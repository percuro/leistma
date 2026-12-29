from datetime import date
from unittest import TestCase

from app.models.planning import Contract
from app.services.bank_days import add_months
from app.services.contract_book import Notice, notice_of
from tests.money_support import MoneySetupMixin

TODAY = date(2026, 11, 24)


class NoticeTests(TestCase):
    def notice(self, today: date = TODAY, **fields) -> Notice | None:
        fields = {"notice_unit": "months", "renews_months": 0} | fields
        return notice_of(Contract(name="x", amount_cents=-1, every_months=1, due_on=TODAY, **fields), today)

    def test_three_months_to_the_end_of_the_year(self):
        fields = {"term_ends_on": date(2026, 12, 31), "notice_count": 3, "renews_months": 12}
        self.assertEqual(
            self.notice(date(2026, 9, 30), **fields),
            Notice(date(2026, 9, 30), date(2026, 12, 31), date(2027, 12, 31)),
        )
        # The day has passed: it is about the year after
        self.assertEqual(
            self.notice(date(2026, 10, 1), **fields),
            Notice(date(2027, 9, 30), date(2027, 12, 31), date(2028, 12, 31)),
        )

    def test_weeks_and_no_notice_at_all(self):
        self.assertEqual(
            self.notice(term_ends_on=date(2026, 12, 31), notice_count=2, notice_unit="weeks"),
            Notice(date(2026, 12, 17), date(2026, 12, 31), None),
        )
        self.assertEqual(self.notice(term_ends_on=date(2026, 12, 31)).by, date(2026, 12, 31))

    def test_nothing_to_say(self):
        self.assertIsNone(self.notice())
        self.assertIsNone(self.notice(term_ends_on=date(2026, 12, 31), ends_on=date(2026, 12, 31)))
        self.assertIsNone(self.notice(term_ends_on=date(2026, 12, 1), notice_count=1))

    def test_the_end_of_february(self):
        notice = self.notice(term_ends_on=date(2027, 2, 28), notice_count=1, renews_months=1)
        self.assertEqual((notice.by, notice.otherwise), (date(2027, 1, 31), date(2027, 3, 31)))


class ContractTests(MoneySetupMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.giro = self.account(visibility="shared")

    def pay(self, name: str, cents, day: int, months: int = 4, every: int = 1, last=date(2026, 11, 1), account=None):
        """Regular payments up to the month of `last`; the ids, the latest first."""
        amounts = [cents] * months if isinstance(cents, int) else cents
        return [
            self.book(account or self.giro, add_months(last, -step * every, day), amount, name)["id"]
            for step, amount in enumerate(amounts)
        ]

    def read(self, client=None) -> dict:
        response = (client or self.alex).get("/v1/contracts")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def add(self, client=None, **fields) -> dict:
        body = {"account_id": self.giro, "name": "Miete", "amount_cents": -95000, "every_months": 1}
        response = (client or self.alex).post("/v1/contracts", json=body | {"due_on": "2026-12-01"} | fields)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def accept(self, *booking_ids: int, client=None):
        return (client or self.alex).post("/v1/contracts/suggestions/accept", json={"booking_ids": booking_ids})

    def test_what_is_found_is_taken_over_with_a_tap(self):
        rent = self.pay("Hausverwaltung Nord", -95000, 2)
        for day in (3, 9, 12, 20):
            self.pay("Bäcker", [-420, -380, -510, -390], day)
        found = self.read()["suggestions"]
        self.assertEqual(
            [(s["name"], s["amount_cents"], s["every_months"]) for s in found], [("Hausverwaltung Nord", -95000, 1)]
        )
        self.assertEqual(
            (found[0]["booking_id"], found[0]["next_on"], len(found[0]["payments"])), (rent[0], "2026-12-02", 4)
        )

        self.assertEqual(self.accept(rent[0]).status_code, 200)
        answer = self.read(self.sam)
        self.assertEqual(answer["suggestions"], [])
        contract = answer["contracts"][0]
        self.assertEqual(
            (contract["state"], contract["next_on"], contract["amount_cents"]), ("runs", "2026-12-02", -95000)
        )
        self.assertEqual([payment["booking_id"] for payment in contract["payments"]], rent)
        self.assertEqual(answer["monthly_costs_cents"], 95000)
        self.refused(self.accept(rent[0]), 409, "suggestion_gone")

    def test_a_refused_suggestion_stays_away_until_it_is_wanted(self):
        rent = self.pay("Hausverwaltung Nord", -95000, 2)
        refused = self.alex.post("/v1/contracts/suggestions/dismiss", json={"booking_id": rent[0]})
        self.assertEqual(refused.status_code, 200, refused.text)
        self.assertEqual((self.read()["suggestions"], self.read()["contracts"]), ([], []))

        self.assertEqual(self.alex.delete(f"/v1/contracts/{refused.json()['contract_id']}").status_code, 204)
        self.assertEqual(len(self.read()["suggestions"]), 1)

        self.alex.post("/v1/contracts/suggestions/dismiss", json={"booking_id": rent[0]})
        made = self.add(booking_id=rent[1], due_on="2026-12-02")
        self.assertEqual(len(made["payments"]), 4)
        self.assertEqual(len(self.read()["contracts"]), 1)

    def test_a_contract_typed_in_first_gets_its_payments(self):
        typed = self.add(name="Unsere Wohnung", amount_cents=-94000)
        self.assertEqual((typed["payments"], typed["next_on"]), ([], "2026-12-01"))
        rent = self.pay("Hausverwaltung Nord", -95000, 1)
        found = self.read()["suggestions"]
        self.assertEqual(found[0]["resembles"], typed["id"])
        self.assertEqual(self.accept(rent[0]).json()["contract_ids"], [typed["id"]])
        contract = self.read()["contracts"][0]
        self.assertEqual((contract["name"], len(contract["payments"])), ("Unsere Wohnung", 4))

    def test_a_new_price_counts_from_the_next_payment(self):
        self.pay("Streamhaus", [-1299, -999, -999, -999], 10)
        contract = self.add(name="Streamhaus", amount_cents=-999, due_on="2026-12-10")
        self.assertEqual((contract["amount_cents"], contract["next_on"]), (-999, "2026-12-10"))
        self.assertEqual(contract["new_price"], {"on": "2026-11-10", "before_cents": -999, "after_cents": -1299})

        changed = self.alex.patch(f"/v1/contracts/{contract['id']}", json={"amount_cents": -1299}).json()
        self.assertEqual(
            (changed["amount_cents"], changed["due_on"], len(changed["payments"])), (-1299, "2026-12-10", 4)
        )
        # What is left out stays
        renamed = self.alex.patch(f"/v1/contracts/{contract['id']}", json={"name": "Filme", "note": "Familie"}).json()
        self.assertEqual((renamed["amount_cents"], renamed["name"], renamed["note"]), (-1299, "Filme", "Familie"))

    def test_yearly_costs_are_put_aside(self):
        self.pay("Versicherung AG", -36000, 15, months=2, every=12, last=date(2026, 3, 1))
        found = self.read()["suggestions"][0]
        self.assertEqual((found["every_months"], found["next_on"]), (12, "2027-03-15"))
        self.accept(found["booking_id"])
        contract = self.read()["contracts"][0]
        # March to November: the ninth of twelve months
        self.assertEqual((contract["monthly_cents"], contract["set_aside_cents"]), (-3000, 27000))
        changed = self.alex.patch(f"/v1/contracts/{contract['id']}", json={"reserve": "none"}).json()
        self.assertEqual(changed["set_aside_cents"], 0)

    def plan(self, name: str = "Waschmaschine", cents: int = -64900, day: str = "2026-12-10", **fields) -> dict:
        return self.add(name=name, amount_cents=cents, every_months=0, due_on=day, **fields)

    def test_a_payment_planned_for_one_day(self):
        planned = self.plan(day="2026-11-27", reserve="account", term_ends_on="2027-12-31", is_joint=True)
        self.assertEqual((planned["state"], planned["next_on"]), ("runs", "2026-11-27"))
        # It belongs to no month: not to the costs, not to the reserves, not to what is split
        self.assertEqual((planned["monthly_cents"], planned["set_aside_cents"], planned["term_ends_on"]), (0, 0, None))
        self.assertEqual(self.read()["monthly_costs_cents"], 0)
        self.assertEqual(self.alex.get("/v1/split").json()["costs"], [])
        self.assertEqual(
            self.alex.post(
                f"/v1/accounts/{self.giro}/balances", json={"day": "2026-11-24", "amount_cents": 200000}
            ).status_code,
            200,
        )
        outlook = self.alex.get("/v1/outlook").json()
        self.assertEqual((outlook["contracts"], outlook["free"]["due_cents"]), (0, -64900))
        self.assertEqual([(c["contract_id"], c["day"]) for c in outlook["coming"]], [(planned["id"], "2026-11-27")])
        # Later than the days looked at: it is there, but does not count yet
        self.alex.patch(f"/v1/contracts/{planned['id']}", json={"due_on": "2026-12-10"})
        self.assertEqual(self.alex.get("/v1/outlook").json()["free"]["due_cents"], 0)

    def test_what_was_planned_is_paid_to_whomever_the_bank_names(self):
        self.plan(day="2026-11-27")
        self.plan("Heizöl Huber", -120000, day="2026-11-26")
        rent = self.add(name="Miete", amount_cents=-64900, due_on="2026-11-24")
        self.book(self.giro, date(2026, 11, 24), -64900, "Miete")
        # Another amount is recognised by its payee only
        self.book(self.giro, date(2026, 11, 24), -71000, "Möbel Berger")
        self.book(self.giro, date(2026, 11, 24), -131000, "Heizöl Huber")
        states = {c["name"]: c["state"] for c in self.read()["contracts"]}
        self.assertEqual(states, {"Waschmaschine": "runs", "Heizöl Huber": "ended", "Miete": "runs"})
        paid = self.book(self.giro, date(2026, 11, 24), -64900, "Elektro Meier OG")
        contracts = {c["name"]: c for c in self.read()["contracts"]}
        done = contracts["Waschmaschine"]
        self.assertEqual((done["state"], done["next_on"], done["due_on"]), ("ended", None, "2026-11-27"))
        self.assertEqual([p["booking_id"] for p in done["payments"]], [paid["id"]])
        self.assertEqual(len(contracts["Miete"]["payments"]), 1)
        self.assertEqual(rent["id"], contracts["Miete"]["id"])

    def test_what_was_paid_before_it_was_planned_is_something_else(self):
        self.book(self.giro, date(2026, 11, 20), -64900, "Elektro Meier OG")
        self.assertEqual(self.plan(day="2026-11-27")["state"], "runs")

    def test_a_planned_day_that_passed_without_a_payment(self):
        self.plan(day="2026-11-12")
        self.assertEqual(self.read()["contracts"][0]["state"], "ended")
        # A few days late, and the bookings go on: it may still come
        self.plan("Rad", day="2026-11-20")
        self.book(self.giro, date(2026, 11, 24), -700, "Bäcker")
        self.assertEqual({c["name"]: c["state"] for c in self.read()["contracts"]}["Rad"], "runs")

    def test_a_regular_one_becomes_one_of_a_kind_and_back(self):
        contract = self.add(name="Studio", amount_cents=-2500)
        once = self.alex.patch(f"/v1/contracts/{contract['id']}", json={"every_months": 0}).json()
        self.assertEqual((once["every_months"], once["monthly_cents"], once["due_on"]), (0, 0, "2026-12-01"))
        back = self.alex.patch(f"/v1/contracts/{contract['id']}", json={"every_months": 1}).json()
        self.assertEqual((back["monthly_cents"], back["state"]), (-2500, "runs"))

    def test_what_did_not_come_rests_and_what_was_cancelled_ends(self):
        gym = self.add(name="Studio", amount_cents=-2500, due_on="2026-08-05")
        self.pay("Studio", -2500, 5, last=date(2026, 8, 1))
        # Something else shows that the bookings go on
        self.book(self.giro, date(2026, 11, 23), -700, "Bäcker")
        self.assertEqual((self.read()["contracts"][0]["state"], self.read()["monthly_costs_cents"]), ("rests", 0))

        self.alex.patch(f"/v1/contracts/{gym['id']}", json={"ends_on": "2026-08-31"})
        contract = self.read()["contracts"][0]
        self.assertEqual((contract["state"], contract["next_on"], contract["paid_after_end"]), ("ended", None, None))
        self.book(self.giro, date(2026, 11, 5), -2500, "Studio")
        self.assertEqual(self.read()["contracts"][0]["paid_after_end"]["day"], "2026-11-05")

    def test_the_last_day_to_cancel(self):
        phone = self.add(name="Handy", amount_cents=-1999, term_ends_on="2027-01-28", notice_count=1, renews_months=1)
        self.assertEqual(
            phone["notice"],
            {"by": "2026-12-28", "ends_on": "2027-01-28", "otherwise": "2027-02-28", "soon": True},
        )
        later = self.alex.patch(f"/v1/contracts/{phone['id']}", json={"term_ends_on": "2028-01-28"}).json()
        self.assertFalse(later["notice"]["soon"])

    def test_the_category_and_what_follows_from_it(self):
        pay = self.pay("Werk GmbH", 310000, 28, last=date(2026, 10, 1))
        self.alex.patch(f"/v1/bookings/{pay[0]}", json={"category": "salary"})
        self.accept(pay[0])
        contract = self.read()["contracts"][0]
        self.assertEqual(
            (contract["category"], contract["category_chosen"], contract["kind"], contract["is_payday"]),
            ("salary", False, "income", True),
        )
        changed = self.alex.patch(
            f"/v1/contracts/{contract['id']}", json={"category": "benefits", "is_payday": False}
        ).json()
        self.assertEqual((changed["category_chosen"], changed["is_payday"], changed["kind"]), (True, False, "income"))
        self.refused(
            self.alex.patch(f"/v1/contracts/{contract['id']}", json={"category": "own-99"}), 404, "category_not_found"
        )

    def test_the_name_says_the_category_until_a_payment_does(self):
        said = {
            name: self.add(name=name, amount_cents=cents)["category"]
            for name, cents in (
                ("Hausratversicherung", -18900),
                ("Kfz-Versicherung", -64200),
                ("Garagenmiete", -6000),
                ("Netflix", -1799),
                ("Kindergeld", 25900),
                ("Gehalt Beispiel AG", 312000),
                ("Dies und das", -1000),
            )
        }
        self.assertEqual(list(said.values()), ["insurance"] * 2 + ["housing", "media", "benefits", "salary", None])

    def test_on_a_weekend_a_salary_comes_before_and_a_standing_order_after(self):
        # 2 January 2027 is a Saturday, New Year's Day a Friday
        for name, category, day in (
            ("Gehalt", None, "2026-12-31"),
            ("Haushaltskasse", "transfer", "2027-01-04"),
        ):
            with self.subTest(name):
                added = self.add(name=name, amount_cents=135000, category=category, due_on="2027-01-02")
                self.assertEqual(added["next_on"], day)

    def test_private_contracts_do_not_exist_for_others(self):
        private = self.account(name="Privat")
        self.pay("Hausverwaltung Nord", -95000, 2, account=private)
        contract = self.add(account_id=private, name="Hausverwaltung Nord", due_on="2026-12-02")
        self.assertEqual(self.read(self.sam)["contracts"], [])
        self.assertEqual(self.read(self.sam)["monthly_costs_cents"], 0)
        path = f"/v1/contracts/{contract['id']}"
        self.refused(self.sam.patch(path, json={"name": "x"}), 404, "contract_not_found")
        self.refused(self.sam.delete(path), 404, "contract_not_found")
        body = {"name": "x", "amount_cents": -1, "every_months": 1, "due_on": "2026-12-01"}
        self.refused(
            self.sam.post("/v1/contracts", json=body | {"account_id": private}), 404, "money_account_not_found"
        )
        # A balance shows no contracts
        self.alex.patch(f"/v1/accounts/{private}", json={"visibility": "balance"})
        self.assertEqual(self.read(self.sam), self.read(self.sam) | {"contracts": [], "suggestions": []})
        self.refused(self.sam.post("/v1/contracts", json=body | {"account_id": private}), 403, "balance_only")
        # Nor can it be moved there, or a payment of it be followed
        shared = self.add(client=self.sam)
        self.refused(self.sam.patch(f"/v1/contracts/{shared['id']}", json={"account_id": private}), 403, "balance_only")
        booking = self.book(private, date(2026, 11, 3), -500, "Geheim")
        self.refused(
            self.sam.post("/v1/contracts", json=body | {"account_id": self.giro, "booking_id": booking["id"]}),
            404,
            "booking_not_found",
        )

    def test_the_household_looks_after_shared_contracts_together(self):
        contract = self.add()
        self.assertEqual(self.sam.patch(f"/v1/contracts/{contract['id']}", json={"note": "Kaution"}).status_code, 200)
        self.assertEqual(self.sam.delete(f"/v1/contracts/{contract['id']}").status_code, 204)

    def test_refusals(self):
        depot = self.account(name="Depot", kind="depot")
        body = {"account_id": depot, "name": "x", "amount_cents": -1, "every_months": 1, "due_on": "2026-12-01"}
        self.refused(self.alex.post("/v1/contracts", json=body), 409, "no_bookings_here")
        self.refused(
            self.alex.post("/v1/contracts", json=body | {"account_id": self.giro, "amount_cents": 0}),
            422,
            "amount_zero",
        )
        response = self.alex.post("/v1/contracts", json=body | {"account_id": self.giro, "every_months": 5})
        self.assertEqual(response.status_code, 422)

    def test_contracts_go_with_their_account(self):
        contract = self.add()
        self.assertEqual(self.alex.delete(f"/v1/accounts/{self.giro}").status_code, 204)
        self.refused(self.alex.delete(f"/v1/contracts/{contract['id']}"), 404, "contract_not_found")
