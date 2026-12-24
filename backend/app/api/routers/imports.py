"""The files that were read in, and lines of them that are in doubt."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.money import ImportDetail, ImportRead, RowDecision
from app.services.import_log import ImportLog
from app.services.import_service import ImportService

router = APIRouter()


@router.get("", response_model=list[ImportRead])
def list_imports(account_id: int | None = None, user: User = Depends(require_user), db: Session = Depends(get_db)):
    return ImportLog(db, user).files(account_id)


@router.get("/{import_id}", response_model=ImportDetail)
def get_import(import_id: int, user: User = Depends(require_user), db: Session = Depends(get_db)):
    return ImportLog(db, user).detail(import_id)


@router.post("/{import_id}/undo", response_model=ImportRead)
def undo_import(import_id: int, user: User = Depends(require_user), db: Session = Depends(get_db)):
    """Takes back everything the file brought; what another file has as well stays."""
    return ImportLog(db, user).one(ImportService(db, user).undo(import_id))


@router.post("/rows/{row_id}/decide", status_code=status.HTTP_204_NO_CONTENT)
def decide_row(row_id: int, data: RowDecision, user: User = Depends(require_user), db: Session = Depends(get_db)):
    ImportService(db, user).decide(row_id, data.keep)
