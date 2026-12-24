"""What is paid again and again: found in the bookings, followed from payment to payment, expected.

Pure arithmetic without a database. A plan says: this amount, every so many months, next on this
day. Following it assigns the payments that were made; what stays without one is still to come.
Payments drift: prices rise, a weekend moves the day, the electricity bill is never the same.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import median_low

from app.services.bank_days import LAST_OF_MONTH, add_months, bank_day, day_of_month, months_between

INTERVALS = (1, 2, 3, 6, 12)
# So many days after the expected one a payment may still come
GRACE = timedelta(days=7)
# How far a payment of the chain may be from its day; bank holidays alone make up to four days
_REACH = {1: 6, 2: 8, 3: 10, 6: 15, 12: 20}
# So often it must have happened to look regular
_AT_LEAST = {1: 3, 2: 3, 3: 3, 6: 2, 12: 2}
# With a different amount every time it takes one more, unless the category already says "contract"
_AT_LEAST_VARYING = 4
_ALIKE = 0.3
_FEW_CENTS = 300


@dataclass(frozen=True, slots=True)
class Payment:
    id: int
    day: date
    cents: int


@dataclass(frozen=True)
class Plan:
    cents: int
    every: int
    # The next payment, seen from the day on which this was written down
    due_on: date

    def due(self, step: int) -> date:
        return add_months(self.due_on, step * self.every, day_of_month(self.due_on))


@dataclass(frozen=True)
class Change:
    """A price that was the same for a while and then another one."""

    on: date
    before_cents: int
    after_cents: int


def _alike(cents: int, other: int) -> bool:
    low, high = sorted((abs(cents), abs(other)))
    return high - low <= _ALIKE * high


def _nearly(cents: int, other: int) -> bool:
    """On the very day a payment may differ more: the price went up, not somebody else was paid."""
    low, high = sorted((abs(cents), abs(other)))
    return high <= 2 * low or high - low <= _FEW_CENTS


def _usual(cents: Sequence[int]) -> int:
    """What to expect after the last three payments. A bonus month does not change the salary, and
    a price that went up stays up; an amount that is always different is best met in the middle."""
    latest = cents[-3:]
    varies = len(latest) == 3 and len(set(latest)) == 3
    return median_low(latest) if varies or latest[-1] > 0 else latest[-1]


@dataclass
class Track:
    """A plan and the payments that were made for it."""

    plan: Plan
    paid: dict[int, Payment] = field(default_factory=dict)
    # On a weekend it is there the bank day before (a salary), not the one after (debits, standing orders)
    early: bool = False

    @property
    def payments(self) -> list[Payment]:
        return [self.paid[step] for step in sorted(self.paid)]

    @property
    def cents(self) -> int:
        """The amount to expect. What was typed in counts until the next payment has come."""
        if not any(step >= 0 for step in self.paid):
            return self.plan.cents
        return _usual([payment.cents for payment in self.payments])

    @property
    def change(self) -> Change | None:
        """The last payment had another amount than the two before it."""
        latest = self.payments[-3:]
        if len(latest) < 3 or latest[2].cents > 0 or latest[0].cents != latest[1].cents:
            return None
        if latest[1].cents == latest[2].cents:
            return None
        return Change(latest[2].day, latest[1].cents, latest[2].cents)

    def _shift(self) -> timedelta:
        """Days by which the payments of late come later (or earlier) than agreed."""
        steps = [step for step in sorted(self.paid) if step >= 0][-3:]
        if len(steps) < 2:
            return timedelta()
        days = median_low([(self.paid[step].day - self._booked(self.plan.due(step))).days for step in steps])
        return timedelta(days=days) if abs(days) > 4 else timedelta()

    def _booked(self, due: date) -> date:
        return bank_day(due, before=self.early)

    def _open(self) -> Iterator[tuple[int, date]]:
        """Steps without a payment, later than the last one that was made."""
        shift = self._shift()
        step = max(max(self.paid, default=-1) + 1, 0)
        while True:
            yield step, self._booked(self.plan.due(step) + shift)
            step += 1

    def missed(self, known: date) -> int:
        """How many payments in a row did not come, as far as the bookings are known."""
        if not self.paid:
            return 0
        count = 0
        for _, day in self._open():
            if day + GRACE >= known:
                return count
            count += 1
        return count

    @property
    def rests(self) -> int:
        """So many missed payments mean that it has probably ended."""
        return 1 if self.plan.every == 12 else 2

    def _ahead(self, known: date, late: bool) -> Iterator[tuple[int, date]]:
        """Steps still to come. One that is a few days late is among them, unless it cannot be: there is
        no payment to go by, or (`late` False) the balance is newer than the bookings and contains it."""
        grace = GRACE if self.paid and late else timedelta()
        return ((step, day) for step, day in self._open() if day + grace > known)

    def coming(
        self, known: date, until: date, ends_on: date | None = None, *, late: bool = True
    ) -> list[tuple[date, int]]:
        """Payments still expected up to and including `until`; `known` is the last day whose bookings are here.

        One that is late is expected for tomorrow."""
        found = []
        for step, day in self._ahead(known, late):
            if day > until or (ends_on is not None and self.plan.due(step) > ends_on):
                return found
            found.append((max(day, known + timedelta(days=1)), self.cents))
        return found

    def next_due(self, known: date, *, late: bool = True) -> date:
        """The day agreed for the next payment; it is booked on the next bank day (see `coming`)."""
        return self.plan.due(next(self._ahead(known, late))[0])

    def next(self, known: date, ends_on: date | None = None, *, late: bool = True) -> date | None:
        far = add_months(known, 2 * self.plan.every + 1)
        coming = self.coming(known, max(far, self.plan.due_on + timedelta(days=31)), ends_on, late=late)
        return coming[0][0] if coming else None

    def set_aside(self, known: date, today: date, *, late: bool = True) -> int:
        """What should be there by now for the next payment, if every month puts aside the same.

        The month after a payment already saves for the next one, so the last month has it all."""
        step = next(self._ahead(known, late))[0]
        months = months_between(self.plan.due(step - 1), today) + 1
        share = min(max(months, 0), self.plan.every)
        return round(abs(self.cents) * share / self.plan.every)


def _closest(
    payments: Sequence[Payment], due: date, cents: int, reach: int, others: Sequence[int], strict: bool
) -> Payment | None:
    best, rank = None, (0, 0)
    for payment in payments:
        apart = abs((payment.day - due).days)
        if apart > reach:
            continue
        fits = _alike(payment.cents, cents) or (not strict and apart <= 6 and _nearly(payment.cents, cents))
        if not fits or any(abs(other - payment.cents) < abs(cents - payment.cents) for other in others):
            continue
        own = (abs(payment.cents - cents), apart)
        if best is None or own < rank:
            best, rank = payment, own
    return best


def follow(plan: Plan, payments: Sequence[Payment], others: Sequence[int] = (), *, early: bool = False) -> Track:
    """Assign payments of the payee (same direction, sorted by day) to the days they were due.

    `others`: amounts of further plans with the same payee, which take what is closer to them."""
    track = Track(plan, early=early)
    if not payments:
        return track
    reach = timedelta(days=min(15 * plan.every, 45))
    first, last = payments[0].day - reach, payments[-1].day + reach
    rest = list(payments)
    # Onwards from the day it was written down, and back from there
    for direction, step in ((1, 0), (-1, -1)):
        cents = plan.cents
        while plan.due(step) <= last if direction == 1 else plan.due(step) >= first:
            found = _closest(rest, plan.due(step), cents, reach.days, others, strict=False)
            if found is not None:
                track.paid[step] = found
                rest.remove(found)
                cents = found.cents
            step += direction
    return track


@dataclass(frozen=True)
class Found:
    plan: Plan
    payments: tuple[Payment, ...]


def _chain(start: Payment, payments: Sequence[Payment], every: int) -> list[Payment]:
    """From the latest payment back, until one is missing. A salary may be far higher once a year."""
    chain, step, strict = [start], 1, start.cents < 0
    while True:
        due = add_months(start.day, -step * every)
        found = _closest([p for p in payments if p not in chain], due, chain[-1].cents, _REACH[every], (), strict)
        if found is None:
            return chain
        chain.append(found)
        step += 1


def _due_day(chain: Sequence[Payment], every: int) -> date:
    """The day the latest payment was due: the most common one, since only bank holidays move it."""
    latest = chain[0]
    if all(add_months(p.day, 0, LAST_OF_MONTH) - p.day <= timedelta(days=3) for p in chain):
        return add_months(latest.day, 0, LAST_OF_MONTH)
    apart = [(p.day - add_months(latest.day, -step * every)).days for step, p in enumerate(chain)]
    most = max(apart.count(days) for days in apart)
    common = [days for days in apart if apart.count(days) == most]
    return latest.day + timedelta(days=max(common) if latest.cents > 0 else min(common))


def _regular(chain: Sequence[Payment], every: int, rest: Sequence[Payment], contract_like: bool | None) -> bool:
    """Often enough, and not just one of many purchases that happen to be a month apart.

    `contract_like`: whether the category speaks for a contract; None if there is none."""
    same = len({payment.cents for payment in chain[:3]}) == 1
    least = _AT_LEAST[every]
    if not same:
        if contract_like is False or (contract_like is None and every > 1):
            return False
        if contract_like is None:
            least = _AT_LEAST_VARYING
    if len(chain) < least:
        return False
    # Two contracts of the same price are paid on the same day; they do not disturb each other
    own = {(payment.day, payment.cents) for payment in chain}
    first, last = chain[-1].day, chain[0].day
    between = [
        p for p in rest if (p.day, p.cents) not in own and first <= p.day <= last and _alike(p.cents, chain[0].cents)
    ]
    return 3 * len(between) <= len(chain)


def find(payments: Sequence[Payment], known: date, contract_like: bool | None) -> list[Found]:
    """Regular payments among those of one payee, all in the same direction and sorted by day."""
    rest, found = list(payments), []
    for every in INTERVALS:
        running = timedelta(days=_REACH[every]) + GRACE
        for start in reversed(payments):
            if start not in rest:
                continue
            if add_months(start.day, every) + running < known:
                break
            chain = _chain(start, rest, every)
            if not _regular(chain, every, rest, contract_like):
                continue
            rest = [payment for payment in rest if payment not in chain]
            due = _due_day(chain, every)
            plan = Plan(_usual([p.cents for p in reversed(chain)]), every, add_months(due, every, day_of_month(due)))
            found.append(Found(plan, tuple(reversed(chain))))
    return found
