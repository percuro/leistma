"""What other apps may show of today: what is free until payday, and what is due before then."""

from datetime import date, timedelta
from unittest import TestCase

from tests.money_support import TODAY, PlanningSetupMixin

OVERVIEW = "/v1/overview/today"
# A file read in today usually ends the day before
YESTERDAY = TODAY - timedelta(days=1)


class OverviewTests(PlanningSetupMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.balance(self.giro, 200000, YESTERDAY)
        self.contract("Gehalt", 310000, date(2026, 11, 30), category="salary")
        self.contract("Miete", -95000, date(2026, 12, 1))

    def test_free_until_payday_and_what_is_due_before(self):
        power = self.contract("Strom", -9000, date(2026, 11, 27))
        phone = self.contract("Handy", -1500, date(2026, 11, 24))
        read = self.get(OVERVIEW)
        self.assertEqual(
            read["free"],
            {
                "cents": 189500,
                "per_day_cents": 31583,
                "until": "2026-11-30",
                "until_payday": True,
                "known_on": "2026-11-23",
            },
        )
        # Neither the salary nor what comes after it; today's is still due
        self.assertEqual(
            read["due"],
            [
                {"contract_id": phone, "name": "Handy", "day": "2026-11-24", "cents": -1500},
                {"contract_id": power, "name": "Strom", "day": "2026-11-27", "cents": -9000},
            ],
        )

    def test_the_same_as_on_the_own_page(self):
        self.contract("Strom", -9000, date(2026, 11, 27))
        self.settings(buffer_cents=250000)
        free, page = self.get(OVERVIEW)["free"], self.outlook()
        self.assertLess(free["cents"], 0)
        self.assertEqual((free["cents"], free["until"]), (page["free"]["free_cents"], page["until"]))

    def test_what_an_older_file_has_not_shown_is_not_due(self):
        account = self.account(name="Haushalt")
        self.balance(account, 50000, date(2026, 11, 10))
        self.contract("Kita", -20000, date(2026, 11, 15), account=account)
        read = self.get(OVERVIEW)
        self.assertEqual(read["due"], [])
        # It is counted as paid, and the older day is named
        self.assertEqual((read["free"]["cents"], read["free"]["known_on"]), (230000, "2026-11-10"))

    def test_without_a_balance_nothing_is_said(self):
        read = self.get(OVERVIEW, self.sam)
        self.assertEqual((read["free"], read["due"]), (None, []))

    def test_everybody_has_their_own(self):
        self.contract("Strom", -9000, date(2026, 11, 27))
        own = self.account(name="Eigenes", client=self.sam)
        self.balance(own, 7000, client=self.sam)
        read = self.get(OVERVIEW, self.sam)
        self.assertEqual((read["free"]["cents"], read["free"]["until_payday"], read["due"]), (7000, False, []))
