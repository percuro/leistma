from dataclasses import dataclass, field
from datetime import date

# More than ten years of a busy account
MAX_ROWS = 20_000


class UnreadableFile(Exception):
    """The whole file cannot be used; `code` tells the interface why."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class RowError(Exception):
    """One line cannot be read; `reason` is shown next to it."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class ParsedTrade:
    isin: str
    name: str
    # Bought, received: positive; sold: negative
    shares: str


@dataclass(frozen=True)
class ParsedBooking:
    line: int
    booked_on: date
    amount_cents: int
    counterparty: str = ""
    purpose: str = ""
    value_on: date | None = None
    counterparty_iban: str | None = None
    booking_type: str = ""
    bank_ref: str | None = None
    # Securities that came or went; without money (a gift, a split) the amount is 0
    trade: ParsedTrade | None = None


@dataclass(frozen=True)
class LeftOut:
    """A line that made no booking."""

    line: int
    status: str  # skipped | error
    reason: str
    text: str


@dataclass(frozen=True)
class ParsedBalance:
    day: date
    amount_cents: int


@dataclass(frozen=True)
class Mapping:
    """Which column of an unknown CSV holds what, by the name in its header."""

    booked_on: str
    amount: str
    counterparty: str | None = None
    purpose: str | None = None
    counterparty_iban: str | None = None
    decimal: str = ","


@dataclass
class ParsedFile:
    format: str
    bank: str
    iban: str | None = None
    bookings: list[ParsedBooking] = field(default_factory=list)
    left_out: list[LeftOut] = field(default_factory=list)
    balances: list[ParsedBalance] = field(default_factory=list)

    @property
    def days(self) -> tuple[date | None, date | None]:
        days = [booking.booked_on for booking in self.bookings]
        return (min(days), max(days)) if days else (None, None)


@dataclass
class UnknownCsv(Exception):
    """A CSV of a bank leistma does not know: somebody has to say what the columns mean."""

    columns: list[str]
    samples: list[list[str]]
    guess: dict[str, str | None]
