"""Income tax with its supplements, and the tax on what savings have earned. Euros a year."""

from __future__ import annotations

import math

from .rules import Rules


def tariff(income: float, rules: Rules) -> float:
    """The curve of § 32a EStG without its rounding, so that a cent more never costs a euro."""
    table = rules.data["tax"]["tariff"]
    if income <= table["free"]:
        return 0.0
    for zone in table["zones"]:
        if income <= zone["to"]:
            y = (income - zone["from"]) / 10000
            return (zone["a"] * y + zone["b"]) * y + zone["c"]
    for step in table["rates"]:
        if income <= step.get("to", math.inf):
            return step["rate"] * income - step["less"]
    raise AssertionError("the last rate has no end")


def income_tax(income: float, rules: Rules) -> int:
    """As the tax office has it: income and tax in whole euros, always rounded down."""
    return math.floor(tariff(math.floor(income), rules))


def solidarity(tax: float, rules: Rules) -> float:
    rule = rules.data["tax"]["solidarity"]
    return min(rule["rate"] * tax, rule["cap"] * max(0.0, tax - rule["free_tax"]))


def with_supplements(income: float, church: float, rules: Rules) -> float:
    """Income tax, solidarity surcharge and church tax on a taxable income."""
    tax = tariff(max(0.0, income), rules)
    return tax * (1 + church) + solidarity(tax, rules)


def on_gains(gains: float, income: float, church: float, rules: Rules) -> float:
    """Tax on the taxable part of what was earned, beside a taxable income (below 0: deductions not used up).

    The flat tax, or the tariff if that is less (§ 32d Abs. 6 EStG).
    """
    rule = rules.data["tax"]["capital"]
    taxable = gains - rule["allowance"]
    if taxable <= 0:
        return 0.0
    # Church tax lowers the flat tax it is paid on (§ 32d Abs. 1 EStG)
    rate = rule["rate"] / (1 + rule["rate"] * church)
    flat = taxable * rate * (1 + rules.data["tax"]["solidarity"]["rate"] + church)
    by_tariff = with_supplements(income + taxable, church, rules) - with_supplements(income, church, rules)
    return min(flat, by_tariff)
