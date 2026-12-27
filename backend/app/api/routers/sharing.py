"""Bookings shared in teilma, and the person's keys for it."""

from datetime import date

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import get_today
from app.db.database import get_db
from app.models.user import User
from app.schemas.money import BookingRead
from app.schemas.sharing import ShareBooking, SharingConnect, SharingRead
from app.services.sharing_service import SharingService

router = APIRouter()


def _service(
    user: User = Depends(require_user), db: Session = Depends(get_db), today: date = Depends(get_today)
) -> SharingService:
    return SharingService(db, user, today)


@router.get("/sharing", response_model=SharingRead)
def read_sharing(service: SharingService = Depends(_service)):
    return SharingRead(groups=service.groups())


@router.post("/sharing/groups", response_model=SharingRead, status_code=status.HTTP_201_CREATED)
def connect_group(data: SharingConnect, service: SharingService = Depends(_service)):
    """Asks teilma what the key is for; one for the same group replaces the earlier one."""
    service.connect(data.key)
    return SharingRead(groups=service.groups())


@router.delete("/sharing/groups/{group}", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_group(group: int, service: SharingService = Depends(_service)):
    service.disconnect(group)


@router.post("/bookings/{booking_id}/share", response_model=BookingRead)
def share_booking(booking_id: int, data: ShareBooking, service: SharingService = Depends(_service)):
    """Without an answer from teilma it is no error: `shared.arrived` is false, and it can be sent again."""
    return service.share(booking_id, data.group, data.title, again=data.again)


@router.post("/bookings/{booking_id}/share/retry", response_model=BookingRead)
def send_again(booking_id: int, service: SharingService = Depends(_service)):
    """Sends the same once more after a lost answer; teilma enters it only once."""
    return service.retry(booking_id)
