"""What money is spent on and where it comes from.

The built-in categories have a fixed key; the interface translates it. A household adds its own
ones ("own-<id>"). The kind says how a category counts:

- expense, income: what they say. Money back lowers the expense it belongs to.
- saving: stays with the household (savings plan, pension), so it is no expense.
- transfer: from one own account to another; counts nowhere.
"""

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.money import OwnCategory

EXPENSE = "expense"
INCOME = "income"
SAVING = "saving"
TRANSFER_KIND = "transfer"

TRANSFER = "transfer"
SALARY = "salary"
BENEFITS = "benefits"
RETURNS = "returns"
INVESTING = "investing"
FEES = "fees"

BUILT_IN: dict[str, str] = {
    "housing": EXPENSE,
    "energy": EXPENSE,
    "groceries": EXPENSE,
    "household": EXPENSE,
    "eating_out": EXPENSE,
    "car": EXPENSE,
    "transit": EXPENSE,
    "children": EXPENSE,
    "health": EXPENSE,
    "clothing": EXPENSE,
    "leisure": EXPENSE,
    "travel": EXPENSE,
    "phone_internet": EXPENSE,
    "media": EXPENSE,
    "insurance": EXPENSE,
    "gifts": EXPENSE,
    "taxes": EXPENSE,
    FEES: EXPENSE,
    "loan": EXPENSE,
    "cash": EXPENSE,
    "other": EXPENSE,
    SALARY: INCOME,
    BENEFITS: INCOME,
    RETURNS: INCOME,
    "other_income": INCOME,
    "savings": SAVING,
    INVESTING: SAVING,
    "pension": SAVING,
    TRANSFER: TRANSFER_KIND,
}
_OWN = "own-"


def own_key(category: OwnCategory) -> str:
    return f"{_OWN}{category.id}"


def kinds(db: Session) -> dict[str, str]:
    """Every category that may stand on a booking, with its kind."""
    return BUILT_IN | {own_key(category): category.kind for category in db.scalars(select(OwnCategory))}


def _own(db: Session, key: str) -> OwnCategory | None:
    number = key.removeprefix(_OWN)
    if key.startswith(_OWN) and number.isdecimal() and number.isascii() and len(number) < 10:
        return db.get(OwnCategory, int(number))
    return None


def get_own(db: Session, key: str) -> OwnCategory:
    """The built-in ones are the same everywhere and cannot be changed."""
    category = _own(db, key)
    if category is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "category_not_found", "There is no such category")
    return category


def ensure_known(db: Session, key: str) -> None:
    if key not in BUILT_IN:
        get_own(db, key)
