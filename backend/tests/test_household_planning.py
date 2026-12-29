from datetime import date
from unittest import TestCase

from sqlalchemy import select

from app.models.planning import PlanningSettings
from app.models.user import User
from app.services import reminders
from app.services.bank_days import add_months
from app.services.split_service import divide
from tests.money_support import TODAY, PlanningSetupMixin


class SplitTests(PlanningSetupMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.shared = self.account(name="Haushalt", visibility="shared")
        self.contract("Miete", -120000, date(2026, 12, 1), account=self.shared, category="housing")
        self.contract("Kino", -1000, date(2026, 12, 1))
        self.contract("Strom", -30000, date(2026, 12, 1), is_joint=True, category="energy")
        self.ids = [member["id"] for member in self.get("/v1/accounts")["members"]]

    def split(self, client=None) -> dict:
        return self.get("/v1/split", client)

    def change(self, **fields):
        body = {"method": "income", "extra_cents": 0, "members": self.ids}
        return self.sam.put("/v1/split", json=body | fields)

    def mine(self, client, **fields):
        return client.patch("/v1/split/me", json=fields)

    def test_by_income(self):
        read = self.split(self.sam)
        self.assertEqual([(cost["name"], cost["paid_by"]) for cost in read["costs"]], [("Miete", None), ("Strom", 1)])
        self.assertEqual([share["complete"] for share in read["shares"]], [False, False])
        self.assertIsNone(read["shares"][0]["share_cents"])

        self.mine(self.alex, income_cents=300000)
        read = self.mine(self.sam, income_cents=150000).json()
        alex, sam = read["shares"]
        self.assertEqual((alex["share_cents"], alex["pays_cents"], alex["rest_cents"]), (100000, 30000, 70000))
        self.assertEqual((sam["share_cents"], sam["percent"]), (50000, 33.3))
        # Everybody gets their own income back, never the other one
        self.assertEqual((read["my_income_cents"], self.split()["my_income_cents"]), (150000, 300000))
        self.assertNotIn("300000", str(read))

    def test_half_each_with_something_for_groceries(self):
        read = self.change(method="equal", extra_cents=60001).json()
        self.assertEqual([share["share_cents"] for share in read["shares"]], [105000, 105001])
        self.assertEqual((read["costs_cents"], read["extra_cents"]), (150000, 60001))

    def test_fixed_amounts_and_what_they_lack(self):
        self.mine(self.alex, fixed_cents=80000)
        self.mine(self.sam, fixed_cents=60000)
        read = self.change(method="fixed").json()
        self.assertEqual((read["left_cents"], read["shares"][1]["rest_cents"]), (-10000, 60000))

    def test_who_takes_part(self):
        read = self.change(method="equal", members=self.ids[1:]).json()
        self.assertEqual([share["share_cents"] for share in read["shares"]], [None, 150000])
        self.refused(self.change(members=[]), 422, "nobody_takes_part")
        self.refused(self.change(members=[99]), 404, "user_not_found")

    def test_whole_cents_add_up(self):
        for cents, weights in ((100, [1, 1, 1]), (1, [5, 7]), (99999, [0, 3, 9]), (700, [0, 0])):
            self.assertEqual(sum(divide(cents, weights)), cents)
        self.assertEqual(divide(700, [0, 0]), [350, 350])

    def test_the_own_salary_as_a_hint(self):
        self.contract("Gehalt", 310000, date(2026, 11, 30), category="salary")
        self.assertEqual((self.split()["income_hint_cents"], self.split(self.sam)["income_hint_cents"]), (310000, None))


class MonthTests(PlanningSetupMixin, TestCase):
    def month(self, month: str = "2026-11", client=None) -> dict:
        return self.get(f"/v1/bookings/month?month={month}", client)

    def test_beside_what_is_usual(self):
        for back, cents in enumerate((-20000, -45000, -40000, -50000)):
            self.book(self.giro, add_months(date(2026, 11, 3), -back), cents, "Markt", category="groceries")
            if back:
                self.book(self.giro, add_months(date(2026, 11, 3), -back), -3000, "Bahn", category="transit")
        self.book(self.giro, date(2026, 11, 4), 5000, "Markt", category="groceries")
        self.book(self.giro, date(2026, 11, 4), -700, "Unbekannt")
        self.book(self.giro, date(2026, 11, 5), 250000, "Werk", category="salary")
        self.book(self.giro, date(2026, 11, 5), -30000, "Sparen", category="savings")
        self.book(self.giro, date(2026, 11, 5), -10000, "Umbuchung", category="transfer")
        read = self.month()
        self.assertEqual(
            [(row["category"], row["amount_cents"], row["usual_cents"]) for row in read["spent"]],
            [("groceries", 15000, 45000), ("transit", 0, 3000), (None, 700, None)],
        )
        self.assertEqual((read["spent_cents"], read["usual_cents"]), (15700, 48000))
        self.assertEqual((read["income_cents"], read["saved_cents"], read["known_on"]), (250000, 30000, "2026-11-05"))
        self.assertEqual(read["months"], ["2026-11", "2026-10", "2026-09", "2026-08"])
        # Looking back, what did not happen is not shown
        self.assertEqual([row["category"] for row in self.month("2026-08")["spent"]], ["groceries", "transit"])
        self.assertIsNone(self.month("2026-08")["usual_cents"])

    def test_an_account_that_joined_later_does_not_make_the_usual_too_small(self):
        for back in range(4):
            self.book(self.giro, add_months(date(2026, 11, 3), -back), -1000, "Markt", category="groceries")
        card = self.account(name="Karte", kind="credit_card")
        self.book(card, date(2026, 11, 4), -40000, "Markt", category="groceries")
        self.assertEqual([(r["amount_cents"], r["usual_cents"]) for r in self.month()["spent"]], [(41000, None)])

    def test_only_what_the_person_reads(self):
        self.book(self.giro, date(2026, 11, 3), -1000, "Markt", category="groceries")
        read = self.month(client=self.sam)
        self.assertEqual((read["spent"], read["months"], read["known_on"]), ([], [], None))
        self.assertEqual(self.alex.get("/v1/bookings/month?month=2026-13").status_code, 422)


class ReminderTests(PlanningSetupMixin, TestCase):
    def due(self, name: str = "alex", today: date = TODAY) -> list[tuple[str, str]]:
        with self.env.SessionLocal() as db:
            user = db.scalar(select(User).where(User.username == name))
            self.found = reminders.due(db, user, today)
            return [(reminder.switch, reminder.kind) for reminder in self.found]

    def test_the_last_day_to_cancel_twice_at_most(self):
        contract = self.contract(
            "Handy", -1999, date(2026, 12, 5), term_ends_on="2027-01-28", notice_count=1, renews_months=12
        )
        self.assertEqual(self.due(), [])
        self.assertEqual(self.due(today=date(2026, 11, 28)), [("cancel", "cancel30:2026-12-28")])
        self.assertEqual(self.found[0].url, f"/fixed?open=contract-{contract}")
        self.assertEqual(
            self.found[0].texts["de"],
            ("Handy: bis 28. Dezember kündbar", "Sonst läuft der Vertrag bis 28. Januar 2028 weiter."),
        )
        self.assertEqual(self.due(today=date(2026, 12, 28)), [("cancel", "cancel7:2026-12-28")])
        self.assertEqual(self.due(today=date(2026, 12, 29)), [])
        self.assertEqual(self.due("sam", date(2026, 12, 28)), [])

    def test_too_little_before_payday(self):
        self.balance(self.giro, 50000)
        self.contract("Gehalt", 310000, date(2026, 12, 1), category="salary")
        self.assertEqual(self.due(), [])
        self.contract("Miete", -60000, date(2026, 11, 27))
        self.assertEqual(self.due(), [("low", "low:2026-12-01")])
        for title, body in self.found[0].texts.values():
            self.assertNotRegex(title + body, r"\d{3}|€|Giro")

    def test_a_file_is_missing_only_where_files_were_read(self):
        self.book(self.giro, date(2026, 9, 1), -1000)
        self.assertEqual(self.due(), [])

    def test_a_balance_that_was_typed_in_grows_old(self):
        self.balance(self.giro, 50000, date(2026, 11, 10))
        self.balance(self.account(name="Geldbörse", kind="cash"), 5000, date(2026, 10, 1))
        self.assertEqual(self.due(), [])
        self.assertEqual(self.due(today=date(2026, 11, 25)), [("file", "balance:2026-11-10")])
        self.assertEqual(self.found[0].url, f"/wealth?open=account-{self.giro}")
        self.assertEqual(self.found[0].texts["de"][1], "Der letzte ist vom 10. November.")
        # Somebody else's account is not mine to look after
        self.assertEqual(self.due("sam", date(2026, 11, 25)), [])

    def test_every_kind_fits_its_column(self):
        self.assertLessEqual(len(f"cancel30:{TODAY}"), 20)
        self.assertLessEqual(len(f"balance:{TODAY}"), 20)


class LeavingTests(PlanningSetupMixin, TestCase):
    def test_export_and_deletion(self):
        self.contract("Miete", -95000, date(2026, 12, 1))
        self.settings(buffer_cents=20000)
        self.alex.patch("/v1/split/me", json={"income_cents": 300000})
        data = self.alex.get("/v1/account/export.json").json()
        self.assertEqual(data["accounts"][0]["contracts"][0]["name"], "Miete")
        self.assertEqual((data["planning"]["buffer_cents"], data["planning"]["income_cents"]), (20000, 300000))

        self.settings(self.sam, buffer_cents=100)
        sam = next(m["id"] for m in self.get("/v1/accounts")["members"] if m["id"] != data["account"]["id"])
        self.assertEqual(self.alex.delete(f"/v1/admin/users/{sam}").status_code, 204)
        with self.env.SessionLocal() as db:
            self.assertIsNone(db.get(PlanningSettings, sam))
