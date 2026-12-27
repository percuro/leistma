"""Stands in for teilma in the end-to-end tests: fixed groups, standard library only.

    python3 e2e/stubs/teilma.py [port]

Answers GET /api/v1/key and POST /api/v1/key/expenses like the real app. An expense whose title contains
"Funkloch" is entered, but the first answer gets lost: the connection closes without one. What arrived can
be read under /_e2e/<title>, to see that it is there once and that nothing else was sent.
"""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

GROUPS = {
    "ak_e2e-shared-flat-000001": (3, "WG Lindengasse", "EUR"),
    "ak_e2e-shared-trip-000002": (4, "Schweden", "SEK"),
}
FOR_BALANCE = "ak_e2e-shared-balance-003"
lock = threading.Lock()
entered: dict[str, dict] = {}


class Handler(BaseHTTPRequestHandler):
    def answer(self, status: int, body: object) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def refuse(self, status: int, code: str) -> None:
        self.answer(status, {"detail": {"code": code, "params": {}, "message": code}})

    def key(self) -> str:
        return self.headers.get("Authorization", "").removeprefix("Bearer ")

    def do_GET(self) -> None:
        if self.path.startswith("/_e2e/"):
            title = unquote(self.path.removeprefix("/_e2e/"))
            return self.answer(200, [sent for sent in entered.values() if sent["body"].get("title") == title])
        if self.path != "/api/v1/key":
            return self.refuse(404, "not_found")
        about = {"label": "leistma", "display_name": "Erika", "expires_at": None}
        if self.key() == FOR_BALANCE:
            return self.answer(200, about | {"scope": "balance", "group_id": None, "group_name": None, "currency": None})
        if self.key() not in GROUPS:
            return self.refuse(401, "token_invalid")
        number, name, currency = GROUPS[self.key()]
        self.answer(200, about | {"scope": "expenses", "group_id": number, "group_name": name, "currency": currency})

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        if self.path != "/api/v1/key/expenses" or self.key() not in GROUPS:
            return self.refuse(401, "token_invalid")
        number, name, currency = GROUPS[self.key()]
        once = self.headers["Idempotency-Key"]
        with lock:
            known = once in entered
            entered.setdefault(once, {"group": name, "body": body})
            entry = list(entered).index(once) + 1
        if not known and "Funkloch" in body["title"]:
            self.close_connection = True
            return None
        total = body["amount_cents"] * (11 if currency == "SEK" else 1)
        path = f"/g/{number}/entries/{entry}"
        shares = {"group_name": name, "currency": currency, "total_cents": total, "my_share_cents": total // 2}
        self.answer(200 if known else 201, {"id": entry, "path": path} | shares)

    def log_message(self, *_: object) -> None:
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5611
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
