"""Talks to teilma: what a key is for, and entering an expense.

The address is the operator's (app.config.get_teilma), never one a person typed. No error text from
teilma or from httpx reaches the browser.
"""

import json
import logging
import re
import time
from dataclasses import dataclass
from datetime import date, datetime

import httpx
from pydantic import BaseModel, Field, ValidationError

from app import __version__
from app.config import APP_NAME, TeilmaSettings

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 8
MAX_ANSWER_BYTES = 64 * 1024
# Where an expense is in teilma; it becomes part of a link
_PATH = re.compile(r"/g/\d{1,18}/entries/\d{1,18}")


class NotReached(Exception):
    """teilma did not get it: no connection, or the address leads elsewhere."""


class NoAnswer(Exception):
    """It was sent, but what became of it is not known."""


@dataclass
class Refused(Exception):
    status: int
    code: str


class KeyInfo(BaseModel):
    scope: str
    display_name: str = Field(min_length=1, max_length=80)
    group_id: int | None
    group_name: str | None = Field(max_length=80)
    currency: str | None = Field(pattern=r"^[A-Z]{3}$")
    expires_at: datetime | None


class Entered(BaseModel):
    path: str = Field(max_length=80)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    my_share_cents: int = Field(ge=0, le=10**12)


def _client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_SECONDS, follow_redirects=False)


def _request(teilma: TeilmaSettings, key: str, method: str, path: str, body: dict | None, headers: dict) -> object:
    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "User-Agent": f"{APP_NAME}/{__version__}",
        **headers,
    }
    until = time.monotonic() + TIMEOUT_SECONDS
    try:
        with (
            _client() as client,
            client.stream(method, f"{teilma.internal_url}/api/v1{path}", json=body, headers=headers) as response,
        ):
            data = b""
            for chunk in response.iter_bytes():
                data += chunk
                if len(data) > MAX_ANSWER_BYTES or time.monotonic() > until:
                    raise NoAnswer
    except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
        logger.warning("teilma is not reachable: %s", type(exc).__name__)
        raise NotReached from exc
    except httpx.HTTPError as exc:
        logger.warning("teilma did not answer: %s", type(exc).__name__)
        raise NoAnswer from exc
    status = response.status_code
    if 300 <= status < 400:
        logger.warning("TEILMA_INTERNAL_URL or TEILMA_URL leads elsewhere (HTTP %s)", status)
        raise NotReached
    try:
        answer = json.loads(data)
    except ValueError:
        answer = None
    if 400 <= status < 500:
        detail = answer.get("detail") if isinstance(answer, dict) else None
        code = detail.get("code") if isinstance(detail, dict) else None
        logger.info("teilma refused: HTTP %s", status)
        raise Refused(status, code if isinstance(code, str) else "")
    if status not in (200, 201):
        logger.warning("teilma answered with HTTP %s", status)
        raise NoAnswer
    return answer


def read_key(teilma: TeilmaSettings, key: str) -> KeyInfo:
    answer = _request(teilma, key, "GET", "/key", None, {})
    try:
        return KeyInfo.model_validate(answer)
    except ValidationError as exc:
        logger.warning("teilma's answer about a key was not understood")
        raise NoAnswer from exc


def enter_expense(
    teilma: TeilmaSettings, key: str, *, title: str, day: date, amount_cents: int, request_key: str
) -> Entered:
    body = {"title": title, "date": day.isoformat(), "amount_cents": amount_cents, "currency": "EUR"}
    answer = _request(teilma, key, "POST", "/key/expenses", body, {"Idempotency-Key": request_key})
    try:
        entered = Entered.model_validate(answer)
    except ValidationError as exc:
        logger.warning("teilma's answer about an expense was not understood")
        raise NoAnswer from exc
    if not _PATH.fullmatch(entered.path):
        logger.warning("teilma named a place that is not an expense")
        raise NoAnswer
    return entered
