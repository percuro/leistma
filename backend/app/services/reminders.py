"""What is worth a push message, each at most once.

No amounts and nobody's balance: a message lies on the lock screen for everybody to read.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Literal

from sqlalchemy.orm import Session

from app.models.user import User

# The switches in schemas/notifications.py
Switch = Literal["cancel", "low", "file"]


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


def due(db: Session, user: User, today: date) -> list[Reminder]:
    return []
