"""Which push notifications go to whom, and when.

Reminders come from a loop in the app (see app/web.py) that calls ``run_due`` once a minute;
``sent_notifications`` remembers what went out, so a restart never repeats one.

Once a day, at the hour each person sets on the clock of the instance's time zone, what
``reminders.due`` names for them goes out, each occasion only once. A run that missed the hour
(a restart) catches up within WINDOW_HOURS. The day is marked as done even when there was
nothing to say, so something that comes up later that day waits for the next one.
"""

import json
import logging
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

from fastapi import BackgroundTasks
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_default_timezone_name, get_push_settings, get_zone
from app.db.database import SessionLocal
from app.models.push import PushSubscription, SentNotification
from app.models.user import User, UserSession
from app.schemas.notifications import NotifySettings
from app.services import push, reminders
from app.services.mail_texts import pick_locale
from app.services.push import Message, Target

logger = logging.getLogger(__name__)

# Longer than a year: a notice period that comes round yearly must not be named twice
KEEP_SENT = timedelta(days=400)
# A reminder still goes out this many hours after its hour (after a restart), not later
WINDOW_HOURS = 3


def settings_of(user: User) -> NotifySettings:
    if not user.notify:
        return NotifySettings()
    try:
        return NotifySettings.model_validate_json(user.notify)
    except ValueError:
        return NotifySettings()


def store_settings(db: Session, user: User, settings: NotifySettings) -> None:
    user.notify = settings.model_dump_json()
    db.commit()


def naive_utc(now: datetime) -> datetime:
    return now.astimezone(UTC).replace(tzinfo=None) if now.tzinfo else now


# --- Texts --------------------------------------------------------------------


def _test_text(locale: str) -> tuple[str, str]:
    if locale == "de":
        return "Benachrichtigungen funktionieren", "So sehen Erinnerungen auf diesem Gerät aus."
    return "Notifications work", "This is how reminders look on this device."


# --- Recipients ---------------------------------------------------------------


def _subscriptions(db: Session, user_ids: list[int], now: datetime) -> dict[int, list[PushSubscription]]:
    """Subscriptions of logins that are still valid."""
    if not user_ids:
        return {}
    rows = db.scalars(
        select(PushSubscription)
        .join(UserSession, UserSession.id == PushSubscription.session_id)
        .where(PushSubscription.user_id.in_(user_ids), UserSession.expires_at > naive_utc(now))
    )
    found: dict[int, list[PushSubscription]] = {}
    for row in rows:
        found.setdefault(row.user_id, []).append(row)
    return found


def _messages(
    subscriptions: dict[int, list[PushSubscription]], user: User, build: Callable[[str], Message]
) -> list[tuple[Target, Message]]:
    return [
        (push.target_of(subscription), build(pick_locale(user.locale, subscription.locale)))
        for subscription in subscriptions.get(user.id, [])
    ]


def deliver_later(background: BackgroundTasks, db: Session, items: list[tuple[Target, Message]]) -> None:
    if not items:
        return
    bind = db.get_bind()

    def run() -> None:
        with Session(bind=bind) as session:
            push.deliver(session, items)

    background.add_task(run)


# --- Events -------------------------------------------------------------------


def push_test_items(db: Session, user: User, session_id: int, now: datetime) -> list[tuple[Target, Message]]:
    """A test message to this device only."""
    subscriptions = [s for s in _subscriptions(db, [user.id], now).get(user.id, []) if s.session_id == session_id]
    items = []
    for subscription in subscriptions:
        title, body = _test_text(pick_locale(user.locale, subscription.locale))
        items.append((push.target_of(subscription), Message(title, body, "/profile", "test")))
    return items


# --- Reminders ----------------------------------------------------------------


def _claim(db: Session, user_id: int, kind: str, ref_id: int, now: datetime) -> bool:
    """Mark a reminder as sent (at ``now``, the clock of the run); False if it was sent before."""
    exists = db.scalar(
        select(SentNotification.id).where(
            SentNotification.user_id == user_id, SentNotification.kind == kind, SentNotification.ref_id == ref_id
        )
    )
    if exists is not None:
        return False
    db.add(SentNotification(user_id=user_id, kind=kind, ref_id=ref_id, created_at=naive_utc(now)))
    # The session does not autoflush: an occasion named twice in one round must be seen here
    db.flush()
    return True


def _window_day(local: datetime, hour: int) -> date | None:
    """The day whose reminder at ``hour`` is due at ``local``, or None outside its window."""
    since = (local.hour - hour) % 24
    if since >= WINDOW_HOURS:
        return None
    return (local - timedelta(hours=since)).date()


def _reminders_for(
    db: Session,
    user: User,
    subscriptions: dict[int, list[PushSubscription]],
    local: datetime,
    now: datetime,
) -> list[tuple[Target, Message]]:
    """The reminders that are due now for one person."""
    settings = settings_of(user)
    day = _window_day(local, settings.hour)
    # Marked first: what counts is what was due at the hour, also when that was nothing
    if day is None or not _claim(db, user.id, f"day:{day.isoformat()}", 0, now):
        return []
    items: list[tuple[Target, Message]] = []
    for reminder in reminders.due(db, user, day):
        if not getattr(settings, reminder.switch) or not _claim(db, user.id, reminder.kind, reminder.ref_id, now):
            continue

        def build(locale: str, reminder=reminder) -> Message:
            title, body = reminder.texts[locale]
            # Two contracts stay two messages; the later word on one contract replaces the earlier
            return Message(title, body, reminder.url, f"{reminder.switch}-{reminder.ref_id}")

        items += _messages(subscriptions, user, build)
    return items


def run_due(db: Session, now: datetime) -> list[tuple[Target, Message]]:
    """Reminders that are due now; claims them (commits) and returns what to send. Also forgets
    what was sent long ago."""
    if get_push_settings() is None:
        return []
    now = naive_utc(now)
    items: list[tuple[Target, Message]] = []
    user_ids = list(
        db.scalars(
            select(PushSubscription.user_id)
            .join(UserSession, UserSession.id == PushSubscription.session_id)
            .where(UserSession.expires_at > now)
            .distinct()
        )
    )
    if user_ids:
        subscriptions = _subscriptions(db, user_ids, now)
        local = now.replace(tzinfo=UTC).astimezone(get_zone(get_default_timezone_name()))
        users = db.scalars(
            select(User)
            .where(User.id.in_(user_ids), User.is_active.is_(True), User.deleted_at.is_(None))
            .order_by(User.id)
        ).all()
        for user in users:
            try:
                items += _reminders_for(db, user, subscriptions, local, now)
            except Exception:
                logger.exception("Reminders for account %s failed", user.id)
    db.execute(delete(SentNotification).where(SentNotification.created_at < now - KEEP_SENT))
    db.commit()
    return items


def run_scheduled() -> None:
    """One round of the reminder loop, with its own database session."""
    with SessionLocal() as db:
        items = run_due(db, datetime.now(UTC))
        if items:
            push.deliver(db, items)


def export_rows(db: Session, user: User) -> dict:
    """For "my data": the settings and which devices receive notifications."""
    rows = db.scalars(select(PushSubscription).where(PushSubscription.user_id == user.id))
    return {
        "settings": json.loads(settings_of(user).model_dump_json()),
        "devices": [
            {
                "created_at": row.created_at.isoformat(),
                "last_success_at": row.last_success_at.isoformat() if row.last_success_at else None,
                "push_service": row.endpoint.split("/")[2],
            }
            for row in rows
        ],
    }
