"""What is worth a push message, each at most once.

No amounts and nobody's balance: a message lies on the lock screen for everybody to read.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.money import KIND_CASH, FileImport
from app.models.user import User
from app.schemas.planning import AheadNotice
from app.services.outlook_service import Outlook

# The switches in schemas/notifications.py
Switch = Literal["cancel", "low", "file"]

# Before the last day to cancel
_EARLY, _LATE = 30, 7
# Older bookings say too little about what comes
_OLD = timedelta(days=14)
_MONTHS = {
    "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(),
    "en": "January February March April May June July August September October November December".split(),
}


@dataclass(frozen=True)
class Reminder:
    switch: Switch
    # Together they name the occasion, which is reminded of once (models.push.SentNotification)
    kind: str
    ref_id: int
    # Language -> title and body
    texts: Mapping[str, tuple[str, str]]
    # Where a tap leads
    url: str


def _day(day: date, language: str, today: date) -> str:
    """The year only where it is not the one everybody thinks of."""
    month = _MONTHS[language][day.month - 1]
    text = f"{day.day}. {month}" if language == "de" else f"{day.day} {month}"
    return text if day - today < timedelta(days=300) else f"{text} {day.year}"


def due(db: Session, user: User, today: date) -> list[Reminder]:
    outlook = Outlook(db, user, today)
    return [*_to_cancel(outlook, today), *_running_low(outlook, today), *_old_news(outlook, user, today)]


def _to_cancel(outlook: Outlook, today: date) -> Iterator[Reminder]:
    for notice in outlook.notices():
        if notice.kind != "cancel" or notice.day > today + timedelta(days=_EARLY):
            continue
        # Whoever adds the contract a few days before gets one message, not two
        stage = _LATE if notice.day <= today + timedelta(days=_LATE) else _EARLY
        yield Reminder(
            "cancel",
            f"cancel{stage}:{notice.day}",
            notice.contract_id,
            {language: _cancel_text(notice, language, today) for language in _MONTHS},
            f"/fixed?open=contract-{notice.contract_id}",
        )


def _cancel_text(notice: AheadNotice, language: str, today: date) -> tuple[str, str]:
    by, ends = _day(notice.day, language, today), _day(notice.ends_on, language, today)
    after = _day(notice.otherwise, language, today) if notice.otherwise else None
    if language == "de":
        body = f"Sonst läuft der Vertrag bis {after} weiter." if after else f"Dann endet der Vertrag am {ends}."
        return f"{notice.name}: bis {by} kündbar", body
    body = f"Otherwise the contract runs on until {after}." if after else f"The contract then ends on {ends}."
    return f"{notice.name}: cancel by {by}", body


def _running_low(outlook: Outlook, today: date) -> Iterator[Reminder]:
    """Less than nothing (or than the buffer) before the next income, if the bookings are recent."""
    payday, low = outlook.payday, None
    known = min((outlook.book.reach[account.id].known for account in outlook.everyday), default=None)
    if payday is not None and known is not None and today - known <= _OLD:
        low = outlook.low(before=payday)
    if low is None or low.amount_cents >= outlook.settings.buffer_cents:
        return
    yield Reminder(
        "low",
        f"low:{payday}",
        0,
        {
            "de": (
                "Vor dem Gehalt wird es knapp",
                f"In der Übersicht steht, was bis {_day(payday, 'de', today)} noch abgebucht wird.",
            ),
            "en": (
                "It gets tight before payday",
                f"The overview shows what is still due before {_day(payday, 'en', today)}.",
            ),
        },
        "/?open=free",
    )


def _old_news(outlook: Outlook, user: User, today: date) -> Iterator[Reminder]:
    """Accounts of the person: the bookings of those that were kept up with files, the balance of the others."""
    mine = [account.id for account in outlook.everyday if account.owner_id == user.id]
    read = dict(
        outlook.db.execute(
            select(FileImport.account_id, func.max(FileImport.created_at))
            .where(FileImport.account_id.in_(mine), FileImport.undone_at.is_(None))
            .group_by(FileImport.account_id)
        ).all()
    )
    old = []
    for account_id, created_at in read.items():
        known = outlook.book.reach[account_id].known
        # A quiet account: a file was read in the other day, there was only nothing new in it
        if max(known, created_at.date()) < today - _OLD:
            old.append(known)
    if old:
        oldest = min(old)
        yield Reminder(
            "file",
            f"file:{oldest}",
            0,
            {
                "de": ("Zeit für eine neue Datei", f"Die Buchungen reichen bis {_day(oldest, 'de', today)}."),
                "en": ("Time for a new file", f"The bookings go up to {_day(oldest, 'en', today)}."),
            },
            "/bookings",
        )
    typed_in = {
        account.id: outlook.book.reach[account.id].known
        for account in outlook.counted
        if account.id in mine and account.id not in read and account.kind != KIND_CASH
    }
    old = {account_id: known for account_id, known in typed_in.items() if known < today - _OLD}
    if old:
        oldest = min(old.values())
        yield Reminder(
            "file",
            f"balance:{oldest}",
            0,
            {
                "de": ("Zeit für einen neuen Stand", f"Der letzte ist vom {_day(oldest, 'de', today)}."),
                "en": ("Time for a new balance", f"The last one is from {_day(oldest, 'en', today)}."),
            },
            f"/wealth?open=account-{min(old)}" if len(old) == 1 else "/wealth",
        )
