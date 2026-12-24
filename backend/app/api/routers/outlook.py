"""Looking ahead: what is free until the next income, and how the household shares its costs."""

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import get_today
from app.db.database import get_db
from app.models.user import User
from app.schemas.planning import OutlookRead, OutlookSettingsUpdate, SplitMine, SplitRead, SplitUpdate
from app.services.outlook_service import Outlook, change_settings
from app.services.split_service import SplitService

router = APIRouter()


@router.get("/outlook", response_model=OutlookRead)
def read_outlook(user: User = Depends(require_user), db: Session = Depends(get_db), today: date = Depends(get_today)):
    return Outlook(db, user, today).read()


@router.patch("/outlook/settings", response_model=OutlookRead)
def change_outlook(
    data: OutlookSettingsUpdate,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    today: date = Depends(get_today),
):
    change_settings(db, user, data)
    return Outlook(db, user, today).read()


def _split(
    user: User = Depends(require_user), db: Session = Depends(get_db), today: date = Depends(get_today)
) -> SplitService:
    return SplitService(db, user, today)


@router.get("/split", response_model=SplitRead)
def read_split(service: SplitService = Depends(_split)):
    return service.read()


@router.put("/split", response_model=SplitRead)
def change_split(data: SplitUpdate, service: SplitService = Depends(_split)):
    return service.update(data)


@router.patch("/split/me", response_model=SplitRead)
def change_my_part(data: SplitMine, service: SplitService = Depends(_split)):
    """Only the person's own income or amount."""
    return service.update_mine(data)
