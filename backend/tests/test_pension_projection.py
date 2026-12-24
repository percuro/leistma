"""The way from the letter to an amount a month: against a second calculation, and what must always hold."""

import json
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

from app.services.pension.projection import Assumptions, Change, Person, Provision, Statement, project
from app.services.pension.rules import Rules

RULES = Rules.load(2027)
TODAY = date(2027, 1, 3)
RECHECK = json.loads((Path(__file__).parent / "fixtures" / "pension-recheck.json").read_text(encoding="utf-8"))
KINDS = {"new_subsidised_contract": "savings_plan"}

ERIKA = Person(
    birth=date(1985, 5, 1),
    statement=Statement(points=20, on=date(2025, 12, 31), income=50_000, insured_since=2005),
    savings=50_000,
    saving=200,
)


def of_the_recheck(case: dict) -> Person:
    letter = case["letter"]
    return Person(
        birth=date.fromisoformat(case["birth"]),
        statement=Statement(
            letter["points"], date.fromisoformat(letter["on"]), letter["income"], letter["insured_since"]
        ),
        status=case["status"],
        premium=case.get("premium", 0),
        children=tuple(case["children_born"]),
        gets_child_allowance=case["gets_child_allowance"],
        church=case["church"],
        savings=case["savings"],
        saving=case["saving_a_month"],
        provisions=tuple(
            Provision(
                kind=KINDS.get(contract["kind"], contract["kind"]),
                from_age=contract["from_age"],
                amount=contract.get("amount"),
                growth=contract.get("increase", 0),
                capital=contract.get("capital", 0),
                monthly=contract.get("a_month", 0),
            )
            for contract in case["contracts"]
        ),
        changes=tuple(
            Change(
                kind=change["kind"],
                from_year=change["from_year"],
                months=change.get("months", 0),
                factor=change.get("part_of_income", 1),
                credited=change.get("counts_for_this_person", False),
                saving_change=change.get("saving_change", 0),
                equity=change.get("equity", 0),
            )
            for change in case["what_if"]
        ),
    )


class RecheckTests(unittest.TestCase):
    """A new law file for 2027 (the value of a point in July) must not change what was checked."""

    def test_the_second_calculation_comes_to_the_same(self):
        rules = Rules.load(RECHECK["law_year"])
        rules.data["statutory"]["point_value"] = RECHECK["point_value"]
        today = date.fromisoformat(RECHECK["today"])
        for case in RECHECK["people"]:
            for age in case["ages"]:
                for course, good in (("low", False), ("high", True)):
                    key = f"{case['id']}-{age}-{course}"
                    expected = RECHECK["results"][key]
                    with self.subTest(key):
                        found = project(of_the_recheck(case), age, today, rules, good=good)
                        # Below 0 there is nothing to spend (docs/pension.md)
                        self.assertAlmostEqual(found.amount, max(0, expected["amount"]), delta=1.5)
                        self.assertAlmostEqual(found.points, expected["points"], places=2)
                        self.assertAlmostEqual(found.savings, expected["savings"], delta=2)


class AlwaysTests(unittest.TestCase):
    def amount(self, person: Person = ERIKA, age: int = 67, good: bool = False, **changes) -> float:
        return project(replace(person, **changes), age, TODAY, RULES, good=good).amount

    def test_the_parts_add_up_to_the_amount(self):
        person = replace(
            ERIKA,
            provisions=(
                Provision("company", 67, amount=300),
                Provision("riester", 67, capital=8_000, monthly=100),
                Provision("private", 65, amount=100),
            ),
        )
        for age in (60, 63, 67, 70):
            found = project(person, age, TODAY, RULES, good=False)
            self.assertAlmostEqual(sum(found.parts.values()), found.amount, places=4)
            self.assertTrue(all(value >= 0 for value in found.parts.values()), found.parts)

    def test_more_of_anything_is_never_less(self):
        base = self.amount()
        self.assertGreater(self.amount(savings=60_000), base)
        self.assertGreater(self.amount(saving=300), base)
        self.assertGreater(self.amount(provisions=(Provision("company", 67, amount=100),)), base)
        self.assertGreater(self.amount(statement=replace(ERIKA.statement, points=22)), base)
        self.assertGreater(self.amount(good=True), base)
        amounts = [self.amount(age=age) for age in range(60, 73)]
        self.assertEqual(amounts, sorted(amounts))

    def test_no_savings_and_no_pension_yet_is_nothing(self):
        self.assertEqual(self.amount(age=55, savings=0, saving=0), 0)

    def test_without_savings_the_amount_is_the_least_year(self):
        # The pension grows less than prices, so the last year is the one that counts
        poor = replace(ERIKA, savings=0, saving=0)
        still = replace(poor, assumptions=Assumptions(adjustment_low=0.02))
        self.assertLess(self.amount(poor), self.amount(still))

    def test_longer_life_and_dearer_things_leave_less(self):
        base = self.amount()
        self.assertLess(self.amount(assumptions=Assumptions(last_age=100)), base)
        self.assertLess(self.amount(assumptions=Assumptions(prices=0.03)), base)

    def test_time_that_has_passed_is_not_counted_again(self):
        earlier = replace(ERIKA.statement, points=19, on=date(2024, 12, 31))
        one_year = project(replace(ERIKA, statement=earlier), 67, TODAY, RULES, good=False).points
        self.assertAlmostEqual(
            one_year - project(ERIKA, 67, TODAY, RULES, good=False).points, 50_000 / 53_452 - 1, places=6
        )


class ChangeTests(unittest.TestCase):
    def found(self, *changes: Change, age: int = 67):
        return project(replace(ERIKA, changes=changes), age, TODAY, RULES, good=False)

    def test_part_time_costs_points(self):
        less = self.found().points - self.found(Change("part_time", 2030, 36, factor=0.5)).points
        self.assertAlmostEqual(less, 1.5 * 50_000 / 53_452, places=6)

    def test_part_time_above_the_ceiling_costs_nothing(self):
        rich = replace(ERIKA, statement=replace(ERIKA.statement, income=250_000))
        full = project(rich, 67, TODAY, RULES, good=False)
        part = project(
            replace(rich, changes=(Change("part_time", 2030, 36, factor=0.5),)), 67, TODAY, RULES, good=False
        )
        self.assertAlmostEqual(full.points, part.points)

    def test_parental_leave_counts_for_one_person_only(self):
        base = self.found().points
        theirs = self.found(Change("parental_leave", 2030, 12, credited=False)).points
        mine = self.found(Change("parental_leave", 2030, 12, credited=True)).points
        self.assertAlmostEqual(base - theirs, 50_000 / 53_452, places=6)
        self.assertAlmostEqual(mine - theirs, 36 * 0.0833, places=4)

    def test_a_home_takes_savings_and_makes_living_cheaper(self):
        house = Change("house", 2032, equity=30_000, saving_change=-100, relief=600)
        found = self.found(house)
        self.assertLess(found.savings, self.found().savings - 30_000)
        self.assertEqual((found.relief, self.found().relief), (600, 0))

    def test_a_home_after_work_ends_or_long_ago_changes_nothing(self):
        for year in (2020, 2060):
            found = self.found(Change("house", year, equity=30_000, saving_change=-100, relief=600))
            self.assertEqual((found.amount, found.relief), (self.found().amount, 0))

    def test_more_equity_than_there_is_leaves_nothing_but_no_debt(self):
        self.assertEqual(self.found(Change("house", 2027, equity=500_000, saving_change=-200)).savings, 0)


if __name__ == "__main__":
    unittest.main()
