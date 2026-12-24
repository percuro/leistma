"""A month at a glance: what was spent on what, beside what is usual."""

from collections import defaultdict
from datetime import date
from statistics import median_low

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.money import Booking, MoneyAccount
from app.models.user import User
from app.schemas.planning import MonthCategory, MonthRead
from app.services.bank_days import add_months
from app.services.booking_service import month_days
from app.services.categories import EXPENSE, INCOME, SAVING, kinds
from app.services.money_access import readable

# "Usual" is the middle one of so many whole months
_COMPARED = 3


def month_name(day: date) -> str:
    return f"{day:%Y-%m}"


class MonthService:
    def __init__(self, db: Session, user: User, today: date):
        self.db = db
        self.today = today
        self._mine = select(MoneyAccount.id).where(readable(user.id))
        self.kinds = kinds(db)

    def _accounts(self) -> dict[int, tuple[date, date]]:
        """The first and the last booking of each account."""
        return {
            account_id: (first, last)
            for account_id, first, last in self.db.execute(
                select(Booking.account_id, func.min(Booking.booked_on), func.max(Booking.booked_on))
                .where(Booking.account_id.in_(self._mine), Booking.removed_at.is_(None))
                .group_by(Booking.account_id)
            )
        }

    def _sums(self, first: date, last: date) -> dict[str, dict[str | None, int]]:
        """Kind -> category -> cents. Without a category the direction decides."""
        incoming = case((Booking.category.is_(None), Booking.amount_cents > 0), else_=False)
        found: dict[str, dict[str | None, int]] = {EXPENSE: {}, INCOME: {}, SAVING: {}}
        for category, is_incoming, cents in self.db.execute(
            select(Booking.category, incoming, func.sum(Booking.amount_cents))
            .where(
                Booking.account_id.in_(self._mine),
                Booking.removed_at.is_(None),
                Booking.booked_on.between(first, last),
            )
            .group_by(Booking.category, incoming)
        ):
            kind = self.kinds.get(category or "", INCOME if is_incoming else EXPENSE)
            if kind in found:
                found[kind][category] = cents
        return found

    def _compared(self, start: date, accounts: dict[int, tuple[date, date]]) -> list[date]:
        """The whole months before this one. An account that joined later would make the usual too small,
        so they begin with the youngest of those that are still used."""
        used = [first for first, last in accounts.values() if last >= start]
        if not used:
            return []
        since, until = max(used), max(last for _, last in accounts.values())
        months = [add_months(start, -back) for back in range(1, _COMPARED + 1)]
        return [
            month for month in months if since <= month.replace(day=5) and month_days(month_name(month))[1] <= until
        ]

    def read(self, month: str) -> MonthRead:
        start, end = month_days(month)
        accounts = self._accounts()
        sums = self._sums(start, end)
        usual_months = [self._sums(*month_days(month_name(past)))[EXPENSE] for past in self._compared(start, accounts)]
        running = start <= self.today <= end
        usual: dict[str | None, int] = defaultdict(int)
        if usual_months:
            for category in {category for past in usual_months for category in past}:
                usual[category] = -median_low([past.get(category, 0) for past in usual_months])
        spent = {category: -cents for category, cents in sums[EXPENSE].items()}
        # Still to come this month
        shown = set(spent) | ({category for category, cents in usual.items() if cents > 0} if running else set())
        rows = [
            MonthCategory(
                category=category,
                amount_cents=spent.get(category, 0),
                usual_cents=usual[category] if usual_months and category is not None else None,
            )
            for category in shown
        ]
        rows.sort(
            key=lambda row: (row.category is None, -row.amount_cents, -(row.usual_cents or 0), row.category or "")
        )
        totals = [-sum(past.values()) for past in usual_months]
        return MonthRead(
            month=month,
            months=self._months(accounts),
            known_on=max((last for _, last in accounts.values()), default=None),
            spent=rows,
            spent_cents=sum(spent.values()),
            usual_cents=median_low(totals) if totals else None,
            income_cents=sum(sums[INCOME].values()),
            saved_cents=-sum(sums[SAVING].values()),
        )

    def _months(self, accounts: dict[int, tuple[date, date]]) -> list[str]:
        if not accounts:
            return []
        first, month = min(first for first, _ in accounts.values()).replace(day=1), self.today.replace(day=1)
        found = []
        while month >= first:
            found.append(month_name(month))
            month = add_months(month, -1)
        return found
