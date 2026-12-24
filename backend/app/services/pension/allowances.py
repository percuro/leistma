"""What the state adds to a subsidised contract. Euros a year, by the law in force: not raised for prices."""

from __future__ import annotations

from collections.abc import Iterable

from .rules import Rules


def riester(paid: float, income: float, children: Iterable[int], year: int, rules: Rules) -> float:
    """The old contracts: a fixed amount, cut down if too little of the income is paid in."""
    if paid <= 0:
        return 0.0
    rule = rules.data["riester"]
    full = rule["basic"] + sum(
        rule["child"] if born >= 2008 else rule["child_born_before_2008"] for born in _counted(children, year, rules)
    )
    least = max(rule["own_least"], min(rule["own_share"] * income, rule["own_most"]) - full)
    return full * min(1.0, paid / least)


def savings_plan(paid: float, children: Iterable[int], year: int, rules: Rules) -> float:
    """The contracts from 2027: a part of what is paid in."""
    rule = rules.data["savings_plan"]
    if year < rule["from_year"] or paid < rule["own_least"]:
        return 0.0
    basic, below = 0.0, 0.0
    for step in rule["steps"]:
        basic += step["share"] * max(0.0, min(paid, step["to"]) - below)
        below = step["to"]
    return basic + len(_counted(children, year, rules)) * min(paid, rule["child_most"])


def _counted(children: Iterable[int], year: int, rules: Rules) -> list[int]:
    until = rules.data["children"]["allowance_until_age"]
    return [born for born in children if born <= year <= born + until]
