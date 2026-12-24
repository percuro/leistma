from datetime import date, timedelta
from unittest import TestCase

from sqlalchemy import update

from app.models.money import Booking
from app.services.bank_days import add_months
from tests.money_support import TODAY, PlanningSetupMixin


class FreeTests(PlanningSetupMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.balance(self.giro, 200000)
        self.contract("Gehalt", 310000, date(2026, 11, 30), category="salary")
        self.contract("Strom", -9000, date(2026, 11, 27))
        self.contract("Miete", -95000, date(2026, 12, 1))

    def test_what_is_due_before_payday_is_not_free(self):
        read = self.outlook()
        self.assertEqual((read["until"], read["until_payday"], read["days"]), ("2026-11-30", True, 6))
        free = read["free"]
        self.assertEqual((free["on_accounts_cents"], free["due_cents"]), (200000, -9000))
        self.assertEqual((free["free_cents"], free["per_day_cents"]), (191000, 31833))
        self.assertEqual([item["name"] for item in read["coming"]], ["Strom", "Gehalt"])

    def test_the_lines_add_up(self):
        self.contract("Versicherung", -36000, date(2027, 3, 15), every=12)
        self.contract("Urlaub", -120000, date(2027, 7, 1), every=12, reserve="elsewhere")
        self.contract("Kindergeld", 25500, date(2026, 11, 26), category="benefits")
        free = self.settings(buffer_cents=20000)["free"]
        # March to November is nine of twelve months; the holiday waits somewhere else
        self.assertEqual((free["reserve_cents"], free["buffer_cents"], free["income_cents"]), (-27000, -20000, 25500))
        lines = [cents for name, cents in free.items() if name not in ("free_cents", "per_day_cents")]
        self.assertEqual(sum(lines), free["free_cents"])

    def test_a_yearly_cost_due_now_is_not_counted_twice(self):
        self.contract("Versicherung", -36000, date(2026, 11, 26), every=12)
        free = self.outlook()["free"]
        self.assertEqual((free["due_cents"], free["reserve_cents"]), (-45000, 0))

    def test_without_an_income_the_month_ends(self):
        for contract in self.get("/v1/contracts")["contracts"]:
            if contract["name"] == "Gehalt":
                self.alex.delete(f"/v1/contracts/{contract['id']}")
        read = self.outlook()
        self.assertEqual((read["until"], read["until_payday"], read["days"]), ("2026-12-01", False, 7))
        self.assertEqual([item["name"] for item in read["coming"]], ["Strom"])

    def test_money_between_the_own_accounts_changes_nothing(self):
        iban, card = "DE89370400440532013000", self.account(name="Karte", kind="credit_card")
        other = self.account(name="Haushalt", iban=iban)
        self.balance(card, -30000)
        self.balance(other, 50000)
        self.contract("Karte", -30000, date(2026, 11, 28), category="transfer")
        for back in range(3):
            day = add_months(date(2026, 11, 25), -1 - back)
            self.book(self.giro, day, -40000, "Haushalt", category="transfer")
        # Only a file names the other account
        with self.env.SessionLocal() as db:
            db.execute(update(Booking).where(Booking.counterparty == "Haushalt").values(counterparty_iban=iban))
            db.commit()
        self.contract("Haushalt", -40000, date(2026, 11, 25), category="transfer")
        read = self.outlook()
        self.assertEqual(read["free"]["on_accounts_cents"], 220000)
        self.assertEqual([item["name"] for item in read["coming"]], ["Strom", "Gehalt"])

    def test_an_account_without_a_balance_is_named(self):
        card = self.account(name="Karte", kind="credit_card")
        read = self.outlook()
        self.assertEqual([a["amount_cents"] for a in read["accounts"] if a["account_id"] == card], [None])
        self.assertEqual(read["free"]["free_cents"], 191000)

    def test_nothing_is_known(self):
        read = self.outlook(self.sam)
        self.assertEqual((read["accounts"], read["free"], read["curve"], read["low"]), ([], None, [], None))
        self.assertIsNone(read["emergency"]["amount_cents"])

    def test_which_accounts_count(self):
        savings = self.account(name="Tagesgeld", kind="savings")
        self.balance(savings, 500000)
        read = self.settings(everyday_accounts=[self.giro, savings])
        self.assertEqual(read["free"]["on_accounts_cents"], 700000)
        self.assertEqual(self.settings(everyday_accounts=None)["free"]["on_accounts_cents"], 200000)
        depot = self.account(name="Depot", kind="depot")
        path = "/v1/outlook/settings"
        self.refused(self.alex.patch(path, json={"everyday_accounts": [depot]}), 409, "no_bookings_here")
        self.refused(self.sam.patch(path, json={"everyday_accounts": [self.giro]}), 404, "money_account_not_found")
        self.refused(self.sam.patch(path, json={"emergency_accounts": [savings]}), 404, "money_account_not_found")

    def test_a_deleted_account_leaves_no_trace_in_the_settings(self):
        second = self.account(name="Zweites")
        self.settings(everyday_accounts=[self.giro, second], emergency_accounts=[second])
        self.alex.delete(f"/v1/accounts/{second}")
        # SQLite may give the number to the next account
        self.account(name="Neu")
        self.assertEqual(self.outlook()["settings"]["everyday_accounts"], [self.giro])
        self.assertEqual(self.outlook()["settings"]["emergency_accounts"], [])


class CurveTests(PlanningSetupMixin, TestCase):
    def spend(self, days: int = 95, cents: int = -2000, until: date = TODAY) -> None:
        """The same every day, at changing places."""
        with self.env.SessionLocal() as db:
            for back in range(days):
                shop, day = f"laden {'abcdefg'[back % 7] * 3}", until - timedelta(days=back)
                db.add(
                    Booking(
                        account_id=self.giro,
                        booked_on=day,
                        amount_cents=cents,
                        counterparty=shop,
                        payee_key=shop,
                        purpose="",
                        fingerprint=str(back),
                    )
                )
            db.commit()

    def test_known_and_expected(self):
        self.balance(self.giro, 100000, date(2026, 11, 1))
        self.book(self.giro, date(2026, 11, 10), -5000)
        self.balance(self.giro, 95000)
        self.contract("Miete", -95000, date(2026, 12, 1))
        self.contract("Gehalt", 310000, date(2026, 12, 15), category="salary")
        read = self.outlook()
        curve = {point["day"]: (point["amount_cents"], point["known"]) for point in read["curve"]}
        self.assertEqual(curve["2026-11-09"], (100000, True))
        self.assertEqual(curve["2026-11-24"], (95000, True))
        self.assertEqual(curve["2026-11-30"], (95000, False))
        self.assertEqual(curve["2026-12-01"], (0, False))
        self.assertEqual(curve["2026-12-15"], (310000, False))
        self.assertEqual(read["low"], {"day": "2026-12-01", "amount_cents": 0, "known": False})
        self.assertEqual(max(curve), "2026-12-29")

    def test_usual_spending(self):
        self.spend()
        self.balance(self.giro, 100000)
        read = self.outlook()
        self.assertEqual(read["daily_cents"], 2000)
        # Up to date: nothing is taken off for days gone by
        self.assertEqual(read["free"]["since_spending_cents"], 0)
        self.assertEqual(read["curve"][-1]["amount_cents"], 100000 - 35 * 2000)

    def test_too_short_a_time_says_nothing(self):
        self.spend(days=20)
        self.balance(self.giro, 100000)
        self.assertIsNone(self.outlook()["daily_cents"])

    def test_old_bookings_are_carried_on(self):
        self.balance(self.giro, 100000, date(2026, 11, 14))
        self.spend(until=date(2026, 11, 14))
        self.contract("Strom", -9000, date(2026, 11, 20))
        read = self.outlook()
        free = read["free"]
        self.assertEqual(read["known_on"], "2026-11-14")
        self.assertEqual((free["since_contracts_cents"], free["since_spending_cents"]), (-9000, -20000))
        today = next(point for point in read["curve"] if point["day"] == TODAY.isoformat())
        self.assertEqual(today["amount_cents"], free["on_accounts_cents"] - 29000)


class EmergencyTests(PlanningSetupMixin, TestCase):
    def test_how_long_it_lasts(self):
        CurveTests.spend(self)
        self.balance(self.giro, 100000)
        self.contract("Miete", -90000, date(2026, 12, 1))
        self.contract("Urlaub", -120000, date(2026, 12, 20), every=12, reserve="elsewhere")
        savings = self.account(name="Tagesgeld", kind="savings", visibility="balance")
        self.balance(savings, 900000)
        read = self.outlook()["emergency"]
        # December to November: the whole year is there
        self.assertEqual((read["reserved_cents"], read["amount_cents"]), (120000, 780000))
        self.assertEqual((read["need_cents"], read["target_months"]), (90000 + 10000 + 60000, 3))
        # The balance is enough to be counted
        self.assertEqual(self.outlook(self.sam)["emergency"]["amount_cents"], 900000)
        self.assertIsNone(self.outlook(self.sam)["emergency"]["need_cents"])
