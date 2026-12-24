"""Old age: what somebody typed in, and what it comes to. Amounts are a month in today's money."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.money import Cents, Day, Name
from app.schemas.planning import Positive

InsuranceLiteral = Literal["pensioner", "voluntary", "private"]
ProvisionLiteral = Literal["company", "civil_service", "riester", "savings_plan", "basis", "private", "other"]
ScenarioLiteral = Literal["part_time", "parental_leave", "house"]
VerdictLiteral = Literal["enough", "tight", "short"]
MissingLiteral = Literal["birthday", "statement", "years"]

Year = Annotated[int, Field(ge=1950, le=2150)]
# Hundredths of a percent a year
Rate = Annotated[int, Field(ge=0, le=1500)]


# ---------- What somebody typed in ----------


class ProfileRead(BaseModel):
    born_on: date | None
    need_cents: int | None
    # What a month costs now, as far as it is known
    need_hint_cents: int | None
    wish_age: int | None
    insured_since: int | None
    insurance: InsuranceLiteral
    premium_cents: int | None
    children: list[int]
    gets_child_allowance: bool
    church_tax: Literal[0, 8, 9]
    # Accounts that count, and those of them without a known balance
    accounts: list[int]
    unknown: list[int]
    savings_cents: int
    saving_cents: int
    is_shared: bool


class ProfileUpdate(BaseModel):
    """What is left out stays as it is; null where the default or "not known" is meant."""

    born_on: Day | None = None
    need_cents: Positive | None = None
    wish_age: int | None = Field(default=None, ge=50, le=75)
    insured_since: Year | None = None
    insurance: InsuranceLiteral = "pensioner"
    premium_cents: Positive | None = None
    children: list[Year] = Field(default=[], max_length=12)
    gets_child_allowance: bool = False
    church_tax: Literal[0, 8, 9] = 0
    accounts: list[int] | None = Field(default=None, max_length=50)
    saving_cents: Positive = 0
    is_shared: bool = False
    prices_bp: Rate | None = None
    return_low_bp: Rate | None = None
    return_high_bp: Rate | None = None
    adjustment_low_bp: Rate | None = None
    adjustment_high_bp: Rate | None = None
    last_age: int | None = Field(default=None, ge=85, le=105)

    @field_validator("children")
    @classmethod
    def _oldest_first(cls, value: list[int]) -> list[int]:
        return sorted(value)


class StatementRead(BaseModel):
    id: int
    stated_on: date
    # Ten-thousandths of a point
    points: int
    income_cents: int
    promised_cents: int | None


class StatementWrite(BaseModel):
    """A letter with the same day replaces the one that is there."""

    stated_on: Day
    points: int = Field(ge=0, le=1_500_000)
    income_cents: Positive
    promised_cents: Positive | None = None


class ProvisionWrite(BaseModel):
    name: Name
    kind: ProvisionLiteral
    from_age: int = Field(ge=50, le=75)
    # Without it, it is worked out from what is in the contract and what goes in
    amount_cents: Positive | None = None
    increase_bp: int = Field(default=0, ge=0, le=500)
    capital_cents: Positive = 0
    monthly_cents: Positive = 0
    stated_year: Year | None = None


class ProvisionRead(ProvisionWrite):
    id: int


class ScenarioWrite(BaseModel):
    kind: ScenarioLiteral
    from_year: Year
    months: int = Field(default=0, ge=0, le=240)
    income_percent: int = Field(default=50, ge=0, le=100)
    is_credited: bool = True
    saving_change_cents: Cents = 0
    equity_cents: Positive = 0
    relief_cents: Positive = 0
    is_active: bool = False


# ---------- What it comes to ----------


class EffectRead(BaseModel):
    """What a scenario changes for one age, everything else as it is switched on."""

    age: int
    low_cents: int
    high_cents: int


class ScenarioRead(ScenarioWrite):
    id: int
    # It has passed: what it changed is in the balances and the letter by now
    is_over: bool
    effects: list[EffectRead]


class PartsRead(BaseModel):
    """Where the lower amount comes from, after tax and insurance; they add up to it."""

    statutory_cents: int
    company_cents: int
    subsidised_cents: int
    own_cents: int


class AgeRead(BaseModel):
    """Work ends at this age."""

    age: int
    year: int
    # If it goes badly, and if it goes well
    low_cents: int
    high_cents: int
    parts: PartsRead
    # Less than the need of today if a house is counted; None: nobody has said what is needed
    need_cents: int | None
    verdict: VerdictLiteral | None
    # The statutory pension starts at this age, with so many thousandths more or less
    pension_age_months: int
    pension_change: int
    # Only for the person: before tax and insurance, at today's value of a point
    pension_gross_cents: int | None
    # Only for the person: the savings on the day work ends, if it goes badly
    savings_cents: int | None


class AssumptionsRead(BaseModel):
    """What counts now, and what is changed from the defaults."""

    prices_bp: int
    return_low_bp: int
    return_high_bp: int
    adjustment_low_bp: int
    adjustment_high_bp: int
    last_age: int
    changed: bool


class ComparedRead(BaseModel):
    """The letter's own promise at the regular age beside the same thing worked out here."""

    promised_cents: int
    worked_out_cents: int
    age_months: int


class SourceRead(BaseModel):
    cite: str
    url: str


class RulesRead(BaseModel):
    year: int
    # False: nothing newer is known although the year has changed
    is_current: bool
    sources: list[SourceRead]


class PersonRead(BaseModel):
    id: int
    name: str
    is_shared: bool


class MineRead(BaseModel):
    """Only for the person it belongs to."""

    profile: ProfileRead
    # The latest one first
    statements: list[StatementRead]
    provisions: list[ProvisionRead]
    compared: ComparedRead | None


class PensionRead(BaseModel):
    person_id: int
    people: list[PersonRead]
    # False: this person does not show it to anybody; everything below stays empty
    is_shown: bool
    # What has to be typed in before there is a result
    missing: list[MissingLiteral]
    need_cents: int | None
    wish_age: int | None
    # The letter the result is made from
    stated_on: date | None
    ages: list[AgeRead]
    scenarios: list[ScenarioRead]
    assumptions: AssumptionsRead | None
    rules: RulesRead
    mine: MineRead | None
