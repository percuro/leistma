"""What is still free until the next income, how the balance will go on, how long the savings last.

For one person: the everyday accounts whose bookings they read, or the ones they chose. What is
expected comes from the contracts and from what was usually spent; nothing of it is stored.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cached_property

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.money import MoneyAccount
from app.models.pension import PensionProfile
from app.models.planning import ELSEWHERE, ON_THE_ACCOUNT, PlanningSettings
from app.models.user import User
from app.schemas.overview import OverviewDue, OverviewFree
from app.schemas.planning import (
    AheadNotice,
    ComingRead,
    CurvePoint,
    EmergencyRead,
    EverydayAccount,
    FreeRead,
    OutlookRead,
    OutlookSettings,
    OutlookSettingsUpdate,
)
from app.services.bank_days import add_months
from app.services.categories import EXPENSE, TRANSFER
from app.services.contract_book import ContractBook, Followed, notice_of
from app.services.contract_service import SOON
from app.services.ledger import Ledger, Standing
from app.services.money_access import MoneyAccess, reads_bookings

EVERYDAY_KINDS = ("giro", "credit_card")
SAVINGS = "savings"
CARD = "credit_card"
# No income is expected later than this
_PAYDAY_WITHIN = timedelta(days=62)
_BACK, _AHEAD = 28, 35
# A balance this old still counts as today's: what was spent since then is not worth a guess
FRESH = timedelta(days=3)
_MONTH = 30


@dataclass(frozen=True)
class Coming:
    followed: Followed
    day: date
    cents: int


def settings_of(db: Session, user_id: int) -> PlanningSettings:
    """The stored ones, or the defaults in a row that is not in the database yet."""
    return db.get(PlanningSettings, user_id) or PlanningSettings(
        user_id=user_id, buffer_cents=0, emergency_months=3, takes_part=True
    )


class Outlook:
    def __init__(self, db: Session, user: User, today: date):
        self.db = db
        self.today = today
        self.access = MoneyAccess(db, user)
        self.settings = settings_of(db, user.id)
        self.visible = [account for account in self.access.visible_accounts() if account.archived_at is None]
        self.ledger = Ledger(db, self.visible)
        self.reads = [account for account in self.visible if reads_bookings(user.id, account)]
        self.book = ContractBook(db, self.reads, self.ledger, today)
        self.everyday = self._chosen(
            self.settings.everyday_accounts, [a for a in self.reads if a.has_bookings], EVERYDAY_KINDS
        )
        self.emergency_accounts = self._chosen(self.settings.emergency_accounts, self.visible, (SAVINGS,))
        self._standings = {account.id: self.ledger.now(account.id) for account in self.visible}

    @staticmethod
    def _chosen(ids: list[int] | None, accounts: Iterable[MoneyAccount], kinds: tuple[str, ...]) -> list[MoneyAccount]:
        """An account that is gone or not shown any more is left out without a word."""
        if ids is None:
            return [account for account in accounts if account.kind in kinds]
        return [account for account in accounts if account.id in ids]

    # ---------- What is expected ----------

    @cached_property
    def _known(self) -> list[tuple[MoneyAccount, Standing]]:
        """Everyday accounts with a balance; the others cannot be part of any sum."""
        pairs = [(account, self._standings[account.id]) for account in self.everyday]
        return [(account, standing) for account, standing in pairs if standing is not None]

    @property
    def counted(self) -> list[MoneyAccount]:
        return [account for account, _ in self._known]

    @cached_property
    def _contracts(self) -> list[Followed]:
        """Contracts that change what is on the everyday accounts together."""
        known = {account.id for account, _ in self._known}
        ibans = {account.iban: account.id for account in self.everyday if account.iban}
        cards = {account.id for account in self.everyday if account.kind == CARD}

        def stays_inside(followed: Followed) -> bool:
            own = followed.contract.account_id
            if followed.counterparty_iban:
                return ibans.get(followed.counterparty_iban, own) != own
            # The bank settles its card without naming an account
            return followed.category == TRANSFER and bool(cards - {own})

        return [
            followed
            for followed in self.book.followed
            if followed.contract.account_id in known and not stays_inside(followed)
        ]

    @cached_property
    def _ahead(self) -> list[Coming]:
        """Everything not yet on the accounts, by day."""
        last = self.today + max(_PAYDAY_WITHIN, timedelta(days=_AHEAD))
        items = [Coming(followed, day, cents) for followed in self._contracts for day, cents in followed.coming(last)]
        return sorted(items, key=lambda item: (item.day, item.cents, item.followed.contract.id))

    @cached_property
    def payday(self) -> date | None:
        paydays = (item.day for item in self._ahead if item.followed.is_payday and item.day > self.today)
        return next(paydays, None)

    @property
    def until(self) -> date:
        return self.payday or add_months(self.today.replace(day=1), 1)

    @property
    def known_on(self) -> date | None:
        """The last day for which the bookings of every everyday account are there."""
        return min((self.book.reach[account.id].known for account, _ in self._known), default=None)

    @cached_property
    def _daily(self) -> dict[int, int | None]:
        return {account.id: self.book.daily_cents(account.id) for account, _ in self._known}

    @property
    def daily_cents(self) -> int | None:
        known = [cents for cents in self._daily.values() if cents is not None]
        return sum(known) if known else None

    def _spends_from(self, account_id: int) -> date:
        """The day after which usual spending is not in the balance."""
        known = self.book.reach[account_id].known
        return known if self.today - known > FRESH else self.today

    # ---------- Free ----------

    def _set_aside(self, followed: Iterable[Followed], reserve: str) -> int:
        return sum(item.set_aside() for item in followed if item.contract.reserve == reserve)

    def free(self) -> FreeRead | None:
        if not self._known:
            return None
        until = self.until
        items = [item for item in self._ahead if item.day < until]
        since = sum(item.cents for item in items if item.day <= self.today)
        before = [item for item in items if item.day > self.today]
        # What is due before then is subtracted as a whole, so nothing has to be put aside for it
        due = {item.followed.contract.id for item in items}
        waiting = [followed for followed in self._contracts if followed.contract.id not in due]
        spent = sum(
            (daily or 0) * (self.today - self._spends_from(account_id)).days
            for account_id, daily in self._daily.items()
        )
        lines = {
            "on_accounts_cents": sum(standing.amount_cents for _, standing in self._known),
            "since_contracts_cents": since,
            "since_spending_cents": -spent,
            "due_cents": sum(item.cents for item in before if item.cents < 0),
            "income_cents": sum(item.cents for item in before if item.cents > 0),
            "reserve_cents": -self._set_aside(waiting, ON_THE_ACCOUNT),
            "buffer_cents": -self.settings.buffer_cents,
        }
        free = sum(lines.values())
        return FreeRead(free_cents=free, per_day_cents=round(free / (until - self.today).days), **lines)

    # ---------- The balance, day by day ----------

    @cached_property
    def curve(self) -> list[CurvePoint]:
        if not self._known:
            return []
        certain = self.known_on
        points = []
        for offset in range(-_BACK, _AHEAD + 1):
            day = self.today + timedelta(days=offset)
            amounts = [self._on(account, standing, day) for account, standing in self._known]
            if None not in amounts:
                points.append(CurvePoint(day=day, amount_cents=sum(amounts), known=day <= certain))
        return points

    def _on(self, account: MoneyAccount, standing: Standing, day: date) -> int | None:
        if day <= self.book.reach[account.id].known:
            return self.ledger.on(account.id, day)
        expected = sum(
            item.cents for item in self._ahead if item.followed.contract.account_id == account.id and item.day <= day
        )
        days = max((day - self._spends_from(account.id)).days, 0)
        return standing.amount_cents + expected - (self._daily[account.id] or 0) * days

    def low(self, before: date | None = None) -> CurvePoint | None:
        points = [p for p in self.curve if p.day >= self.today and (before is None or p.day < before)]
        return min(points, key=lambda point: (point.amount_cents, point.day), default=None)

    # ---------- For a rainy day ----------

    @property
    def has_fixed_costs(self) -> bool:
        """Without any contract a month looks cheaper than it is: the rent is missing."""
        return any(f.runs and f.kind == EXPENSE and not f.is_once for f in self._contracts)

    def emergency(self) -> EmergencyRead:
        standings = [(account.id, self._standings[account.id]) for account in self.emergency_accounts]
        amounts = [standing.amount_cents for _, standing in standings if standing is not None]
        reserved = self._set_aside(self.book.followed, ELSEWHERE)
        costs = sum(
            -followed.monthly_cents for followed in self._contracts if followed.runs and followed.kind == EXPENSE
        )
        daily = self.daily_cents
        return EmergencyRead(
            accounts=[account_id for account_id, _ in standings],
            unknown=[account_id for account_id, standing in standings if standing is None],
            amount_cents=max(sum(amounts) - reserved, 0) if amounts else None,
            reserved_cents=reserved,
            need_cents=(costs + daily * _MONTH) or None if daily is not None else None,
            target_months=self.settings.emergency_months,
        )

    # ---------- Worth a word ----------

    def notices(self) -> list[AheadNotice]:
        found = []
        for followed in self.book.followed:
            contract = followed.contract
            notice = notice_of(contract, self.today) if followed.runs else None
            if notice is not None and notice.by <= self.today + SOON:
                found.append(
                    AheadNotice(
                        kind="cancel",
                        contract_id=contract.id,
                        name=contract.name,
                        day=notice.by,
                        ends_on=notice.ends_on,
                        otherwise=notice.otherwise,
                    )
                )
            paid = followed.paid_after_end
            if paid is not None and paid.day >= self.today - SOON:
                found.append(
                    AheadNotice(
                        kind="paid_after_end",
                        contract_id=contract.id,
                        name=contract.name,
                        day=paid.day,
                        ends_on=contract.ends_on,
                    )
                )
        return sorted(found, key=lambda notice: (notice.day, notice.contract_id))

    # ---------- For other apps ----------

    def overview_free(self) -> OverviewFree | None:
        free, known_on = self.free(), self.known_on
        if free is None or known_on is None:
            return None
        return OverviewFree(
            cents=free.free_cents,
            per_day_cents=free.per_day_cents,
            until=self.until,
            until_payday=self.payday is not None,
            known_on=known_on,
        )

    def overview_due(self) -> list[OverviewDue]:
        """What an older file has not shown yet is left out: it is probably paid."""
        return [
            OverviewDue(
                contract_id=item.followed.contract.id, name=item.followed.contract.name, day=item.day, cents=item.cents
            )
            for item in self._ahead
            if self.today <= item.day < self.until and item.cents < 0
        ]

    # ---------- All of it ----------

    def read(self) -> OutlookRead:
        until, payday = self.until, self.payday
        return OutlookRead(
            today=self.today,
            until=until,
            until_payday=payday is not None,
            days=(until - self.today).days,
            accounts=[
                EverydayAccount(
                    account_id=account.id,
                    amount_cents=standing.amount_cents if standing else None,
                    known_on=self.book.reach[account.id].known if standing else None,
                )
                for account in self.everyday
                for standing in (self._standings[account.id],)
            ],
            known_on=self.known_on,
            free=self.free(),
            daily_cents=self.daily_cents,
            curve=self.curve,
            low=self.low(),
            coming=[
                ComingRead(
                    contract_id=item.followed.contract.id,
                    account_id=item.followed.contract.account_id,
                    name=item.followed.contract.name,
                    day=item.day,
                    amount_cents=item.cents,
                    category=item.followed.category,
                )
                for item in self._ahead
                if item.day < until or (item.day == payday and item.followed.is_payday)
            ],
            emergency=self.emergency(),
            notices=self.notices(),
            contracts=sum(not followed.is_once for followed in self.book.followed),
            suggestions=len(self.book.suggestions),
            settings=self.read_settings(),
        )

    def read_settings(self) -> OutlookSettings:
        return OutlookSettings(
            everyday_accounts=[account.id for account in self.everyday],
            emergency_accounts=[account.id for account in self.emergency_accounts],
            buffer_cents=self.settings.buffer_cents,
            emergency_months=self.settings.emergency_months,
        )


def forget_accounts(db: Session, account_ids: Iterable[int]) -> None:
    """The database may give the number of a deleted account to the next one."""
    gone = set(account_ids)
    for model, names in (
        (PlanningSettings, ("everyday_accounts", "emergency_accounts")),
        (PensionProfile, ("accounts",)),
    ):
        for row in db.scalars(select(model)):
            for name in names:
                chosen = getattr(row, name)
                if chosen is not None and gone & set(chosen):
                    # Without any of the chosen ones left, the default ones count again
                    setattr(row, name, [account_id for account_id in chosen if account_id not in gone] or None)


def change_settings(db: Session, user: User, data: OutlookSettingsUpdate) -> None:
    access = MoneyAccess(db, user)
    for account_id in data.everyday_accounts or ():
        if not access.get_readable(account_id).has_bookings:
            raise AppError(status.HTTP_409_CONFLICT, "no_bookings_here", "This kind of account has no bookings")
    for account_id in data.emergency_accounts or ():
        access.get_visible(account_id)
    settings = settings_of(db, user.id)
    for name, value in data.model_dump(exclude_unset=True).items():
        setattr(settings, name, value)
    db.add(settings)
    db.commit()
