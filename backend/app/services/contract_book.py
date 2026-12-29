"""The contracts on some accounts, each with the payments that were made for it, and what else looks like one.

Nothing of this is stored: a payment belongs to a contract because of its payee, day and amount
(services/recurring.py). So a file read in twice, taken back or sorted anew needs no repair here.
"""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median_low
from typing import NamedTuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.money import FROM_FILE, SHARED, Booking, FileImport, MoneyAccount
from app.models.planning import Contract
from app.services.bank_days import add_months, day_of_month
from app.services.categories import EXPENSE, INCOME, RETURNS, SALARY, TRANSFER, kinds
from app.services.importing.payee import shop
from app.services.importing.values import tidy
from app.services.ledger import Ledger
from app.services.recurring import GRACE, ONCE, Payment, Plan, Track, find, follow, follow_once
from app.services.sorting import contract_category

# A yearly payment is found once it was made twice; the second may be a year old itself
LOOK_BACK = timedelta(days=800)
# How long a new price is worth a word
_NEW_PRICE = timedelta(days=60)

# A regular payment of these is a contract even if the amount is another one each time
_CONTRACTS = frozenset(
    "housing energy phone_internet media insurance loan taxes fees salary benefits other_income pension".split()
)
# Here only the very same amount each time says so: whoever goes to the same shop every month has no contract with it
_PURCHASES = frozenset(
    "groceries household eating_out car transit health clothing leisure travel gifts savings investing transfer".split()
)
_NEVER = frozenset({RETURNS, "cash"})
# For everyday spending: the middle one of so many stretches of so many days
_STRETCHES = 3
_STRETCH = timedelta(days=30)


class _Row(NamedTuple):
    """A booking, as far as it matters here."""

    id: int
    account_id: int
    booked_on: date
    amount_cents: int
    payee_key: str
    category: str | None
    counterparty_iban: str | None


@dataclass(frozen=True)
class Reach:
    """How far an account is known."""

    # The last day whose bookings are here; None: there are none
    books: date | None
    # The last day at whose end the balance is known
    known: date

    @property
    def late(self) -> bool:
        """Whether a payment missing in the bookings can still come: not when the balance is newer."""
        return self.books is not None and self.books >= self.known


@dataclass(frozen=True)
class Notice:
    """The last day on which a contract can be cancelled for the end of its term."""

    by: date
    ends_on: date
    # It goes on until then otherwise; None: from then on it can be cancelled at any time
    otherwise: date | None


def notice_of(contract: Contract, today: date) -> Notice | None:
    """None: cancelled already, no term, or the day has passed and nothing renews it."""
    if contract.ends_on is not None or contract.term_ends_on is None:
        return None
    end, day = contract.term_ends_on, day_of_month(contract.term_ends_on)
    count, renews = contract.notice_count or 0, contract.renews_months
    while True:
        by = end - timedelta(weeks=count) if contract.notice_unit == "weeks" else add_months(end, -count, day)
        after = add_months(end, renews, day) if renews else None
        if by >= today:
            return Notice(by, end, after)
        if after is None:
            return None
        end = after


@dataclass
class Followed:
    contract: Contract
    track: Track
    category: str | None
    kind: str
    # Of the last payment
    counterparty_iban: str | None
    reach: Reach
    today: date

    @property
    def cents(self) -> int:
        return self.track.cents

    @property
    def is_once(self) -> bool:
        """Planned for one day: it is due and then over, and belongs to no month."""
        return self.contract.every_months == ONCE

    @property
    def monthly_cents(self) -> int:
        return 0 if self.is_once else round(self.cents / self.contract.every_months)

    @property
    def ended(self) -> bool:
        if self.track.is_over(self.reach.known, late=self.reach.late):
            return True
        return self.contract.ends_on is not None and self.contract.ends_on < self.today

    @property
    def rests(self) -> bool:
        """The last payments did not come: it has probably ended."""
        return self.reach.books is not None and self.track.missed(self.reach.books) >= self.track.rests

    @property
    def runs(self) -> bool:
        return not self.ended and not self.rests

    @property
    def is_payday(self) -> bool:
        chosen = self.contract.is_payday
        return self.cents > 0 and not self.is_once and (chosen if chosen is not None else self.category == SALARY)

    @property
    def is_joint(self) -> bool:
        chosen = self.contract.is_joint
        if self.is_once:
            return False
        return chosen if chosen is not None else self.contract.account.visibility == SHARED

    @property
    def paid_after_end(self) -> Payment | None:
        ends_on, payments = self.contract.ends_on, self.track.payments
        return payments[-1] if ends_on and payments and payments[-1].day > ends_on + GRACE else None

    @property
    def new_price(self):
        change = self.track.change
        return change if change is not None and change.on >= self.today - _NEW_PRICE else None

    def coming(self, until: date) -> list[tuple[date, int]]:
        if not self.runs:
            return []
        return self.track.coming(self.reach.known, until, self.contract.ends_on, late=self.reach.late)

    def next(self) -> date | None:
        if not self.runs:
            return None
        return self.track.next(self.reach.known, self.contract.ends_on, late=self.reach.late)

    def next_due(self) -> date:
        return self.track.next_due(self.reach.known, late=self.reach.late)

    def set_aside(self) -> int:
        """What should be there by now for a cost that comes less than once a month."""
        if self.contract.every_months in (ONCE, 1) or self.cents > 0 or self.next() is None:
            return 0
        return self.track.set_aside(self.reach.known, self.today, late=self.reach.late)


@dataclass(frozen=True)
class Suggested:
    account_id: int
    name: str
    payee_key: str
    plan: Plan
    payments: Sequence[Payment]
    category: str | None
    # A contract that was typed in and probably means this one
    resembles: Contract | None

    @property
    def key(self) -> int:
        """The booking of the latest payment."""
        return self.payments[-1].id


class ContractBook:
    def __init__(self, db: Session, accounts: Iterable[MoneyAccount], ledger: Ledger, today: date):
        self.db = db
        self.today = today
        self.accounts = {account.id: account for account in accounts}
        self.kinds = kinds(db)
        self.reach = self._reaches(ledger)
        self._rows = self._load()
        contracts = db.scalars(
            select(Contract).where(Contract.account_id.in_(self.accounts)).order_by(Contract.id)
        ).all()
        # Payments of each payee that no contract has taken, by the direction the money goes
        self._rest: dict[tuple[int, str, bool], list[_Row]] = defaultdict(list)
        for row in self._rows:
            if row.payee_key and row.amount_cents:
                self._rest[(row.account_id, row.payee_key, row.amount_cents > 0)].append(row)
        self.followed: list[Followed] = []
        self._contract_payments: set[int] = set()
        # What was planned once takes what is left: a payment of a regular contract is not it
        for contract in sorted(contracts, key=lambda contract: contract.every_months == ONCE):
            followed = self._follow(contract, contracts)
            # One that was refused only keeps its payments from being suggested again
            if contract.dismissed_at is None:
                self.followed.append(followed)
                self._contract_payments.update(payment.id for payment in followed.track.payments)
        self.followed.sort(key=lambda followed: followed.contract.id)
        self.suggestions = self._suggest()

    def _reaches(self, ledger: Ledger) -> dict[int, Reach]:
        files = dict(
            self.db.execute(
                select(FileImport.account_id, func.max(FileImport.last_day))
                .where(FileImport.account_id.in_(self.accounts), FileImport.undone_at.is_(None))
                .group_by(FileImport.account_id)
            ).all()
        )
        found = {}
        for account_id in self.accounts:
            balances = ledger.known.get(account_id, [])
            in_files = [balance.day for balance in balances if balance.source == FROM_FILE]
            books = max(
                filter(None, [files.get(account_id), ledger.last_booking_day(account_id), *in_files]), default=None
            )
            known = max(filter(None, [books, balances[-1].day if balances else None]), default=self.today)
            found[account_id] = Reach(books and min(books, self.today), min(known, self.today))
        return found

    def _load(self) -> list[_Row]:
        columns = (getattr(Booking, name) for name in _Row._fields)
        return [
            _Row(*row)
            for row in self.db.execute(
                select(*columns)
                .where(
                    Booking.account_id.in_(self.accounts),
                    Booking.removed_at.is_(None),
                    Booking.booked_on >= self.today - LOOK_BACK,
                    Booking.booked_on <= self.today,
                )
                .order_by(Booking.booked_on, Booking.id)
            )
        ]

    # ---------- Contracts ----------

    def _follow(self, contract: Contract, contracts: Iterable[Contract]) -> Followed:
        incoming = contract.amount_cents > 0
        rows = self._rest.get((contract.account_id, contract.payee_key, incoming), []) if contract.payee_key else []
        others = [
            other.amount_cents
            for other in contracts
            if other is not contract
            and other.every_months != ONCE
            and (other.account_id, other.payee_key) == (contract.account_id, contract.payee_key)
            and (other.amount_cents > 0) == incoming
        ]
        plan = Plan(contract.amount_cents, contract.every_months, contract.due_on)
        if plan.once:
            track, latest = self._follow_once(contract, plan, {row.id for row in rows})
        else:
            payments = [Payment(row.id, row.booked_on, row.amount_cents) for row in rows]
            track = follow(plan, payments, others, early=incoming)
            latest = self._take(rows, {payment.id for payment in track.payments})
        category = contract.category or (latest[-1].category if latest else contract_category(contract.name, incoming))
        kind = self.kind(category, contract.amount_cents)
        # Money from an account of one's own arrives when the standing order leaves there
        track.early = incoming and kind != TRANSFER
        return Followed(
            contract=contract,
            track=track,
            category=category,
            kind=kind,
            counterparty_iban=latest[-1].counterparty_iban if latest else None,
            reach=self.reach[contract.account_id],
            today=self.today,
        )

    @staticmethod
    def _take(rows: list[_Row], paid: set[int]) -> list[_Row]:
        """A payment belongs to one contract only."""
        taken = [row for row in rows if row.id in paid]
        if taken:
            rows[:] = [row for row in rows if row.id not in paid]
        return taken

    def _follow_once(self, contract: Contract, plan: Plan, same_payee: set[int]) -> tuple[Track, list[_Row]]:
        """Among all payments since it was planned: something paid before cannot be it."""
        incoming, planned_on = contract.amount_cents > 0, contract.created_at.date()
        lists = [
            rows
            for (account_id, _, way), rows in self._rest.items()
            if account_id == contract.account_id and way == incoming
        ]
        payments = [
            Payment(row.id, row.booked_on, row.amount_cents)
            for rows in lists
            for row in rows
            if row.booked_on >= planned_on
        ]
        track = follow_once(plan, payments, same_payee, early=incoming)
        paid = {payment.id for payment in track.payments}
        return track, [row for rows in lists for row in self._take(rows, paid)]

    def kind(self, category: str | None, cents: int) -> str:
        """How it counts; without a category the direction decides."""
        return self.kinds.get(category or "", INCOME if cents > 0 else EXPENSE)

    # ---------- Suggestions ----------

    def _suggest(self) -> list[Suggested]:
        found = []
        for (account_id, payee, _), rows in self._rest.items():
            account = self.accounts[account_id]
            category = rows[-1].category if rows else None
            if len(rows) < 2 or category in _NEVER or account.archived_at is not None:
                continue
            like = True if category in _CONTRACTS else False if category in _PURCHASES else None
            payments = [Payment(row.id, row.booked_on, row.amount_cents) for row in rows]
            for regular in find(payments, self.reach[account_id].books or self.today, like):
                found.append((account_id, payee, category, regular))
        names = self._names([regular.payments[-1].id for *_, regular in found])
        suggestions = [
            Suggested(
                account_id=account_id,
                name=names[regular.payments[-1].id] or payee,
                payee_key=payee,
                plan=regular.plan,
                payments=regular.payments,
                category=category,
                resembles=self._resembled(account_id, regular.plan),
            )
            for account_id, payee, category, regular in found
        ]
        # What costs the most in a month comes first, income before it
        return sorted(suggestions, key=lambda s: (s.plan.cents < 0, -abs(s.plan.cents) / s.plan.every, s.key))

    def _names(self, booking_ids: list[int]) -> dict[int, str]:
        columns = select(Booking.id, Booking.counterparty, Booking.purpose).where(Booking.id.in_(booking_ids))
        return {
            booking_id: tidy(shop(counterparty, purpose), 80)
            for booking_id, counterparty, purpose in self.db.execute(columns)
        }

    def _resembled(self, account_id: int, plan: Plan) -> Contract | None:
        """Typed in under a name of its own ("Rent"), or the same contract with a new payee."""
        for followed in self.followed:
            contract = followed.contract
            if (
                contract.account_id == account_id
                and contract.every_months == plan.every
                and (followed.rests or not followed.track.paid)
                and not followed.ended
                and abs(followed.cents - plan.cents) * 20 <= abs(plan.cents)
            ):
                return contract
        return None

    # ---------- Everything else ----------

    def daily_cents(self, account_id: int) -> int | None:
        """What is usually spent in a day besides contracts, as a positive amount; None: too little to go by."""
        books = self.reach[account_id].books
        rows = [row for row in self._rows if row.account_id == account_id]
        if books is None or not rows:
            return None
        regular = self._contract_payments.union(*({p.id for p in s.payments} for s in self.suggestions))
        spent = [
            row
            for row in rows
            if row.id not in regular
            and (row.amount_cents < 0 if row.category is None else self.kinds.get(row.category) == EXPENSE)
        ]
        stretches = []
        for number in range(_STRETCHES):
            last = books - number * _STRETCH
            if last - _STRETCH < rows[0].booked_on - timedelta(days=1):
                break
            stretches.append(-sum(row.amount_cents for row in spent if last - _STRETCH < row.booked_on <= last))
        return max(round(median_low(stretches) / _STRETCH.days), 0) if stretches else None
