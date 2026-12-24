"""Health and care insurance in old age. Euros a month."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .rules import Rules

# In the insurance for pensioners, a voluntary member of a public fund, insured privately
Status = Literal["pensioner", "voluntary", "private"]


@dataclass(frozen=True)
class Income:
    statutory: float = 0.0
    # Company pensions, and pensions of civil servants, which have no free amount
    company: float = 0.0
    civil: float = 0.0
    # Counts only for voluntary members
    other: float = 0.0


@dataclass(frozen=True)
class Contributions:
    """What each income costs; rest: what is due whatever comes in."""

    statutory: float = 0.0
    company: float = 0.0
    other: float = 0.0
    rest: float = 0.0

    @property
    def total(self) -> float:
        return self.statutory + self.company + self.other + self.rest


def contributions(
    income: Income, status: Status, rules: Rules, *, childless: bool = False, premium: float = 0.0
) -> Contributions:
    rule = rules.data["insurance"]
    health = rule["general_rate"] + rule["extra_rate"]
    care = rule["care"]["rate"] + (rule["care"]["childless"] if childless else 0.0)
    if status == "private":
        # The pension insurance pays its half, at most half of the premium
        return Contributions(rest=premium - min(health / 2 * income.statutory, premium / 2))

    ceiling = rule["ceiling"]
    statutory = min(income.statutory, ceiling)
    pensions = income.company + income.civil
    from_statutory = statutory * (health / 2 + care)
    if status == "pensioner":
        free = rule["company_free"] * rule["reference_amount"]
        if pensions <= free:
            return Contributions(statutory=from_statutory)
        left = ceiling - statutory
        for_health = min(pensions - min(free, income.company), left)
        return Contributions(statutory=from_statutory, company=for_health * health + min(pensions, left) * care)

    pensions = min(pensions, ceiling - statutory)
    other = min(income.other, ceiling - statutory - pensions)
    lacks = max(0.0, rule["least_income"] * rule["reference_amount"] - statutory - pensions - other)
    reduced = rule["reduced_rate"] + rule["extra_rate"] + care
    return Contributions(
        statutory=from_statutory, company=pensions * (health + care), other=other * reduced, rest=lacks * reduced
    )
