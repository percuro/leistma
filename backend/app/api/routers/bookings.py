"""Bookings: looking up, typing in, sorting, taking out."""

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import get_today
from app.db.database import get_db
from app.models.user import User
from app.schemas.money import (
    BookingCreate,
    BookingPage,
    BookingRead,
    BookingsSort,
    BookingUpdate,
    Removed,
    ReviewRead,
    Sorted,
)
from app.schemas.planning import MonthRead
from app.services.booking_service import BookingService
from app.services.month_service import MonthService
from app.services.review_service import ReviewService

router = APIRouter()
_MONTH = r"^(19|20|21)\d{2}-(0[1-9]|1[0-2])$"


def _service(
    user: User = Depends(require_user), db: Session = Depends(get_db), today: date = Depends(get_today)
) -> BookingService:
    return BookingService(db, user, today)


@router.get("", response_model=BookingPage)
def list_bookings(
    account_id: int | None = None,
    category: str | None = Query(default=None, max_length=32, description='A category, or "none" for unsorted ones'),
    month: str | None = Query(default=None, pattern=_MONTH),
    q: str | None = Query(default=None, max_length=100, description="Words of the booking, or an amount"),
    before: str | None = Query(default=None, max_length=40, description="`next` of the page before"),
    service: BookingService = Depends(_service),
):
    return service.page(account_id, category, month, q, before)


@router.post("", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
def create_booking(data: BookingCreate, service: BookingService = Depends(_service)):
    return service.create(data)


@router.get("/review", response_model=ReviewRead)
def review(user: User = Depends(require_user), db: Session = Depends(get_db), today: date = Depends(get_today)):
    """What waits for an answer: lines in doubt, payees without a category, gaps."""
    return ReviewService(db, user, today).read()


@router.get("/month", response_model=MonthRead)
def month_at_a_glance(
    month: str = Query(pattern=_MONTH),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    today: date = Depends(get_today),
):
    """What was spent on what, beside what is usual."""
    return MonthService(db, user, today).read(month)


@router.post("/sort", response_model=Sorted)
def sort_bookings(data: BookingsSort, service: BookingService = Depends(_service)):
    return Sorted(also=service.sort(data.booking_ids, data.category))


@router.patch("/{booking_id}", response_model=BookingRead)
def update_booking(booking_id: int, data: BookingUpdate, service: BookingService = Depends(_service)):
    return service.update(booking_id, data)


@router.delete("/{booking_id}", response_model=Removed)
def remove_booking(booking_id: int, service: BookingService = Depends(_service)):
    return Removed(restorable=service.remove(booking_id))


@router.post("/{booking_id}/restore", response_model=BookingRead)
def restore_booking(booking_id: int, service: BookingService = Depends(_service)):
    return service.restore(booking_id)
