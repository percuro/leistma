"""The person's overview for other apps, also reachable with a key."""

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import get_today
from app.db.database import get_db
from app.models.user import User
from app.schemas.overview import OverviewToday
from app.services.outlook_service import Outlook
from app.services.review_service import ReviewService

router = APIRouter()


@router.get("/today", response_model=OverviewToday)
def today_overview(user: User = Depends(require_user), db: Session = Depends(get_db), today: date = Depends(get_today)):
    outlook = Outlook(db, user, today)
    return OverviewToday(
        date=today,
        to_review=ReviewService(db, user, today).total(),
        free=outlook.overview_free(),
        due=outlook.overview_due(),
    )
