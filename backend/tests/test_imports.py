"""Reading files in: what is new is added once, what is there is recognised, all of it can be undone."""

import unittest
from datetime import date

from tests.bank_files import (
    DKB_CARD,
    GIRO_IBAN,
    N26,
    OTHER_BANK,
    OTHER_IBAN,
    TRADE_REPUBLIC,
    camt,
    camt_balance,
    camt_entry,
    dkb_giro,
)
from tests.money_support import MoneySetupMixin

RENT = (date(2026, 11, 2), -90000, "Hausverwaltung", "Miete 11/26")
PAY = (date(2026, 11, 3), 250000, "Arbeitgeber", "Gehalt")
SHOP = (date(2026, 11, 5), -2345, "REWE Markt", "Einkauf")
FUEL = (date(2026, 11, 9), -6100, "Tankstelle Nord", "Diesel")


class CountsMixin:
    def assert_counts(self, done: dict, **expected):
        kinds = ("new", "known", "doubt", "skipped", "error")
        self.assertEqual({kind: done[kind] for kind in kinds}, dict.fromkeys(kinds, 0) | expected)


class ReadingInTest(CountsMixin, MoneySetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.giro = self.account(bank="dkb", kind="giro")

    def test_first_file(self):
        done = self.read_in(self.giro, dkb_giro(RENT, PAY, balance=(date(2026, 11, 3), 200000), pending=SHOP))
        self.assert_counts(done, new=2, skipped=1)
        self.assertEqual((done["first_day"], done["last_day"], done["by"]), ("2026-11-02", "2026-11-03", "Alex"))
        self.assertEqual(done["balance"], "first")
        self.assertEqual(self.standing(self.giro), 200000)
        # The account learned its IBAN from the file
        account = self.alex.get(f"/v1/accounts/{self.giro}").json()["account"]
        self.assertEqual(account["iban_hint"], GIRO_IBAN[-4:])
        left_out = self.alex.get(f"/v1/imports/{done['id']}").json()["left_out"]
        self.assertEqual([(row["status"], row["reason"]) for row in left_out], [("skipped", "pending")])

    def test_files_that_overlap(self):
        self.read_in(self.giro, dkb_giro(RENT, PAY))
        done = self.read_in(self.giro, dkb_giro(PAY, SHOP, FUEL))
        self.assert_counts(done, new=2, known=1)
        self.assertEqual(len(self.bookings()), 4)

    def test_two_equal_bookings_on_one_day_are_two(self):
        coffee = (date(2026, 11, 5), -300, "Bäckerei", "Danke")
        self.assert_counts(self.read_in(self.giro, dkb_giro(coffee)), new=1)
        self.assert_counts(self.read_in(self.giro, dkb_giro(coffee, coffee, PAY)), new=2, known=1)
        self.assert_counts(self.read_in(self.giro, dkb_giro(coffee, coffee, SHOP)), new=1, known=2)
        self.assertEqual(len(self.bookings(q="bäckerei")), 2)

    def test_the_same_file_again(self):
        data = dkb_giro(RENT, PAY)
        first = self.read_in(self.giro, data)
        error = self.refused(self.send(self.giro, data), 409, "file_known")
        self.assertTrue(error["params"]["day"])
        self.alex.post(f"/v1/imports/{first['id']}/undo")
        self.assert_counts(self.read_in(self.giro, data), new=2)

    def test_another_format_of_the_same_bank_raises_doubt_not_duplicates(self):
        self.read_in(self.giro, dkb_giro(RENT, SHOP))
        done = self.read_in(
            self.giro,
            camt(
                camt_entry(date(2026, 11, 2), -90000, "Hausverwaltung GmbH", "MIETE NOVEMBER", "r1"),
                # Booked a day later, as another list of the bank may say
                camt_entry(date(2026, 11, 6), -2345, "REWE", "Karte", "r2"),
                camt_entry(date(2026, 11, 9), -6100, "Tankstelle Nord", "Diesel", "r3"),
            ),
        )
        self.assert_counts(done, new=1, doubt=2)
        review = self.review()
        self.assertEqual([doubt["resembles"]["counterparty"] for doubt in review["doubts"]], [RENT[2], SHOP[2]])
        rent, shop = (doubt["row_id"] for doubt in review["doubts"])
        self.assertEqual(self.alex.post(f"/v1/imports/rows/{rent}/decide", json={"keep": "one"}).status_code, 204)
        self.assertEqual(self.alex.post(f"/v1/imports/rows/{shop}/decide", json={"keep": "both"}).status_code, 204)
        self.refused(self.alex.post(f"/v1/imports/rows/{rent}/decide", json={"keep": "both"}), 409, "already_decided")
        self.assert_counts(self.alex.get(f"/v1/imports/{done['id']}").json()["done"], new=2, known=1)
        self.assertEqual(len(self.bookings()), 4)
        # Once decided, the next file of that kind asks nothing again
        again = self.read_in(
            self.giro,
            camt(
                camt_entry(date(2026, 11, 2), -90000, "Hausverwaltung GmbH", "MIETE NOVEMBER", "r1"),
                camt_entry(date(2026, 11, 10), -500, "Kiosk", "", "r4"),
            ),
        )
        self.assert_counts(again, new=1, known=1)

    def test_the_same_amount_in_the_same_kind_of_file_is_another_booking(self):
        self.read_in(self.giro, dkb_giro(SHOP, FUEL))
        # The file reaches over the 5th and does not list that booking: this one is no copy of it
        other = (date(2026, 11, 6), -2345, "Buchladen", "Roman")
        done = self.read_in(self.giro, dkb_giro(SHOP, other, FUEL))
        self.assert_counts(done, new=1, known=2)

    def test_a_booking_typed_in_before_the_file_came(self):
        typed = self.book(self.giro, date(2026, 11, 7), -6100, "Tanken", category="car", note="Urlaub")
        done = self.read_in(self.giro, dkb_giro(FUEL))
        self.assert_counts(done, doubt=1)
        row = self.review()["doubts"][0]["row_id"]
        self.alex.post(f"/v1/imports/rows/{row}/decide", json={"keep": "one"})
        (booking,) = self.bookings()
        self.assertEqual(booking["id"], typed["id"])
        # What the bank knows, and what the person said about it
        self.assertEqual((booking["booked_on"], booking["counterparty"]), ("2026-11-09", "Tankstelle Nord"))
        self.assertEqual((booking["category"], booking["note"]), ("car", "Urlaub"))
        self.assert_counts(self.read_in(self.giro, dkb_giro(FUEL, SHOP)), new=1, known=1)

    def test_securities(self):
        cash = self.account(name="Verrechnung", bank="trade_republic")
        depot = self.account(name="Depot", kind="depot", bank="trade_republic")
        self.assert_counts(self.read_in(cash, TRADE_REPUBLIC), new=5, skipped=1)
        holdings = self.alex.get(f"/v1/accounts/{depot}").json()["holdings"]
        self.assertEqual(
            {(h["name"], h["shares"], h["paid_cents"]) for h in holdings},
            {("Welt ETF", "1.5", 25100 - 10850), ("Muster AG", "1", 0)},
        )
        categories = {b["booking_type"]: b["category"] for b in self.bookings(account_id=cash)}
        self.assertEqual(categories["BUY"], "investing")
        self.assertEqual(categories["DIVIDEND"], "returns")

    def test_the_csv_of_an_unknown_bank(self):
        account = self.account(name="Tagesgeld", kind="savings")
        answer = self.send(account, OTHER_BANK).json()
        self.assertIsNone(answer["done"])
        guess = {key: name for key, name in answer["columns"]["guess"].items() if name}
        mapping = self.alex.put(f"/v1/accounts/{account}/csv-mapping", json=guess)
        self.assertEqual(mapping.status_code, 204, mapping.text)
        self.assert_counts(self.read_in(account, OTHER_BANK), new=2)
        self.assertEqual(self.alex.get(f"/v1/accounts/{account}").json()["csv_mapping"]["amount"], "Betrag")
        self.alex.delete(f"/v1/accounts/{account}/csv-mapping")
        self.assertIsNotNone(self.send(account, OTHER_BANK).json()["columns"])


class WrongFileTest(CountsMixin, MoneySetupMixin, unittest.TestCase):
    def test_a_file_of_another_account(self):
        giro = self.account(bank="dkb", iban=GIRO_IBAN)
        savings = self.account(name="Tagesgeld", kind="savings", bank="dkb")
        error = self.refused(self.send(savings, dkb_giro(RENT)), 409, "other_account")
        self.assertEqual(error["params"]["account"], "Giro")
        self.refused(self.send(giro, dkb_giro(RENT, iban=OTHER_IBAN)), 409, "other_account")
        self.refused(self.send(giro, N26), 409, "other_account")
        self.refused(self.send(giro, DKB_CARD), 409, "other_account")
        self.assertEqual(self.bookings(), [])

    def test_the_name_of_a_private_account_of_somebody_else_is_not_told(self):
        self.account(self.sam, name="Geheim", bank="dkb", iban=GIRO_IBAN)
        mine = self.account(bank="dkb", iban=OTHER_IBAN)
        error = self.refused(self.send(mine, dkb_giro(RENT)), 409, "other_account")
        self.assertIsNone(error["params"]["account"])
        # Without an IBAN of its own there is nothing to compare, and nothing is said
        fresh = self.account(bank="dkb")
        self.assert_counts(self.read_in(fresh, dkb_giro(RENT)), new=1)

    def test_files_without_a_booking(self):
        giro = self.account()
        self.refused(self.send(giro, dkb_giro()), 422, "file_empty")
        error = self.refused(self.send(giro, dkb_giro(SHOP).replace(b"-23,45", b"?")), 422, "nothing_readable")
        self.assertEqual((error["params"]["reason"], error["params"]["line"]), ("amount", 4))
        self.refused(self.send(giro, b"%PDF-1.7\n\x00"), 422, "file_unreadable")
        self.refused(self.send(giro, b"Hallo"), 422, "format_unknown")
        self.assertEqual(self.alex.get("/v1/imports").json(), [])

    def test_a_thing_has_no_bookings(self):
        house = self.account(name="Haus", kind="asset")
        self.refused(self.send(house, dkb_giro(RENT)), 409, "no_bookings_here")

    def test_only_this_route_takes_a_large_body(self):
        giro = self.account()
        many = dkb_giro(*[(date(2026, 1, 1 + n % 28), -100 - n, f"Laden {n}", "x" * 60) for n in range(800)])
        self.assertGreater(len(many), 100_000)
        self.assert_counts(self.read_in(giro, many), new=800)
        self.refused(self.send(giro, b"x" * (5 * 1024 * 1024 + 1)), 413, "request_too_large")
        self.refused(self.alex.post("/v1/bookings", content=many), 413, "request_too_large")
        self.assertEqual(self.env.client(None).post(f"/v1/accounts/{giro}/imports?file_name=a").status_code, 401)


class UndoTest(CountsMixin, MoneySetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.giro = self.account(bank="dkb")

    def undo(self, done: dict) -> dict:
        response = self.alex.post(f"/v1/imports/{done['id']}/undo")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_everything_the_file_brought_goes(self):
        done = self.read_in(self.giro, dkb_giro(RENT, PAY, balance=(date(2026, 11, 3), 200000)))
        self.assertIsNotNone(self.undo(done)["undone_at"])
        self.assertEqual((self.bookings(), self.standing(self.giro)), ([], None))
        self.assertIsNotNone(self.undo(done)["undone_at"])
        self.assertEqual(len(self.alex.get("/v1/imports").json()), 1)

    def test_what_another_file_has_too_stays(self):
        first = self.read_in(self.giro, dkb_giro(RENT, PAY))
        second = self.read_in(self.giro, dkb_giro(PAY, SHOP))
        self.undo(first)
        self.assertEqual([b["counterparty"] for b in self.bookings()], [SHOP[2], PAY[2]])
        self.undo(second)
        self.assertEqual(self.bookings(), [])

    def test_a_line_in_doubt_becomes_the_booking_when_the_other_goes(self):
        first = self.read_in(self.giro, dkb_giro(RENT))
        self.read_in(self.giro, camt(camt_entry(RENT[0], RENT[1], "Hausverwaltung GmbH", "MIETE", "r1")))
        self.assertEqual(len(self.review()["doubts"]), 1)
        self.undo(first)
        self.assertEqual([b["counterparty"] for b in self.bookings()], ["Hausverwaltung GmbH"])
        self.assertEqual(self.review()["doubts"], [])

    def test_what_was_done_by_hand_is_counted_before(self):
        done = self.read_in(self.giro, dkb_giro(RENT, FUEL))
        rent = next(b for b in self.bookings() if b["counterparty"] == RENT[2])
        self.alex.patch(f"/v1/bookings/{rent['id']}", json={"category": "housing"})
        self.assertEqual(self.alex.get(f"/v1/imports/{done['id']}").json()["done"]["by_hand"], 1)


class AddingUpTest(CountsMixin, MoneySetupMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.giro = self.account(bank="dkb")
        self.read_in(self.giro, dkb_giro(RENT, PAY, balance=(date(2026, 11, 3), 200000)))

    def test_the_next_file_fits(self):
        done = self.read_in(self.giro, dkb_giro(PAY, SHOP, balance=(date(2026, 11, 5), 197655)))
        self.assertEqual((done["balance"], done["missing_cents"]), ("ok", None))
        self.assertEqual(self.standing(self.giro), 197655)

    def test_a_missing_file_shows_as_a_gap_until_it_comes(self):
        done = self.read_in(self.giro, dkb_giro(FUEL, balance=(date(2026, 11, 9), 200000 - 2345 - 6100)))
        self.assertEqual((done["balance"], done["missing_cents"]), ("gap", -2345))
        # The latest balance of the bank counts, not the sum of what is here
        self.assertEqual(self.standing(self.giro), 191555)
        gap = {"account_id": self.giro, "after": "2026-11-03", "until": "2026-11-09", "missing_cents": -2345}
        self.assertEqual(self.review()["gaps"], [gap])
        self.assertEqual(self.alex.get("/v1/accounts").json()["accounts"][0]["gaps"], 1)
        self.read_in(self.giro, dkb_giro(SHOP))
        self.assertEqual(self.review()["gaps"], [])
        self.assertEqual(self.alex.get(f"/v1/imports/{done['id']}").json()["done"]["balance"], "ok")

    def test_savings_without_bookings_miss_nothing(self):
        savings = self.account(name="Tagesgeld", kind="savings")
        for month, cents in ((8, 100000), (9, 118000), (10, 121000)):
            self.alex.post(
                f"/v1/accounts/{savings}/balances", json={"day": f"2026-{month:02}-28", "amount_cents": cents}
            )
        self.assertEqual(self.review()["gaps"], [])
        # From the first booking on it has to add up: 30 euros came in, 100 are more on it
        self.book(savings, date(2026, 11, 3), 3000, "Zinsen")
        self.alex.post(f"/v1/accounts/{savings}/balances", json={"day": "2026-11-20", "amount_cents": 131000})
        (gap,) = self.review()["gaps"]
        self.assertEqual((gap["after"], gap["missing_cents"]), ("2026-10-28", 7000))

    def test_a_file_from_the_middle_of_a_day(self):
        noon = date(2026, 11, 9)
        self.read_in(self.giro, dkb_giro(SHOP, FUEL, balance=(noon, 191555)))
        late = (noon, -1500, "Kino", "Abend")
        done = self.read_in(self.giro, dkb_giro(FUEL, late, balance=(date(2026, 11, 10), 190055)))
        self.assertEqual((done["balance"], self.review()["gaps"]), ("ok", []))
        self.assertEqual(self.standing(self.giro), 190055)

    def test_camt_brings_the_balance_before_too(self):
        done = self.read_in(
            self.giro,
            camt(
                camt_entry(date(2026, 11, 5), -2345, "REWE", "x", "r1"),
                balances=camt_balance("OPBD", date(2026, 11, 4), 200000)
                + camt_balance("CLBD", date(2026, 11, 5), 197655),
            ),
        )
        self.assertEqual(done["balance"], "ok")

    def test_a_file_without_a_balance(self):
        self.assertEqual(self.read_in(self.giro, dkb_giro(SHOP))["balance"], "missing")
        self.assertEqual(self.standing(self.giro), 197655)


if __name__ == "__main__":
    unittest.main()
