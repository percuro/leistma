#!/usr/bin/env python3
"""What do one's own banks give through Enable Banking?

Asks once and writes down the *shape* of each answer: field names and types, how many bookings, how
far back, how often a field is filled. Never values: the report names no person, no account number,
no amount and no purpose, so it can be read and shared.

    python3 bank_probe.py banks         which German banks are there, and on what terms? (no consent)
    python3 bank_probe.py link DKB      give consent at the bank, then fetch at once
    python3 bank_probe.py ask DKB       fetch again, a day later: are the references still the same?
    python3 bank_probe.py forget        withdraw every consent and delete the answers
    python3 bank_probe.py --selftest    check everything against a stand-in, no network

The key:      ~/.config/leistma/<application id>.pem   (chmod 600; the file keeps the name it was
              downloaded with). It signs a pass that is good for an hour and never leaves the machine.
The reports:  ~/.cache/leistma/probe/report-*.md
The answers:  ~/.cache/leistma/probe/raw/   (the real data, readable by the owner only; outside any
              synced folder; `forget` deletes them)

It reads only: the consent covers balances and bookings and ends after ten days. Standard library
plus the `openssl` program for the signature. API: https://enablebanking.com/docs/api/reference/
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

BASE = "https://api.enablebanking.com"
KEY_DIR = Path.home() / ".config" / "leistma"
OUT = Path.home() / ".cache" / "leistma" / "probe"
COUNTRY = "DE"
WANTED = ("DKB", "N26", "Trade Republic")
CONSENT_DAYS = 10
PAUSE_SECONDS = 1.0
MAX_PAGES = 60
# Values of these keys are kinds from a fixed list, nothing about a person; the report may name them
NAMED_VALUES = {
    "status",
    "balance_type",
    "credit_debit_indicator",
    "cash_account_type",
    "usage",
    "psu_status",
    "currency",
    "scheme_name",
    "code",
    "sub_code",
}
KIND = re.compile(r"^[A-Za-z_ -]{1,30}$")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_MOMENT = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")
NUMBER = re.compile(r"^-?\d+(\.\d+)?$")


# ---- The shape of an answer ----


def shape(value: object, key: str = "", depth: int = 0) -> object:
    """The structure of an answer without its values."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        if not value.strip():
            return "str (empty)"
        if key in NAMED_VALUES and KIND.match(value):
            return f"str = {value!r}"
        if ISO_DATE.match(value):
            return "date"
        if ISO_MOMENT.match(value):
            return "datetime"
        return "str (a number)" if NUMBER.match(value) else "str"
    if depth >= 8:
        return "…"
    if isinstance(value, list):
        if not value:
            return ["(empty)"]
        merged: object = None
        for item in value:
            merged = merge(merged, shape(item, key, depth + 1))
        return [f"({len(value)} entries)", merged]
    if isinstance(value, dict):
        return {str(k): shape(v, str(k), depth + 1) for k, v in value.items()}
    return type(value).__name__


def merge(a: object, b: object) -> object:
    """Two shapes of entries of the same list: every field that occurs, with every type it had."""
    if a is None or a == "null":
        return b if a is None or not isinstance(b, str) else join(a, b)
    if isinstance(a, dict) and isinstance(b, dict):
        return {k: merge(a.get(k), b[k]) if k in b else a[k] for k in list(a) + [k for k in b if k not in a]}
    if isinstance(a, list) and isinstance(b, list):
        if len(a) == 2 and len(b) == 2:
            return ["(some entries)" if a[0] != b[0] else a[0], merge(a[1], b[1])]
        return a if len(a) >= len(b) else b
    if isinstance(a, str) and isinstance(b, str):
        return join(a, b)
    return a


def join(a: str, b: str) -> str:
    return " | ".join(sorted(set(a.split(" | ")) | set(b.split(" | "))))


def tree(value: object, indent: int = 0) -> list[str]:
    pad = "  " * indent
    if isinstance(value, dict):
        lines = []
        for k, v in value.items():
            if isinstance(v, (dict, list)):
                lines.append(f"{pad}{k}:")
                lines.extend(tree(v, indent + 1))
            else:
                lines.append(f"{pad}{k}: {v}")
        return lines or [f"{pad}(no fields)"]
    if isinstance(value, list):
        if len(value) == 1:
            return [f"{pad}{value[0]}"]
        return [f"{pad}list {value[0]}, each:", *tree(value[1], indent + 1)]
    return [f"{pad}{value}"]


# ---- What counts for the import: which fields can be relied on ----


def text_of(booking: dict) -> str:
    return " ".join(str(line) for line in booking.get("remittance_information") or []).strip()


def counterparty(booking: dict) -> tuple[dict, dict]:
    """The other side: the creditor of a debit, the debtor of a credit."""
    side = "creditor" if booking.get("credit_debit_indicator") == "DBIT" else "debtor"
    return booking.get(side) or {}, booking.get(f"{side}_account") or {}


def content(booking: dict) -> tuple:
    amount = booking.get("transaction_amount") or {}
    name = counterparty(booking)[0].get("name")
    return (
        booking.get("booking_date"),
        amount.get("amount"),
        amount.get("currency"),
        booking.get("credit_debit_indicator"),
        name,
        text_of(booking),
    )


def facts(bookings: list[dict], pages: int, today: date) -> list[str]:
    if not bookings:
        return ["no bookings"]
    booked = [b for b in bookings if b.get("status") == "BOOK"]
    total = len(bookings)

    def share(test) -> str:  # noqa: ANN001
        hits = sum(1 for b in bookings if test(b))
        return f"{hits} of {total}"

    dates = sorted(d for b in bookings if (d := b.get("booking_date")))
    references = Counter(b["entry_reference"] for b in booked if b.get("entry_reference"))
    alike = Counter(content(b) for b in booked)
    lines = [
        f"bookings: {total} on {pages} page(s)",
        "status: " + ", ".join(f"{k} {n}" for k, n in sorted(Counter(str(b.get("status")) for b in bookings).items())),
        f"oldest booking: {(today - date.fromisoformat(dates[0][:10])).days} days ago"
        if dates
        else "no booking date at all",
        f"with booking date: {share(lambda b: b.get('booking_date'))}",
        f"with value date: {share(lambda b: b.get('value_date'))}",
        f"with entry_reference: {share(lambda b: b.get('entry_reference'))}",
        f"booked, sharing their entry_reference with another: {sum(n for n in references.values() if n > 1)}",
        f"with name of the other side: {share(lambda b: counterparty(b)[0].get('name'))}",
        f"with account of the other side: {share(lambda b: any(counterparty(b)[1].values()))}",
        f"with purpose: {share(text_of)}",
        f"with bank transaction code: {share(lambda b: (b.get('bank_transaction_code') or {}).get('code'))}",
        f"with balance after booking: {share(lambda b: b.get('balance_after_transaction'))}",
        # Really two bookings, or one twice? A rule on content alone would have to guess here
        f"booked, alike in day, amount, name and purpose: {sum(n for n in alike.values() if n > 1)}",
    ]
    return lines


def compare(old: list[dict], new: list[dict]) -> list[str]:
    """Two fetches of the same account: does a booking keep its reference and its content?"""
    old = [b for b in old if b.get("status") == "BOOK" and b.get("booking_date")]
    booked = [b for b in new if b.get("status") == "BOOK" and b.get("booking_date")]
    if not old or not booked:
        return ["nothing to compare"]
    since = max(min(b["booking_date"] for b in old), min(b["booking_date"] for b in booked))
    old = [b for b in old if b["booking_date"] >= since]
    references = {b["entry_reference"]: content(b) for b in booked if b.get("entry_reference")}
    contents = Counter(content(b) for b in booked)
    with_reference = [b for b in old if b.get("entry_reference")]
    found = [b for b in with_reference if b["entry_reference"] in references]
    return [
        f"booked in both spans, earlier fetch: {len(old)}",
        f"reference found again: {len(found)} of {len(with_reference)}",
        f"of these with other content: {sum(1 for b in found if references[b['entry_reference']] != content(b))}",
        f"content found again: {sum((Counter(content(b) for b in old) & contents).values())} of {len(old)}",
    ]


# ---- Key, pass and requests ----


def find_key() -> Path:
    keys = sorted(KEY_DIR.glob("*.pem"))
    if len(keys) != 1:
        sys.exit(f"{len(keys)} keys in {KEY_DIR}, there must be exactly one: <application id>.pem")
    if keys[0].stat().st_mode & 0o077:
        sys.exit(f"The key is readable by others: chmod 600 {keys[0]}")
    return keys[0]


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def signed_pass(key: Path, now: int) -> str:
    head = {"typ": "JWT", "alg": "RS256", "kid": key.stem}
    body = {"iss": "enablebanking.com", "aud": "api.enablebanking.com", "iat": now, "exp": now + 3600}
    signed = ".".join(b64(json.dumps(part, separators=(",", ":")).encode()) for part in (head, body))
    made = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", str(key)], input=signed.encode(), capture_output=True, check=False
    )
    if made.returncode:
        sys.exit("openssl could not sign with this key. Is it the file the browser saved, unchanged?")
    return f"{signed}.{b64(made.stdout)}"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """The pass goes to one address and is not carried on to another."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


class Api:
    def __init__(self, key: Path) -> None:
        self.token = signed_pass(key, int(time.time()))
        self.opener = urllib.request.build_opener(NoRedirect)
        self.results: list[dict] = []

    def call(
        self,
        name: str,
        path: str,
        *,
        params: dict | None = None,
        body: dict | None = None,
        method: str = "",
        keep: str = "",
    ) -> object:
        """One request. `name` goes into the report, `path` with its ids does not."""
        url = BASE + path + (f"?{urllib.parse.urlencode(params)}" if params else "")
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/json", "User-Agent": "bank-probe"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            url,
            method=method or ("POST" if body is not None else "GET"),
            headers=headers,
            data=json.dumps(body).encode() if body is not None else None,
        )
        result: dict = {"name": name}
        started = time.monotonic()
        answer, sent_back = b"", {}
        try:
            with self.opener.open(request, timeout=90) as response:
                answer, sent_back = response.read(), dict(response.headers)
                result["status"] = response.status
        except urllib.error.HTTPError as error:
            answer, sent_back = error.read(), dict(error.headers)
            result["status"] = error.code
        except (urllib.error.URLError, TimeoutError):
            result["status"] = "no answer"
        result["ms"] = round((time.monotonic() - started) * 1000)
        result["limits"] = {k: v for k, v in sent_back.items() if re.search(r"rate|limit|retry|quota", k, re.I)}
        data: object = None
        if answer:
            if keep:
                (OUT / "raw" / f"{keep}.json").write_bytes(answer)
            try:
                data = json.loads(answer)
            except ValueError:
                result["error"] = "not JSON"
        if result["status"] not in (200, 201, 204):
            # Only the code of the error: its text may quote what was asked
            code = data.get("error") if isinstance(data, dict) else None
            result["error"] = (
                code if isinstance(code, str) and re.fullmatch(r"[A-Z_]{3,60}", code) else "without a code"
            )
            data = None
        self.results.append(result)
        print(f"{result['status']}  {result['ms']:>6} ms  {name}  {result.get('error', '')}".rstrip())
        time.sleep(PAUSE_SECONDS)
        return data


# ---- Commands ----


def slug(bank: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", bank.lower()).strip("-")


def write_report(name: str, lines: list[str]) -> None:
    report = OUT / f"report-{name}.md"
    report.write_text("\n".join(lines) + "\n")
    print(f"\nReport: {report}")


def request_table(api: Api) -> list[str]:
    lines = ["| Request | Status | ms | Limit headers |", "|---|---|---|---|"]
    for r in api.results:
        limits = ", ".join(f"{k}: {v}" for k, v in r["limits"].items()) or "–"
        lines.append(f"| {r['name']} | {r['status']} {r.get('error', '')} | {r['ms']} | {limits} |".replace("  ", " "))
    return lines


def all_banks(api: Api) -> list[dict]:
    found = api.call("banks", "/aspsps", params={"country": COUNTRY, "psu_type": "personal"}, keep="banks")
    return found.get("aspsps", []) if isinstance(found, dict) else []


def matching(banks: list[dict], wanted: str) -> list[dict]:
    exact = [b for b in banks if b["name"].lower() == wanted.lower()]
    return exact or [b for b in banks if wanted.lower() in b["name"].lower()]


def show_banks(api: Api) -> None:
    app = api.call("application", "/application")
    if not isinstance(app, dict):
        sys.exit("The application does not answer. Is the key file named after the application id?")
    banks = all_banks(api)
    lines = [
        "# Enable Banking: which banks, on what terms",
        "",
        f"Asked on {date.today().isoformat()}. {len(banks)} banks for private customers in {COUNTRY}.",
        "",
        f"The application: {app.get('environment')}, {'active' if app.get('active') else 'NOT active yet'}.",
        "",
        "| Bank | Consent at most | Ways to sign in | Beta | Headers it wants |",
        "|---|---|---|---|---|",
    ]
    for wanted in WANTED:
        hits = matching(banks, wanted)
        if not hits:
            lines.append(f"| {wanted} | **not listed** | | | |")
        for bank in hits:
            days = (bank.get("maximum_consent_validity") or 0) // 86400
            methods = [m for m in bank.get("auth_methods") or [] if m.get("psu_type", "personal") == "personal"]
            ways = ", ".join(sorted({str(m.get("approach") or m.get("name")) for m in methods}))
            wants = ", ".join(bank.get("required_psu_headers") or []) or "–"
            lines.append(f"| {bank['name']} | {days} days | {ways} | {'yes' if bank.get('beta') else 'no'} | {wants} |")
    print("\n" + "\n".join(lines))
    write_report("banks", lines + ["", *request_table(api)])


def link(api: Api, wanted: str) -> None:
    app = api.call("application", "/application")
    addresses = app.get("redirect_urls") if isinstance(app, dict) else None
    if not addresses:
        sys.exit("The application has no redirect address, or does not answer.")
    if not app.get("active"):
        sys.exit("The application is not active yet: link the accounts in the control panel first.")
    hits = matching(all_banks(api), wanted)
    if len(hits) != 1:
        sys.exit(
            f"{len(hits)} banks match {wanted!r}: "
            + (", ".join(b["name"] for b in hits) or "none")
            + ". Give the exact name."
        )
    bank = hits[0]
    longest = bank.get("maximum_consent_validity") or CONSENT_DAYS * 86400
    until = datetime.now(UTC) + timedelta(seconds=min(CONSENT_DAYS * 86400, longest - 600))
    state = secrets.token_urlsafe(24)
    begun = api.call(
        "consent begun",
        "/auth",
        body={
            "access": {"valid_until": until.isoformat(timespec="seconds"), "balances": True, "transactions": True},
            "aspsp": {"name": bank["name"], "country": bank["country"]},
            "state": state,
            "redirect_url": addresses[0],
            "psu_type": "personal",
            "language": "de",
        },
    )
    if not isinstance(begun, dict) or not begun.get("url"):
        sys.exit("The bank did not begin the consent, see the error above.")
    print(f"\n1. Open this address in the browser and give your consent at {bank['name']}:\n\n   {begun['url']}\n")
    print(f"2. Afterwards the browser goes to {addresses[0]}. That page may well fail to load.")
    came_back = input("   Copy the whole address from the address bar and paste it here: ").strip()
    query = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(came_back).query).items()}
    if not hmac.compare_digest(query.get("state", "").encode(), state.encode()):
        sys.exit("This address does not belong to the consent just begun. Start again.")
    if "code" not in query:
        sys.exit(f"No consent: {query.get('error', 'no reason given')}")
    name = slug(bank["name"])
    # Some of it is shown only once, so it is kept
    session = api.call("consent redeemed", "/sessions", body={"code": query["code"]}, keep=f"session-{name}")
    if not isinstance(session, dict) or not session.get("accounts"):
        sys.exit("No accounts in the consent, see the error above.")
    fetch(api, bank["name"], session)


def fetch(api: Api, bank: str, session: dict) -> None:
    name = slug(bank)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    today = date.today()
    sections: list[str] = []
    for number, account in enumerate(session["accounts"], 1):
        label = f"account {number}"
        if not account.get("uid"):
            sections += [f"## Account {number}", "", "- listed, but the bank does not let it be read", ""]
            continue
        uid = urllib.parse.quote(account["uid"], safe="")
        # The same account in a later consent has another uid and maybe another place in the list
        same = hashlib.sha256(str(account.get("identification_hash") or number).encode()).hexdigest()[:10]
        details = api.call(f"{label}: details", f"/accounts/{uid}/details", keep=f"{name}-{stamp}-{same}-details")
        balances = api.call(f"{label}: balances", f"/accounts/{uid}/balances", keep=f"{name}-{stamp}-{same}-balances")
        bookings, pages, following = [], 0, None
        while pages < MAX_PAGES:
            params = {"strategy": "longest", **({"continuation_key": following} if following else {})}
            page = api.call(f"{label}: bookings, page {pages + 1}", f"/accounts/{uid}/transactions", params=params)
            if not isinstance(page, dict):
                break
            pages += 1
            bookings += page.get("transactions") or []
            following = page.get("continuation_key")
            if not following:
                break
        earlier = sorted((OUT / "raw").glob(f"{name}-*-{same}-bookings.json"))
        (OUT / "raw" / f"{name}-{stamp}-{same}-bookings.json").write_text(json.dumps(bookings))
        sections += [f"## Account {number}", "", *[f"- {line}" for line in facts(bookings, pages, today)], ""]
        if following:
            sections += ["**Not complete:** there were more pages than were fetched.", ""]
        if earlier:
            sections += [
                "Against the fetch before:",
                "",
                *[f"- {line}" for line in compare(json.loads(earlier[-1].read_text()), bookings)],
                "",
            ]
        for title, data in (("Details", details), ("Balances", balances), ("A booking", bookings)):
            if data:
                sections += [f"### {title}", "", "```", *tree(shape(data)), "```", ""]
    head = [
        f"# {bank} through Enable Banking: what it gives",
        "",
        f"Asked on {today.isoformat()}. Shapes and counts only, no values.",
        "",
    ]
    write_report(name, [*head, *request_table(api), "", *sections])
    print(f"Answers (real data): {OUT / 'raw'}")


def ask(api: Api, wanted: str) -> None:
    kept = sorted((OUT / "raw").glob(f"session-*{slug(wanted)}*.json"))
    if len(kept) != 1:
        sys.exit(f"{len(kept)} consents for {wanted!r}. First: bank_probe.py link {wanted!r}")
    session = json.loads(kept[0].read_text())
    fetch(api, (session.get("aspsp") or {}).get("name") or wanted, session)


def forget(api: Api) -> None:
    left = []
    for kept in sorted((OUT / "raw").glob("session-*.json")):
        session = json.loads(kept.read_text()).get("session_id")
        if not session:
            continue
        api.call(
            f"consent withdrawn: {kept.stem.removeprefix('session-')}",
            f"/sessions/{urllib.parse.quote(session, safe='')}",
            method="DELETE",
        )
        # 404: the bank or time has ended it already
        if api.results[-1]["status"] not in (200, 204, 404) and api.results[-1].get("error") != "EXPIRED_SESSION":
            left.append(kept.stem)
    if left:
        sys.exit(f"Not withdrawn: {', '.join(left)}. The answers stay, so that you can try again.")
    shutil.rmtree(OUT / "raw")
    print("Every consent is withdrawn and the answers are deleted. The reports stay.")


def prepare() -> None:
    os.umask(0o077)
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    OUT.chmod(0o700)
    (OUT / "raw").chmod(0o700)


def main(arguments: list[str]) -> None:
    command, name = (arguments + ["", ""])[:2]
    if command == "--selftest":
        return selftest()
    if command not in ("banks", "link", "ask", "forget") or (command in ("link", "ask")) != bool(name):
        sys.exit(__doc__)
    prepare()
    api = Api(find_key())
    if command == "banks":
        return show_banks(api)
    if command == "forget":
        return forget(api)
    return link(api, name) if command == "link" else ask(api, name)


# ---- Selftest: the whole way against a stand-in on this machine ----


def selftest() -> None:
    import builtins
    import contextlib
    import io
    import tempfile
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    global BASE, KEY_DIR, OUT, PAUSE_SECONDS
    secret = [
        "Erika Beispiel",
        "DE02120300000000202051",
        "Baeckerei Sonne",
        "Rechnung 4711",
        "1234.56",
        "17.30",
        "REF-1",
        "uid-one",
        "code-xyz",
        "session-abc",
    ]

    def booking(reference: str | None, amount: str, days: int, **more: object) -> dict:
        return {
            "entry_reference": reference,
            "transaction_amount": {"currency": "EUR", "amount": amount},
            "credit_debit_indicator": "DBIT",
            "status": "BOOK",
            "creditor": {"name": secret[2]},
            "creditor_account": {"iban": secret[1]},
            "remittance_information": [secret[3]],
            "booking_date": (date.today() - timedelta(days=days)).isoformat(),
            **more,
        }

    first = [booking("REF-1", "17.30", 3), booking("REF-2", "17.30", 3), booking(None, "5.00", 400, creditor=None)]
    second = [booking("REF-3", "1.00", 0, status="PDNG"), booking("REF-3", "2.00", 9), booking("REF-3", "3.00", 9)]
    seen: list[str] = []

    class StandIn(BaseHTTPRequestHandler):
        def answer(self, data: object, status: int = 200) -> None:
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            seen.append(f"GET {self.path}")
            tokens.append(self.headers["Authorization"].removeprefix("Bearer "))
            address = urllib.parse.urlsplit(self.path)
            query = urllib.parse.parse_qs(address.query)
            if address.path == "/application":
                return self.answer(
                    {"environment": "PRODUCTION", "active": True, "redirect_urls": ["https://example.org/bank"]}
                )
            if address.path == "/aspsps":
                bank = {
                    "name": "DKB",
                    "country": "DE",
                    "maximum_consent_validity": 15552000,
                    "auth_methods": [{"approach": "REDIRECT"}],
                    "beta": False,
                }
                return self.answer({"aspsps": [bank, {**bank, "name": "Trade Republic"}]})
            if address.path.endswith("/details"):
                return self.answer(
                    {"account_id": {"iban": secret[1]}, "name": secret[0], "usage": "PRIV", "currency": "EUR"}
                )
            if address.path.endswith("/balances"):
                return self.answer({"error": "ASPSP_RATE_LIMIT_EXCEEDED", "message": secret[0]}, 429)
            if "continuation_key" in query:
                return self.answer({"transactions": second, "continuation_key": None})
            return self.answer({"transactions": first, "continuation_key": "next page"})

        def do_POST(self) -> None:  # noqa: N802
            sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append(f"POST {self.path}")
            if self.path == "/auth":
                asked.update(sent)
                return self.answer({"url": "https://bank.example/consent"})
            assert sent == {"code": secret[8]}, sent
            return self.answer({"session_id": secret[9], "aspsp": {"name": "DKB"}, "accounts": accounts})

        def do_DELETE(self) -> None:  # noqa: N802
            seen.append(f"DELETE {self.path}")
            self.answer({"message": "OK"})

        def log_message(self, *args: object) -> None:
            pass

    asked: dict = {}
    accounts = [{"uid": secret[7], "name": secret[0], "identification_hash": "one"}, {"identification_hash": "two"}]
    tokens: list[str] = []
    real_input = builtins.input
    with tempfile.TemporaryDirectory() as folder:
        KEY_DIR, OUT, PAUSE_SECONDS = Path(folder) / "key", Path(folder) / "out", 0
        KEY_DIR.mkdir()
        key = KEY_DIR / "app-id.pem"
        subprocess.run(["openssl", "genrsa", "-out", str(key), "2048"], capture_output=True, check=True)
        subprocess.run(
            ["openssl", "rsa", "-in", str(key), "-pubout", "-out", f"{folder}/public"], capture_output=True, check=True
        )
        server = HTTPServer(("127.0.0.1", 0), StandIn)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        BASE = f"http://127.0.0.1:{server.server_port}"
        printed = io.StringIO()

        def refused(*arguments: str) -> str:
            try:
                main(list(arguments))
            except SystemExit as end:
                return str(end)
            raise AssertionError(f"not refused: {arguments}")

        try:
            with contextlib.redirect_stdout(printed):
                key.chmod(0o644)
                assert "readable by others" in refused("banks")
                key.chmod(0o600)
                main(["banks"])
                assert "none" in refused("link", "N26")
                builtins.input = lambda _: f"https://example.org/bank?code={secret[8]}&state=another"
                assert "does not belong" in refused("link", "DKB")
                builtins.input = lambda _: f"https://example.org/bank?error=access_denied&state={asked['state']}"
                assert "access_denied" in refused("link", "DKB")
                assert not any(line == "POST /sessions" for line in seen), seen
                builtins.input = lambda _: f"https://example.org/bank?code={secret[8]}&state={asked['state']}"
                main(["link", "DKB"])
                once = (OUT / "report-dkb.md").read_text()
                time.sleep(1.1)  # the answers are named after the second
                second[1]["entry_reference"] = "REF-NEW"
                main(["ask", "DKB"])
                again = (OUT / "report-dkb.md").read_text()
                time.sleep(1.1)
                accounts.reverse()
                main(["link", "DKB"])
            anew = (OUT / "report-dkb.md").read_text()
            banks = (OUT / "report-banks.md").read_text()
            modes = {oct(p.stat().st_mode & 0o777) for p in OUT.rglob("*") if p.is_file()}
            with contextlib.redirect_stdout(printed):
                main(["forget"])
            assert not (OUT / "raw").exists() and f"DELETE /sessions/{secret[9]}" in seen
        finally:
            builtins.input = real_input
            server.shutdown()

        signed, _, signature = tokens[0].rpartition(".")
        head, body = (json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))) for part in signed.split("."))
        assert head == {"typ": "JWT", "alg": "RS256", "kid": "app-id"} and body["exp"] - body["iat"] == 3600, (
            head,
            body,
        )
        Path(f"{folder}/signature").write_bytes(base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4)))
        checked = subprocess.run(
            ["openssl", "dgst", "-sha256", "-verify", f"{folder}/public", "-signature", f"{folder}/signature"],
            input=signed.encode(),
            capture_output=True,
            check=False,
        )
        assert checked.returncode == 0, checked

    for text in (once, again, anew, banks, printed.getvalue()):
        for value in secret:
            assert value not in text, f"{value!r} in the text:\n{text}"
    assert modes == {"0o600"}, modes
    assert asked["access"]["balances"] is True and asked["psu_type"] == "personal", asked
    assert datetime.fromisoformat(asked["access"]["valid_until"]) < datetime.now(UTC) + timedelta(
        days=CONSENT_DAYS, minutes=1
    )
    for line in (
        "bookings: 6 on 2 page(s)",
        "status: BOOK 5, PDNG 1",
        "oldest booking: 400 days ago",
        "with entry_reference: 5 of 6",
        "booked, sharing their entry_reference with another: 2",
        "with name of the other side: 5 of 6",
        "booked, alike in day, amount, name and purpose: 2",
        "ASPSP_RATE_LIMIT_EXCEEDED",
        "usage: str = 'PRIV'",
        "amount: str (a number)",
    ):
        assert line in once, f"{line!r} missing in:\n{once}"
    assert "Against the fetch before" not in once and "reference found again: 4 of 4" in again, again
    assert "content found again: 5 of 5" in again and "of these with other content: 1" in again, again
    assert "## Account 2\n\n- listed, but the bank does not let it be read" in once, once
    # A new consent lists the accounts the other way round, and still each is held against itself
    assert "## Account 1\n\n- listed, but" in anew and "reference found again: 4 of 4" in anew, anew
    assert "| N26 | **not listed**" in banks and "| DKB | 180 days | REDIRECT | no |" in banks, banks
    print(once)
    print("ok")


if __name__ == "__main__":
    main(sys.argv[1:])
