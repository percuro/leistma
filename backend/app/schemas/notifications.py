from pydantic import BaseModel, Field


class NotifySettings(BaseModel):
    """Which reminders an account wants, and when; every one can be switched off.

    The hour is on the clock of the instance's time zone (DEFAULT_TIMEZONE)."""

    hour: int = Field(default=8, ge=0, le=23)
    # A contract whose notice period is about to end
    cancel: bool = True
    # An account that runs low before the salary arrives
    low: bool = True
    # Nothing new from an account for a long while: no file from the bank, no balance typed in
    file: bool = True


class NotificationsRead(BaseModel):
    settings: NotifySettings
    # This device (the current login) receives push notifications
    this_device: bool
    # Devices of the account that receive them
    devices: int


class SubscriptionKeys(BaseModel):
    p256dh: str = Field(min_length=80, max_length=100)
    auth: str = Field(min_length=16, max_length=50)


class PushSubscriptionWrite(BaseModel):
    """What PushSubscription.toJSON() gives in the browser, plus the interface language."""

    endpoint: str = Field(min_length=10, max_length=1000)
    keys: SubscriptionKeys
    locale: str | None = Field(default=None, max_length=5)


class PushSubscriptionDelete(BaseModel):
    endpoint: str = Field(min_length=10, max_length=1000)
