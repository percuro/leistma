"""Who sees what: private accounts do not exist for others, "balance" shows the balance and no more."""

import json
import unittest
from datetime import date, timedelta

from tests.bank_files import GIRO_IBAN, OTHER_IBAN, dkb_giro
from tests.money_support import MoneySetupMixin

DAY = date(2026, 11, 5)
SECRET = "Geheimer Laden"


class VisibilityTest(MoneySetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.ids = {
            visibility: self.account(
                name=f"Konto {visibility}", visibility=visibility, balance_cents=100000, bank="dkb"
            )
            for visibility in ("private", "balance", "shared")
        }
        self.imports = {
            visibility: self.read_in(account_id, dkb_giro((DAY, -1000, SECRET, visibility), iban=iban))["id"]
            for (visibility, account_id), iban in zip(
                self.ids.items(), (GIRO_IBAN, OTHER_IBAN, "DE02500105170137075030"), strict=True
            )
        }
        self.booking_ids = {b["purpose"]: b["id"] for b in self.bookings()}

    def test_a_new_account_is_private(self):
        account_id = self.account(name="Neu")
        self.assertEqual(self.alex.get(f"/v1/accounts/{account_id}").json()["account"]["visibility"], "private")
        self.refused(self.sam.get(f"/v1/accounts/{account_id}"), 404, "money_account_not_found")

    def test_the_list_of_the_other_person(self):
        accounts = {a["name"]: a for a in self.sam.get("/v1/accounts").json()["accounts"]}
        self.assertEqual(set(accounts), {"Konto balance", "Konto shared"})
        balance, shared = accounts["Konto balance"], accounts["Konto shared"]
        self.assertEqual((balance["reads_bookings"], shared["reads_bookings"]), (False, True))
        self.assertEqual(balance["standing"]["amount_cents"], 100000)
        self.assertEqual((balance["iban_hint"], balance["last_booking_on"], balance["gaps"]), (None, None, 0))
        self.assertEqual(shared["iban_hint"], "5030")
        self.assertFalse(shared["mine"])

    def test_no_answer_to_the_other_person_mentions_what_is_private(self):
        self.alex.post("/v1/rules", json={"words": SECRET, "category": "leisure", "shared": False})
        for path in (
            "/v1/accounts",
            "/v1/accounts/wealth",
            "/v1/bookings",
            "/v1/bookings/review",
            "/v1/imports",
            "/v1/rules",
            "/v1/categories",
            "/v1/overview/today",
            "/v1/account/export.json",
        ):
            text = json.dumps(self.sam.get(path).json(), ensure_ascii=False)
            self.assertNotIn("Konto private", text, path)
            for visibility in ("private", "balance"):
                self.assertNotIn(f'"purpose": "{visibility}"', text, path)
        self.assertEqual(self.sam.get("/v1/rules").json(), [])
        self.assertEqual([b["purpose"] for b in self.bookings(self.sam)], ["shared"])
        self.assertEqual(self.sam.get("/v1/overview/today").json()["to_review"], 1)
        counted = {c["key"]: c["count"] for c in self.sam.get("/v1/categories").json()}
        self.assertEqual(counted["leisure"], 0)

    def test_every_way_to_the_bookings_is_closed(self):
        for visibility, status, code in (
            ("private", 404, "money_account_not_found"),
            ("balance", 403, "balance_only"),
        ):
            account_id = self.ids[visibility]
            with self.subTest(visibility=visibility):
                for method, path, body in (
                    ("GET", f"/v1/accounts/{account_id}", None),
                    ("GET", f"/v1/bookings?account_id={account_id}", None),
                    ("GET", f"/v1/imports?account_id={account_id}", None),
                    ("POST", f"/v1/accounts/{account_id}/imports?file_name=a.csv", {}),
                    ("POST", f"/v1/accounts/{account_id}/balances", {"day": "2026-11-01", "amount_cents": 1}),
                    ("DELETE", f"/v1/accounts/{account_id}/balances/1", None),
                    ("PUT", f"/v1/accounts/{account_id}/csv-mapping", {"booked_on": "a", "amount": "b"}),
                    ("DELETE", f"/v1/accounts/{account_id}/csv-mapping", None),
                    (
                        "POST",
                        "/v1/bookings",
                        {"account_id": account_id, "booked_on": "2026-11-01", "amount_cents": 1},
                    ),
                ):
                    self.refused(self.sam.request(method, path, json=body), status, code)
                owner_code = "money_account_not_found" if visibility == "private" else "owner_only"
                for method, body in (("PATCH", {"visibility": "shared"}), ("DELETE", None)):
                    response = self.sam.request(method, f"/v1/accounts/{account_id}", json=body)
                    self.refused(response, status, owner_code)
                booking_id, import_id = self.booking_ids[visibility], self.imports[visibility]
                for method, path, body, missing in (
                    ("PATCH", f"/v1/bookings/{booking_id}", {"note": "x"}, "booking_not_found"),
                    ("DELETE", f"/v1/bookings/{booking_id}", None, "booking_not_found"),
                    ("POST", f"/v1/bookings/{booking_id}/restore", None, "booking_not_found"),
                    (
                        "POST",
                        "/v1/bookings/sort",
                        {"booking_ids": [booking_id], "category": "car"},
                        "booking_not_found",
                    ),
                    ("GET", f"/v1/imports/{import_id}", None, "import_not_found"),
                    ("POST", f"/v1/imports/{import_id}/undo", None, "import_not_found"),
                ):
                    self.refused(self.sam.request(method, path, json=body), 404, missing)

    def test_admins_see_no_more_than_others(self):
        account_id = self.account(self.sam, name="Sams Konto")
        self.refused(self.alex.get(f"/v1/accounts/{account_id}"), 404, "money_account_not_found")

    def test_a_shared_account_is_kept_by_both_but_owned_by_one(self):
        shared = self.ids["shared"]
        done = self.read_in(shared, dkb_giro((DAY, -200, "Kiosk", "x"), iban="DE02500105170137075030"), self.sam)
        self.assertEqual(done["by"], "Sam")
        kiosk = next(b for b in self.bookings() if b["counterparty"] == "Kiosk")
        self.assertEqual(self.sam.patch(f"/v1/bookings/{kiosk['id']}", json={"note": "Eis"}).status_code, 200)
        self.refused(self.sam.patch(f"/v1/accounts/{shared}", json={"name": "Meins"}), 403, "owner_only")
        self.refused(self.sam.delete(f"/v1/accounts/{shared}"), 403, "owner_only")

    def test_taking_back_what_was_shared(self):
        self.alex.patch(f"/v1/accounts/{self.ids['shared']}", json={"visibility": "private"})
        self.assertEqual(self.bookings(self.sam), [])
        self.refused(self.sam.get(f"/v1/accounts/{self.ids['shared']}"), 404, "money_account_not_found")

    def test_handing_a_shared_account_over(self):
        path = f"/v1/accounts/{self.ids['shared']}"
        self.refused(self.alex.patch(path, json={"owner_id": 99}), 404, "user_not_found")
        private = f"/v1/accounts/{self.ids['private']}"
        self.refused(self.alex.patch(private, json={"owner_id": self.sam_id}), 409, "not_shared")
        self.assertEqual(self.alex.patch(path, json={"owner_id": self.sam_id}).status_code, 200)
        self.refused(self.alex.delete(path), 403, "owner_only")
        self.assertEqual(self.sam.patch(path, json={"name": "Haushalt"}).json()["name"], "Haushalt")


class WealthTest(MoneySetupMixin, unittest.TestCase):
    def wealth(self, client=None) -> dict:
        return (client or self.alex).get("/v1/accounts/wealth").json()

    def test_each_person_has_a_total_of_what_they_see(self):
        self.account(name="Privat", balance_cents=100000)
        self.account(name="Haus", kind="asset", balance_cents=30000000, visibility="balance")
        self.account(name="Kredit", kind="loan", balance_cents=-20000000, visibility="shared")
        self.account(self.sam, name="Sam", balance_cents=5000)
        self.assertEqual(self.wealth()["total_cents"], 10100000)
        self.assertEqual(self.wealth(self.sam)["total_cents"], 10005000)

    def test_months_go_back_as_far_as_something_is_known(self):
        self.assertEqual(self.wealth(), {"total_cents": 0, "months": [], "joined": [], "unknown": []})
        giro = self.account(bank="dkb")
        self.read_in(
            giro,
            dkb_giro(
                (date(2026, 9, 10), 10000, "A", "a"),
                (date(2026, 10, 10), -4000, "B", "b"),
                balance=(date(2026, 11, 1), 50000),
            ),
        )
        house = self.account(name="Haus", kind="asset")
        self.assertEqual(self.wealth()["unknown"], [house])
        for day, cents in ((date(2026, 11, 1), 900000), (date(2026, 11, 24), 1000000)):
            self.alex.post(f"/v1/accounts/{house}/balances", json={"day": day.isoformat(), "amount_cents": cents})
        wealth = self.wealth()
        self.assertEqual(
            wealth["months"],
            [
                {"day": "2026-09-30", "total_cents": 54000},
                {"day": "2026-10-31", "total_cents": 50000},
                {"day": "2026-11-24", "total_cents": 1050000},
            ],
        )
        # The house was there before; that the total jumps is no gain
        self.assertEqual(wealth["joined"], [{"account_id": house, "day": "2026-11-24"}])
        self.assertEqual(wealth["unknown"], [])

    def test_an_archived_account_leaves_the_total(self):
        old = self.account(name="Alt", balance_cents=5000)
        self.alex.patch(f"/v1/accounts/{old}", json={"archived": True})
        self.assertEqual(self.wealth()["total_cents"], 0)
        self.assertTrue(self.alex.get("/v1/accounts").json()["accounts"][0]["archived"])


class BalancesTest(MoneySetupMixin, unittest.TestCase):
    def balance(self, account_id: int, day: date, cents: int):
        return self.alex.post(
            f"/v1/accounts/{account_id}/balances", json={"day": day.isoformat(), "amount_cents": cents}
        )

    def test_cash(self):
        today = self.env.today
        purse = self.account(name="Bargeld", kind="cash", balance_cents=5000)
        self.book(purse, today, -300)
        self.assertEqual(self.standing(purse), 4700)
        # Counted again: that is what is in it, whatever was forgotten
        self.balance(purse, today, 4000)
        self.assertEqual(self.standing(purse), 4000)
        self.book(purse, today, -100)
        self.assertEqual(self.standing(purse), 3900)

    def test_what_was_typed_in_can_be_corrected_and_removed(self):
        depot = self.account(name="Depot", kind="depot")
        day = date(2026, 10, 31)
        self.balance(depot, day, 100)
        detail = self.balance(depot, day, 200).json()
        self.assertEqual([(b["day"], b["amount_cents"]) for b in detail["balances"]], [("2026-10-31", 200)])
        path = f"/v1/accounts/{depot}/balances"
        self.refused(self.balance(depot, self.env.today + timedelta(days=1), 1), 422, "day_in_future")
        self.refused(self.alex.delete(f"{path}/999"), 404, "balance_not_found")
        self.assertEqual(self.alex.delete(f"{path}/{detail['balances'][0]['id']}").json()["balances"], [])
        self.assertIsNone(self.standing(depot))

    def test_a_balance_from_a_file_goes_only_with_the_file(self):
        giro = self.account()
        self.read_in(giro, dkb_giro((DAY, -1, "a", "a"), balance=(DAY, 100)))
        (balance,) = self.alex.get(f"/v1/accounts/{giro}").json()["balances"]
        self.assertEqual(balance["source"], "file")
        self.refused(self.alex.delete(f"/v1/accounts/{giro}/balances/{balance['id']}"), 409, "balance_from_file")

    def test_iban(self):
        self.refused(
            self.alex.post("/v1/accounts", json={"name": "a", "kind": "giro", "iban": "DE00"}), 422, "iban_invalid"
        )
        giro = self.account(iban="de02 1203 0000 0000 2020 51")
        self.assertEqual(self.alex.get(f"/v1/accounts/{giro}").json()["account"]["iban_hint"], "2051")
        self.assertIsNone(self.alex.patch(f"/v1/accounts/{giro}", json={"iban": ""}).json()["iban_hint"])


if __name__ == "__main__":
    unittest.main()
