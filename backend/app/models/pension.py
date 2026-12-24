"""What somebody typed in about old age. It belongs to one person; the household sees results if they want."""

from datetime import date

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

# In the insurance for pensioners, a voluntary member of a public fund, insured privately
PENSIONER = "pensioner"
VOLUNTARY = "voluntary"
PRIVATELY = "private"
INSURANCES = (PENSIONER, VOLUNTARY, PRIVATELY)

COMPANY = "company"
CIVIL_SERVICE = "civil_service"
RIESTER = "riester"
SAVINGS_PLAN = "savings_plan"
BASIS = "basis"
PRIVATE_PENSION = "private"
OTHER = "other"
PROVISIONS = (COMPANY, CIVIL_SERVICE, RIESTER, SAVINGS_PLAN, BASIS, PRIVATE_PENSION, OTHER)

PART_TIME = "part_time"
PARENTAL_LEAVE = "parental_leave"
HOUSE = "house"
SCENARIOS = (PART_TIME, PARENTAL_LEAVE, HOUSE)


class PensionProfile(Base):
    """One person. Rates are hundredths of a percent; NULL: the assumption in the file with the rules."""

    __tablename__ = "pension_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    born_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    # A month, in today's money
    need_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Shown besides the usual ages
    wish_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    insured_since: Mapped[int | None] = mapped_column(Integer, nullable=True)
    insurance: Mapped[str] = mapped_column(String(12), nullable=False, default=PENSIONER, server_default=PENSIONER)
    # A month, only for private insurance
    premium_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Years in which children were born
    children: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    gets_child_allowance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    # Percent of the income tax: 0, 8 or 9
    church_tax: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # Own accounts whose value is meant for old age; NULL: the depots
    accounts: Mapped[list[int] | None] = mapped_column(JSON, nullable=True)
    saving_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # The household sees the results, not what they are made of
    is_shared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    prices_bp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    return_low_bp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    return_high_bp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    adjustment_low_bp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    adjustment_high_bp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_age: Mapped[int | None] = mapped_column(Integer, nullable=True)


class PensionStatement(Base):
    """A yearly letter of the pension insurance. The latest one counts, the others stay to look back at."""

    __tablename__ = "pension_statements"
    __table_args__ = (UniqueConstraint("user_id", "stated_on", name="uq_pension_statement_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    # The points count up to this day, usually the last one of a year
    stated_on: Mapped[date] = mapped_column(Date, nullable=False)
    # Ten-thousandths of a point, as exact as the letter
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    # A year, before tax, at the time of typing in
    income_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    # What the letter promises at the regular age without any increase, to compare with
    promised_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)


class PensionProvision(Base):
    """A contract for old age: with the monthly amount it will pay, or what is in it and what goes in."""

    __tablename__ = "pension_provisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    from_age: Mapped[int] = mapped_column(Integer, nullable=False)
    # A month before tax; "other": as it is paid out. NULL: worked out from the next two
    amount_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # So much more every year once it is paid, in hundredths of a percent
    increase_bp: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    capital_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    monthly_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # Year of the letter this was taken from
    stated_year: Mapped[int | None] = mapped_column(Integer, nullable=True)


class PensionScenario(Base):
    """What if: something that may happen on the way, from January of a year on."""

    __tablename__ = "pension_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    from_year: Mapped[int] = mapped_column(Integer, nullable=False)
    # Part time and parental leave
    months: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # Part time: percent of the income that is left
    income_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=50, server_default="50")
    # Parental leave: the first three years count for this person's pension
    is_credited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1")
    # A month, what is saved more (or less: below 0) while it lasts
    saving_change_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # House: what is taken from the savings, and what living costs less a month in old age
    equity_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    relief_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # Counted in the result; its effect is shown either way
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
