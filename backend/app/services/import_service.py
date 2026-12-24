"""Reading a file into an account: find what is new, keep a record of every line, undo it again.

Nothing is left out silently. Each line of a file is one of these (models.money.ImportRow):

- new: made a booking
- known: the booking was there already, from an earlier file or by hand
- doubt: looks like a booking that is there but not quite; waits in the review list for "keep one"
  or "keep both"
- skipped: no booking yet (still pending at the bank)
- error: could not be read

Two equal bookings on one day are no duplicate: they are counted. If the file has two and the
account one, one is new.
"""

import hashlib
import threading
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from fastapi import status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.money import (
    BY_HAND,
    FROM_FILE,
    KIND_CARD,
    ROW_DOUBT,
    ROW_ERROR,
    ROW_KNOWN,
    ROW_NEW,
    Balance,
    Booking,
    FileImport,
    ImportRow,
    MoneyAccount,
    Trade,
)
from app.models.user import User
from app.services.auth_service import utcnow
from app.services.importing import read_file
from app.services.importing.payee import fingerprint, payee_key
from app.services.importing.types import Mapping, ParsedBooking, ParsedFile, ParsedTrade, UnknownCsv, UnreadableFile
from app.services.importing.values import tidy
from app.services.money_access import MoneyAccess
from app.services.sorting import Sorter, resort_iban

# Two formats of a bank, or a booking typed in by hand, may differ by a weekend
NEAR = timedelta(days=3)
# One import at a time: finding what is new and storing it must not overlap (a single process, see Dockerfile)
_one_at_a_time = threading.Lock()


@dataclass
class Counts:
    new: int = 0
    known: int = 0
    doubt: int = 0
    skipped: int = 0
    error: int = 0
    # New bookings of this import somebody sorted or annotated by hand: lost when it is undone
    by_hand: int = 0


def counts_of(db: Session, import_ids: list[int]) -> dict[int, Counts]:
    found: dict[int, Counts] = defaultdict(Counts)
    for import_id, row_status, count in db.execute(
        select(ImportRow.import_id, ImportRow.status, func.count())
        .where(ImportRow.import_id.in_(import_ids))
        .group_by(ImportRow.import_id, ImportRow.status)
    ):
        setattr(found[import_id], row_status, count)
    for import_id, count in db.execute(
        select(Booking.import_id, func.count())
        .where(Booking.import_id.in_(import_ids), (Booking.category_source == BY_HAND) | (Booking.note != ""))
        .group_by(Booking.import_id)
    ):
        found[import_id].by_hand = count
    return found


def _content(parsed: ParsedBooking) -> dict:
    """What a line in doubt says, to make the booking later."""
    return {
        "booked_on": parsed.booked_on.isoformat(),
        "value_on": parsed.value_on.isoformat() if parsed.value_on else None,
        "amount_cents": parsed.amount_cents,
        "counterparty": parsed.counterparty,
        "counterparty_iban": parsed.counterparty_iban,
        "purpose": parsed.purpose,
        "booking_type": parsed.booking_type,
        "bank_ref": parsed.bank_ref,
        "trade": vars(parsed.trade) if parsed.trade else None,
    }


def _from_content(line: int, content: dict) -> ParsedBooking:
    value_on, trade = content["value_on"], content["trade"]
    return ParsedBooking(
        line=line,
        **{
            **content,
            "booked_on": date.fromisoformat(content["booked_on"]),
            "value_on": date.fromisoformat(value_on) if value_on else None,
            "trade": ParsedTrade(**trade) if trade else None,
        },
    )


class _Matcher:
    """Finds for each line of a file the booking that is there already. Each is found only once."""

    def __init__(self, bookings: list[Booking], formats: dict[int | None, str], parsed: ParsedFile):
        self.free = {booking.id: booking for booking in bookings}
        self.formats = formats
        self.format = parsed.format
        self.first, self.last = parsed.days
        self.by_ref: dict[tuple[str, int], list[int]] = defaultdict(list)
        self.by_print: dict[str, list[int]] = defaultdict(list)
        self.by_amount: dict[int, list[int]] = defaultdict(list)
        for booking in bookings:
            if booking.bank_ref:
                self.by_ref[booking.bank_ref, booking.amount_cents].append(booking.id)
            self.by_print[booking.fingerprint].append(booking.id)
            self.by_amount[booking.amount_cents].append(booking.id)

    def _take(self, ids: list[int]) -> Booking | None:
        return next((self.free.pop(booking_id) for booking_id in ids if booking_id in self.free), None)

    def same(self, parsed: ParsedBooking, print_: str) -> Booking | None:
        found = self._take(self.by_ref[parsed.bank_ref, parsed.amount_cents]) if parsed.bank_ref else None
        return found or self._take(self.by_print[print_])

    def similar(self, parsed: ParsedBooking) -> Booking | None:
        """The same amount at nearly the same time, in a booking no line of the file accounts for."""
        near = [
            booking
            for booking_id in self.by_amount[parsed.amount_cents]
            if (booking := self.free.get(booking_id)) is not None
            and booking.removed_at is None
            and self._could_be(booking, parsed)
        ]
        if not near:
            return None
        nearest = min(near, key=lambda booking: (abs(booking.booked_on - parsed.booked_on), booking.id))
        return self.free.pop(nearest.id)

    def _could_be(self, booking: Booking, parsed: ParsedBooking) -> bool:
        if abs(booking.booked_on - parsed.booked_on) > NEAR:
            return False
        if self.formats.get(booking.import_id) != self.format:
            return True
        # A file of the same kind would list it as it did before, if it reaches that far
        return self.first <= booking.booked_on <= self.last


class ImportService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.access = MoneyAccess(db, user)

    # ---------- Reading in ----------

    def read_in(self, account_id: int, file_name: str, data: bytes) -> FileImport | UnknownCsv:
        """The import, or for the CSV of an unknown bank its columns: then the account needs a mapping."""
        account = self.access.get_readable(account_id)
        if not account.has_bookings:
            raise AppError(status.HTTP_409_CONFLICT, "no_bookings_here", "This kind of account has no bookings")
        try:
            parsed = read_file(data, Mapping(**account.csv_mapping) if account.csv_mapping else None)
        except UnknownCsv as unknown:
            return unknown
        except UnreadableFile as exc:
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, exc.code, str(exc)) from exc
        if not parsed.bookings:
            self._nothing_in_it(parsed)
        self._ensure_right_account(account, parsed)
        checksum = hashlib.sha256(data).hexdigest()
        with _one_at_a_time:
            self._ensure_new_file(account, checksum)
            return self._store(account, file_name, checksum, parsed)

    @staticmethod
    def _nothing_in_it(parsed: ParsedFile) -> None:
        unreadable = next((line for line in parsed.left_out if line.status == ROW_ERROR), None)
        if unreadable is not None:
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "nothing_readable",
                "No line of this file could be read",
                reason=unreadable.reason,
                line=unreadable.line,
            )
        if not parsed.balances:
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "file_empty", "There are no bookings in this file")

    def _ensure_right_account(self, account: MoneyAccount, parsed: ParsedFile) -> None:
        """Bookings in the wrong account are the most tedious mistake: refuse what cannot be right."""
        other = None
        if parsed.iban is not None and parsed.iban != account.iban:
            other = self.db.scalar(
                select(MoneyAccount).where(
                    MoneyAccount.iban == parsed.iban, MoneyAccount.id.in_(self.access.readable_ids())
                )
            )
        wrong_iban = parsed.iban is not None and account.iban is not None and parsed.iban != account.iban
        wrong_bank = "other" not in (parsed.bank, account.bank) and parsed.bank != account.bank
        wrong_kind = parsed.format == "csv:dkb-card" and account.kind != KIND_CARD
        if other is not None or wrong_iban or wrong_bank or wrong_kind:
            raise AppError(
                status.HTTP_409_CONFLICT,
                "other_account",
                "This file belongs to another account",
                account=other.name if other is not None else None,
            )

    def _ensure_new_file(self, account: MoneyAccount, checksum: str) -> None:
        before = self.db.scalar(
            select(FileImport.created_at)
            .where(FileImport.account_id == account.id, FileImport.checksum == checksum, FileImport.undone_at.is_(None))
            .limit(1)
        )
        if before is not None:
            raise AppError(
                status.HTTP_409_CONFLICT,
                "file_known",
                "This file was read in before",
                day=before.date().isoformat(),
            )

    def _store(self, account: MoneyAccount, file_name: str, checksum: str, parsed: ParsedFile) -> FileImport:
        first_day, last_day = parsed.days
        file_import = FileImport(
            account_id=account.id,
            user_id=self.user.id,
            file_name=tidy(file_name, 160) or "?",
            format=parsed.format,
            checksum=checksum,
            first_day=first_day,
            last_day=last_day,
        )
        self.db.add(file_import)
        self.db.flush()
        rows = [
            ImportRow(
                import_id=file_import.id,
                line=line.line,
                status=line.status,
                reason=line.reason,
                content={"text": line.text},
            )
            for line in parsed.left_out
        ]
        made = self._bookings(account, file_import, parsed, rows)
        for balance in parsed.balances:
            self.db.add(
                Balance(
                    account_id=account.id,
                    day=balance.day,
                    amount_cents=balance.amount_cents,
                    source=FROM_FILE,
                    import_id=file_import.id,
                )
            )
        # What the file knows about the account and nobody has said yet
        new_iban = parsed.iban if account.iban is None else None
        account.iban = account.iban or parsed.iban
        if account.bank == "other":
            account.bank = parsed.bank
        self.db.add_all(rows)
        self.db.flush()
        Sorter(self.db, account).sort(made)
        resort_iban(self.db, new_iban)
        self.db.commit()
        return file_import

    def _bookings(
        self, account: MoneyAccount, file_import: FileImport, parsed: ParsedFile, rows: list[ImportRow]
    ) -> list[Booking]:
        """Makes the new ones and adds a row for every booking of the file."""
        if not parsed.bookings:
            return []
        first_day, last_day = parsed.days
        # Those taken out by hand count too: the next file must not bring them back
        there = list(
            self.db.scalars(
                select(Booking)
                .where(Booking.account_id == account.id, Booking.booked_on.between(first_day - NEAR, last_day + NEAR))
                .order_by(Booking.id)
            )
        )
        formats: dict[int | None, str] = dict(
            self.db.execute(select(FileImport.id, FileImport.format).where(FileImport.account_id == account.id)).all()
        )
        matcher = _Matcher(there, formats, parsed)
        prints = {
            line.line: fingerprint(line.booked_on, line.amount_cents, line.counterparty, line.purpose)
            for line in parsed.bookings
        }
        # First every line that is certain, so that a doubtful one never takes its booking away
        known = {line.line: matcher.same(line, prints[line.line]) for line in parsed.bookings}
        made: list[Booking] = []
        for line in parsed.bookings:
            row = ImportRow(import_id=file_import.id, line=line.line)
            rows.append(row)
            if (same := known[line.line]) is not None:
                row.status, row.booking_id = ROW_KNOWN, same.id
            elif (similar := matcher.similar(line)) is not None:
                row.status, row.booking_id, row.content = ROW_DOUBT, similar.id, _content(line)
            else:
                row.status, row.booking = ROW_NEW, _booking(account.id, file_import.id, line, prints[line.line])
                made.append(row.booking)
        return made

    # ---------- Deciding on a line in doubt ----------

    def decide(self, row_id: int, keep: str) -> None:
        """ "one": it is the booking that is there; "both": it is another one."""
        with _one_at_a_time:
            row = self.access.get_import_row(row_id)
            if row.status != ROW_DOUBT or row.file_import.undone_at is not None:
                raise AppError(status.HTTP_409_CONFLICT, "already_decided", "This line is not in doubt any more")
            line = _from_content(row.line, row.content)
            if keep == "both" or row.booking is None:
                self._make_new(row, line)
            else:
                _take_over(row.booking, line)
                row.status, row.content = ROW_KNOWN, None
            self.db.commit()

    def _make_new(self, row: ImportRow, line: ParsedBooking) -> None:
        account = row.file_import.account
        print_ = fingerprint(line.booked_on, line.amount_cents, line.counterparty, line.purpose)
        booking = _booking(account.id, row.import_id, line, print_)
        row.status, row.booking, row.content = ROW_NEW, booking, None
        self.db.add(booking)
        self.db.flush()
        Sorter(self.db, account).sort([booking])

    def settle_without(self, booking: Booking) -> None:
        """The booking goes: lines that only looked like it are the only ones there now."""
        for row in self.db.scalars(
            select(ImportRow).where(ImportRow.booking_id == booking.id, ImportRow.status == ROW_DOUBT)
        ).all():
            self._make_new(row, _from_content(row.line, row.content))

    # ---------- Undoing ----------

    def undo(self, import_id: int) -> FileImport:
        """Takes back everything the file brought. Bookings another file has as well stay and
        belong to that one from now on."""
        with _one_at_a_time:
            file_import = self.access.get_import(import_id)
            if file_import.undone_at is not None:
                return file_import
            also_in = dict(
                self.db.execute(
                    select(ImportRow.booking_id, func.max(ImportRow.import_id))
                    .join(FileImport, FileImport.id == ImportRow.import_id)
                    .join(Booking, Booking.id == ImportRow.booking_id)
                    .where(
                        Booking.import_id == import_id,
                        ImportRow.import_id != import_id,
                        ImportRow.status == ROW_KNOWN,
                        FileImport.undone_at.is_(None),
                    )
                    .group_by(ImportRow.booking_id)
                ).all()
            )
            for booking in self.db.scalars(select(Booking).where(Booking.id.in_(also_in))):
                booking.import_id = also_in[booking.id]
            self.db.flush()
            self.db.execute(delete(Booking).where(Booking.import_id == import_id))
            self.db.execute(delete(Balance).where(Balance.import_id == import_id))
            file_import.undone_at = utcnow()
            self.db.flush()
            self.db.expire_all()
            # What only looked like one of the bookings that are gone now is the only one there
            alone = self.db.scalars(
                select(ImportRow)
                .join(FileImport)
                .where(
                    FileImport.account_id == file_import.account_id,
                    FileImport.undone_at.is_(None),
                    ImportRow.status == ROW_DOUBT,
                    ImportRow.booking_id.is_(None),
                )
            )
            for row in alone.all():
                self._make_new(row, _from_content(row.line, row.content))
            self.db.commit()
            return file_import


def _booking(account_id: int, import_id: int, line: ParsedBooking, print_: str) -> Booking:
    trade = line.trade
    return Booking(
        account_id=account_id,
        import_id=import_id,
        booked_on=line.booked_on,
        value_on=line.value_on,
        amount_cents=line.amount_cents,
        counterparty=line.counterparty,
        counterparty_iban=line.counterparty_iban,
        purpose=line.purpose,
        booking_type=line.booking_type,
        bank_ref=line.bank_ref,
        fingerprint=print_,
        payee_key=payee_key(line.counterparty, line.purpose),
        trade=Trade(isin=trade.isin, name=trade.name, shares=trade.shares) if trade is not None else None,
    )


def _take_over(booking: Booking, line: ParsedBooking) -> None:
    """The booking is known under the words of this file from now on, so the next one raises no doubt.
    One typed in by hand also gets what only the bank knows; category and note stay."""
    booking.fingerprint = fingerprint(line.booked_on, line.amount_cents, line.counterparty, line.purpose)
    booking.bank_ref = line.bank_ref or booking.bank_ref
    if booking.import_id is None:
        booking.booked_on, booking.value_on = line.booked_on, line.value_on
        booking.counterparty = line.counterparty or booking.counterparty
        booking.counterparty_iban = line.counterparty_iban
        booking.purpose = line.purpose or booking.purpose
        booking.booking_type = line.booking_type
        booking.payee_key = payee_key(booking.counterparty, booking.purpose)
