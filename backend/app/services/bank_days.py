"""Months counted from a day, and the days on which banks book.

SEPA payments are only booked on days on which the European system TARGET is open: not on
weekends, New Year's Day, Good Friday, Easter Monday, 1 May, 25 and 26 December.
"""

from calendar import monthrange
from datetime import date, timedelta
from functools import cache

_DAY = timedelta(days=1)
LAST_OF_MONTH = 31


def _easter(year: int) -> date:
    """Easter Sunday (Gregorian calendar, after Meeus, Jones and Butcher)."""
    a, (b, c) = year % 19, divmod(year, 100)
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    weekday = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * weekday) // 451
    month, day = divmod(h + weekday - 7 * m + 114, 31)
    return date(year, month, day + 1)


@cache
def _holidays(year: int) -> frozenset[date]:
    easter = _easter(year)
    fixed = {date(year, 1, 1), date(year, 5, 1), date(year, 12, 25), date(year, 12, 26)}
    return frozenset(fixed | {easter - 2 * _DAY, easter + _DAY})


def bank_day(day: date, *, before: bool) -> date:
    """That day, or the next one on which banks book: before it for a salary, after it for a debit."""
    step = -_DAY if before else _DAY
    while day.weekday() >= 5 or day in _holidays(day.year):
        day += step
    return day


def day_of_month(day: date) -> int:
    """The last day of a month stands for "at the end of the month"."""
    return LAST_OF_MONTH if day.day == monthrange(day.year, day.month)[1] else day.day


def add_months(day: date, months: int, of_month: int | None = None) -> date:
    """So many months later, on the given day of the month or the last one it has."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(of_month or day.day, monthrange(year, month + 1)[1]))


def months_between(earlier: date, later: date) -> int:
    """Whole months from one day to the other."""
    months = (later.year - earlier.year) * 12 + later.month - earlier.month
    return months if add_months(earlier, months) <= later else months - 1
