"""Accounts, bookings, files and what is to be checked. Amounts are whole euro cents."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.sharing import SharedRead

KindLiteral = Literal["giro", "savings", "credit_card", "cash", "depot", "loan", "asset"]
BankLiteral = Literal["dkb", "n26", "trade_republic", "other"]
VisibilityLiteral = Literal["private", "balance", "shared"]
CategoryKindLiteral = Literal["expense", "income", "saving", "transfer"]
SourceLiteral = Literal["manual", "rule", "learned", "list", "transfer"]
RowStatusLiteral = Literal["new", "known", "doubt", "skipped", "error"]

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
CategoryKey = Annotated[str, StringConstraints(min_length=1, max_length=32, pattern=r"^[a-z0-9_-]+$")]
# Ten billion euros, far from what an integer column cannot hold
Cents = Annotated[int, Field(ge=-(10**12), le=10**12)]
# Of days a person types in; the upper end is checked against today
Day = Annotated[date, Field(ge=date(1950, 1, 1), le=date(2150, 12, 31))]


# ---------- Accounts ----------


class Member(BaseModel):
    id: int
    name: str


class StandingRead(BaseModel):
    amount_cents: int
    # The day it was last known for certain, from a file or typed in
    known_on: date


class AccountRead(BaseModel):
    id: int
    name: str
    kind: KindLiteral
    bank: BankLiteral
    owner_id: int
    mine: bool
    visibility: VisibilityLiteral
    # False: only the balance is shared, everything below "standing" stays empty
    reads_bookings: bool
    has_bookings: bool
    archived: bool
    # None: no balance is known yet
    standing: StandingRead | None
    # The last four characters
    iban_hint: str | None = None
    last_booking_on: date | None = None
    # Places where the bookings do not add up
    gaps: int = 0


class AccountsRead(BaseModel):
    accounts: list[AccountRead]
    # Everybody in the household, for "Alex sees …"
    members: list[Member]


class AccountCreate(BaseModel):
    name: Name
    kind: KindLiteral
    bank: BankLiteral = "other"
    iban: str | None = Field(default=None, max_length=42)
    visibility: VisibilityLiteral = "private"
    # What is on it today, or what it is worth
    balance_cents: Cents | None = None


class AccountUpdate(BaseModel):
    """Only the owner; what is left out stays as it is."""

    name: Name | None = None
    bank: BankLiteral | None = None
    iban: str | None = Field(default=None, max_length=42)
    visibility: VisibilityLiteral | None = None
    archived: bool | None = None
    position: int | None = Field(default=None, ge=0, le=1000)
    # Hands a shared account over to somebody else
    owner_id: int | None = None


class BalanceRead(BaseModel):
    id: int
    day: date
    amount_cents: int
    source: Literal["file", "manual"]


class BalanceCreate(BaseModel):
    """What was on the account at the end of the day; for a depot or a thing, what it is worth."""

    day: Day
    amount_cents: Cents


class GapRead(BaseModel):
    account_id: int
    after: date
    until: date
    # Positive: money came in that no booking tells of
    missing_cents: int


class HoldingRead(BaseModel):
    """Securities as far as the files tell: how many are left and what was paid for them."""

    isin: str
    name: str
    shares: str
    # Purchases less sales, fees included
    paid_cents: int


class AccountDetail(BaseModel):
    account: AccountRead
    balances: list[BalanceRead]
    gaps: list[GapRead]
    holdings: list[HoldingRead]
    # A mapping for the CSV of this bank is stored
    csv_mapping: "CsvMapping | None"


# ---------- Files ----------


class CsvMapping(BaseModel):
    """Which column holds what, by its name in the header."""

    booked_on: str = Field(min_length=1, max_length=120)
    amount: str = Field(min_length=1, max_length=120)
    counterparty: str | None = Field(default=None, max_length=120)
    purpose: str | None = Field(default=None, max_length=120)
    counterparty_iban: str | None = Field(default=None, max_length=120)
    decimal: Literal[",", "."] = ","


class CsvColumns(BaseModel):
    """A CSV of an unknown bank: its columns, a few lines, and what they probably mean."""

    columns: list[str]
    samples: list[list[str]]
    guess: dict[str, str | None]


class ImportRead(BaseModel):
    id: int
    account_id: int
    file_name: str
    format: str
    by: str
    created_at: datetime
    undone_at: datetime | None
    first_day: date | None
    last_day: date | None
    new: int
    known: int
    doubt: int
    skipped: int
    error: int
    # Sorted or annotated by hand since: lost when the import is undone
    by_hand: int
    # Whether the file fits the balances known before
    balance: Literal["missing", "first", "ok", "gap"]
    missing_cents: int | None = None


class ImportAnswer(BaseModel):
    """Either the file was read in, or its columns have to be explained first."""

    done: ImportRead | None = None
    columns: CsvColumns | None = None


class ImportRowRead(BaseModel):
    """A line that made no booking."""

    id: int
    line: int
    status: RowStatusLiteral
    reason: str | None
    text: str


class ImportDetail(BaseModel):
    done: ImportRead
    left_out: list[ImportRowRead]


class RowDecision(BaseModel):
    keep: Literal["one", "both"]


# ---------- Bookings ----------


class TradeRead(BaseModel):
    isin: str
    name: str
    shares: str


class BookingRead(BaseModel):
    id: int
    account_id: int
    booked_on: date
    value_on: date | None
    amount_cents: int
    counterparty: str
    counterparty_iban: str | None
    purpose: str
    booking_type: str
    category: str | None
    category_source: SourceLiteral | None
    note: str
    # Typed in, not from a file
    by_hand: bool
    trade: TradeRead | None = None
    # Shared in teilma (schemas/sharing.py)
    shared: SharedRead | None = None


class BookingPage(BaseModel):
    bookings: list[BookingRead]
    # All that match, not only this page
    count: int
    sum_cents: int
    # Send as `before` for the next page
    next: str | None


class BookingCreate(BaseModel):
    account_id: int
    booked_on: Day
    amount_cents: Cents
    counterparty: str = Field(default="", max_length=200)
    purpose: str = Field(default="", max_length=2000)
    category: CategoryKey | None = None
    note: str = Field(default="", max_length=500)


class BookingUpdate(BaseModel):
    """What is left out stays as it is. Day, amount and texts only of bookings typed in by hand."""

    # None: sort it automatically again
    category: CategoryKey | None = None
    note: str | None = Field(default=None, max_length=500)
    booked_on: Day | None = None
    amount_cents: Cents | None = None
    counterparty: str | None = Field(default=None, max_length=200)
    purpose: str | None = Field(default=None, max_length=2000)


class BookingsSort(BaseModel):
    booking_ids: list[int] = Field(min_length=1, max_length=1000)
    category: CategoryKey


class Sorted(BaseModel):
    # Other bookings that followed on their own
    also: int


class Removed(BaseModel):
    # False: it was only typed in, and is gone for good
    restorable: bool


# ---------- To be checked ----------


class DoubtRead(BaseModel):
    """A line of a file that looks like a booking that is there, but not quite."""

    row_id: int
    account_id: int
    file_name: str
    booked_on: date
    amount_cents: int
    counterparty: str
    purpose: str
    resembles: BookingRead


class UnsortedRead(BaseModel):
    """Bookings of one payee without a category; one answer is enough for all of them."""

    payee: str
    booking_ids: list[int]
    count: int
    sum_cents: int
    latest: BookingRead
    # Best first; from what was sorted before
    suggestions: list[str]
    # The first of them when it comes from the same or a similar payee, not only from habit
    guess: str | None


class ReviewRead(BaseModel):
    doubts: list[DoubtRead]
    unsorted: list[UnsortedRead]
    gaps: list[GapRead]
    # More unsorted payees than are listed here
    more: int
    total: int


# ---------- Categories and rules ----------


class CategoryRead(BaseModel):
    key: str
    kind: CategoryKindLiteral
    # None: built in, the interface has its name
    name: str | None
    archived: bool
    # How many bookings the person sees in it
    count: int


class CategoryCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    kind: Literal["expense", "income", "saving"]


class CategoryUpdate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None = None
    archived: bool | None = None


class RuleRead(BaseModel):
    id: int
    words: str
    category: str
    # For everybody's accounts, or only for the person's own that are not shared
    shared: bool


class RuleCreate(BaseModel):
    words: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)]
    category: CategoryKey
    shared: bool


class RuleCreated(BaseModel):
    rule: RuleRead
    # Bookings that changed because of it
    sorted: int


# ---------- What everything is worth ----------


class WealthMonth(BaseModel):
    # The last day of the month, or today
    day: date
    total_cents: int


class Joined(BaseModel):
    """An account the months know only from this day on: the jump is no gain."""

    account_id: int
    day: date


class WealthRead(BaseModel):
    """Only what the person sees; accounts others keep private are not in it, and not counted."""

    total_cents: int
    months: list[WealthMonth]
    joined: list[Joined]
    # Accounts without a known balance: missing from the total
    unknown: list[int]


AccountDetail.model_rebuild()
