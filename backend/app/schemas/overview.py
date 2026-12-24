from datetime import date

from pydantic import BaseModel


class OverviewToday(BaseModel):
    """What another app may show of today. Part of the stable API: fields are only ever added."""

    date: date
    # Bookings and gaps that wait for an answer, as in the review list
    to_review: int
