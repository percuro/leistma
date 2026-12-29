"""What a household expects: contracts and salaries, and how somebody wants to look ahead."""

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.models.money import MoneyAccount

# Where the money for a cost that comes less than once a month waits
ON_THE_ACCOUNT = "account"
ELSEWHERE = "elsewhere"
NOWHERE = "none"
RESERVES = (ON_THE_ACCOUNT, ELSEWHERE, NOWHERE)

WEEKS = "weeks"
MONTHS = "months"

BY_INCOME = "income"
EQUAL = "equal"
FIXED = "fixed"
SPLITS = (BY_INCOME, EQUAL, FIXED)


class Contract(Base):
    """Money that comes or goes again and again. Seen by everybody who reads the account's bookings."""

    __tablename__ = "contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("money_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # Its payments carry this payee; empty: nothing to recognise them by
    payee_key: Mapped[str] = mapped_column(String(80), nullable=False, default="", server_default="")
    # Negative: goes off the account. What is expected follows the payments (services/recurring.py)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    # 0: planned for one day, and not again
    every_months: Mapped[int] = mapped_column(Integer, nullable=False)
    # The next payment, seen from the day on which this was written down
    due_on: Mapped[date] = mapped_column(Date, nullable=False)
    # NULL: the one its last payment has
    category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # "Free until" ends with this income; NULL: if it is a salary
    is_payday: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    reserve: Mapped[str] = mapped_column(
        String(12), nullable=False, default=ON_THE_ACCOUNT, server_default=ON_THE_ACCOUNT
    )
    # Shown to everybody as a shared cost, whatever the account; NULL: if the account is shared
    is_joint: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # The agreed time ends here, and so long before it one has to say so
    term_ends_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    notice_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notice_unit: Mapped[str] = mapped_column(String(8), nullable=False, default=MONTHS, server_default=MONTHS)
    # So many months it goes on without notice; 0: from then on it can be cancelled at any time
    renews_months: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # Cancelled: nothing is due after this day
    ends_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default="")
    # "This is no contract": keeps the suggestion from coming back
    dismissed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    account: Mapped[MoneyAccount] = relationship()


class PlanningSettings(Base):
    """How one person looks ahead. Without a row the defaults count."""

    __tablename__ = "planning_settings"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    # Ids of accounts; NULL: current accounts and cards, or savings accounts
    everyday_accounts: Mapped[list[int] | None] = mapped_column(JSON, nullable=True)
    emergency_accounts: Mapped[list[int] | None] = mapped_column(JSON, nullable=True)
    # Never counted as free
    buffer_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    emergency_months: Mapped[int] = mapped_column(Integer, nullable=False, default=3, server_default="3")
    # Part in the shared costs; the income is shown to nobody else
    takes_part: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1")
    income_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fixed_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)


class CostSplit(Base):
    """How the household shares its costs: one row."""

    __tablename__ = "cost_split"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    method: Mapped[str] = mapped_column(String(8), nullable=False, default=BY_INCOME, server_default=BY_INCOME)
    # Put into the shared purse each month besides the fixed costs, for groceries and the like
    extra_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
