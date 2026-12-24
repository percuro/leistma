"""Old age over the API: what is typed in, who sees what, and what comes out of it."""

from datetime import date, timedelta
from unittest import TestCase

from sqlalchemy import func, select

from app.models.pension import PensionProfile, PensionProvision, PensionScenario, PensionStatement
from tests.money_support import TODAY, PlanningSetupMixin
from tests.support import PASSWORD

LETTER = {"stated_on": "2025-12-31", "points": 200_000, "income_cents": 5_000_000}
COMPANY = {"name": "Betriebsrente", "kind": "company", "from_age": 67, "amount_cents": 30_000}
PART_TIME = {"kind": "part_time", "from_year": 2030, "months": 36, "income_percent": 50}


class PensionMixin(PlanningSetupMixin):
    def pension(self, client=None, **params) -> dict:
        response = (client or self.alex).get("/v1/pension", params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def ok(self, response) -> dict:
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def profile(self, client=None, **fields) -> dict:
        return self.ok((client or self.alex).patch("/v1/pension/profile", json=fields))

    def letter(self, client=None, **fields) -> dict:
        return self.ok((client or self.alex).put("/v1/pension/statements", json=LETTER | fields))

    def add(self, what: str, body: dict, client=None, **fields) -> dict:
        return self.ok((client or self.alex).post(f"/v1/pension/{what}", json=body | fields))

    def typed_in(self, client=None, **fields) -> dict:
        self.profile(client, born_on="1985-05-01", insured_since=2005, need_cents=180_000, **fields)
        return self.letter(client)

    def at(self, read: dict, age: int = 67) -> dict:
        return next(entry for entry in read["ages"] if entry["age"] == age)


class ResultTests(PensionMixin, TestCase):
    def test_nothing_typed_in_is_no_result_and_no_zero(self):
        read = self.pension()
        self.assertEqual((read["missing"], read["ages"], read["is_shown"]), (["birthday", "statement"], [], True))
        self.assertIsNone(read["need_cents"])
        self.assertEqual(self.profile(born_on="1985-05-01")["missing"], ["statement"])

    def test_the_four_ages_and_ones_own(self):
        read = self.typed_in()
        self.assertEqual([entry["age"] for entry in read["ages"]], [63, 65, 67, 70])
        self.assertEqual(self.at(read)["year"], 2052)
        read = self.profile(wish_age=61)
        self.assertEqual([entry["age"] for entry in read["ages"]], [61, 63, 65, 67, 70])
        self.assertEqual(read["wish_age"], 61)

    def test_the_answer_says_whether_it_is_enough(self):
        entry = self.at(self.typed_in())
        self.assertLess(entry["low_cents"], entry["high_cents"])
        self.assertEqual(sum(entry["parts"].values()), entry["low_cents"])
        between = (entry["low_cents"] + entry["high_cents"]) // 2
        for need, verdict in ((entry["low_cents"], "enough"), (between, "tight"), (entry["high_cents"] + 1, "short")):
            self.assertEqual(self.at(self.profile(need_cents=need))["verdict"], verdict)
        self.assertIsNone(self.at(self.profile(need_cents=None))["verdict"])

    def test_deductions_for_an_early_start(self):
        read = self.typed_in()
        early, regular, late = self.at(read, 63), self.at(read), self.at(read, 70)
        self.assertEqual((early["pension_age_months"], early["pension_change"]), (63 * 12, -144))
        self.assertEqual((regular["pension_age_months"], regular["pension_change"]), (67 * 12, 0))
        self.assertEqual(late["pension_change"], 180)

    def test_depots_count_until_accounts_are_chosen(self):
        depot, savings = self.account(name="Depot", kind="depot"), self.account(name="Tagesgeld", kind="savings")
        self.balance(depot, 5_000_000)
        read = self.typed_in()
        self.assertEqual((read["mine"]["profile"]["accounts"], read["mine"]["profile"]["unknown"]), ([depot], []))
        self.assertEqual(read["mine"]["profile"]["savings_cents"], 5_000_000)
        less = self.at(read)["low_cents"]
        read = self.profile(accounts=[depot, savings])
        # A missing balance is named, not counted as nothing in silence
        self.assertEqual(read["mine"]["profile"]["unknown"], [savings])
        self.balance(savings, 1_000_000)
        self.assertGreater(self.at(self.pension())["low_cents"], less)
        self.assertEqual(self.profile(accounts=[])["mine"]["profile"]["savings_cents"], 0)

    def test_what_a_month_costs_is_only_named_with_contracts(self):
        for weeks in range(1, 13):
            self.book(self.giro, TODAY - timedelta(weeks=weeks), -7_000, "Markt")
        self.balance(self.giro, 100_000)
        # Without the rent it would be far too little
        self.assertIsNotNone(self.outlook()["emergency"]["need_cents"])
        self.assertIsNone(self.pension()["mine"]["profile"]["need_hint_cents"])
        self.contract("Miete", -90_000, TODAY + timedelta(days=5))
        read = self.pension()["mine"]["profile"]["need_hint_cents"]
        self.assertGreater(read, 90_000)
        self.assertEqual(read, self.outlook()["emergency"]["need_cents"])

    def test_a_deleted_account_is_not_counted_any_more(self):
        depot = self.account(name="Depot", kind="depot")
        self.balance(depot, 5_000_000)
        self.typed_in(accounts=[depot])
        self.assertIn(self.alex.delete(f"/v1/accounts/{depot}").status_code, (200, 204))
        self.assertEqual(self.pension()["mine"]["profile"]["accounts"], [])

    def test_compared_with_the_letter(self):
        self.assertIsNone(self.typed_in()["mine"]["compared"])
        compared = self.letter(promised_cents=190_000)["mine"]["compared"]
        self.assertEqual((compared["promised_cents"], compared["age_months"]), (190_000, 67 * 12))
        # 20 points and 26 years and 4 months of 50,000 euros, 42.52 euros a point
        self.assertAlmostEqual(compared["worked_out_cents"], 100 * 42.52 * (20 + 316 / 12 * 50_000 / 51_944), delta=2)

    def test_the_newest_letter_counts(self):
        self.typed_in()
        read = self.letter(stated_on="2024-12-31", points=190_000)
        self.assertEqual((read["stated_on"], len(read["mine"]["statements"])), ("2025-12-31", 2))
        read = self.letter(points=210_000)
        self.assertEqual([row["points"] for row in read["mine"]["statements"]], [210_000, 190_000])
        newest = read["mine"]["statements"][0]["id"]
        read = self.ok(self.alex.delete(f"/v1/pension/statements/{newest}"))
        self.assertEqual(read["stated_on"], "2024-12-31")

    def test_contracts_count(self):
        less = self.at(self.typed_in())
        read = self.add("provisions", COMPANY)
        self.assertGreater(self.at(read)["parts"]["company_cents"], 0)
        self.assertGreater(self.at(read)["low_cents"], less["low_cents"])
        row = read["mine"]["provisions"][0]
        read = self.ok(self.alex.put(f"/v1/pension/provisions/{row['id']}", json=COMPANY | {"amount_cents": 60_000}))
        self.assertEqual(read["mine"]["provisions"][0]["amount_cents"], 60_000)
        read = self.ok(self.alex.delete(f"/v1/pension/provisions/{row['id']}"))
        self.assertEqual(self.at(read), less)

    def test_assumptions(self):
        read = self.typed_in()
        self.assertEqual(
            read["assumptions"],
            {
                "prices_bp": 200,
                "return_low_bp": 200,
                "return_high_bp": 500,
                "adjustment_low_bp": 100,
                "adjustment_high_bp": 200,
                "last_age": 95,
                "changed": False,
            },
        )
        changed = self.profile(last_age=100, prices_bp=300)
        self.assertTrue(changed["assumptions"]["changed"])
        self.assertLess(self.at(changed)["low_cents"], self.at(read)["low_cents"])
        back = self.profile(last_age=None, prices_bp=None)
        self.assertEqual((back["assumptions"], back["ages"]), (read["assumptions"], read["ages"]))

    def test_the_law_is_named(self):
        rules = self.pension()["rules"]
        self.assertEqual((rules["year"], rules["is_current"]), (2026, True))
        self.assertTrue(all(source["url"].startswith("https://") for source in rules["sources"]))


class ScenarioTests(PensionMixin, TestCase):
    def test_it_says_what_it_would_change_before_it_is_switched_on(self):
        before = self.at(self.typed_in())
        read = self.add("scenarios", PART_TIME)
        scenario = read["scenarios"][0]
        effect = next(entry for entry in scenario["effects"] if entry["age"] == 67)
        self.assertLess(effect["low_cents"], 0)
        self.assertEqual(self.at(read), before)

        read = self.ok(self.alex.put(f"/v1/pension/scenarios/{scenario['id']}", json=PART_TIME | {"is_active": True}))
        self.assertAlmostEqual(self.at(read)["low_cents"], before["low_cents"] + effect["low_cents"], delta=100)
        switched_on = next(entry for entry in read["scenarios"][0]["effects"] if entry["age"] == 67)
        self.assertAlmostEqual(switched_on["low_cents"], effect["low_cents"], delta=100)

    def test_a_home_lowers_the_need(self):
        self.typed_in(saving_cents=50_000)
        house = {"kind": "house", "from_year": 2035, "equity_cents": 2_000_000, "relief_cents": 70_000}
        self.assertEqual(self.at(self.add("scenarios", house, is_active=True))["need_cents"], 110_000)

    def test_what_has_passed_is_named_and_changes_nothing(self):
        before = self.typed_in()["ages"]
        read = self.add("scenarios", PART_TIME, from_year=2020, is_active=True)
        self.assertTrue(read["scenarios"][0]["is_over"])
        self.assertEqual((read["scenarios"][0]["effects"], read["ages"]), ([], before))

    def test_they_go(self):
        self.typed_in()
        row = self.add("scenarios", PART_TIME)["scenarios"][0]
        self.assertEqual(self.ok(self.alex.delete(f"/v1/pension/scenarios/{row['id']}"))["scenarios"], [])


class WhoSeesWhatTests(PensionMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.typed_in()
        self.add("provisions", COMPANY)
        self.add("scenarios", PART_TIME)
        self.alex_id = self.pension()["person_id"]

    def test_nobody_else_until_it_is_shared(self):
        read = self.pension(self.sam, person_id=self.alex_id)
        self.assertEqual((read["is_shown"], read["missing"], read["ages"], read["scenarios"]), (False, [], [], []))
        for name in ("need_cents", "wish_age", "stated_on", "assumptions", "mine"):
            self.assertIsNone(read[name], name)

    def test_shared_is_the_result_and_not_what_it_was_made_from(self):
        mine = self.profile(is_shared=True)
        read = self.pension(self.sam, person_id=self.alex_id)
        self.assertTrue(read["is_shown"])
        self.assertEqual(self.at(read)["low_cents"], self.at(mine)["low_cents"])
        self.assertIsNone(read["mine"])
        for entry in read["ages"]:
            self.assertEqual((entry["pension_gross_cents"], entry["savings_cents"]), (None, None))
        for secret in ("200000", "5000000", "Betriebsrente", "1985"):
            self.assertNotIn(secret, str(read))

    def test_sam_starts_with_their_own_empty_page(self):
        read = self.pension(self.sam)
        self.assertNotEqual(read["person_id"], self.alex_id)
        self.assertEqual(read["missing"], ["birthday", "statement"])
        self.assertEqual([person["is_shared"] for person in read["people"]], [False, False])

    def test_nobody_changes_what_belongs_to_somebody_else(self):
        self.profile(is_shared=True)
        mine = self.pension()["mine"]
        scenario = self.pension()["scenarios"][0]["id"]
        for response in (
            self.sam.delete(f"/v1/pension/statements/{mine['statements'][0]['id']}"),
            self.sam.put(f"/v1/pension/provisions/{mine['provisions'][0]['id']}", json=COMPANY),
            self.sam.delete(f"/v1/pension/provisions/{mine['provisions'][0]['id']}"),
            self.sam.put(f"/v1/pension/scenarios/{scenario}", json=PART_TIME),
            self.sam.delete(f"/v1/pension/scenarios/{scenario}"),
        ):
            self.refused(response, 404, "pension_entry_not_found")
        self.assertEqual(self.pension()["mine"], mine)

    def test_an_account_of_somebody_else_is_never_counted(self):
        shared = self.account(self.sam, name="Haushalt", kind="savings", visibility="shared")
        self.refused(self.alex.patch("/v1/pension/profile", json={"accounts": [shared]}), 403, "owner_only")

    def test_somebody_who_does_not_exist(self):
        self.refused(self.alex.get("/v1/pension", params={"person_id": 999}), 404, "person_not_found")

    def test_everything_goes_with_the_person_and_comes_with_the_export(self):
        export = self.get("/v1/account/export.json")["pension"]
        self.assertIn("Betriebsrente", str(export))
        self.assertNotIn("Betriebsrente", str(self.get("/v1/account/export.json", self.sam)))
        self.typed_in(self.sam)
        response = self.sam.request("DELETE", "/v1/account", json={"password": PASSWORD})
        self.assertIn(response.status_code, (200, 204), response.text)
        with self.env.SessionLocal() as db:
            for model in (PensionProfile, PensionStatement):
                self.assertEqual(db.scalar(select(func.count()).select_from(model)), 1)
        self.assertEqual([person["id"] for person in self.pension()["people"]], [self.alex_id])


class RefusedTests(PensionMixin, TestCase):
    def test_what_cannot_be(self):
        cases = (
            ("patch", "profile", {"born_on": "2015-01-01"}, "birthday_out_of_range"),
            ("patch", "profile", {"born_on": "1952-01-01"}, "birthday_out_of_range"),
            ("patch", "profile", {"return_low_bp": 600}, "low_above_high"),
            ("put", "statements", LETTER | {"stated_on": "2026-11-25"}, "statement_in_future"),
            ("post", "provisions", COMPANY | {"amount_cents": None}, "provision_without_amount"),
            ("post", "provisions", COMPANY | {"kind": "savings_plan", "from_age": 62}, "provision_age"),
            ("post", "scenarios", PART_TIME | {"months": 0}, "scenario_without_months"),
        )
        for method, path, body, code in cases:
            with self.subTest(code):
                self.refused(self.alex.request(method, f"/v1/pension/{path}", json=body), 409, code)
        loan = self.account(name="Kredit", kind="loan")
        self.refused(self.alex.patch("/v1/pension/profile", json={"accounts": [loan]}), 409, "loan_is_no_provision")
        self.assertEqual(self.pension()["missing"], ["birthday", "statement"])

    def test_there_is_an_end_to_it(self):
        for _ in range(8):
            self.add("scenarios", PART_TIME)
        self.refused(self.alex.post("/v1/pension/scenarios", json=PART_TIME), 409, "too_many_entries")

    def test_somebody_who_works_longer_than_the_last_age_shown(self):
        self.profile(born_on=date(TODAY.year - 70, 1, 2).isoformat())
        self.assertEqual(self.letter()["missing"], ["years"])
        self.assertEqual([entry["age"] for entry in self.profile(wish_age=72)["ages"]], [72])

    def test_nothing_without_signing_in(self):
        self.assertEqual(self.env.client(None).get("/v1/pension").status_code, 401)

    def test_scenarios_and_provisions_leave_no_trace(self):
        self.typed_in()
        provision = self.add("provisions", COMPANY)["mine"]["provisions"][0]["id"]
        self.ok(self.alex.delete(f"/v1/pension/provisions/{provision}"))
        with self.env.SessionLocal() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(PensionProvision)), 0)
            self.assertEqual(db.scalar(select(func.count()).select_from(PensionScenario)), 0)
