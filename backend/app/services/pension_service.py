"""Old age for one person: what they typed in, turned into the projection, and the projection into words.

Everything is worked out anew each time (services/pension); only what was typed in is stored.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from functools import cached_property

from fastapi import status
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.money import KIND_DEPOT, KIND_LOAN, MoneyAccount
from app.models.pension import (
    BASIS,
    HOUSE,
    RIESTER,
    SAVINGS_PLAN,
    PensionProfile,
    PensionProvision,
    PensionScenario,
    PensionStatement,
)
from app.models.user import User
from app.schemas.pension import (
    AgeRead,
    AssumptionsRead,
    ComparedRead,
    EffectRead,
    MineRead,
    PartsRead,
    PensionRead,
    PersonRead,
    ProfileRead,
    ProfileUpdate,
    ProvisionRead,
    ProvisionWrite,
    RulesRead,
    ScenarioRead,
    ScenarioWrite,
    SourceRead,
    StatementRead,
    StatementWrite,
)
from app.services.ledger import Ledger
from app.services.money_access import MoneyAccess
from app.services.outlook_service import Outlook
from app.services.pension import projection, statutory
from app.services.pension.rules import Rules

AGES = (63, 65, 67, 70)
YOUNGEST, OLDEST = 16, 70
MOST_STATEMENTS, MOST_PROVISIONS, MOST_SCENARIOS = 60, 20, 8
# Before these ages a contract must not pay (§ 1 AltZertG, § 10 EStG)
_EARLIEST = {RIESTER: 60, BASIS: 60, SAVINGS_PLAN: 65}
_LATEST = {SAVINGS_PLAN: 70}
_RATES = ("prices", "return_low", "return_high", "adjustment_low", "adjustment_high")
_BP = 10_000


def _cents(euros: float) -> int:
    return round(euros * 100)


def _refuse(code: str, text: str, status_code: int = status.HTTP_409_CONFLICT, **params: object) -> AppError:
    return AppError(status_code, code, text, **params)


class PensionService:
    def __init__(self, db: Session, user: User, today: date):
        self.db = db
        self.user = user
        self.today = today
        self.rules = Rules.load(today.year)

    # ---------- What is stored ----------

    def _profile(self, user_id: int) -> PensionProfile:
        """The stored one, or the defaults in a row that is not in the database yet."""
        return self.db.get(PensionProfile, user_id) or PensionProfile(
            user_id=user_id,
            insurance="pensioner",
            children=[],
            gets_child_allowance=False,
            church_tax=0,
            saving_cents=0,
            is_shared=False,
        )

    def _rows[Row: (PensionStatement, PensionProvision, PensionScenario)](
        self, model: type[Row], user_id: int, *order: object
    ) -> Sequence[Row]:
        return self.db.scalars(select(model).where(model.user_id == user_id).order_by(*order)).all()

    def _own[Row: (PensionStatement, PensionProvision, PensionScenario)](self, model: type[Row], row_id: int) -> Row:
        """Nobody else's; there is no difference between "not there" and "not yours"."""
        row = self.db.get(model, row_id)
        if row is None or row.user_id != self.user.id:
            raise _refuse("pension_entry_not_found", "Entry not found", status.HTTP_404_NOT_FOUND)
        return row

    def _room_for(self, model: type[PensionStatement | PensionProvision | PensionScenario], most: int) -> None:
        count = self.db.scalar(select(func.count()).select_from(model).where(model.user_id == self.user.id))
        if (count or 0) >= most:
            raise _refuse("too_many_entries", "There are too many entries", max=most)

    # ---------- Changes, always by the person themselves ----------

    def change_profile(self, data: ProfileUpdate) -> None:
        values = data.model_dump(exclude_unset=True)
        profile = self._profile(self.user.id)
        for name, value in values.items():
            setattr(profile, name, value)
        if "born_on" in values and profile.born_on is not None:
            age = self.today.year - profile.born_on.year
            if not YOUNGEST <= age <= OLDEST:
                raise _refuse("birthday_out_of_range", "Only for people who still work", min=YOUNGEST, max=OLDEST)
        access = MoneyAccess(self.db, self.user)
        for account_id in values.get("accounts") or ():
            if access.get_owned(account_id).kind == KIND_LOAN:
                raise _refuse("loan_is_no_provision", "A loan cannot be counted for old age")
        assumed = self._assumptions(profile)
        if assumed.return_low > assumed.return_high or assumed.adjustment_low > assumed.adjustment_high:
            raise _refuse("low_above_high", "The lower assumption is above the higher one")
        self.db.add(profile)
        self.db.commit()

    def write_statement(self, data: StatementWrite) -> None:
        if data.stated_on > self.today:
            raise _refuse("statement_in_future", "The day of the points is in the future")
        row = self.db.scalar(
            select(PensionStatement).where(
                PensionStatement.user_id == self.user.id, PensionStatement.stated_on == data.stated_on
            )
        )
        if row is None:
            self._room_for(PensionStatement, MOST_STATEMENTS)
            row = PensionStatement(user_id=self.user.id)
        self._store(row, data)

    def add_provision(self, data: ProvisionWrite) -> None:
        self._room_for(PensionProvision, MOST_PROVISIONS)
        self._check_provision(data)
        self._store(PensionProvision(user_id=self.user.id), data)

    def change_provision(self, provision_id: int, data: ProvisionWrite) -> None:
        row = self._own(PensionProvision, provision_id)
        self._check_provision(data)
        self._store(row, data)

    @staticmethod
    def _check_provision(data: ProvisionWrite) -> None:
        if data.amount_cents is None and not data.capital_cents and not data.monthly_cents:
            raise _refuse("provision_without_amount", "Neither a pension nor a balance is given")
        earliest, latest = _EARLIEST.get(data.kind, 0), _LATEST.get(data.kind, 200)
        if not earliest <= data.from_age <= latest:
            raise _refuse("provision_age", "This kind of contract pays from another age on", min=earliest, max=latest)

    def add_scenario(self, data: ScenarioWrite) -> None:
        self._room_for(PensionScenario, MOST_SCENARIOS)
        self._check_scenario(data)
        self._store(PensionScenario(user_id=self.user.id), data)

    def change_scenario(self, scenario_id: int, data: ScenarioWrite) -> None:
        row = self._own(PensionScenario, scenario_id)
        self._check_scenario(data)
        self._store(row, data)

    @staticmethod
    def _check_scenario(data: ScenarioWrite) -> None:
        if data.kind != HOUSE and not data.months:
            raise _refuse("scenario_without_months", "It has to last at least a month")

    def _store(self, row: PensionStatement | PensionProvision | PensionScenario, data: BaseModel) -> None:
        for name, value in data.model_dump().items():
            setattr(row, name, value)
        self.db.add(row)
        self.db.commit()

    def remove(self, model: type[PensionStatement | PensionProvision | PensionScenario], row_id: int) -> None:
        self.db.delete(self._own(model, row_id))
        self.db.commit()

    # ---------- The answer ----------

    def read(self, person_id: int | None = None) -> PensionRead:
        members = self.db.scalars(
            select(User).where(User.deleted_at.is_(None), User.is_active.is_(True)).order_by(User.id)
        ).all()
        shared = {member.id: self._profile(member.id).is_shared for member in members}
        person = next((member for member in members if member.id == (person_id or self.user.id)), None)
        if person is None:
            raise _refuse("person_not_found", "Person not found", status.HTTP_404_NOT_FOUND)
        is_mine = person.id == self.user.id
        empty = PensionRead(
            person_id=person.id,
            people=[PersonRead(id=m.id, name=m.display_name, is_shared=shared[m.id]) for m in members],
            is_shown=is_mine or shared[person.id],
            missing=[],
            need_cents=None,
            wish_age=None,
            stated_on=None,
            ages=[],
            scenarios=[],
            assumptions=None,
            rules=RulesRead(
                year=self.rules.year,
                is_current=self.rules.year == self.today.year,
                sources=[SourceRead(cite=source.cite, url=source.url) for source in self.rules.sources()],
            ),
            mine=None,
        )
        if not empty.is_shown:
            return empty
        return empty.model_copy(update=_OnePerson(self, person).read(is_mine))

    def _assumptions(self, profile: PensionProfile) -> projection.Assumptions:
        default = self.rules.data["assumptions"]
        rates = {
            name: default[name] if (own := getattr(profile, f"{name}_bp")) is None else own / _BP for name in _RATES
        }
        return projection.Assumptions(**rates, last_age=profile.last_age or default["last_age"])


class _OnePerson:
    """Everything about one person, and the projection for each age."""

    def __init__(self, service: PensionService, person: User):
        self.service, self.user = service, person
        self.db, self.today, self.rules = service.db, service.today, service.rules
        self.profile = service._profile(person.id)
        self.statements = service._rows(PensionStatement, person.id, PensionStatement.stated_on.desc())
        self.provisions = service._rows(PensionProvision, person.id, PensionProvision.id)
        self.scenarios = service._rows(PensionScenario, person.id, PensionScenario.from_year, PensionScenario.id)
        self.assumed = service._assumptions(self.profile)

    @cached_property
    def accounts(self) -> list[MoneyAccount]:
        """Only the person's own ones, so nothing is counted for two people."""
        chosen = self.profile.accounts
        owned = self.db.scalars(
            select(MoneyAccount)
            .where(MoneyAccount.owner_id == self.user.id, MoneyAccount.archived_at.is_(None))
            .order_by(MoneyAccount.position, MoneyAccount.id)
        )
        return [a for a in owned if (a.kind == KIND_DEPOT if chosen is None else a.id in chosen)]

    @cached_property
    def values(self) -> dict[int, int | None]:
        ledger = Ledger(self.db, self.accounts)
        standings = {account.id: ledger.now(account.id) for account in self.accounts}
        return {key: standing.amount_cents if standing else None for key, standing in standings.items()}

    @property
    def savings_cents(self) -> int:
        return max(0, sum(value or 0 for value in self.values.values()))

    # ---------- Into the projection ----------

    @cached_property
    def person(self) -> projection.Person | None:
        born, letter = self.profile.born_on, next(iter(self.statements), None)
        if born is None or letter is None:
            return None
        return projection.Person(
            birth=born,
            statement=projection.Statement(
                points=letter.points / 10_000,
                on=letter.stated_on,
                income=letter.income_cents / 100,
                insured_since=self.profile.insured_since,
            ),
            status=self.profile.insurance,
            premium=(self.profile.premium_cents or 0) / 100,
            children=tuple(self.profile.children),
            gets_child_allowance=self.profile.gets_child_allowance,
            church=self.profile.church_tax / 100,
            savings=self.savings_cents / 100,
            saving=self.profile.saving_cents / 100,
            provisions=tuple(self._provision(row) for row in self.provisions),
            changes=tuple(self._change(row) for row in self.scenarios if row.is_active),
            assumptions=self.assumed,
        )

    @staticmethod
    def _provision(row: PensionProvision) -> projection.Provision:
        return projection.Provision(
            kind=row.kind,
            from_age=row.from_age,
            amount=None if row.amount_cents is None else row.amount_cents / 100,
            growth=row.increase_bp / _BP,
            capital=row.capital_cents / 100,
            monthly=row.monthly_cents / 100,
        )

    @staticmethod
    def _change(row: PensionScenario) -> projection.Change:
        return projection.Change(
            kind=row.kind,
            from_year=row.from_year,
            months=row.months,
            factor=row.income_percent / 100,
            credited=row.is_credited,
            saving_change=row.saving_change_cents / 100,
            equity=row.equity_cents / 100,
            relief=row.relief_cents / 100,
        )

    def _project(self, person: projection.Person, age: int) -> tuple[projection.Projection, projection.Projection]:
        low, high = (projection.project(person, age, self.today, self.rules, good=good) for good in (False, True))
        return low, high

    @cached_property
    def _results(self) -> dict[int, tuple[projection.Projection, projection.Projection]]:
        if self.person is None:
            return {}
        now = statutory.month_number(self.today)
        ages = {age for age in (*AGES, self.profile.wish_age) if age}
        ahead = [age for age in sorted(ages) if statutory.first_month(self.person.birth, age * 12) > now]
        return {age: self._project(self.person, age) for age in ahead}

    # ---------- Out of it ----------

    def read(self, is_mine: bool) -> dict[str, object]:
        return {
            "missing": self._missing(),
            "need_cents": self.profile.need_cents,
            "wish_age": self.profile.wish_age,
            "stated_on": self.statements[0].stated_on if self.statements else None,
            "ages": [self._age(age, low, high, is_mine) for age, (low, high) in self._results.items()],
            "scenarios": [self._scenario(row) for row in self.scenarios],
            "assumptions": self._read_assumptions(),
            "mine": self._mine() if is_mine else None,
        }

    def _missing(self) -> list[str]:
        missing = [
            name for name, there in (("birthday", self.profile.born_on), ("statement", self.statements)) if not there
        ]
        return missing or ([] if self._results else ["years"])

    def _age(self, age: int, low: projection.Projection, high: projection.Projection, is_mine: bool) -> AgeRead:
        need = self.profile.need_cents
        if need is not None:
            need = max(0, need - _cents(low.relief))
        low_cents, high_cents = _cents(low.amount), _cents(max(low.amount, high.amount))
        verdict = None
        if need is not None:
            verdict = "enough" if low_cents >= need else "tight" if high_cents >= need else "short"
        first = statutory.first_month(self.profile.born_on, age * 12)
        value = self.rules.data["statutory"]["point_value"]
        return AgeRead(
            age=age,
            year=first // 12,
            low_cents=low_cents,
            high_cents=high_cents,
            parts=self._parts(low, low_cents),
            need_cents=need,
            verdict=verdict,
            pension_age_months=low.start.age,
            pension_change=round((low.start.factor - 1) * 1000),
            pension_gross_cents=_cents(low.points * low.start.factor * value) if is_mine else None,
            savings_cents=_cents(low.savings) if is_mine else None,
        )

    @staticmethod
    def _parts(low: projection.Projection, total: int) -> PartsRead:
        """Whole cents that add up again."""
        statutory_, company, subsidised = (_cents(low.parts[p]) for p in ("statutory", "company", "subsidised"))
        own = max(0, total - statutory_ - company - subsidised)
        return PartsRead(statutory_cents=statutory_, company_cents=company, subsidised_cents=subsidised, own_cents=own)

    def _scenario(self, row: PensionScenario) -> ScenarioRead:
        now = statutory.month_number(self.today)
        last = row.from_year * 12 + (12 if row.kind == HOUSE else row.months)
        is_over = last <= now
        return ScenarioRead(
            **{name: getattr(row, name) for name in ScenarioWrite.model_fields},
            id=row.id,
            is_over=is_over,
            effects=[] if is_over else self._effects(row),
        )

    def _effects(self, row: PensionScenario) -> list[EffectRead]:
        """With it less without it; what living costs less counts as if it were more money."""
        if self.person is None:
            return []
        change, others = self._change(row), tuple(self._change(o) for o in self.scenarios if o.is_active and o != row)
        other = (*others, change) if not row.is_active else others
        changed = replace(self.person, changes=other)
        found = []
        for age, results in self._results.items():
            here = [result.amount + result.relief for result in results]
            there = [result.amount + result.relief for result in self._project(changed, age)]
            low, high = ((a - b if row.is_active else b - a) for a, b in zip(here, there, strict=True))
            found.append(EffectRead(age=age, low_cents=_cents(low), high_cents=_cents(high)))
        return found

    def _read_assumptions(self) -> AssumptionsRead:
        rates = {f"{name}_bp": round(getattr(self.assumed, name) * _BP) for name in _RATES}
        stored = [getattr(self.profile, name) for name in (*rates, "last_age")]
        return AssumptionsRead(
            **rates, last_age=self.assumed.last_age, changed=any(value is not None for value in stored)
        )

    def _need_hint(self) -> int | None:
        outlook = Outlook(self.db, self.user, self.today)
        return outlook.emergency().need_cents if outlook.has_fixed_costs else None

    def _mine(self) -> MineRead:
        profile = self.profile
        plain = set(ProfileRead.model_fields) & set(ProfileUpdate.model_fields) - {"accounts"}
        return MineRead(
            profile=ProfileRead(
                **{name: getattr(profile, name) for name in plain},
                need_hint_cents=self._need_hint(),
                accounts=[account.id for account in self.accounts],
                unknown=[account_id for account_id, value in self.values.items() if value is None],
                savings_cents=self.savings_cents,
            ),
            statements=[
                StatementRead(**{name: getattr(row, name) for name in StatementRead.model_fields})
                for row in self.statements
            ],
            provisions=[
                ProvisionRead(**{name: getattr(row, name) for name in ProvisionRead.model_fields})
                for row in self.provisions
            ],
            compared=self._compared(),
        )

    def _compared(self) -> ComparedRead | None:
        """At the regular age, without any scenario and without increases, as the letter has it."""
        if self.person is None or self.statements[0].promised_cents is None:
            return None
        regular = self.rules.regular_age(self.person.birth.year)
        since = statutory.month_number(self.person.statement.on) + 1
        months = max(0, statutory.first_month(self.person.birth, regular) - since)
        points = self.person.statement.points + months * statutory.points_a_month(
            self.person.statement.income, self.rules
        )
        return ComparedRead(
            promised_cents=self.statements[0].promised_cents,
            worked_out_cents=_cents(points * self.rules.data["statutory"]["point_value"]),
            age_months=regular,
        )


# ---------- When a person goes, and what they take along ----------


def forget_person(db: Session, user_id: int) -> None:
    for model in (PensionProfile, PensionStatement, PensionProvision, PensionScenario):
        db.execute(delete(model).where(model.user_id == user_id))
