"""Sharing a booking in teilma, the household's app for shared expenses."""

from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class SharingGroupRead(BaseModel):
    """One of the person's groups in teilma; its key is never shown again."""

    id: int
    group_name: str
    currency: str
    # Whose key it is there: this person has then paid
    payer_name: str
    expires_at: datetime | None
    # False: the instance's SECRETS_KEY has changed, the key has to be entered again
    readable: bool


class SharingRead(BaseModel):
    groups: list[SharingGroupRead]


class SharingConnect(BaseModel):
    # Letters, digits, - and _ only: it goes into a header
    key: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^ak_[A-Za-z0-9_-]{20,120}$")]


class ShareBooking(BaseModel):
    # `id` of a SharingGroupRead
    group: int
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    # It has been shared before, and is to be entered another time
    again: bool = False


class SharedRead(BaseModel):
    mine: bool
    by: str
    sent_on: date
    # False: no answer came, it may or may not be there
    arrived: bool
    # Only for the person who shared it
    title: str | None = None
    group_name: str | None = None
    url: str | None = None
    currency: str | None = None
    my_share_cents: int | None = Field(default=None, description="What of it the person bears, in `currency`")
