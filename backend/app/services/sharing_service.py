"""Sharing a booking in teilma: only its amount, its day and a text go there, and only when asked.

Each person enters a key of their own for each group. What is sent is written down first, with a key
for the request: when no answer comes, the same can be sent again and is entered only once.
"""

from datetime import UTC, date
from uuid import uuid4

from fastapi import status
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import TeilmaSettings, get_teilma
from app.errors import AppError
from app.models.sharing import SharedBooking, SharingKey
from app.models.user import User
from app.schemas.money import BookingRead
from app.schemas.sharing import SharingGroupRead
from app.services import secret_box, security_log, teilma_client
from app.services.booking_service import read_booking
from app.services.money_access import MoneyAccess
from app.services.teilma_client import NoAnswer, NotReached, Refused

MAX_GROUPS = 20


def _conflict(code: str, message: str, **params) -> AppError:
    return AppError(status.HTTP_409_CONFLICT, code, message, **params)


def _not_reached() -> AppError:
    return AppError(status.HTTP_502_BAD_GATEWAY, "teilma_not_reached", "teilma cannot be reached")


def _meaning(refused: Refused) -> AppError:
    """What teilma's refusal means here. Never 401: that would be about the session in this app."""
    if refused.status == status.HTTP_401_UNAUTHORIZED:
        return _conflict("sharing_key_refused", "teilma refused the key")
    if refused.status == status.HTTP_403_FORBIDDEN:
        return _conflict("sharing_key_other_use", "The key is not for entering expenses")
    if refused.status == status.HTTP_404_NOT_FOUND:
        return _conflict("sharing_group_gone", "The group is gone, or the person is no longer in it")
    if refused.status == status.HTTP_429_TOO_MANY_REQUESTS:
        return _conflict("sharing_too_often", "teilma asks to wait a little")
    if refused.code == "date_out_of_range":
        return _conflict("sharing_day_refused", "teilma does not take expenses this old")
    if refused.code == "rate_unknown":
        return _conflict("sharing_rate_unknown", "teilma has no exchange rate for this day")
    if refused.code == "already_sent":
        return _conflict("sharing_deleted_there", "It arrived the first time and has been deleted in teilma since")
    return _conflict("sharing_refused", "teilma did not take the expense")


class SharingService:
    def __init__(self, db: Session, user: User, today: date):
        self.db, self.user, self.today = db, user, today
        self.access = MoneyAccess(db, user)

    @staticmethod
    def _teilma() -> TeilmaSettings:
        teilma = get_teilma()
        if teilma is None:
            raise _conflict("sharing_off", "This instance is not connected to teilma")
        return teilma

    # ---------- Groups ----------

    def groups(self) -> list[SharingGroupRead]:
        if get_teilma() is None:
            return []
        keys = self.db.scalars(
            select(SharingKey)
            .where(SharingKey.user_id == self.user.id)
            .order_by(func.lower(SharingKey.group_name), SharingKey.id)
        )
        return [
            SharingGroupRead(
                id=key.id,
                group_name=key.group_name,
                currency=key.currency,
                payer_name=key.payer_name,
                expires_at=key.expires_at,
                readable=secret_box.unseal(key.secret) is not None,
            )
            for key in keys
        ]

    def connect(self, key: str) -> None:
        teilma = self._teilma()
        # Nothing of the database is held while teilma is asked
        self.db.commit()
        try:
            info = teilma_client.read_key(teilma, key)
        except (NotReached, NoAnswer) as exc:
            raise _not_reached() from exc
        except Refused as refused:
            raise _meaning(refused) from refused
        if info.scope != "expenses" or info.group_id is None or not info.group_name or info.currency is None:
            raise _conflict("sharing_key_other_use", "The key is not for entering expenses")
        mine = select(SharingKey).where(SharingKey.user_id == self.user.id)
        row = self.db.scalar(mine.where(SharingKey.group_id == info.group_id))
        if row is None:
            if self.db.scalar(select(func.count()).select_from(mine.subquery())) >= MAX_GROUPS:
                raise _conflict("too_many_sharing_groups", "Too many groups", max=MAX_GROUPS)
            row = SharingKey(user_id=self.user.id, group_id=info.group_id)
            self.db.add(row)
        expires_at = info.expires_at
        if expires_at is not None and expires_at.tzinfo is not None:
            expires_at = expires_at.astimezone(UTC).replace(tzinfo=None)
        row.group_name, row.currency, row.payer_name = info.group_name, info.currency, info.display_name
        row.secret, row.expires_at = secret_box.seal(key), expires_at
        security_log.record(self.db, "sharing.connected", actor=self.user, target=self.user, commit=False)
        self.db.commit()

    def disconnect(self, group: int) -> None:
        """The key itself still works in teilma until it is removed there."""
        row = self._key(group)
        # Without the key they could not be sent again
        self.db.execute(
            delete(SharedBooking).where(
                SharedBooking.user_id == self.user.id,
                SharedBooking.group_id == row.group_id,
                SharedBooking.path.is_(None),
            )
        )
        self.db.delete(row)
        security_log.record(self.db, "sharing.disconnected", actor=self.user, target=self.user, commit=False)
        self.db.commit()

    def _key(self, group: int) -> SharingKey:
        row = self.db.get(SharingKey, group)
        if row is None or row.user_id != self.user.id:
            raise AppError(status.HTTP_404_NOT_FOUND, "sharing_group_not_found", "This group is not connected")
        return row

    @staticmethod
    def _secret(row: SharingKey) -> str:
        secret = secret_box.unseal(row.secret)
        if secret is None:
            raise _conflict("sharing_key_unreadable", "The key can no longer be read; enter it again")
        return secret

    # ---------- Bookings ----------

    def share(self, booking_id: int, group: int, title: str, *, again: bool) -> BookingRead:
        teilma = self._teilma()
        booking = self.access.get_booking(booking_id)
        if booking.amount_cents >= 0:
            raise _conflict("only_spending_is_shared", "Only money that was spent can be shared")
        key = self._key(group)
        secret = self._secret(key)
        values = {
            "user_id": self.user.id,
            "request_key": uuid4().hex,
            "group_id": key.group_id,
            "group_name": key.group_name,
            "title": title,
            "day": booking.booked_on,
            "amount_cents": -booking.amount_cents,
            "sent_on": self.today,
            **dict.fromkeys(("path", "currency", "my_share_cents")),
        }
        before = _values(booking.shared) if booking.shared else None
        if before is not None and not again:
            raise self._already()
        if before is None:
            self.db.add(SharedBooking(booking_id=booking_id, **values))
            try:
                self.db.commit()
            except IntegrityError as exc:
                # Tapped twice, or two people at the same time
                self.db.rollback()
                raise self._already() from exc
        elif not self._replace(booking_id, before["request_key"], values):
            raise self._already()
        return self._send(teilma, secret, booking_id, values, undo=lambda: self._undo(booking_id, values, before))

    def retry(self, booking_id: int) -> BookingRead:
        teilma = self._teilma()
        booking = self.access.get_booking(booking_id)
        shared = booking.shared
        if shared is None or shared.user_id != self.user.id:
            raise _conflict("booking_not_shared", "This booking was not shared")
        if shared.path is not None:
            return read_booking(booking, self.user.id)
        key = self.db.scalar(
            select(SharingKey).where(SharingKey.user_id == self.user.id, SharingKey.group_id == shared.group_id)
        )
        if key is None:
            raise AppError(status.HTTP_404_NOT_FOUND, "sharing_group_not_found", "This group is not connected")
        values = _values(shared)
        return self._send(teilma, self._secret(key), booking_id, values, undo=None)

    def _send(self, teilma: TeilmaSettings, secret: str, booking_id: int, values: dict, undo) -> BookingRead:
        self.db.commit()
        try:
            entered = teilma_client.enter_expense(
                teilma,
                secret,
                title=values["title"],
                day=values["day"],
                amount_cents=values["amount_cents"],
                request_key=values["request_key"],
            )
        except NoAnswer:
            pass
        except NotReached as exc:
            if undo:
                undo()
            raise _not_reached() from exc
        except Refused as refused:
            if undo:
                undo()
            elif refused.code == "already_sent":
                self._undo(booking_id, values, None)
            raise _meaning(refused) from refused
        else:
            answer = {
                "path": entered.path,
                "currency": entered.currency,
                "my_share_cents": entered.my_share_cents,
            }
            self._replace(booking_id, values["request_key"], answer)
        self.db.expire_all()
        return read_booking(self.access.get_booking(booking_id), self.user.id)

    def _replace(self, booking_id: int, request_key: str, values: dict) -> bool:
        """Only if it is still the one it was: somebody else may have been faster."""
        done = self.db.execute(
            update(SharedBooking)
            .where(SharedBooking.booking_id == booking_id, SharedBooking.request_key == request_key)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        self.db.commit()
        return done.rowcount == 1

    def _undo(self, booking_id: int, values: dict, before: dict | None) -> None:
        """teilma has not got it: as if it had not been sent, with what was there before."""
        if before is not None:
            self._replace(booking_id, values["request_key"], before)
            return
        self.db.execute(
            delete(SharedBooking)
            .where(SharedBooking.booking_id == booking_id, SharedBooking.request_key == values["request_key"])
            .execution_options(synchronize_session=False)
        )
        self.db.commit()

    @staticmethod
    def _already() -> AppError:
        return _conflict("already_shared", "This booking has been shared already")


def _values(shared: SharedBooking) -> dict:
    return {
        column.key: getattr(shared, column.key)
        for column in SharedBooking.__table__.columns
        if column.key != "booking_id"
    }
