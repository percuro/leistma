"""Bookings shared in teilma, the household's app for shared expenses."""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.models.money import Booking
from app.models.user import User


class SharingKey(Base):
    """A person's key for one of their groups in teilma. It can enter expenses there, nothing else."""

    __tablename__ = "sharing_keys"
    __table_args__ = (UniqueConstraint("user_id", "group_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # The group's number and name in teilma, and the currency it counts in
    group_id: Mapped[int] = mapped_column(Integer, nullable=False)
    group_name: Mapped[str] = mapped_column(String(80), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    # Whose key it is there: this person has then paid
    payer_name: Mapped[str] = mapped_column(String(80), nullable=False)
    # Encrypted (services/secret_box.py)
    secret: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class SharedBooking(Base):
    """What was sent to teilma for a booking. Written before it is sent: when no answer comes, sending
    it again with the same `request_key` does not enter it twice."""

    __tablename__ = "shared_bookings"

    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    request_key: Mapped[str] = mapped_column(String(64), nullable=False)
    group_id: Mapped[int] = mapped_column(Integer, nullable=False)
    group_name: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    sent_on: Mapped[date] = mapped_column(Date, nullable=False)
    # What teilma answered: where the expense is, and the person's own share. None: no answer yet
    path: Mapped[str | None] = mapped_column(String(80), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    my_share_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)

    booking: Mapped[Booking] = relationship(back_populates="shared")
    user: Mapped[User] = relationship()
