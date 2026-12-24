"""Days, amounts and texts the way banks write them."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.services.importing.types import RowError

_DATE_FORMATS = (
    (re.compile(r"\d{4}-\d{2}-\d{2}"), "%Y-%m-%d"),
    (re.compile(r"\d{1,2}\.\d{1,2}\.\d{4}"), "%d.%m.%Y"),
    (re.compile(r"\d{1,2}\.\d{1,2}\.\d{2}"), "%d.%m.%y"),
    (re.compile(r"\d{1,2}/\d{1,2}/\d{4}"), "%d/%m/%Y"),
)
_SPACES = re.compile(r"\s+")
_IBAN = re.compile(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}")
# Ten billion euros; anything above is a column that was mistaken for an amount
_LARGEST = Decimal(10) ** 10


def read_day(text: str) -> date:
    text = text.strip()
    for shape, pattern in _DATE_FORMATS:
        if shape.fullmatch(text):
            try:
                return datetime.strptime(text, pattern).date()
            except ValueError:
                break
    raise RowError("date")


def read_decimal(text: str, decimal: str) -> Decimal:
    """An amount with its sign. `decimal` is the character before the cents; the other one of
    "." and "," groups thousands and must stand where it does that."""
    cleaned = re.sub(r"(€|EUR|\s|')", "", text.replace("−", "-"))
    if cleaned.endswith("-"):  # some banks put the sign behind
        cleaned = "-" + cleaned[:-1]
    group = "." if decimal == "," else ","
    if not re.fullmatch(rf"[+-]?(\d+|\d{{1,3}}({re.escape(group)}\d{{3}})+)({re.escape(decimal)}\d+)?", cleaned):
        raise RowError("amount")
    try:
        value = Decimal(cleaned.replace(group, "").replace(decimal, "."))
    except InvalidOperation as exc:
        raise RowError("amount") from exc
    if abs(value) >= _LARGEST:
        raise RowError("amount")
    return value


def to_cents(value: Decimal) -> int:
    cents = value * 100
    if cents != cents.to_integral_value():
        # Never rounded silently: a bank books whole cents
        raise RowError("amount")
    return int(cents)


def read_cents(text: str, decimal: str) -> int:
    return to_cents(read_decimal(text, decimal))


def tidy(text: str | None, limit: int) -> str:
    return _SPACES.sub(" ", text or "").strip()[:limit]


def read_iban(text: str | None) -> str | None:
    """The IBAN without spaces, or None: a wrong one is worth no error, it only helps to recognise."""
    value = re.sub(r"\s", "", text or "").upper()
    if not _IBAN.fullmatch(value):
        return None
    digits = "".join(str(int(char, 36)) for char in value[4:] + value[:4])
    return value if int(digits) % 97 == 1 else None
