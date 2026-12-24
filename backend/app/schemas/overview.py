from datetime import date

from pydantic import BaseModel


class OverviewFree(BaseModel):
    """What the person can still spend until payday, as on the Today page."""

    # Below zero: this much is missing
    cents: int
    per_day_cents: int
    # The next payday; without one the first day of the next month
    until: date
    until_payday: bool
    # The last day the bookings are known for; what came after it is an estimate
    known_on: date


class OverviewDue(BaseModel):
    """A contract that is paid before then."""

    contract_id: int
    name: str
    day: date
    # Below zero: it goes off the account
    cents: int


class OverviewToday(BaseModel):
    """What another app may show of today. Part of the stable API: fields are only ever added."""

    date: date
    # Bookings and gaps that wait for an answer, as in the review list
    to_review: int
    # None: no everyday account has a balance yet
    free: OverviewFree | None
    # From today on, the next one first
    due: list[OverviewDue]
