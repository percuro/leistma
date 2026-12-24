"""Who bears what of the costs a household shares.

Everybody sees the shares. An income is only ever returned to the person it belongs to, but with
"by income" the others can work the ratio out; the interface says so before it is typed in.
"""

from collections.abc import Sequence
from datetime import date
from itertools import accumulate, pairwise

from fastapi import status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.money import SHARED, MoneyAccount
from app.models.planning import BY_INCOME, EQUAL, FIXED, Contract, CostSplit, PlanningSettings
from app.models.user import User
from app.schemas.planning import JointCost, ShareRead, SplitMine, SplitRead, SplitUpdate
from app.services.categories import INCOME, TRANSFER_KIND
from app.services.contract_book import ContractBook
from app.services.ledger import Ledger
from app.services.outlook_service import settings_of


def divide(cents: int, weights: Sequence[int]) -> list[int]:
    """Whole cents that add up again; without any weight everybody gets the same."""
    if not sum(weights):
        weights = [1] * len(weights)
    total = sum(weights)
    marks = [round(cents * reached / total) for reached in accumulate(weights, initial=0)]
    return [later - earlier for earlier, later in pairwise(marks)]


class SplitService:
    def __init__(self, db: Session, user: User, today: date):
        self.db = db
        self.user = user
        self.today = today

    def _members(self) -> list[User]:
        return list(
            self.db.scalars(select(User).where(User.deleted_at.is_(None), User.is_active.is_(True)).order_by(User.id))
        )

    def _split(self) -> CostSplit:
        return self.db.scalar(select(CostSplit)) or CostSplit(method=BY_INCOME, extra_cents=0)

    def _joint_costs(self) -> list[JointCost]:
        """Of shared accounts, and what somebody marked as a shared cost on an account of their own."""
        marked = select(Contract.account_id).where(Contract.is_joint.is_(True))
        accounts = self.db.scalars(
            select(MoneyAccount).where(
                or_(MoneyAccount.visibility == SHARED, MoneyAccount.id.in_(marked)), MoneyAccount.archived_at.is_(None)
            )
        ).all()
        book = ContractBook(self.db, accounts, Ledger(self.db, accounts), self.today)
        costs = [
            JointCost(
                contract_id=followed.contract.id,
                name=followed.contract.name,
                monthly_cents=-followed.monthly_cents,
                paid_by=None if followed.contract.account.visibility == SHARED else followed.contract.account.owner_id,
            )
            for followed in book.followed
            if followed.is_joint and followed.runs and followed.cents < 0 and followed.kind != TRANSFER_KIND
        ]
        return sorted(costs, key=lambda cost: (-cost.monthly_cents, cost.contract_id))

    def _income_hint(self) -> int | None:
        """The person's own salaries, as far as they come in on an account of theirs."""
        accounts = self.db.scalars(
            select(MoneyAccount).where(MoneyAccount.owner_id == self.user.id, MoneyAccount.archived_at.is_(None))
        ).all()
        book = ContractBook(self.db, accounts, Ledger(self.db, accounts), self.today)
        return sum(f.monthly_cents for f in book.followed if f.runs and f.kind == INCOME and f.is_payday) or None

    def read(self) -> SplitRead:
        split, costs, members = self._split(), self._joint_costs(), self._members()
        settings = {member.id: settings_of(self.db, member.id) for member in members}
        taking_part = [member for member in members if settings[member.id].takes_part]
        total = sum(cost.monthly_cents for cost in costs) + split.extra_cents
        shares = dict(
            zip(
                [member.id for member in taking_part],
                self._shares(split.method, total, [settings[member.id] for member in taking_part]),
                strict=True,
            )
        )
        mine = settings[self.user.id]
        given = list(shares.values())
        return SplitRead(
            method=split.method,
            costs=costs,
            costs_cents=total - split.extra_cents,
            extra_cents=split.extra_cents,
            shares=[
                self._share(member, settings[member.id], split.method, shares.get(member.id), total, costs)
                for member in members
            ],
            left_cents=sum(given) - total if split.method == FIXED and given and None not in given else None,
            my_income_cents=mine.income_cents,
            my_fixed_cents=mine.fixed_cents,
            income_hint_cents=self._income_hint(),
        )

    @staticmethod
    def _shares(method: str, total: int, people: list[PlanningSettings]) -> list[int | None]:
        if method == FIXED:
            return [person.fixed_cents for person in people]
        if method == EQUAL:
            return divide(total, [1] * len(people))
        incomes = [person.income_cents for person in people]
        # One missing income changes everybody's share
        return [None] * len(people) if None in incomes else divide(total, incomes)

    @staticmethod
    def _share(
        member: User, settings: PlanningSettings, method: str, share: int | None, total: int, costs: list[JointCost]
    ) -> ShareRead:
        pays = sum(cost.monthly_cents for cost in costs if cost.paid_by == member.id)
        needed = {BY_INCOME: settings.income_cents, FIXED: settings.fixed_cents, EQUAL: 0}[method]
        return ShareRead(
            user_id=member.id,
            name=member.display_name,
            takes_part=settings.takes_part,
            complete=not settings.takes_part or needed is not None,
            share_cents=share,
            percent=round(100 * share / total, 1) if share is not None and total else None,
            pays_cents=pays,
            rest_cents=share - pays if share is not None else None,
        )

    # ---------- Changing ----------

    def update(self, data: SplitUpdate) -> SplitRead:
        """Everybody in the household may; it is their agreement."""
        members = self._members()
        if not set(data.members) <= {member.id for member in members}:
            raise AppError(status.HTTP_404_NOT_FOUND, "user_not_found", "There is no such person")
        if not data.members:
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "nobody_takes_part", "Somebody has to take part")
        split = self._split()
        split.method, split.extra_cents = data.method, data.extra_cents
        self.db.add(split)
        for member in members:
            settings = settings_of(self.db, member.id)
            settings.takes_part = member.id in data.members
            self.db.add(settings)
        self.db.commit()
        return self.read()

    def update_mine(self, data: SplitMine) -> SplitRead:
        settings = settings_of(self.db, self.user.id)
        for name, value in data.model_dump(exclude_unset=True).items():
            setattr(settings, name, value)
        self.db.add(settings)
        self.db.commit()
        return self.read()
