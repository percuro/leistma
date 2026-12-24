"""The statutory pension: when it can start, what that costs, and the points it is made of."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .rules import Rules


@dataclass(frozen=True)
class Start:
    # Age in months, and what the points are multiplied with
    age: int
    factor: float


def month_number(day: date) -> int:
    return day.year * 12 + day.month - 1


def first_month(birth: date, age: int) -> int:
    """The first month at whose beginning somebody has reached the age (in months), as a month number.

    An age is reached with the end of the day before the birthday: who was born on the first of a
    month has a pension from that month on, everybody else from the next one (§ 99 SGB VI).
    """
    return month_number(birth) + age + (birth.day > 1)


def start(birth: date, stops_at: int, insured_since: int | None, rules: Rules) -> Start:
    """When the pension starts for somebody who stops working at this age (in months): as soon as it can.

    Without a year since when somebody is insured, 35 years count as reached and 45 do not.
    """
    ages, points = rules.data["ages"], rules.data["statutory"]
    regular = rules.regular_age(birth.year)
    if stops_at >= regular:
        return Start(stops_at, 1 + points["late_per_month"] * (stops_at - regular))
    years = None if insured_since is None else first_month(birth, stops_at) / 12 - (insured_since + 0.5)
    if years is not None and years >= ages["very_long_insured_years"]:
        without_deduction = rules.very_long_insured_age(birth.year)
        if stops_at >= without_deduction:
            return Start(stops_at, 1.0)
    if years is None or years >= ages["long_insured_years"]:
        age = max(stops_at, ages["long_insured"] * 12)
        return Start(age, 1 - points["early_per_month"] * (regular - age))
    return Start(regular, 1.0)


def points_a_month(income: float, rules: Rules) -> float:
    """What a yearly income is worth, up to the ceiling."""
    rule = rules.data["statutory"]
    return min(income, rule["ceiling"]) / rule["average_earnings"] / 12


def most_points_a_month(rules: Rules) -> float:
    rule = rules.data["statutory"]
    return rule["ceiling"] / rule["average_earnings"] / 12
