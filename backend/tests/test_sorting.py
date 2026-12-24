"""Sorting: by rules, from what was sorted before, from a short list; never over a choice made by hand."""

import unittest
from datetime import date, timedelta

from tests.bank_files import GIRO_IBAN, OTHER_IBAN, dkb_giro
from tests.money_support import MoneySetupMixin

DAY = date(2026, 11, 5)


class SortingTest(MoneySetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.giro = self.account()
        self.shared = self.account(name="Haushalt", visibility="shared")

    def sorted_as(self, booking: dict) -> tuple:
        return booking["category"], booking["category_source"]

    def rule(self, words: str, category: str, shared: bool = True, client=None) -> dict:
        response = (client or self.alex).post(
            "/v1/rules", json={"words": words, "category": category, "shared": shared}
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def again(self, booking: dict, client=None) -> dict:
        found = self.bookings(client, account_id=booking["account_id"])
        return next(b for b in found if b["id"] == booking["id"])

    def test_well_known_names(self):
        for name, purpose, cents, category in (
            ("REWE Markt GmbH", "", -100, "groceries"),
            ("DM FIL.0123 H:65432", "", -100, "household"),
            ("ALDI TALK", "", -100, "phone_internet"),
            ("PayPal Europe S.a.r.l.", "Ihr Einkauf bei Zalando, 12", -100, "clothing"),
            ("Arbeitgeber AG", "Gehaltszahlung 11", 100, "salary"),
            ("Freundeskreis", "Belohnung", 100, None),
            ("Bundesagentur Familienkasse", "KG 123", 100, "benefits"),
            ("Shellac Studio", "", -100, None),
            ("Lindner Verwaltung", "Miete 12/2026 Wohnung 4", -100, "housing"),
            ("Lindner Verwaltung", "Vermietetes Zimmer", -100, None),
            ("Lindner Verwaltung", "Miete zurück", 100, None),
            ("Ferienbank", "Kreditrate 7", -100, "loan"),
            # Who is paid says more than what for
            ("ADAC", "Versicherung", -100, "car"),
        ):
            with self.subTest(name=name):
                self.assertEqual(self.book(self.giro, DAY, cents, name, purpose=purpose)["category"], category)

    def test_a_payee_is_learned_after_two_answers(self):
        bookings = [self.book(self.giro, DAY - timedelta(days=n), -100, "Hofladen Ott") for n in range(4)]
        self.alex.patch(f"/v1/bookings/{bookings[0]['id']}", json={"category": "groceries"})
        self.assertIsNone(self.again(bookings[2])["category"])
        answer = self.alex.post("/v1/bookings/sort", json={"booking_ids": [bookings[1]["id"]], "category": "groceries"})
        self.assertEqual(answer.json(), {"also": 2})
        self.assertEqual(self.sorted_as(self.again(bookings[2])), ("groceries", "learned"))
        self.assertEqual(self.sorted_as(self.book(self.giro, DAY, -5, "Hofladen Ott")), ("groceries", "learned"))
        # Whoever changes their mind takes the others along, but not what was decided by hand
        ids = [b["id"] for b in bookings]
        self.alex.post("/v1/bookings/sort", json={"booking_ids": ids[:1], "category": "gifts"})
        self.assertIsNone(self.again(bookings[3])["category"])
        self.assertEqual(self.sorted_as(self.again(bookings[1])), ("groceries", "manual"))

    def test_own_choice_beats_the_list(self):
        first, second, third = (self.book(self.giro, DAY, -n, "Rewe") for n in (1, 2, 3))
        self.alex.post("/v1/bookings/sort", json={"booking_ids": [first["id"], second["id"]], "category": "eating_out"})
        self.assertEqual(self.sorted_as(self.again(third)), ("eating_out", "learned"))
        # Back to automatic
        body = self.alex.patch(f"/v1/bookings/{first['id']}", json={"category": None}).json()
        self.assertEqual(self.sorted_as(body), ("groceries", "list"))

    def test_rules(self):
        booking = self.book(self.giro, DAY, -100, "Verein Blau-Weiß", purpose="Beitrag 2026")
        by_hand = self.book(self.giro, DAY, -100, "Verein Blau-Weiß", category="gifts")
        rule = self.rule("blau-weiß", "leisure")
        self.assertEqual(rule["sorted"], 1)
        self.assertEqual(self.sorted_as(self.again(booking)), ("leisure", "rule"))
        self.assertEqual(self.sorted_as(self.again(by_hand)), ("gifts", "manual"))
        # The same words again: the rule changes, there is no second one
        self.assertEqual(self.rule("Blau-Weiß", "children")["rule"]["id"], rule["rule"]["id"])
        self.assertEqual(self.again(booking)["category"], "children")
        self.assertEqual(self.alex.delete(f"/v1/rules/{rule['rule']['id']}").status_code, 204)
        self.assertIsNone(self.again(booking)["category"])
        self.refused(self.alex.delete(f"/v1/rules/{rule['rule']['id']}"), 404, "rule_not_found")
        unknown = self.alex.post("/v1/rules", json={"words": "abc", "category": "own-99", "shared": True})
        self.refused(unknown, 404, "category_not_found")

    def test_personal_rules_stay_with_the_person(self):
        self.rule("Verein", "leisure", shared=True)
        personal = self.rule("Verein Blau", "gifts", shared=False)["rule"]
        self.assertEqual(self.book(self.giro, DAY, -1, "Verein Blau")["category"], "gifts")
        # On the shared account only what everybody may know
        self.assertEqual(self.book(self.shared, DAY, -1, "Verein Blau")["category"], "leisure")
        sams = self.account(self.sam, name="Sam")
        self.assertEqual(self.book(sams, DAY, -1, "Verein Blau", self.sam)["category"], "leisure")
        self.assertEqual([r["words"] for r in self.sam.get("/v1/rules").json()], ["Verein"])
        self.refused(self.sam.delete(f"/v1/rules/{personal['id']}"), 404, "rule_not_found")

    def test_a_shared_account_learns_only_from_shared_ones(self):
        for n in (1, 2, 3):
            self.book(self.giro, DAY, -n, "Praxis am Eck GbR", category="gifts")
        self.assertEqual(self.sorted_as(self.book(self.shared, DAY, -1, "Eckladen Geheim")), (None, None))
        self.assertNotEqual(self.book(self.shared, DAY, -1, "Praxis am Eck GbR")["category"], "gifts")
        # The other way round it helps: what both sorted counts on private accounts too
        for n in (1, 2):
            self.book(self.shared, DAY, -n, "Hofladen Ott", category="groceries")
        self.assertEqual(self.book(self.giro, DAY, -1, "Hofladen Ott")["category"], "groceries")
        # And sharing an account leaves behind what was learned in private
        learned = self.book(self.giro, DAY, -9, "Praxis am Eck GbR")
        self.assertEqual(self.sorted_as(learned), ("gifts", "learned"))
        third = self.account(name="Drittes")
        there = self.book(third, DAY, -9, "Praxis am Eck GbR")
        self.assertEqual(there["category"], "gifts")
        self.alex.patch(f"/v1/accounts/{third}", json={"visibility": "shared"})
        self.assertNotEqual(self.again(there)["category"], "gifts")

    def test_how_many_followed_elsewhere_is_not_told(self):
        sams = self.account(self.sam, name="Sam")
        for n in (1, 2, 3):
            self.book(sams, DAY, -n, "Hofladen Ott", self.sam)
        ids = [self.book(self.shared, DAY, -n, "Hofladen Ott")["id"] for n in (1, 2, 3)]
        answer = self.alex.post("/v1/bookings/sort", json={"booking_ids": ids[:2], "category": "groceries"})
        self.assertEqual(answer.json(), {"also": 1})
        self.assertEqual({b["category"] for b in self.bookings(self.sam, account_id=sams)}, {"groceries"})

    def test_transfers_between_accounts_of_the_household(self):
        sams = self.account(self.sam, name="Sam", bank="dkb", iban=OTHER_IBAN)
        # Sam's account is private, but what Sam pays in is no income
        self.read_in(
            self.shared, dkb_giro((DAY, 50000, "Sam Muster", "Anteil"), iban=GIRO_IBAN, partner_iban=OTHER_IBAN)
        )
        (booking,) = self.bookings()
        self.assertEqual(self.sorted_as(booking), ("transfer", "transfer"))
        self.sam.delete(f"/v1/accounts/{sams}")
        self.assertIsNone(self.again(booking)["category"])


class CategoriesTest(MoneySetupMixin, unittest.TestCase):
    def test_own_categories(self):
        made = self.alex.post("/v1/categories", json={"name": " Haustier ", "kind": "expense"})
        self.assertEqual((made.status_code, made.json()["name"]), (201, "Haustier"))
        key = made.json()["key"]
        self.refused(self.sam.post("/v1/categories", json={"name": "haustier", "kind": "saving"}), 409, "name_taken")
        giro = self.account()
        self.assertEqual(self.book(giro, DAY, -1, "Tierarzt", category=key)["category"], key)
        changed = self.sam.patch(f"/v1/categories/{key}", json={"name": "Katze", "archived": True}).json()
        # Sam does not see Alex's private booking, so it is not counted
        self.assertEqual((changed["name"], changed["archived"], changed["count"]), ("Katze", True, 0))
        listed = {c["key"]: c for c in self.alex.get("/v1/categories").json()}
        self.assertEqual((listed[key]["count"], listed["groceries"]["name"]), (1, None))

    def test_built_in_and_unknown_ones(self):
        self.refused(self.alex.patch("/v1/categories/groceries", json={"name": "x"}), 404, "category_not_found")
        giro = self.account()
        booking = self.book(giro, DAY, -1)
        for key in ("own-1", "own-0x1", "quatsch"):
            answer = self.alex.patch(f"/v1/bookings/{booking['id']}", json={"category": key})
            self.refused(answer, 404, "category_not_found")


class ReviewTest(MoneySetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.giro = self.account()

    def test_one_question_for_each_payee_the_biggest_first(self):
        for n in range(3):
            self.book(self.giro, DAY - timedelta(days=n), -1000, "Hofladen Ott")
        self.book(self.giro, DAY, -5000, "Schreinerei Klein")
        self.book(self.giro, DAY, -1, "Rewe")
        self.book(self.giro, DAY - timedelta(days=500), -99999, "Von früher")
        review = self.review()
        self.assertEqual(
            [(u["latest"]["counterparty"], u["count"], u["sum_cents"]) for u in review["unsorted"]],
            [("Schreinerei Klein", 1, -5000), ("Hofladen Ott", 3, -3000)],
        )
        self.assertEqual((review["total"], review["more"]), (2, 0))
        self.assertEqual(self.alex.get("/v1/overview/today").json(), {"date": "2026-11-24", "to_review": 2})
        self.alex.post(
            "/v1/bookings/sort", json={"booking_ids": review["unsorted"][1]["booking_ids"], "category": "groceries"}
        )
        self.assertEqual(self.review()["total"], 1)

    def test_suggestions(self):
        self.book(self.giro, DAY, -1, "Hofladen Ott", category="gifts")
        self.book(self.giro, DAY, -1, "Hofladen Beck")
        (unsorted,) = self.review()["unsorted"]
        self.assertEqual((unsorted["suggestions"][0], unsorted["guess"]), ("gifts", "gifts"))
        self.assertEqual(len(unsorted["suggestions"]), 3)
        income = self.account(name="Zweites")
        self.book(income, DAY, 500000, "Unbekannt")
        unknown = self.review()["unsorted"][0]
        self.assertIn("other_income", unknown["suggestions"])
        # Nothing speaks for one of them
        self.assertIsNone(unknown["guess"])

    def test_a_payment_within_the_household_looks_like_a_transfer(self):
        self.book(self.giro, DAY, 80000, "Sam Beispiel")
        self.book(self.giro, DAY, -4000, "Samstagsmarkt")
        found = {u["payee"]: u for u in self.review()["unsorted"]}
        self.assertEqual(
            {payee.split()[0]: u["guess"] for payee, u in found.items()}, {"sam": "transfer", "samstagsmarkt": None}
        )

    def test_payments_nobody_can_be_told_from_are_asked_one_by_one(self):
        for n in (1, 2):
            self.book(self.giro, DAY, -n, "PayPal Europe S.a.r.l.")
        self.assertEqual([u["count"] for u in self.review()["unsorted"]], [1, 1])

    def test_archived_accounts_ask_nothing(self):
        self.book(self.giro, DAY, -1, "Hofladen Ott")
        self.alex.patch(f"/v1/accounts/{self.giro}", json={"archived": True})
        self.assertEqual(self.review()["total"], 0)


if __name__ == "__main__":
    unittest.main()
