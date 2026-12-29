"""Contracts, the look ahead, how the household shares its costs, a month at a glance."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.money import CategoryKey, CategoryKindLiteral, Cents, Day, Name

# So many months lie between two payments; 0: planned for one day, and not again
EveryLiteral = Literal[0, 1, 2, 3, 6, 12]
ReserveLiteral = Literal["account", "elsewhere", "none"]
NoticeUnitLiteral = Literal["weeks", "months"]
SplitLiteral = Literal["income", "equal", "fixed"]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
# What somebody earns, sets aside or adds: never below zero
Positive = Annotated[int, Field(ge=0, le=10**12)]


# ---------- Contracts ----------


class PaymentRead(BaseModel):
    booking_id: int
    day: date
    amount_cents: int


class PriceChange(BaseModel):
    on: date
    before_cents: int
    after_cents: int


class NoticeRead(BaseModel):
    # The last day to cancel, and when the contract ends then
    by: date
    ends_on: date
    # Without a word it runs until then; None: from ends_on it can be cancelled at any time
    otherwise: date | None
    # Worth a line on the page
    soon: bool


class ContractRead(BaseModel):
    id: int
    account_id: int
    name: str
    # What the next payment will probably be; negative: goes off the account
    amount_cents: int
    monthly_cents: int
    every_months: EveryLiteral
    # The day agreed for the next payment, and the day it will be booked; None: nothing is expected any more
    due_on: date
    next_on: date | None
    # From the last payment, unless somebody chose one
    category: str | None
    category_chosen: bool
    kind: CategoryKindLiteral
    is_payday: bool
    # Counts for everybody in "who bears what"
    is_joint: bool
    reserve: ReserveLiteral
    # What should be there by now for a cost that comes less than once a month
    set_aside_cents: int
    term_ends_on: date | None
    notice_count: int | None
    notice_unit: NoticeUnitLiteral
    renews_months: int
    notice: NoticeRead | None
    # Cancelled to this day
    ends_on: date | None
    note: str
    # rests: the last payments did not come; ended: cancelled, and the day has passed
    state: Literal["runs", "rests", "ended"]
    new_price: PriceChange | None
    # Paid although it had ended
    paid_after_end: PaymentRead | None
    # The latest payments, the newest first
    payments: list[PaymentRead]


class SuggestionRead(BaseModel):
    """Regular payments nobody has called a contract yet."""

    # Names the suggestion when it is accepted or refused
    booking_id: int
    account_id: int
    name: str
    amount_cents: int
    every_months: EveryLiteral
    next_on: date
    category: str | None
    payments: list[PaymentRead]
    # The contract that would get these payments, instead of a new one
    resembles: int | None


class ContractsRead(BaseModel):
    contracts: list[ContractRead]
    suggestions: list[SuggestionRead]
    # Of everything that runs, by the kind of its category
    monthly_costs_cents: int
    monthly_income_cents: int
    monthly_saving_cents: int


class ContractFields(BaseModel):
    category: CategoryKey | None = None
    is_payday: bool | None = None
    is_joint: bool | None = None
    reserve: ReserveLiteral = "account"
    term_ends_on: Day | None = None
    notice_count: int | None = Field(default=None, ge=1, le=36)
    notice_unit: NoticeUnitLiteral = "months"
    renews_months: int = Field(default=0, ge=0, le=60)
    ends_on: Day | None = None
    note: Note = ""


class ContractCreate(ContractFields):
    account_id: int
    name: Name
    amount_cents: Cents
    every_months: EveryLiteral
    due_on: Day
    # "This comes again": follows the payee of this booking
    booking_id: int | None = None


class ContractUpdate(ContractFields):
    """What is left out stays as it is."""

    account_id: int | None = None
    name: Name | None = None
    amount_cents: Cents | None = None
    every_months: EveryLiteral | None = None
    due_on: Day | None = None


class SuggestionsAccept(BaseModel):
    booking_ids: list[int] = Field(min_length=1, max_length=200)


class SuggestionsAccepted(BaseModel):
    contract_ids: list[int]


class SuggestionDismiss(BaseModel):
    booking_id: int


class Dismissed(BaseModel):
    # Deleting it brings the suggestion back
    contract_id: int


# ---------- Looking ahead ----------


class EverydayAccount(BaseModel):
    account_id: int
    # None: no balance is known, so it is not part of the sum
    amount_cents: int | None
    known_on: date | None


class CurvePoint(BaseModel):
    day: date
    amount_cents: int
    # False: expected
    known: bool


class ComingRead(BaseModel):
    contract_id: int
    account_id: int
    name: str
    day: date
    amount_cents: int
    category: str | None


class FreeRead(BaseModel):
    """What is left until the next income, and how it comes about: the lines add up to `free_cents`."""

    free_cents: int
    per_day_cents: int
    on_accounts_cents: int
    # Since the oldest of the known balances: contracts, and what is usually spent
    since_contracts_cents: int
    since_spending_cents: int
    due_cents: int
    income_cents: int
    reserve_cents: int
    buffer_cents: int


class EmergencyRead(BaseModel):
    accounts: list[int]
    unknown: list[int]
    # Without what lies there for yearly costs; None: no balance is known
    amount_cents: int | None
    reserved_cents: int
    # Costs of a month: contracts and what is usually spent; None: nothing to go by
    need_cents: int | None
    target_months: int


class AheadNotice(BaseModel):
    kind: Literal["cancel", "paid_after_end"]
    contract_id: int
    name: str
    day: date
    ends_on: date
    otherwise: date | None = None


class OutlookSettings(BaseModel):
    everyday_accounts: list[int]
    emergency_accounts: list[int]
    buffer_cents: int
    emergency_months: int


class OutlookRead(BaseModel):
    today: date
    # The next income, or the first day of the next month if none is expected
    until: date
    until_payday: bool
    days: int
    accounts: list[EverydayAccount]
    # The oldest of the known balances
    known_on: date | None
    # None: no balance is known
    free: FreeRead | None
    # Usually spent in a day besides contracts; None: too little to go by
    daily_cents: int | None
    curve: list[CurvePoint]
    low: CurvePoint | None
    coming: list[ComingRead]
    emergency: EmergencyRead
    notices: list[AheadNotice]
    contracts: int
    suggestions: int
    settings: OutlookSettings


class OutlookSettingsUpdate(BaseModel):
    """What is left out stays; null brings back the default accounts."""

    everyday_accounts: list[int] | None = Field(default=None, max_length=50)
    emergency_accounts: list[int] | None = Field(default=None, max_length=50)
    buffer_cents: Positive = 0
    emergency_months: int = Field(default=3, ge=1, le=24)


# ---------- Sharing costs ----------


class JointCost(BaseModel):
    contract_id: int
    name: str
    monthly_cents: int
    # Paid from an account of this person that is not shared; None: from a shared one
    paid_by: int | None


class ShareRead(BaseModel):
    user_id: int
    name: str
    takes_part: bool
    # What is needed for the chosen method is there
    complete: bool
    # None as long as something is missing
    share_cents: int | None
    percent: float | None
    # Joint costs that go off this person's own account
    pays_cents: int
    # What is still to be put into the shared purse; negative: gets something back
    rest_cents: int | None


class SplitRead(BaseModel):
    method: SplitLiteral
    costs: list[JointCost]
    costs_cents: int
    extra_cents: int
    shares: list[ShareRead]
    # With fixed amounts: what they lack (negative) or leave over
    left_cents: int | None
    # Only the person's own entries
    my_income_cents: int | None
    my_fixed_cents: int | None
    # From their own salary, to be taken over with a tap
    income_hint_cents: int | None


class SplitUpdate(BaseModel):
    method: SplitLiteral
    extra_cents: Positive
    # Who takes part
    members: list[int] = Field(max_length=100)


class SplitMine(BaseModel):
    income_cents: Positive | None = None
    fixed_cents: Positive | None = None


# ---------- A month ----------


class MonthCategory(BaseModel):
    category: str | None
    # Positive: spent
    amount_cents: int
    # In a whole month, from the last ones; None: there is none to compare with
    usual_cents: int | None


class MonthRead(BaseModel):
    month: str
    # Months whose bookings are here, the newest first
    months: list[str]
    # The day until which it is known, for the running month
    known_on: date | None
    spent: list[MonthCategory]
    spent_cents: int
    usual_cents: int | None
    income_cents: int
    saved_cents: int
