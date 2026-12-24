"""Contracts and other regular payments of the accounts whose bookings a person reads."""

from datetime import date

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import get_today
from app.db.database import get_db
from app.models.user import User
from app.schemas.planning import (
    ContractCreate,
    ContractRead,
    ContractsRead,
    ContractUpdate,
    Dismissed,
    SuggestionDismiss,
    SuggestionsAccept,
    SuggestionsAccepted,
)
from app.services.contract_service import ContractService

router = APIRouter()


def _service(
    user: User = Depends(require_user), db: Session = Depends(get_db), today: date = Depends(get_today)
) -> ContractService:
    return ContractService(db, user, today)


@router.get("", response_model=ContractsRead)
def list_contracts(service: ContractService = Depends(_service)):
    return service.read()


@router.post("", response_model=ContractRead, status_code=status.HTTP_201_CREATED)
def add_contract(data: ContractCreate, service: ContractService = Depends(_service)):
    return service.create(data)


@router.patch("/{contract_id}", response_model=ContractRead)
def change_contract(contract_id: int, data: ContractUpdate, service: ContractService = Depends(_service)):
    return service.update(contract_id, data)


@router.delete("/{contract_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contract(contract_id: int, service: ContractService = Depends(_service)):
    """Its payments stay, and may be suggested again."""
    service.delete(contract_id)


@router.post("/suggestions/accept", response_model=SuggestionsAccepted)
def accept_suggestions(data: SuggestionsAccept, service: ContractService = Depends(_service)):
    return SuggestionsAccepted(contract_ids=service.accept(data.booking_ids))


@router.post("/suggestions/dismiss", response_model=Dismissed)
def dismiss_suggestion(data: SuggestionDismiss, service: ContractService = Depends(_service)):
    return Dismissed(contract_id=service.dismiss(data.booking_id))
