"""Who sees which account. Every read and every change of money goes through here.

- private: only the owner; for everybody else the account does not exist (404, no name anywhere).
- balance: the household sees name, owner and balance; the bookings stay with the owner.
- shared: the household sees everything and helps: reads files in, sorts, removes. Name, visibility
  and deletion stay with the owner.

Instance admins have no more rights here than anybody else.
"""

from fastapi import status
from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.money import BALANCE_ONLY, SHARED, Booking, FileImport, ImportRow, MoneyAccount
from app.models.user import User


def _not_found() -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, "money_account_not_found", "Account not found")


def reads_bookings(user_id: int, account: MoneyAccount) -> bool:
    return account.owner_id == user_id or account.visibility == SHARED


def sees(user_id: int, account: MoneyAccount) -> bool:
    return account.owner_id == user_id or account.visibility in (SHARED, BALANCE_ONLY)


def visible(user_id: int) -> ColumnElement[bool]:
    """Accounts whose balance the person sees."""
    return or_(MoneyAccount.owner_id == user_id, MoneyAccount.visibility.in_((SHARED, BALANCE_ONLY)))


def readable(user_id: int) -> ColumnElement[bool]:
    """Accounts whose bookings the person sees."""
    return or_(MoneyAccount.owner_id == user_id, MoneyAccount.visibility == SHARED)


class MoneyAccess:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user_id = user.id

    def visible_accounts(self) -> list[MoneyAccount]:
        order = (MoneyAccount.archived_at.is_not(None), MoneyAccount.position, MoneyAccount.id)
        return list(self.db.scalars(select(MoneyAccount).where(visible(self.user_id)).order_by(*order)))

    def readable_ids(self) -> list[int]:
        return list(self.db.scalars(select(MoneyAccount.id).where(readable(self.user_id))))

    def get_visible(self, account_id: int) -> MoneyAccount:
        account = self.db.get(MoneyAccount, account_id)
        if account is None or not sees(self.user_id, account):
            raise _not_found()
        return account

    def get_readable(self, account_id: int) -> MoneyAccount:
        """The account with its bookings; 403 where only the balance is shown."""
        account = self.get_visible(account_id)
        if not reads_bookings(self.user_id, account):
            raise AppError(status.HTTP_403_FORBIDDEN, "balance_only", "Only the balance of this account is shared")
        return account

    def get_owned(self, account_id: int) -> MoneyAccount:
        account = self.get_visible(account_id)
        if account.owner_id != self.user_id:
            raise AppError(status.HTTP_403_FORBIDDEN, "owner_only", "Only the owner of the account can do this")
        return account

    def get_booking(self, booking_id: int, *, removed: bool = False) -> Booking:
        booking = self.db.get(Booking, booking_id)
        if (
            booking is None
            or (booking.removed_at is not None) != removed
            or not reads_bookings(self.user_id, booking.account)
        ):
            raise AppError(status.HTTP_404_NOT_FOUND, "booking_not_found", "Booking not found")
        return booking

    def get_import(self, import_id: int) -> FileImport:
        found = self.db.get(FileImport, import_id)
        if found is None or not reads_bookings(self.user_id, found.account):
            raise AppError(status.HTTP_404_NOT_FOUND, "import_not_found", "Import not found")
        return found

    def get_import_row(self, row_id: int) -> ImportRow:
        row = self.db.get(ImportRow, row_id)
        if row is None or not reads_bookings(self.user_id, row.file_import.account):
            raise AppError(status.HTTP_404_NOT_FOUND, "import_row_not_found", "This line was not found")
        return row
