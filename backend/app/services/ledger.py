"""How much is on an account, and whether the bookings add up.

A balance is known from a file or typed in (models.money.Balance); the bookings carry it on from
there. Seen the other way round, every known balance says what must have been on the account
before the first booking here. As long as nothing is missing, all of them say the same; where two
neighbours differ, bookings between them are missing or there twice.

What only has a value now and then (a depot, a house) is worth what was last typed in.
"""

from bisect import bisect_right
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from itertools import accumulate, pairwise

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.models.money import (
    FROM_FILE,
    ROW_DOUBT,
    ROW_KNOWN,
    ROW_NEW,
    Balance,
    Booking,
    FileImport,
    ImportRow,
    MoneyAccount,
)


@dataclass(frozen=True)
class Known:
    """A known balance; `start` is what it says was there before the first booking."""

    id: int
    day: date
    amount_cents: int
    source: str
    import_id: int | None
    start: int


@dataclass(frozen=True)
class Gap:
    """Between two known balances the bookings miss `missing_cents` (positive: money came in)."""

    after: date
    until: date
    missing_cents: int


@dataclass(frozen=True)
class Standing:
    amount_cents: int
    # The day it was last known for certain
    known_on: date


class Ledger:
    def __init__(self, db: Session, accounts: Iterable[MoneyAccount]):
        self.db = db
        self.accounts = {account.id: account for account in accounts}
        ids = list(self.accounts)
        totals: dict[int, list[tuple[date, int]]] = defaultdict(list)
        for account_id, day, cents in db.execute(
            select(Booking.account_id, Booking.booked_on, func.sum(Booking.amount_cents))
            .where(Booking.account_id.in_(ids), Booking.removed_at.is_(None))
            .group_by(Booking.account_id, Booking.booked_on)
            .order_by(Booking.booked_on)
        ):
            totals[account_id].append((day, cents))
        self._days = {account_id: [day for day, _ in rows] for account_id, rows in totals.items()}
        self._sums = {
            account_id: list(accumulate((cents for _, cents in rows), initial=0)) for account_id, rows in totals.items()
        }
        came_later = self._came_later(ids)
        self.known: dict[int, list[Known]] = defaultdict(list)
        for row in db.scalars(select(Balance).where(Balance.account_id.in_(ids)).order_by(Balance.day, Balance.id)):
            included = self._sum(row.account_id, row.day) - came_later.get(row.id, 0)
            self.known[row.account_id].append(
                Known(row.id, row.day, row.amount_cents, row.source, row.import_id, row.amount_cents - included)
            )

    def _came_later(self, account_ids: list[int]) -> dict[int, int]:
        """Bookings on the day of a balance that it does not contain yet.

        A file made in the middle of a day lists only what was booked so far; the rest of that day
        comes with the next file. And who types in a balance and then a payment means: this goes off it.
        """
        listed = exists().where(
            ImportRow.import_id == Balance.import_id,
            ImportRow.booking_id == Booking.id,
            ImportRow.status.in_((ROW_NEW, ROW_KNOWN, ROW_DOUBT)),
        )
        same_day = (Booking.account_id == Balance.account_id) & (Booking.booked_on == Balance.day)
        in_no_line = (Balance.source == FROM_FILE) & (Balance.day >= FileImport.first_day) & ~listed
        typed_after = (
            (Balance.source != FROM_FILE) & Booking.import_id.is_(None) & (Booking.created_at > Balance.created_at)
        )
        return dict(
            self.db.execute(
                select(Balance.id, func.sum(Booking.amount_cents))
                .outerjoin(FileImport, FileImport.id == Balance.import_id)
                .join(Booking, same_day)
                .where(Balance.account_id.in_(account_ids), Booking.removed_at.is_(None), in_no_line | typed_after)
                .group_by(Balance.id)
            ).all()
        )

    def _sum(self, account_id: int, day: date) -> int:
        """Every booking up to the end of that day."""
        days = self._days.get(account_id)
        return self._sums[account_id][bisect_right(days, day)] if days else 0

    def now(self, account_id: int) -> Standing | None:
        """The balance after every booking that is here; None when none was ever known."""
        known = self.known.get(account_id)
        if not known:
            return None
        last = known[-1]
        if not self.accounts[account_id].has_bookings:
            return Standing(last.amount_cents, last.day)
        return Standing(last.start + self._sums.get(account_id, [0])[-1], last.day)

    def on(self, account_id: int, day: date) -> int | None:
        """The balance at the end of a day, None where nothing is known about it."""
        known = self.known.get(account_id)
        if not known:
            return None
        before = [item for item in known if item.day <= day]
        if not self.accounts[account_id].has_bookings:
            return before[-1].amount_cents if before else None
        if before:
            return before[-1].start + self._sum(account_id, day)
        # Backwards from the first known balance, as far as there are bookings
        days = self._days.get(account_id)
        if not days or day < days[0]:
            return None
        return known[0].start + self._sum(account_id, day)

    def _missing(self, account_id: int, earlier: Known, later: Known) -> int:
        """What the bookings between two known balances do not explain.

        Before the first booking there is nothing to miss: savings whose balance is typed in once a
        month are complete that way."""
        days = self._days.get(account_id)
        return later.start - earlier.start if days and days[0] <= later.day else 0

    def gaps(self, account_id: int) -> list[Gap]:
        if not self.accounts[account_id].has_bookings:
            return []
        return [
            Gap(earlier.day, later.day, missing)
            for earlier, later in pairwise(self.known.get(account_id, []))
            if (missing := self._missing(account_id, earlier, later))
        ]

    def check(self, account_id: int, import_id: int) -> tuple[str, int | None]:
        """Whether a file fits what was known before: "missing" (it names no balance), "first"
        (nothing to compare it with), "ok", or "gap" with the amount that is missing."""
        known = self.known.get(account_id, [])
        own = [position for position, item in enumerate(known) if item.import_id == import_id]
        if not own:
            return "missing", None
        steps = [self._missing(account_id, known[position - 1], known[position]) for position in own if position > 0]
        if not steps:
            return "first", None
        missing = sum(steps)
        return ("gap", missing) if any(steps) else ("ok", None)

    def last_booking_day(self, account_id: int) -> date | None:
        days = self._days.get(account_id)
        return days[-1] if days else None
