"""The money of a household: accounts, what the bank wrote down, and where it came from.

Amounts are whole euro cents. A value that is not known is NULL, never 0.
"""

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.models.user import User

if TYPE_CHECKING:
    from app.models.sharing import SharedBooking

# Accounts with bookings, and things that only have a value now and then
KIND_GIRO = "giro"
KIND_SAVINGS = "savings"
KIND_CARD = "credit_card"
KIND_CASH = "cash"
KIND_DEPOT = "depot"
KIND_LOAN = "loan"
KIND_ASSET = "asset"
KINDS = (KIND_GIRO, KIND_SAVINGS, KIND_CARD, KIND_CASH, KIND_DEPOT, KIND_LOAN, KIND_ASSET)
# Their balance follows from bookings; of the others only a value entered by hand is known
BOOKED_KINDS = frozenset({KIND_GIRO, KIND_SAVINGS, KIND_CARD, KIND_CASH})

BANKS = ("dkb", "n26", "trade_republic", "other")

# Who else in the household sees an account; a new one is private
PRIVATE = "private"
BALANCE_ONLY = "balance"
SHARED = "shared"
VISIBILITIES = (PRIVATE, BALANCE_ONLY, SHARED)

# How a booking got its category
BY_HAND = "manual"
BY_RULE = "rule"
BY_LEARNING = "learned"
BY_LIST = "list"
BY_TRANSFER = "transfer"

# What became of a line of an imported file
ROW_NEW = "new"
ROW_KNOWN = "known"
ROW_DOUBT = "doubt"
ROW_SKIPPED = "skipped"
ROW_ERROR = "error"

FROM_FILE = "file"


class MoneyAccount(Base):
    """An account, a depot, a loan or a thing of value. Belongs to one person, who alone decides
    who else sees it (services/money_access.py)."""

    __tablename__ = "money_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    bank: Mapped[str] = mapped_column(String(16), nullable=False, default="other", server_default="other")
    iban: Mapped[str | None] = mapped_column(String(34), nullable=True)
    visibility: Mapped[str] = mapped_column(String(8), nullable=False, default=PRIVATE, server_default=PRIVATE)
    # How to read this bank's CSV, once somebody showed it (services/importing/csv_generic.py)
    csv_mapping: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    owner: Mapped[User] = relationship()

    @property
    def has_bookings(self) -> bool:
        return self.kind in BOOKED_KINDS


class FileImport(Base):
    """One file that was read. The file itself is not kept, only its checksum."""

    __tablename__ = "file_imports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("money_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Who read it in; stays as an anonymous row when that person leaves
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    file_name: Mapped[str] = mapped_column(String(160), nullable=False)
    # "camt", "csv:dkb-giro", "csv:own", …
    format: Mapped[str] = mapped_column(String(32), nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    first_day: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_day: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    undone_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    account: Mapped[MoneyAccount] = relationship()
    user: Mapped[User] = relationship()
    rows: Mapped[list["ImportRow"]] = relationship(
        back_populates="file_import", cascade="all, delete-orphan", order_by="ImportRow.line"
    )


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        Index("ix_bookings_account_day", "account_id", "booked_on"),
        Index("ix_bookings_account_fingerprint", "account_id", "fingerprint"),
        Index("ix_bookings_payee_key", "payee_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("money_accounts.id", ondelete="CASCADE"), nullable=False)
    # NULL: entered by hand
    import_id: Mapped[int | None] = mapped_column(
        ForeignKey("file_imports.id", ondelete="CASCADE"), nullable=True, index=True
    )
    booked_on: Mapped[date] = mapped_column(Date, nullable=False)
    value_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    counterparty: Mapped[str] = mapped_column(String(200), nullable=False, default="", server_default="")
    counterparty_iban: Mapped[str | None] = mapped_column(String(34), nullable=True)
    purpose: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    # The bank's word for the kind of booking ("Lastschrift", "Presentment")
    booking_type: Mapped[str] = mapped_column(String(80), nullable=False, default="", server_default="")
    # The bank's own number of the booking, if the file has one
    bank_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # Day, amount and texts in one checksum: finds the same booking in another file
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    # Who was paid, without branch numbers and legal forms (services/importing/payee.py)
    payee_key: Mapped[str] = mapped_column(String(80), nullable=False, default="", server_default="")
    # A key of services/categories.py, or "own-<id>"; NULL: not sorted yet
    category: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    category_source: Mapped[str | None] = mapped_column(String(16), nullable=True)
    note: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default="")
    # Taken out by hand. The row stays, so that the next file does not bring it back
    removed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    account: Mapped[MoneyAccount] = relationship()
    trade: Mapped["Trade | None"] = relationship(
        back_populates="booking", cascade="all, delete-orphan", passive_deletes=True
    )
    shared: Mapped["SharedBooking | None"] = relationship(
        back_populates="booking", cascade="all, delete-orphan", passive_deletes=True
    )


class ImportRow(Base):
    """A line of an imported file and what became of it: nothing is left out silently."""

    __tablename__ = "import_rows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    import_id: Mapped[int] = mapped_column(
        ForeignKey("file_imports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    line: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    # Why it was skipped, could not be read or is in doubt
    reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # new: the booking made of it; known: the one that was there; doubt: the one it resembles
    booking_id: Mapped[int | None] = mapped_column(
        ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # What the line says; only for lines that are in doubt, skipped or unreadable
    content: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    file_import: Mapped[FileImport] = relationship(back_populates="rows")
    booking: Mapped[Booking | None] = relationship()


class Balance(Base):
    """What was on an account at the end of a day: from a file, or read off and typed in."""

    __tablename__ = "balances"
    __table_args__ = (Index("ix_balances_account_day", "account_id", "day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("money_accounts.id", ondelete="CASCADE"), nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(8), nullable=False)
    import_id: Mapped[int | None] = mapped_column(
        ForeignKey("file_imports.id", ondelete="CASCADE"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class Trade(Base):
    """What a booking on a broker's account bought or sold. Never a price of today."""

    __tablename__ = "trades"

    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), primary_key=True)
    isin: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    # Bought, received: positive; sold: negative. As text, shares have up to ten decimals
    shares: Mapped[str] = mapped_column(String(32), nullable=False)

    booking: Mapped[Booking] = relationship(back_populates="trade")


class OwnCategory(Base):
    """A category the household added to the built-in ones."""

    __tablename__ = "own_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    kind: Mapped[str] = mapped_column(String(8), nullable=False)
    # Hidden from the choice; bookings keep it
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SortingRule(Base):
    """ "Always sort this payee there." Without an owner it counts for everybody."""

    __tablename__ = "sorting_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # NULL: a rule of the household; otherwise only for this person's accounts that are not shared
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    # Found in the payee or the purpose, upper and lower case alike
    words: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
