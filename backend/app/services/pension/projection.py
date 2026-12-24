"""How much somebody can spend each month from the day they stop working, in today's money and after tax.

Two parts: month by month until then (points, savings, contracts with their allowances), then year by
year up to the last age (income, insurance, tax, what is taken from the savings). The answer is the
highest amount that stays the same all the time without the savings ever running out.

Everything is counted in today's money. Limits of the law are taken to rise with prices; what the law
fixes in euros (allowances, the tax-free part of a pension, contracts without an increase) loses value.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from functools import cached_property
from typing import Literal

from . import allowances, insurance, statutory, tax
from .rules import Rules

Kind = Literal["company", "civil_service", "riester", "savings_plan", "basis", "private", "other"]
ChangeKind = Literal["part_time", "parental_leave", "house"]
Part = Literal["statutory", "company", "subsidised", "own"]
PARTS: tuple[Part, ...] = ("statutory", "company", "subsidised", "own")

SUBSIDISED = ("riester", "savings_plan")
# Paid out as agreed in today's money; everything else is a number of euros that prices eat away
KEEPS_PACE = ("civil_service", "other")
_PART_OF: dict[Kind, Part] = {
    "company": "company",
    "civil_service": "company",
    "riester": "subsidised",
    "savings_plan": "subsidised",
    "basis": "subsidised",
    "private": "own",
    "other": "own",
}
# Beside a salary only the flat tax counts, never the tariff
_WHILE_WORKING = 100_000.0
# So exact is the answer, in euros a year
_EXACT = 0.5


@dataclass(frozen=True)
class Statement:
    """From the yearly letter of the pension insurance."""

    points: float
    # The points count up to this day; from then on they grow with the income
    on: date
    income: float = 0.0
    insured_since: int | None = None


@dataclass(frozen=True)
class Provision:
    """A contract that pays from an age on: a known amount, or what capital and payments will become."""

    kind: Kind
    from_age: int
    # A month
    amount: float | None = None
    growth: float = 0.0
    capital: float = 0.0
    monthly: float = 0.0


@dataclass(frozen=True)
class Change:
    """Something that may happen on the way, from January of a year on."""

    kind: ChangeKind
    from_year: int
    months: int = 0
    # Part time: part of the income that is left
    factor: float = 1.0
    # Parental leave: the time counts for this person's pension
    credited: bool = False
    # What is saved more or less a month while it lasts; with a house until work ends
    saving_change: float = 0.0
    # House: taken from the savings, and what living costs less a month in old age
    equity: float = 0.0
    relief: float = 0.0


@dataclass(frozen=True)
class Assumptions:
    prices: float = 0.02
    return_low: float = 0.02
    return_high: float = 0.05
    adjustment_low: float = 0.01
    adjustment_high: float = 0.02
    last_age: int = 95


@dataclass(frozen=True)
class Person:
    birth: date
    statement: Statement
    status: insurance.Status = "pensioner"
    # A month, only if insured privately
    premium: float = 0.0
    children: tuple[int, ...] = ()
    gets_child_allowance: bool = False
    church: float = 0.0
    # What is set aside for old age, and what is added a month
    savings: float = 0.0
    saving: float = 0.0
    provisions: tuple[Provision, ...] = ()
    changes: tuple[Change, ...] = ()
    assumptions: Assumptions = field(default_factory=Assumptions)


@dataclass(frozen=True)
class Projection:
    """A month, in today's money."""

    amount: float
    parts: dict[Part, float]
    start: statutory.Start
    points: float
    # The savings on the day work ends
    savings: float
    # What living costs less because of a house bought on the way
    relief: float


def project(person: Person, stop_age: int, today: date, rules: Rules, *, good: bool) -> Projection:
    """good: the higher return together with the higher adjustment of pensions, else the lower ones."""
    return _Course(person, stop_age, today, rules, good).project()


@dataclass(frozen=True)
class _Year:
    """One year of old age: what comes in, and what of it is left. A year, not a month."""

    net: float
    # Of this net, by where it comes from
    parts: dict[Part, float]
    # Taxable income beside gains, below 0 if deductions are left
    taxable: float
    # What gains add to the insurance of a voluntary member
    on_gains: Callable[[float], float] | None


class _Course:
    def __init__(self, person: Person, stop_age: int, today: date, rules: Rules, good: bool):
        self.person, self.rules, self.stop_age = person, rules, stop_age
        assumed = person.assumptions
        self.prices = 1 + assumed.prices
        self.growth = (1 + (assumed.return_high if good else assumed.return_low)) / self.prices
        self.adjusted = (1 + (assumed.adjustment_high if good else assumed.adjustment_low)) / self.prices
        self.now = statutory.month_number(today)
        self.stop = statutory.first_month(person.birth, stop_age * 12)
        # Months until work ends, and years from then to the last age
        self.months = max(0, self.stop - self.now)
        self.years = assumed.last_age - stop_age
        self.start = statutory.start(person.birth, stop_age * 12, person.statement.insured_since, rules)

    def project(self) -> Projection:
        savings, paid_in = self._savings()
        years = [self._year(k) for k in range(self.years)]
        amount = max(0.0, _highest(lambda level: self._lowest_pot(level, savings, paid_in, years), years, savings))
        parts = {part: sum(year.parts[part] for year in years) / len(years) for part in PARTS}
        # The savings bear what is missing; private contracts count as savings of one's own, too
        parts["own"] += amount - sum(year.net for year in years) / len(years)
        parts = {part: max(0.0, value) for part, value in parts.items()}
        total = sum(parts.values())
        scale = amount / total if total else 0.0
        return Projection(
            amount=amount / 12,
            parts={part: value * scale / 12 for part, value in parts.items()},
            start=self.start,
            points=self.points,
            savings=savings,
            relief=sum(change.relief for change in self.person.changes if self._bought(change) is not None),
        )

    # ---- until work ends, month by month ----

    def _months_of(self, change: Change) -> range:
        if change.kind == "house":
            bought = self._bought(change)
            return range(0) if bought is None else range(bought, self.months)
        first = change.from_year * 12 - self.now
        return range(max(0, first), min(self.months, max(0, first + change.months)))

    def _bought(self, change: Change) -> int | None:
        """The month of a purchase before work ends. One of an earlier year is in the balances already."""
        month = max(0, change.from_year * 12 - self.now)
        return month if change.kind == "house" and self.now // 12 <= change.from_year and month < self.months else None

    @cached_property
    def points(self) -> float:
        rate = statutory.points_a_month(self.person.statement.income, self.rules)
        since = statutory.month_number(self.person.statement.on) + 1
        # The part of the income that is earned, month by month; the ceiling comes afterwards
        earned = [1.0] * self.months
        for change in self.person.changes:
            if change.kind in ("part_time", "parental_leave"):
                for month in self._months_of(change):
                    earned[month] *= change.factor if change.kind == "part_time" else 0.0
        worth = {
            part: statutory.points_a_month(self.person.statement.income * part, self.rules) for part in set(earned)
        }
        ahead = [worth[part] for part in earned]
        for change in self.person.changes:
            if change.kind == "parental_leave" and change.credited:
                self._add_child(ahead, change)
        return self.person.statement.points + rate * max(0, min(self.now, self.stop) - since) + sum(ahead)

    def _add_child(self, ahead: list[float], change: Change) -> None:
        rule = self.rules.data["statutory"]["children"]
        most = statutory.most_points_a_month(self.rules)
        first = max(0, change.from_year * 12 - self.now)
        for month in range(first, min(self.months, first + rule["months"])):
            ahead[month] += min(rule["points_per_month"], max(0.0, most - ahead[month]))

    def _savings(self) -> tuple[float, float]:
        """What is saved on the last day of work, and how much of it was paid in, both in today's money.

        Prices eat away what was paid in as well: tax falls on gains that are only made of inflation.
        """
        monthly = [self.person.saving] * self.months
        taken: dict[int, float] = {}
        for change in self.person.changes:
            for month in self._months_of(change):
                monthly[month] += change.saving_change
            if (bought := self._bought(change)) is not None:
                taken[bought] = taken.get(bought, 0.0) + change.equity
        growth, prices = self.growth ** (1 / 12), self.prices ** (1 / 12)
        pot = paid_in = self.person.savings
        for month, saved in enumerate(monthly):
            if month in taken and pot > 0:
                sold = min(pot, self._sold(taken[month], pot, paid_in, _WHILE_WORKING))
                paid_in *= 1 - sold / pot
                pot -= sold
            pot = pot * growth + max(0.0, saved)
            paid_in = paid_in / prices + max(0.0, saved)
        return pot, paid_in

    def _capital_of(self, provision: Provision, months: int) -> float:
        """What a contract has become after so many months; payments end with work."""
        growth = self.growth ** (1 / 12)
        pot = provision.capital
        share = self._share_of(provision)
        for month in range(months):
            pot *= growth
            if month < self.months:
                pot += provision.monthly + share * self._allowance((self.now + month) // 12) / 12
        return pot

    def _share_of(self, provision: Provision) -> float:
        paid = sum(self._paid_into(kind) for kind in SUBSIDISED)
        return provision.monthly * 12 / paid if provision.kind in SUBSIDISED and paid else 0.0

    def _paid_into(self, kind: Kind) -> float:
        return 12 * sum(contract.monthly for contract in self.person.provisions if contract.kind == kind)

    def _allowance(self, year: int) -> float:
        """For all subsidised contracts together, in today's money. One new contract brings the new rules for all."""
        prices = self.prices ** (year - self.now // 12)
        children = self.person.children if self.person.gets_child_allowance else ()
        paid = sum(self._paid_into(kind) for kind in SUBSIDISED) * prices
        new = self._paid_into("savings_plan") > 0
        if new and year >= self.rules.data["savings_plan"]["from_year"]:
            return allowances.savings_plan(paid, children, year, self.rules) / prices
        paid = self._paid_into("riester") * prices
        return allowances.riester(paid, self.person.statement.income * prices, children, year, self.rules) / prices

    # ---- afterwards, year by year ----

    def _at(self, k: float) -> float:
        """Years from today to a moment k years after the end of work."""
        return self.months / 12 + k

    def _pays(self, provision: Provision, k: int) -> float:
        """What a contract pays a month in year k after the end of work."""
        begins = max(provision.from_age, self.stop_age)
        since = k + 0.5 - (begins - self.stop_age)
        if since < 0:
            return 0.0
        if provision.amount is None:
            return self._even_payment(provision, begins)
        if provision.kind in KEEPS_PACE:
            return provision.amount
        fixed_at = self._at(begins - self.stop_age)
        return provision.amount / self.prices**fixed_at * ((1 + provision.growth) / self.prices) ** since

    def _even_payment(self, provision: Provision, begins: int) -> float:
        """Paid out in equal parts up to the last age, while the rest goes on earning."""
        known = self._even.get(provision)
        if known is None:
            capital = self._capital_of(provision, self.months + 12 * (begins - self.stop_age))
            years = self.person.assumptions.last_age - begins
            known = capital / sum(self.growth ** -(year + 0.5) for year in range(years)) / 12
            self._even[provision] = known
        return known

    @cached_property
    def _even(self) -> dict[Provision, float]:
        return {}

    @cached_property
    def _pension_begins(self) -> int:
        """Months between the end of work and the first statutory pension."""
        return self.start.age - self.stop_age * 12

    @cached_property
    def _pension(self) -> float:
        """A month, at today's value of a point."""
        return self.points * self.start.factor * self.rules.data["statutory"]["point_value"]

    def _year(self, k: int) -> _Year:
        person = self.person
        with_pension = min(12, max(0, 12 * (k + 1) - self._pension_begins))
        pension = self._pension * self.adjusted ** self._at(k + 0.5) if with_pension else 0.0
        contracts = [(contract, self._pays(contract, k)) for contract in person.provisions]
        gross = dict.fromkeys(PARTS, 0.0) | {"statutory": pension * with_pension}
        taxed = dict.fromkeys(PARTS, 0.0) | {"statutory": max(0.0, pension - self._tax_free(k)) * with_pension}
        for contract, amount in contracts:
            gross[_PART_OF[contract.kind]] += amount * 12
            taxed[_PART_OF[contract.kind]] += amount * 12 * self._taxed_share(contract)

        # Until the statutory pension starts nobody is in the insurance for pensioners
        spans = [
            (months, self._status(amount), self._insured_income(amount, contracts))
            for months, amount in ((with_pension, pension), (12 - with_pension, 0.0))
            if months
        ]
        due = [(months, self._contributions(status, income)) for months, status, income in spans]
        insured = sum(months * part.total for months, part in due)

        rule = self.rules.data["tax"]
        all_taxed = sum(taxed.values())
        deductible = insured * (_BASIC_COVER if person.status == "private" else 1)
        taxable = all_taxed - min(rule["pension_expenses"], all_taxed) - rule["special_expenses"] - deductible
        owed = self._tax(taxable)

        parts = {part: gross[part] - (owed * taxed[part] / all_taxed if all_taxed else 0.0) for part in PARTS}
        parts["statutory"] -= sum(months * part.statutory for months, part in due)
        parts["company"] -= sum(months * part.company for months, part in due)
        _spread(parts, sum(months * part.other for months, part in due), {p: gross[p] for p in ("subsidised", "own")})
        # A premium or a least contribution is due whatever comes in: everything that comes in bears it
        _spread(parts, sum(months * part.rest for months, part in due), gross)

        def on_gains(gains: float) -> float:
            return (
                sum(
                    months * self._contributions(status, replace(income, other=income.other + gains / 12)).total
                    for months, status, income in spans
                )
                - insured
            )

        voluntary = any(status == "voluntary" for _, status, _ in spans)
        return _Year(sum(parts.values()), parts, taxable, on_gains if voluntary else None)

    def _tax(self, income: float) -> float:
        return tax.with_supplements(income, self.person.church, self.rules)

    def _status(self, pension: float) -> insurance.Status:
        return "voluntary" if self.person.status == "pensioner" and not pension else self.person.status

    @staticmethod
    def _insured_income(pension: float, contracts: Sequence[tuple[Provision, float]]) -> insurance.Income:
        def of(*kinds: Kind) -> float:
            return sum(amount for contract, amount in contracts if contract.kind in kinds)

        others = of("riester", "savings_plan", "basis", "private")
        return insurance.Income(statutory=pension, company=of("company"), civil=of("civil_service"), other=others)

    def _contributions(self, status: insurance.Status, income: insurance.Income) -> insurance.Contributions:
        return insurance.contributions(
            income, status, self.rules, childless=not self.person.children, premium=self.person.premium
        )

    def _tax_free(self, k: int) -> float:
        """A month, the part of the statutory pension without tax: euros fixed when it starts."""
        first = self._pension_begins // 12
        if k < first:
            return 0.0
        start_year = (self.stop + self._pension_begins) // 12
        at_start = self._pension * self.adjusted ** self._at(first + 0.5)
        return (1 - self.rules.pension_share(start_year)) * at_start / self.prices ** (k - first)

    def _taxed_share(self, provision: Provision) -> float:
        begins = max(provision.from_age, self.stop_age)
        if provision.kind == "other":
            return 0.0
        if provision.kind == "private":
            return self.rules.annuity_share(begins)
        if provision.kind == "basis":
            return self.rules.pension_share(statutory.first_month(self.person.birth, begins * 12) // 12)
        return 1.0

    # ---- what the savings add ----

    def _lowest_pot(self, level: float, savings: float, paid_in: float, years: Sequence[_Year]) -> float:
        """The least the savings come down to if this much is spent every year; below 0: it is too much."""
        growth, prices = self.growth**0.5, self.prices**0.5
        pot, lowest = savings, float("inf")
        for year in years:
            pot *= growth
            paid_in /= prices
            missing = level - year.net
            if missing <= 0:
                pot -= missing
                paid_in -= missing
            else:
                sold = self._sold(missing, pot, paid_in, year.taxable, year.on_gains)
                paid_in = paid_in * (1 - sold / pot) if pot > sold else 0.0
                pot -= sold
                lowest = min(lowest, pot)
            pot *= growth
            paid_in /= prices
        return min(lowest, pot)

    def _sold(
        self, net: float, pot: float, paid_in: float, income: float, more: Callable[[float], float] | None = None
    ) -> float:
        """What has to be sold to have this much left after tax, beside a taxable income."""
        gains = max(0.0, 1 - paid_in / pot) if pot > 0 else 0.0
        if not gains:
            return net
        gains *= 1 - self.rules.data["tax"]["capital"]["fund_free"]
        sold = net
        for _ in range(8):
            before = sold
            # Contributions on gains lower the tax on everything else
            due = more(before * gains) if more else 0.0
            sold = net + due + tax.on_gains(before * gains, income - due, self.person.church, self.rules)
            if due:
                sold -= self._tax(income) - self._tax(income - due)
            if abs(sold - before) < _EXACT / 10:
                break
        return sold


def _spread(parts: dict[Part, float], cost: float, gross: dict[Part, float]) -> None:
    """Takes a cost off the parts, by what each brings in; off the savings if nothing comes in."""
    total = sum(gross.values())
    for part, amount in gross.items() if total else [("own", 1.0)]:
        parts[part] -= cost * amount / (total or 1.0)


# Of a private premium, the part for what the public insurance covers as well: only that lowers the tax
_BASIC_COVER = 0.8


def _highest(lowest_pot: Callable[[float], float], years: Sequence[_Year], savings: float) -> float:
    """The yearly amount at which the savings just last: where a falling curve crosses zero."""
    low, high = 0.0, max(1.0, sum(year.net for year in years) / len(years) + savings / len(years))
    at_low, at_high = lowest_pot(low), lowest_pot(high)
    if at_low <= 0:
        return 0.0
    while at_high > 0:
        low, at_low, high = high, at_high, high * 1.5
        at_high = lowest_pot(high)
    side = 0
    while high - low > _EXACT:
        # Regula falsi; the end that stays is weighed less each time (Illinois)
        middle = (low * at_high - high * at_low) / (at_high - at_low)
        middle = min(max(middle, low + _EXACT / 4), high - _EXACT / 4)
        at_middle = lowest_pot(middle)
        if at_middle > 0:
            low, at_low = middle, at_middle
            at_high = at_high / 2 if side == 1 else at_high
            side = 1
        else:
            high, at_high = middle, at_middle
            at_low = at_low / 2 if side == -1 else at_low
            side = -1
    return low
