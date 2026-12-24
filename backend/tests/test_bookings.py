"""Looking bookings up, typing them in, changing and removing them; and taking everything along or out."""

import unittest
from datetime import date, timedelta

from tests.bank_files import TRADE_REPUBLIC, camt, camt_entry, dkb_giro
from tests.money_support import MoneySetupMixin
from tests.support import PASSWORD

DAY = date(2026, 11, 5)
RENT = (date(2026, 11, 2), -90000, "Hausverwaltung", "Miete 11/26")


class LookingUpTest(MoneySetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.giro = self.account()

    def names(self, **params) -> list[str]:
        return [b["counterparty"] for b in self.bookings(**params)]

    def test_filters(self):
        cash = self.account(name="Bar", kind="cash")
        self.book(self.giro, DAY, -4050, "Rewe", purpose="Überweisung 100%")
        self.book(self.giro, date(2026, 10, 31), -3990, "Schreinerei Klein", note="Regal")
        self.book(cash, DAY, -400000, "Autohaus")
        self.assertEqual(self.names(account_id=cash), ["Autohaus"])
        self.assertEqual(self.names(month="2026-10"), ["Schreinerei Klein"])
        self.assertEqual(self.names(category="groceries"), ["Rewe"])
        self.assertEqual(self.names(category="none"), ["Autohaus", "Schreinerei Klein"])
        for text, found in (
            ("überweisung REWE", ["Rewe"]),
            ("100%", ["Rewe"]),
            ("regal", ["Schreinerei Klein"]),
            ("40", ["Rewe"]),
            ("40,5", ["Rewe"]),
            ("39,90 €", ["Schreinerei Klein"]),
            ("4.000", ["Autohaus"]),
            ("_", []),
        ):
            with self.subTest(text=text):
                self.assertEqual(self.names(q=text), found)

    def test_pages(self):
        for n in range(70):
            self.book(self.giro, DAY - timedelta(days=n % 3), -100, f"Laden {n}")
        first = self.alex.get("/v1/bookings").json()
        self.assertEqual((first["count"], first["sum_cents"], len(first["bookings"])), (70, -7000, 60))
        second = self.alex.get("/v1/bookings", params={"before": first["next"]}).json()
        self.assertEqual((second["count"], len(second["bookings"]), second["next"]), (70, 10, None))
        ids = [b["id"] for b in first["bookings"] + second["bookings"]]
        self.assertEqual(len(set(ids)), 70)
        self.refused(self.alex.get("/v1/bookings?before=gestern"), 422, "cursor_invalid")
        self.assertEqual(self.alex.get("/v1/bookings?month=2026-13").status_code, 422)


class ChangingTest(MoneySetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.giro = self.account(bank="dkb")

    def test_typed_in_bookings_can_be_changed(self):
        booking = self.book(self.giro, DAY, -100, "Markt")
        self.assertTrue(booking["by_hand"])
        path = f"/v1/bookings/{booking['id']}"
        changed = self.alex.patch(path, json={"amount_cents": -250, "counterparty": "Rewe", "category": "gifts"})
        self.assertEqual((changed.json()["amount_cents"], changed.json()["category"]), (-250, "gifts"))
        future = (self.env.today + timedelta(days=1)).isoformat()
        self.refused(self.alex.patch(path, json={"booked_on": future}), 422, "day_in_future")
        body = {"account_id": self.giro, "booked_on": future, "amount_cents": -1}
        self.refused(self.alex.post("/v1/bookings", json=body), 422, "day_in_future")

    def test_what_the_bank_wrote_stays(self):
        self.read_in(self.giro, dkb_giro(RENT))
        (rent,) = self.bookings()
        path = f"/v1/bookings/{rent['id']}"
        self.refused(self.alex.patch(path, json={"amount_cents": 1}), 409, "booking_from_file")
        self.assertEqual(self.alex.patch(path, json={"note": " für Mai "}).json()["note"], "für Mai")

    def test_a_removed_booking_does_not_come_back_with_the_next_file(self):
        self.read_in(self.giro, dkb_giro(RENT, balance=(RENT[0], 10000)))
        (rent,) = self.bookings()
        path = f"/v1/bookings/{rent['id']}"
        self.assertEqual(self.alex.delete(path).json(), {"restorable": True})
        self.refused(self.alex.delete(path), 404, "booking_not_found")
        done = self.read_in(self.giro, dkb_giro(RENT, (DAY, -1, "a", "a")))
        self.assertEqual((done["new"], done["known"]), (1, 1))
        self.assertEqual(len(self.bookings()), 1)
        self.assertEqual(self.alex.post(f"{path}/restore").json()["id"], rent["id"])
        self.assertEqual(len(self.bookings()), 2)
        self.refused(self.alex.post(f"{path}/restore"), 404, "booking_not_found")

    def test_a_typed_in_booking_is_gone_for_good(self):
        booking = self.book(self.giro, DAY, -100)
        self.assertEqual(self.alex.delete(f"/v1/bookings/{booking['id']}").json(), {"restorable": False})
        self.refused(self.alex.post(f"/v1/bookings/{booking['id']}/restore"), 404, "booking_not_found")

    def test_removing_what_a_line_in_doubt_looks_like(self):
        self.book(self.giro, RENT[0], RENT[1], "Miete")
        self.read_in(self.giro, camt(camt_entry(RENT[0], RENT[1], "Hausverwaltung", "MIETE", "r1")))
        typed = next(b for b in self.bookings() if b["by_hand"])
        self.alex.delete(f"/v1/bookings/{typed['id']}")
        self.assertEqual([b["counterparty"] for b in self.bookings()], ["Hausverwaltung"])
        self.assertEqual(self.review()["doubts"], [])

    def test_limits(self):
        house = self.account(name="Haus", kind="asset")
        body = {"account_id": house, "booked_on": "2026-11-01", "amount_cents": 1}
        self.refused(self.alex.post("/v1/bookings", json=body), 409, "no_bookings_here")
        for wrong in ({"amount_cents": 10**13}, {"booked_on": "0001-01-01"}, {"note": "x" * 501}):
            answer = self.alex.post("/v1/bookings", json=body | {"account_id": self.giro} | wrong)
            self.assertEqual(answer.status_code, 422, wrong)


class LeavingTest(MoneySetupMixin, unittest.TestCase):
    def test_export_holds_the_own_accounts(self):
        cash = self.account(name="Verrechnung", bank="trade_republic", balance_cents=100)
        self.read_in(cash, TRADE_REPUBLIC)
        self.account(self.sam, name="Sam", visibility="shared")
        self.alex.post("/v1/rules", json={"words": "Verein", "category": "gifts", "shared": False})
        body = self.alex.get("/v1/account/export.json").json()
        (account,) = body["accounts"]
        self.assertEqual((account["name"], len(account["bookings"])), ("Verrechnung", 5))
        self.assertEqual([rule["words"] for rule in body["rules"]], ["Verein"])

    def test_deleting_an_account_or_a_person_takes_the_money_part_along(self):
        from sqlalchemy import func, select

        from app.models.money import Balance, Booking, FileImport, ImportRow, MoneyAccount, SortingRule, Trade

        def left() -> list[int]:
            tables = (MoneyAccount, FileImport, ImportRow, Booking, Balance, Trade, SortingRule)
            with self.env.SessionLocal() as db:
                return [db.scalar(select(func.count()).select_from(table)) for table in tables]

        for client in (self.alex, self.sam):
            cash = self.account(client, name="Verrechnung", bank="trade_republic", balance_cents=100)
            self.read_in(cash, TRADE_REPUBLIC, client)
        self.sam.post("/v1/rules", json={"words": "Verein", "category": "gifts", "shared": False})
        self.assertEqual(self.alex.delete(f"/v1/accounts/{cash - 1}").status_code, 204)
        self.assertEqual(left(), [1, 1, 6, 5, 1, 3, 1])
        gone = self.sam.request("DELETE", "/v1/account", json={"password": PASSWORD})
        self.assertEqual(gone.status_code, 204, gone.text)
        self.assertEqual(left(), [0] * 7)


if __name__ == "__main__":
    unittest.main()
