"""Points, tax, insurance and allowances: what the law says for cases that can be checked by hand."""

import unittest
from datetime import date

from app.services.pension import allowances, insurance, statutory, tax
from app.services.pension.rules import Rules, RulesError

R26, R27 = Rules.load(2026), Rules.load(2027)


class RuleFileTests(unittest.TestCase):
    def test_a_later_year_changes_only_what_it_names(self):
        self.assertEqual(R26.data["statutory"]["average_earnings"], 51944)
        self.assertEqual(R27.data["statutory"]["average_earnings"], 53452)
        self.assertEqual(R27.data["statutory"]["point_value"], R26.data["statutory"]["point_value"])
        self.assertEqual((R26.year, R27.year), (2026, 2027))

    def test_years_without_a_file_use_the_nearest_one(self):
        self.assertEqual(Rules.load(2020).year, 2026)
        self.assertEqual(Rules.load(2099).year, max(R27.year, Rules.load(2099).year))

    def test_every_number_names_its_source(self):
        for path, section in R27.sections():
            values = [key for key, value in section.items() if not isinstance(value, dict) and key != "sources"]
            parent = path.rsplit(".", 1)[0]
            named = section.get("sources") or next((s.get("sources") for p, s in R27.sections() if p == parent), None)
            if values:
                self.assertTrue(named, path)
        for source in R27.sources():
            self.assertTrue(source.url.startswith("https://"), source)

    def test_an_unknown_source_is_noticed(self):
        with self.assertRaises(RulesError):
            Rules({"year": 1, "as_of": "2026-01-01", "sources": {}, "tax": {"sources": ["nowhere"]}})

    def test_ages(self):
        for born, regular, very_long in (
            (1958, (66, 0), (64, 0)),
            (1963, (66, 10), (64, 10)),
            (1964, (67, 0), (65, 0)),
        ):
            self.assertEqual(divmod(R27.regular_age(born), 12), regular)
            self.assertEqual(divmod(R27.very_long_insured_age(born), 12), very_long)
        self.assertEqual(R27.regular_age(1990), 67 * 12)

    def test_taxed_parts(self):
        self.assertAlmostEqual(R27.pension_share(2026), 0.84)
        self.assertAlmostEqual(R27.pension_share(2057), 0.995)
        self.assertEqual(R27.pension_share(2058), 1.0)
        self.assertEqual(R27.pension_share(2070), 1.0)
        self.assertEqual((R27.annuity_share(65), R27.annuity_share(67)), (0.18, 0.17))


class StatutoryTests(unittest.TestCase):
    def test_the_first_month(self):
        """§ 99 SGB VI: born on the first of a month, the pension starts in that month."""
        self.assertEqual(statutory.first_month(date(1964, 5, 1), 67 * 12), 2031 * 12 + 4)
        self.assertEqual(statutory.first_month(date(1964, 5, 2), 67 * 12), 2031 * 12 + 5)

    def start(self, stops_at: float, since: int | None, born: int = 1985) -> tuple[float, float]:
        found = statutory.start(date(born, 1, 15), round(stops_at * 12), since, R27)
        return found.age / 12, round(found.factor, 4)

    def test_it_starts_as_soon_as_it_can(self):
        self.assertEqual(self.start(67, 2005), (67, 1.0))
        self.assertEqual(self.start(70, 2005), (70, 1.18))
        self.assertEqual(self.start(65, 2010), (65, 0.928))
        # Not before 63, and then as long as the savings have to bear everything
        self.assertEqual(self.start(60, 2005), (63, 0.856))

    def test_forty_five_years_cost_nothing(self):
        self.assertEqual(self.start(65, 2003), (65, 1.0))
        # Not yet old enough for it
        self.assertEqual(self.start(64, 2000), (64, 0.892))

    def test_less_than_thirty_five_years_wait_for_the_regular_age(self):
        self.assertEqual(self.start(63, 2016), (67, 1.0))
        self.assertEqual(self.start(63, None), (63, 0.856))

    def test_points(self):
        self.assertAlmostEqual(statutory.points_a_month(53452, R27) * 12, 1)
        self.assertAlmostEqual(statutory.points_a_month(500_000, R27) * 12, 106200 / 53452)


class TaxTests(unittest.TestCase):
    def test_the_tariff(self):
        for income, expected in (
            (12348, 0),
            (15000, 435),
            (17799, 1034),
            (69878, 18213),
            (100000, 30864),
            (300000, 115529),
        ):
            self.assertEqual(tax.income_tax(income, R26), expected, income)

    def test_the_tariff_has_no_steps(self):
        for border in (12348, 17799, 69878, 277825):
            self.assertAlmostEqual(tax.tariff(border + 0.5, R26), tax.tariff(border, R26), delta=1.0)

    def test_the_surcharge_starts_slowly(self):
        self.assertEqual(tax.solidarity(20350, R26), 0)
        self.assertAlmostEqual(tax.solidarity(21350, R26), 119)
        self.assertAlmostEqual(tax.solidarity(50000, R26), 2750)

    def test_gains(self):
        self.assertEqual(tax.on_gains(1000, 50000, 0, R26), 0)
        self.assertAlmostEqual(tax.on_gains(3000, 60000, 0, R26), 2000 * 0.26375)
        # With church tax: 25 % becomes e / (4 + k)
        self.assertAlmostEqual(tax.on_gains(3000, 60000, 0.09, R26), 2000 / 4.09 * (1 + 0.055 + 0.09))
        # With little beside it the tariff is less
        self.assertEqual(tax.on_gains(9000, 3000, 0, R26), 0)
        self.assertEqual(tax.on_gains(9000, -2000, 0, R26), 0)
        self.assertLess(tax.on_gains(9000, 10000, 0, R26), 8000 * 0.26375)


class InsuranceTests(unittest.TestCase):
    """2027: 14.6 % and 2.9 % for health, 3.6 % for care (0.9 more without children)."""

    def total(
        self, status: str = "pensioner", *, childless: bool = False, premium: float = 0, **income: float
    ) -> float:
        return insurance.contributions(
            insurance.Income(**income), status, R27, childless=childless, premium=premium
        ).total

    def test_half_of_health_and_all_of_care_on_the_statutory_pension(self):
        self.assertAlmostEqual(self.total(statutory=2000), 2000 * (0.0875 + 0.036))
        self.assertAlmostEqual(self.total(statutory=2000, childless=True), 2000 * (0.0875 + 0.045))

    def test_company_pensions_above_the_free_amount(self):
        free = 4130 / 20
        self.assertAlmostEqual(self.total(company=free), 0)
        self.assertAlmostEqual(self.total(company=406.5), 200 * 0.175 + 406.5 * 0.036)
        # A civil servant's pension has a threshold only
        self.assertAlmostEqual(self.total(civil=406.5), 406.5 * 0.211)
        self.assertAlmostEqual(self.total(company=100, civil=300), 300 * 0.175 + 400 * 0.036)

    def test_never_above_the_ceiling(self):
        self.assertAlmostEqual(self.total(statutory=3000, company=9000), 3000 * 0.1235 + 3375 * 0.211)
        self.assertAlmostEqual(self.total("voluntary", other=20000), 6375 * (0.14 + 0.029 + 0.036))

    def test_private_contracts_count_only_for_voluntary_members(self):
        self.assertAlmostEqual(self.total(statutory=1500, other=500), 1500 * 0.1235)
        self.assertAlmostEqual(self.total("voluntary", statutory=1500, other=500), 1500 * 0.1235 + 500 * 0.205)

    def test_voluntary_members_pay_at_least_for_a_third_of_the_reference_amount(self):
        self.assertAlmostEqual(self.total("voluntary"), 4130 / 3 * 0.205)
        self.assertAlmostEqual(self.total("voluntary", other=300), 4130 / 3 * 0.205)

    def test_private_insurance(self):
        self.assertAlmostEqual(self.total("private", statutory=2000, premium=700), 700 - 2000 * 0.0875)
        self.assertAlmostEqual(self.total("private", statutory=5000, premium=500), 250)


class AllowanceTests(unittest.TestCase):
    def riester(self, paid: float, income: float, children: tuple[int, ...] = (), year: int = 2026) -> float:
        return allowances.riester(paid, income, children, year, R27)

    def new(self, paid: float, children: tuple[int, ...] = (), year: int = 2027) -> float:
        return allowances.savings_plan(paid, children, year, R27)

    def test_riester(self):
        self.assertEqual(self.riester(0, 50000), 0)
        self.assertEqual(self.riester(1925, 52500), 175)
        # Half of what would be needed: half of the allowance
        self.assertAlmostEqual(self.riester(825, 45625), 175 * 825 / (0.04 * 45625 - 175))
        self.assertEqual(self.riester(60, 5000, (2010, 2015)), 775)
        self.assertEqual(self.riester(60, 5000, (2007,), 2025), 360)
        # The child turned 18 the year before
        self.assertEqual(self.riester(60, 5000, (2007,), 2026), 175)

    def test_the_contracts_from_2027(self):
        self.assertEqual(self.new(1800, year=2026), 0)
        self.assertEqual(self.new(119), 0)
        self.assertEqual(self.new(120), 60)
        self.assertEqual(self.new(360), 180)
        self.assertEqual(self.new(1800), 540)
        self.assertEqual(self.new(5000), 540)
        self.assertEqual(self.new(240, (2020, 2024)), 120 + 2 * 240)
        self.assertEqual(self.new(1800, (2020,)), 540 + 300)


if __name__ == "__main__":
    unittest.main()
