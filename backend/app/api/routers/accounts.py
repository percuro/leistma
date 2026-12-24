"""Bank accounts, depots, loans and things of value, their balances, and reading files into them."""

from datetime import date

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import get_today
from app.db.database import get_db
from app.models.user import User
from app.schemas.money import (
    AccountCreate,
    AccountDetail,
    AccountRead,
    AccountsRead,
    AccountUpdate,
    BalanceCreate,
    CsvColumns,
    CsvMapping,
    ImportAnswer,
    WealthRead,
)
from app.services.import_log import ImportLog
from app.services.import_service import ImportService
from app.services.importing.types import UnknownCsv
from app.services.money_account_service import MoneyAccountService

router = APIRouter()


def _service(
    user: User = Depends(require_user), db: Session = Depends(get_db), today: date = Depends(get_today)
) -> MoneyAccountService:
    return MoneyAccountService(db, user, today)


async def _file(request: Request, _: User = Depends(require_user)) -> bytes:
    """The body as it is, read only once the login is checked; its size: middleware/body_limit.py."""
    return await request.body()


@router.get("", response_model=AccountsRead)
def list_accounts(service: MoneyAccountService = Depends(_service)):
    """Every account whose balance the person sees. Private ones of others are not mentioned."""
    return service.accounts()


@router.post("", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
def create_account(data: AccountCreate, service: MoneyAccountService = Depends(_service)):
    return service.create(data)


@router.get("/wealth", response_model=WealthRead)
def wealth(service: MoneyAccountService = Depends(_service)):
    return service.wealth()


@router.get("/{account_id}", response_model=AccountDetail)
def get_account(account_id: int, service: MoneyAccountService = Depends(_service)):
    return service.detail(account_id)


@router.patch("/{account_id}", response_model=AccountRead)
def update_account(account_id: int, data: AccountUpdate, service: MoneyAccountService = Depends(_service)):
    return service.update(account_id, data)


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(account_id: int, service: MoneyAccountService = Depends(_service)):
    service.delete(account_id)


@router.post("/{account_id}/balances", response_model=AccountDetail)
def add_balance(account_id: int, data: BalanceCreate, service: MoneyAccountService = Depends(_service)):
    return service.add_balance(account_id, data)


@router.delete("/{account_id}/balances/{balance_id}", response_model=AccountDetail)
def delete_balance(account_id: int, balance_id: int, service: MoneyAccountService = Depends(_service)):
    return service.delete_balance(account_id, balance_id)


@router.put("/{account_id}/csv-mapping", status_code=status.HTTP_204_NO_CONTENT)
def set_csv_mapping(account_id: int, data: CsvMapping, service: MoneyAccountService = Depends(_service)):
    """What the columns of this bank's CSV mean; after that the file can be read in."""
    service.set_csv_mapping(account_id, data)


@router.delete("/{account_id}/csv-mapping", status_code=status.HTTP_204_NO_CONTENT)
def forget_csv_mapping(account_id: int, service: MoneyAccountService = Depends(_service)):
    service.set_csv_mapping(account_id, None)


@router.post("/{account_id}/imports", response_model=ImportAnswer)
def import_file(
    account_id: int,
    file_name: str = Query(min_length=1, max_length=255),
    data: bytes = Depends(_file),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    """The body is the file itself (application/octet-stream). It is read and not kept."""
    result = ImportService(db, user).read_in(account_id, file_name, data)
    if isinstance(result, UnknownCsv):
        return ImportAnswer(columns=CsvColumns(columns=result.columns, samples=result.samples, guess=result.guess))
    return ImportAnswer(done=ImportLog(db, user).one(result))
