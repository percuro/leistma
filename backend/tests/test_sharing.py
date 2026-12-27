"""Bookings shared in teilma: what goes there, what an answer means, and who sees it here."""

import json
import unittest
from datetime import date
from unittest import mock

import httpx
from sqlalchemy import select, update

from app.config import ConfigError, validate
from app.models.sharing import SharedBooking, SharingKey
from app.models.user import User
from tests.money_support import MoneySetupMixin
from tests.support import PASSWORD

SECRETS_KEY = "dGVzdC1rZXktb2YtMzItYnl0ZXMtZm9yLWZlcm5ldCE="
KEY = "ak_" + "a" * 40
OTHER_KEY = "ak_" + "b" * 40
BALANCE_KEY = "ak_" + "c" * 40
DAY = date(2026, 11, 20)


class Teilma:
    """Stands in for teilma: keeps what was entered, or fails the way it is told to."""

    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.entered: dict[str, dict] = {}
        self.fail = None
        self.after = None
        self.groups = {KEY: (3, "Flat", "EUR", "Alex"), OTHER_KEY: (4, "Trip", "SEK", "Alex")}

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.answer))

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if isinstance(self.fail, Exception):
            raise self.fail
        if self.fail is not None:
            return self.fail
        key = request.headers["authorization"].removeprefix("Bearer ")
        if request.url.path == "/api/v1/key":
            return self.about(key)
        if key not in self.groups:
            return refusal(401, "token_invalid")
        group_id, group_name, currency, _ = self.groups[key]
        once = request.headers["idempotency-key"]
        known = once in self.entered
        self.entered.setdefault(once, json.loads(request.content))
        if self.after is not None:
            raise self.after
        number = list(self.entered).index(once) + 1
        body = {"id": number, "path": f"/g/{group_id}/entries/{number}", "group_name": group_name}
        cents = self.entered[once]["amount_cents"]
        body |= {"currency": currency, "total_cents": cents, "my_share_cents": cents // 2}
        return httpx.Response(200 if known else 201, json=body)

    def about(self, key: str) -> httpx.Response:
        nothing = {"group_id": None, "group_name": None, "currency": None, "expires_at": None}
        if key == BALANCE_KEY:
            return httpx.Response(200, json={"label": "x", "scope": "balance", "display_name": "Alex", **nothing})
        if key not in self.groups:
            return refusal(401, "token_invalid")
        group_id, group_name, currency, name = self.groups[key]
        group = {"group_id": group_id, "group_name": group_name, "currency": currency}
        until = {"expires_at": "2027-05-01T10:00:00Z"}
        return httpx.Response(200, json={"label": "x", "scope": "expenses", "display_name": name, **group, **until})


def refusal(status: int, code: str) -> httpx.Response:
    return httpx.Response(status, json={"detail": {"code": code, "params": {}, "message": "secret words"}})


class SharingCase(MoneySetupMixin, unittest.TestCase):
    ENV = {
        "TEILMA_URL": "https://split.example.org/",
        "TEILMA_INTERNAL_URL": "http://teilma:8000",
        "SECRETS_KEY": SECRETS_KEY,
    }

    def setUp(self):
        super().setUp()
        env = mock.patch.dict("os.environ", self.ENV)
        env.start()
        self.addCleanup(env.stop)
        self.teilma = Teilma()
        client = mock.patch("app.services.teilma_client._client", self.teilma.client)
        client.start()
        self.addCleanup(client.stop)
        self.giro = self.account()

    def connect(self, key: str = KEY, client=None) -> int:
        response = (client or self.alex).post("/v1/sharing/groups", json={"key": key})
        self.assertEqual(response.status_code, 201, response.text)
        name = self.teilma.groups[key][1]
        return next(group["id"] for group in response.json()["groups"] if group["group_name"] == name)

    def groups(self, client=None) -> list[dict]:
        return (client or self.alex).get("/v1/sharing").json()["groups"]

    def share(self, booking: int, group: int, client=None, title: str = "Groceries", **fields):
        return (client or self.alex).post(
            f"/v1/bookings/{booking}/share", json={"group": group, "title": title, **fields}
        )

    def retry(self, booking: int, client=None):
        return (client or self.alex).post(f"/v1/bookings/{booking}/share/retry")

    def shared(self, client=None) -> dict | None:
        return self.bookings(client)[0]["shared"]


class GroupsTest(SharingCase):
    def test_a_key_is_checked_and_never_shown_again(self):
        self.connect()
        self.assertEqual(str(self.teilma.requests[0].url), "http://teilma:8000/api/v1/key")
        (group,) = self.groups()
        self.assertEqual((group["group_name"], group["currency"], group["payer_name"]), ("Flat", "EUR", "Alex"))
        self.assertEqual((group["expires_at"], group["readable"]), ("2027-05-01T10:00:00", True))
        self.assertNotIn(KEY, json.dumps(self.groups()))
        with self.env.SessionLocal() as db:
            self.assertNotIn(KEY, db.scalar(select(SharingKey.secret)))
        self.assertEqual(self.groups(self.sam), [])

    def test_another_key_for_the_same_group_replaces_the_first(self):
        first = self.connect()
        self.teilma.groups[BALANCE_KEY + "d"] = (3, "Our flat", "EUR", "Alex")
        self.assertEqual(self.connect(BALANCE_KEY + "d"), first)
        self.assertEqual([group["group_name"] for group in self.groups()], ["Our flat"])

    def test_keys_that_are_not_taken(self):
        def post(key):
            return self.alex.post("/v1/sharing/groups", json={"key": key})

        self.refused(post(BALANCE_KEY), 409, "sharing_key_other_use")
        self.refused(post("ak_" + "z" * 40), 409, "sharing_key_refused")
        asked = len(self.teilma.requests)
        self.assertEqual(post("ak_short").status_code, 422)
        self.assertEqual(post(KEY + "\r\nX-Other: 1").status_code, 422)
        self.assertEqual(len(self.teilma.requests), asked)
        self.assertEqual(self.groups(), [])

    def test_teilma_cannot_be_reached_or_says_something_else(self):
        for fail in (
            httpx.ConnectError("no"),
            httpx.ReadTimeout("no"),
            httpx.Response(502),
            httpx.Response(302, headers={"Location": "https://auth.example.org"}),
            httpx.Response(200, text="<html>"),
            httpx.Response(200, json={"scope": "expenses"}),
            httpx.Response(200, content=b" " * 100_000),
        ):
            self.teilma.fail = fail
            detail = self.refused(self.alex.post("/v1/sharing/groups", json={"key": KEY}), 502, "teilma_not_reached")
            self.assertNotIn("html", json.dumps(detail))

    def test_too_many_groups(self):
        self.connect()
        with mock.patch("app.services.sharing_service.MAX_GROUPS", 1):
            self.refused(self.alex.post("/v1/sharing/groups", json={"key": OTHER_KEY}), 409, "too_many_sharing_groups")
            self.connect()

    def test_only_the_own_group_is_removed(self):
        group = self.connect()
        self.refused(self.sam.delete(f"/v1/sharing/groups/{group}"), 404, "sharing_group_not_found")
        self.assertEqual(self.alex.delete(f"/v1/sharing/groups/{group}").status_code, 204)
        self.assertEqual(self.groups(), [])

    def test_the_secrets_key_changed(self):
        group = self.connect()
        booking = self.book(self.giro, DAY, -4210)
        with mock.patch.dict("os.environ", {"SECRETS_KEY": "A" * 43 + "="}):
            self.assertFalse(self.groups()[0]["readable"])
            self.refused(self.share(booking["id"], group), 409, "sharing_key_unreadable")
        self.assertIsNone(self.shared())


class ShareTest(SharingCase):
    def setUp(self):
        super().setUp()
        self.group = self.connect()
        self.booking = self.book(self.giro, DAY, -4210, name="Billa 123 Wien", note="private", purpose="card 77")
        self.teilma.requests.clear()

    def test_only_amount_day_and_text_are_sent(self):
        response = self.share(self.booking["id"], self.group, title="  Groceries ")
        self.assertEqual(response.status_code, 200, response.text)
        (request,) = self.teilma.requests
        self.assertEqual(
            json.loads(request.content),
            {"title": "Groceries", "date": "2026-11-20", "amount_cents": 4210, "currency": "EUR"},
        )
        shared = {
            "mine": True,
            "by": "Alex",
            "sent_on": "2026-11-24",
            "arrived": True,
            "title": "Groceries",
            "group_name": "Flat",
            "url": "https://split.example.org/g/3/entries/1",
            "currency": "EUR",
            "my_share_cents": 2105,
        }
        self.assertEqual(response.json()["shared"], shared)
        self.assertEqual(self.shared(), shared)

    def test_a_second_time_only_when_asked_for(self):
        self.share(self.booking["id"], self.group)
        self.refused(self.share(self.booking["id"], self.group), 409, "already_shared")
        self.assertEqual(len(self.teilma.entered), 1)
        other = self.connect(OTHER_KEY)
        again = self.share(self.booking["id"], other, again=True).json()["shared"]
        self.assertEqual((again["group_name"], again["currency"]), ("Trip", "SEK"))
        self.assertEqual(len(self.teilma.entered), 2)

    def test_a_refusal_leaves_everything_as_it_was(self):
        for fail, code in (
            (refusal(401, "token_invalid"), "sharing_key_refused"),
            (refusal(403, "token_not_allowed"), "sharing_key_other_use"),
            (refusal(404, "group_not_found"), "sharing_group_gone"),
            (refusal(422, "rate_unknown"), "sharing_rate_unknown"),
            (refusal(422, "date_out_of_range"), "sharing_day_refused"),
            (refusal(422, "something"), "sharing_refused"),
            (httpx.Response(400, json=["?"]), "sharing_refused"),
            (refusal(429, "too_many_attempts"), "sharing_too_often"),
        ):
            self.teilma.fail = fail
            detail = self.refused(self.share(self.booking["id"], self.group), 409, code)
            self.assertNotIn("secret words", json.dumps(detail))
            self.assertIsNone(self.shared())
        for fail in (httpx.ConnectError("no"), httpx.Response(301)):
            self.teilma.fail = fail
            self.refused(self.share(self.booking["id"], self.group), 502, "teilma_not_reached")
            self.assertIsNone(self.shared())

    def test_a_refused_second_time_keeps_the_first(self):
        first = self.share(self.booking["id"], self.group).json()["shared"]
        self.teilma.fail = refusal(422, "something")
        self.refused(self.share(self.booking["id"], self.group, title="X", again=True), 409, "sharing_refused")
        self.assertEqual(self.shared(), first)

    def test_a_lost_answer_and_the_same_again(self):
        self.teilma.after = httpx.ReadTimeout("lost")
        shared = self.share(self.booking["id"], self.group).json()["shared"]
        self.assertEqual((shared["arrived"], shared["url"], shared["title"]), (False, None, "Groceries"))
        # Not a new one by accident
        self.refused(self.share(self.booking["id"], self.group), 409, "already_shared")
        self.assertFalse(self.retry(self.booking["id"]).json()["shared"]["arrived"])
        self.teilma.after = None
        shared = self.retry(self.booking["id"]).json()["shared"]
        self.assertEqual((shared["arrived"], shared["url"]), (True, "https://split.example.org/g/3/entries/1"))
        self.assertEqual(len(self.teilma.entered), 1)
        # Once it is there, nothing is sent
        asked = len(self.teilma.requests)
        self.assertTrue(self.retry(self.booking["id"]).json()["shared"]["arrived"])
        self.assertEqual(len(self.teilma.requests), asked)

    def test_answers_that_say_nothing_leave_it_open(self):
        entered = {"path": "/g/3/entries/1", "currency": "EUR", "my_share_cents": 1}
        for number, answer in enumerate(
            (
                httpx.Response(503),
                httpx.Response(200, text="<html>"),
                httpx.Response(201, json=entered | {"path": "//evil.example.org"}),
                httpx.Response(201, json=entered | {"path": "/g/3/entries/1?next=//evil"}),
                httpx.Response(201, json=entered | {"my_share_cents": "many"}),
            )
        ):
            booking = self.book(self.giro, DAY, -100 - number)
            self.teilma.fail = answer
            shared = self.share(booking["id"], self.group).json()["shared"]
            self.assertEqual((shared["arrived"], shared["url"]), (False, None))

    def test_refused_while_trying_again(self):
        self.teilma.after = httpx.ReadTimeout("lost")
        self.share(self.booking["id"], self.group)
        # The key no longer works: whether it arrived is as unknown as before
        self.teilma.fail = refusal(401, "token_invalid")
        self.refused(self.retry(self.booking["id"]), 409, "sharing_key_refused")
        self.teilma.fail = httpx.ConnectError("no")
        self.refused(self.retry(self.booking["id"]), 502, "teilma_not_reached")
        self.assertFalse(self.shared()["arrived"])
        self.teilma.fail = refusal(409, "already_sent")
        self.refused(self.retry(self.booking["id"]), 409, "sharing_deleted_there")
        self.assertIsNone(self.shared())
        self.refused(self.retry(self.booking["id"]), 409, "booking_not_shared")

    def test_without_the_group_open_ones_are_forgotten_and_the_others_stay(self):
        other = self.book(self.giro, date(2026, 11, 21), -500)
        self.share(self.booking["id"], self.group)
        self.teilma.after = httpx.ReadTimeout("lost")
        self.share(other["id"], self.group)
        self.alex.delete(f"/v1/sharing/groups/{self.group}")
        newest, first = self.bookings()
        self.assertIsNone(newest["shared"])
        self.assertTrue(first["shared"]["arrived"])

    def test_only_spending(self):
        for cents in (500, 0):
            booking = self.book(self.giro, DAY, cents)
            self.refused(self.share(booking["id"], self.group), 409, "only_spending_is_shared")
        self.assertEqual(self.teilma.requests, [])

    def test_a_booking_or_a_group_that_is_not_theirs(self):
        self.refused(self.share(self.booking["id"], self.group, self.sam), 404, "booking_not_found")
        self.refused(self.retry(self.booking["id"], self.sam), 404, "booking_not_found")
        shared = self.account(name="Household", visibility="shared")
        booking = self.book(shared, DAY, -900)
        self.refused(self.share(booking["id"], self.group, self.sam), 404, "sharing_group_not_found")
        self.assertEqual(self.teilma.requests, [])

    def test_others_of_a_shared_account_see_only_who_and_when(self):
        shared = self.account(name="Household", visibility="shared")
        booking = self.book(shared, DAY, -900)
        self.share(booking["id"], self.group)
        seen = self.shared(self.sam)
        self.assertEqual((seen["mine"], seen["by"], seen["sent_on"]), (False, "Alex", "2026-11-24"))
        self.assertEqual({seen[name] for name in ("title", "group_name", "url", "currency", "my_share_cents")}, {None})
        theirs = self.connect(client=self.sam)
        self.refused(self.share(booking["id"], theirs, self.sam), 409, "already_shared")
        self.refused(self.retry(booking["id"], self.sam), 409, "booking_not_shared")

    def test_titles(self):
        for title in ("", "   ", "x" * 121):
            self.assertEqual(self.share(self.booking["id"], self.group, title=title).status_code, 422)

    def test_the_booking_goes_and_so_does_the_mark(self):
        self.share(self.booking["id"], self.group)
        self.assertEqual(self.alex.delete(f"/v1/bookings/{self.booking['id']}").status_code, 200)
        with self.env.SessionLocal() as db:
            self.assertEqual(db.scalars(select(SharedBooking)).all(), [])

    def test_export_and_deletion_of_the_account(self):
        self.share(self.booking["id"], self.group)
        export = self.alex.get("/v1/account/export.json").json()["sharing"]
        self.assertEqual([group["group_name"] for group in export["groups"]], ["Flat"])
        self.assertEqual([row["title"] for row in export["bookings"]], ["Groceries"])
        self.assertNotIn("secret", json.dumps(export))
        # The account stays with Sam, what Alex shared of it is forgotten
        theirs = self.account(self.sam, name="Household", visibility="shared")
        booking = self.book(theirs, date(2026, 11, 22), -900)
        self.share(booking["id"], self.group)
        self.assertEqual(self.shared(self.sam)["by"], "Alex")
        with self.env.SessionLocal() as db:
            # The last admin could not leave
            db.execute(update(User).values(role="admin"))
            db.commit()
        response = self.alex.request("DELETE", "/v1/account", json={"password": PASSWORD})
        self.assertEqual(response.status_code, 204, response.text)
        self.assertIsNone(self.shared(self.sam))
        with self.env.SessionLocal() as db:
            self.assertEqual(db.scalars(select(SharingKey)).all(), [])


class SharingOffTest(SharingCase):
    ENV: dict = {}

    def test_without_teilma_nothing_is_offered(self):
        booking = self.book(self.giro, DAY, -4210)
        self.assertIsNone(self.alex.get("/v1/meta").json()["teilma_url"])
        self.assertEqual(self.groups(), [])
        self.refused(self.alex.post("/v1/sharing/groups", json={"key": KEY}), 409, "sharing_off")
        self.refused(self.share(booking["id"], 1), 409, "sharing_off")
        self.refused(self.retry(booking["id"]), 409, "sharing_off")
        self.assertEqual(self.teilma.requests, [])


class ConfigurationTest(SharingCase):
    def check(self, **values: str) -> str:
        with mock.patch.dict("os.environ", values):
            try:
                validate()
            except ConfigError as error:
                return str(error)
        return ""

    def test_addresses(self):
        self.assertEqual(self.check(), "")
        self.assertEqual(self.alex.get("/v1/meta").json()["teilma_url"], "https://split.example.org")
        for url in ("https://split.example.org/app", "https://a:b@split.example.org", "https://", "http://x/?a=1"):
            self.assertIn("TEILMA_URL", self.check(TEILMA_URL=url))
            self.assertIn("TEILMA_INTERNAL_URL", self.check(TEILMA_INTERNAL_URL=url))
        self.assertIn("needs TEILMA_URL", self.check(TEILMA_URL=""))

    def test_the_key_is_needed_only_with_teilma(self):
        self.assertIn("SECRETS_KEY", self.check(SECRETS_KEY=""))
        self.assertIn("32 bytes", self.check(SECRETS_KEY="c2hvcnQ="))
        self.assertIn("cannot be read", self.check(SECRETS_KEY_FILE="/does/not/exist"))
        self.assertEqual(self.check(TEILMA_URL="", TEILMA_INTERNAL_URL="", SECRETS_KEY=""), "")


if __name__ == "__main__":
    unittest.main()
