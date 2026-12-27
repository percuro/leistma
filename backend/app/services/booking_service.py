"""Looking bookings up, typing them in, sorting them by hand and taking them out."""

import calendar
import re
from collections.abc import Iterable
from datetime import date

from fastapi import status
from sqlalchemy import ColumnElement, String, and_, exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.config import get_teilma
from app.errors import AppError
from app.models.money import BY_HAND, Booking, ImportRow, MoneyAccount
from app.models.sharing import SharedBooking
from app.models.user import User
from app.schemas.money import BookingCreate, BookingPage, BookingRead, BookingUpdate, SharedRead, TradeRead
from app.services import categories
from app.services.auth_service import utcnow
from app.services.import_service import ImportService
from app.services.importing.payee import fingerprint, payee_key
from app.services.importing.values import tidy
from app.services.money_access import MoneyAccess, readable
from app.services.sorting import Sorter, resort_payees

PAGE = 60
UNSORTED = "none"
_AMOUNT = re.compile(r"[-+−]?(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?")


def read_shared(shared: SharedBooking, user_id: int) -> SharedRead:
    """Others see only that and by whom it was shared: the group is a matter of who is in it."""
    mine = shared.user_id == user_id
    read = SharedRead(mine=mine, by=shared.user.display_name, sent_on=shared.sent_on, arrived=shared.path is not None)
    if mine:
        teilma = get_teilma()
        read.title, read.group_name = shared.title, shared.group_name
        read.url = teilma.url + shared.path if teilma and shared.path else None
        read.currency, read.my_share_cents = shared.currency, shared.my_share_cents
    return read


def read_booking(booking: Booking, user_id: int) -> BookingRead:
    trade = booking.trade
    return BookingRead(
        id=booking.id,
        account_id=booking.account_id,
        booked_on=booking.booked_on,
        value_on=booking.value_on,
        amount_cents=booking.amount_cents,
        counterparty=booking.counterparty,
        counterparty_iban=booking.counterparty_iban,
        purpose=booking.purpose,
        booking_type=booking.booking_type,
        category=booking.category,
        category_source=booking.category_source,
        note=booking.note,
        by_hand=booking.import_id is None,
        trade=TradeRead(isin=trade.isin, name=trade.name, shares=trade.shares) if trade else None,
        shared=read_shared(booking.shared, user_id) if booking.shared else None,
    )


def month_days(month: str) -> tuple[date, date]:
    """First and last day of "2026-12"."""
    year, number = int(month[:4]), int(month[5:])
    return date(year, number, 1), date(year, number, calendar.monthrange(year, number)[1])


def _amount(text: str) -> tuple[int, int] | None:
    """What a search for "40" or "39,90" means in cents: from, to."""
    found = _AMOUNT.fullmatch(text.replace("€", "").strip())
    if found is None or len(found[1]) > 12:
        return None
    euros = int(found[1].replace(".", "")) * 100
    if found[2] is None:
        return euros, euros + 99
    cents = euros + int(found[2].ljust(2, "0"))
    return cents, cents


def _matches(text: str) -> ColumnElement[bool]:
    """Every word somewhere in the texts, or the amount."""
    fields = func.casefold(
        Booking.counterparty + " " + Booking.purpose + " " + Booking.note + " " + Booking.booking_type, type_=String
    )
    found = and_(*(fields.contains(word, autoescape=True) for word in text.casefold().split()))
    amount = _amount(text)
    return found if amount is None else or_(found, func.abs(Booking.amount_cents).between(*amount))


def _cursor(text: str) -> ColumnElement[bool]:
    day, _, number = text.partition("_")
    try:
        before, booking_id = date.fromisoformat(day), int(number)
    except ValueError as exc:
        raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "cursor_invalid", "No such page") from exc
    return or_(Booking.booked_on < before, and_(Booking.booked_on == before, Booking.id < booking_id))


class BookingService:
    def __init__(self, db: Session, user: User, today: date):
        self.db = db
        self.user = user
        self.today = today
        self.access = MoneyAccess(db, user)

    def page(
        self,
        account_id: int | None = None,
        category: str | None = None,
        month: str | None = None,
        search: str | None = None,
        before: str | None = None,
    ) -> BookingPage:
        """The newest first."""
        conditions = [Booking.removed_at.is_(None)]
        if account_id is not None:
            conditions.append(Booking.account_id == self.access.get_readable(account_id).id)
        else:
            conditions.append(Booking.account_id.in_(select(MoneyAccount.id).where(readable(self.user.id))))
        if category == UNSORTED:
            conditions.append(Booking.category.is_(None))
        elif category:
            conditions.append(Booking.category == category)
        if month:
            conditions.append(Booking.booked_on.between(*month_days(month)))
        if search and search.strip():
            conditions.append(_matches(search.strip()))
        count, total = self.db.execute(
            select(func.count(), func.coalesce(func.sum(Booking.amount_cents), 0)).where(*conditions)
        ).one()
        if before:
            conditions.append(_cursor(before))
        found = list(
            self.db.scalars(
                select(Booking)
                .options(selectinload(Booking.trade), selectinload(Booking.shared))
                .where(*conditions)
                .order_by(Booking.booked_on.desc(), Booking.id.desc())
                .limit(PAGE + 1)
            )
        )
        shown = found[:PAGE]
        return BookingPage(
            bookings=[read_booking(booking, self.user.id) for booking in shown],
            count=count,
            sum_cents=total,
            next=f"{shown[-1].booked_on}_{shown[-1].id}" if len(found) > PAGE else None,
        )

    # ---------- Typing in ----------

    def create(self, data: BookingCreate) -> BookingRead:
        account = self.access.get_readable(data.account_id)
        if not account.has_bookings:
            raise AppError(status.HTTP_409_CONFLICT, "no_bookings_here", "This kind of account has no bookings")
        self._ensure_past(data.booked_on)
        booking = Booking(account_id=account.id, note=data.note.strip(), created_at=utcnow())
        self._set_texts(booking, data.booked_on, data.amount_cents, data.counterparty, data.purpose)
        self.db.add(booking)
        self.db.flush()
        if data.category is not None:
            self._sort_by_hand([booking], data.category)
        else:
            Sorter(self.db, account).sort([booking])
        self.db.commit()
        return read_booking(booking, self.user.id)

    def _ensure_past(self, day: date) -> None:
        if day > self.today:
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "day_in_future", "This day is still to come")

    @staticmethod
    def _set_texts(booking: Booking, day: date, cents: int, counterparty: str, purpose: str) -> None:
        booking.booked_on, booking.amount_cents = day, cents
        booking.counterparty, booking.purpose = tidy(counterparty, 200), tidy(purpose, 2000)
        booking.fingerprint = fingerprint(day, cents, booking.counterparty, booking.purpose)
        booking.payee_key = payee_key(booking.counterparty, booking.purpose)

    def update(self, booking_id: int, data: BookingUpdate) -> BookingRead:
        booking = self.access.get_booking(booking_id)
        given = data.model_dump(exclude_unset=True)
        if data.note is not None:
            booking.note = data.note.strip()
        texts = {key: value for key, value in given.items() if key not in ("category", "note") and value is not None}
        if texts:
            if booking.import_id is not None or self._in_a_file(booking):
                raise AppError(status.HTTP_409_CONFLICT, "booking_from_file", "What the bank wrote cannot be changed")
            self._ensure_past(texts.get("booked_on", booking.booked_on))
            self._set_texts(
                booking,
                texts.get("booked_on", booking.booked_on),
                texts.get("amount_cents", booking.amount_cents),
                texts.get("counterparty", booking.counterparty),
                texts.get("purpose", booking.purpose),
            )
        if data.category is not None:
            self._sort_by_hand([booking], data.category)
        elif "category" in given:
            booking.category = booking.category_source = None
            self.db.flush()
            resort_payees(self.db, [booking.payee_key])
            Sorter(self.db, booking.account).sort([booking])
        self.db.commit()
        return read_booking(booking, self.user.id)

    # ---------- Sorting by hand ----------

    def sort(self, booking_ids: Iterable[int], category: str) -> int:
        """The same answer for several bookings; returns how many others followed."""
        also = self._sort_by_hand([self.access.get_booking(booking_id) for booking_id in set(booking_ids)], category)
        self.db.commit()
        return also

    def _sort_by_hand(self, bookings: list[Booking], category: str) -> int:
        categories.ensure_known(self.db, category)
        for booking in bookings:
            booking.category, booking.category_source = category, BY_HAND
        self.db.flush()
        changed = resort_payees(self.db, {booking.payee_key for booking in bookings})
        # Only those the person sees: how many followed elsewhere is not theirs to know
        return sum(changed[account_id] for account_id in self.access.readable_ids())

    # ---------- Taking out ----------

    def _in_a_file(self, booking: Booking) -> bool:
        return bool(self.db.scalar(select(exists().where(ImportRow.booking_id == booking.id))))

    def remove(self, booking_id: int) -> bool:
        """True: it can be brought back. One that a file lists stays as a mark, otherwise the next
        file would bring it again; one that was only typed in is gone."""
        booking = self.access.get_booking(booking_id)
        ImportService(self.db, self.user).settle_without(booking)
        self.db.flush()
        keep = booking.import_id is not None or self._in_a_file(booking)
        if keep:
            booking.removed_at = utcnow()
        else:
            self.db.delete(booking)
        self.db.commit()
        return keep

    def restore(self, booking_id: int) -> BookingRead:
        booking = self.access.get_booking(booking_id, removed=True)
        booking.removed_at = None
        self.db.commit()
        return read_booking(booking, self.user.id)
