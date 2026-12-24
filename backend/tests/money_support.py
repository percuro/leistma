"""Short ways through the API for tests about money."""

from datetime import date

from tests.support import UsersSetupMixin

TODAY = date(2026, 11, 24)


class MoneySetupMixin(UsersSetupMixin):
    """Alex and Sam, with helpers; today is 2026-11-24."""

    def account(self, client=None, name: str = "Giro", kind: str = "giro", **fields) -> int:
        response = (client or self.alex).post("/v1/accounts", json={"name": name, "kind": kind, **fields})
        assert response.status_code == 201, response.text
        return response.json()["id"]

    def send(self, account_id: int, data: bytes, client=None, name: str = "umsaetze.csv"):
        return (client or self.alex).post(
            f"/v1/accounts/{account_id}/imports",
            params={"file_name": name},
            content=data,
            headers={"Content-Type": "application/octet-stream"},
        )

    def read_in(self, account_id: int, data: bytes, client=None) -> dict:
        response = self.send(account_id, data, client)
        assert response.status_code == 200, response.text
        done = response.json()["done"]
        assert done is not None, response.text
        return done

    def bookings(self, client=None, **params) -> list[dict]:
        response = (client or self.alex).get("/v1/bookings", params=params)
        assert response.status_code == 200, response.text
        return response.json()["bookings"]

    def book(self, account_id: int, day: date, cents: int, name: str = "Laden", client=None, **fields) -> dict:
        response = (client or self.alex).post(
            "/v1/bookings",
            json={
                "account_id": account_id,
                "booked_on": day.isoformat(),
                "amount_cents": cents,
                "counterparty": name,
                **fields,
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    def review(self, client=None) -> dict:
        response = (client or self.alex).get("/v1/bookings/review")
        assert response.status_code == 200, response.text
        return response.json()

    def standing(self, account_id: int, client=None) -> int | None:
        detail = (client or self.alex).get("/v1/accounts").json()["accounts"]
        standing = next(account["standing"] for account in detail if account["id"] == account_id)
        return standing["amount_cents"] if standing else None

    def refused(self, response, status: int, code: str) -> dict:
        self.assertEqual((response.status_code, response.json()["detail"]["code"]), (status, code), response.text)
        return response.json()["detail"]


class PlanningSetupMixin(MoneySetupMixin):
    """Alex has a current account; short ways to balances, contracts and the outlook."""

    def setUp(self):
        super().setUp()
        self.giro = self.account()

    def get(self, path: str, client=None) -> dict:
        response = (client or self.alex).get(path)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def outlook(self, client=None) -> dict:
        return self.get("/v1/outlook", client)

    def settings(self, client=None, **fields) -> dict:
        response = (client or self.alex).patch("/v1/outlook/settings", json=fields)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def balance(self, account: int, cents: int, day: date = TODAY, client=None) -> None:
        response = (client or self.alex).post(
            f"/v1/accounts/{account}/balances", json={"day": day.isoformat(), "amount_cents": cents}
        )
        self.assertEqual(response.status_code, 200, response.text)

    def contract(self, name: str, cents: int, due_on: date, every: int = 1, account=None, client=None, **fields) -> int:
        response = (client or self.alex).post(
            "/v1/contracts",
            json={
                "account_id": account or self.giro,
                "name": name,
                "amount_cents": cents,
                "every_months": every,
                "due_on": due_on.isoformat(),
                **fields,
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]
