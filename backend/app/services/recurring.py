"""What is paid again and again: found in the bookings, followed from payment to payment, expected.

Pure arithmetic without a database. A plan says: this amount, every so many months, next on this
day. Following it assigns the payments that were made; what stays without one is still to come.
Payments drift: prices rise, a weekend moves the day, the electricity bill is never the same.
"""

from bisect import bisect_left, bisect_right
from collections.abc import Collection, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import median_low

from app.services.bank_days import LAST_OF_MONTH, add_months, bank_day, day_of_month, months_between

INTERVALS = (1, 2, 3, 6, 12)
# Instead of an interval: planned for one day, and then never again
ONCE = 0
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
# What was planned once is paid within so many days of its day; to its own payee also later
_ONCE_APART, _ONCE_LATE = 14, 31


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

    @property
    def once(self) -> bool:
        return self.every == ONCE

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
        if self.plan.once:
            if not self.paid:
                yield 0, self._booked(self.plan.due_on)
            return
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
        grace = GRACE if (self.paid or self.plan.once) and late else timedelta()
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
        if self.plan.once:
            return self.plan.due_on
        return self.plan.due(next(self._ahead(known, late))[0])

    def is_over(self, known: date, *, late: bool = True) -> bool:
        """Planned once, and paid or past."""
        return self.plan.once and next(self._ahead(known, late), None) is None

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


class _Calendar:
    """Payments sorted by day. A supermarket has thousands of them: whoever asks for a few days must
    not go through all."""

    def __init__(self, payments: Iterable[Payment]):
        self.payments = list(payments)
        self._days = [payment.day for payment in self.payments]

    def between(self, first: date, last: date) -> Sequence[Payment]:
        return self.payments[bisect_left(self._days, first) : bisect_right(self._days, last)]


def _closest(
    calendar: _Calendar,
    taken: Collection[int],
    due: date,
    cents: int,
    reach: int,
    others: Sequence[int],
    strict: bool,
) -> Payment | None:
    """`taken`: the ids of payments that belong to another day already."""
    best, rank = None, (0, 0)
    for payment in calendar.between(due - timedelta(days=reach), due + timedelta(days=reach)):
        if payment.id in taken:
            continue
        apart = abs((payment.day - due).days)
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
    calendar, taken = _Calendar(payments), set()
    # Onwards from the day it was written down, and back from there
    for direction, step in ((1, 0), (-1, -1)):
        cents = plan.cents
        while plan.due(step) <= last if direction == 1 else plan.due(step) >= first:
            found = _closest(calendar, taken, plan.due(step), cents, reach.days, others, strict=False)
            if found is not None:
                track.paid[step] = found
                taken.add(found.id)
                cents = found.cents
            step += direction
    return track


def follow_once(plan: Plan, payments: Iterable[Payment], same_payee: Collection[int], *, early: bool = False) -> Track:
    """The payment that was planned for one day. Nobody knows its payee beforehand, so the amount says which it was.

    `payments`: all in the same direction; `same_payee`: the ids of those to the payee the plan names."""
    ranks = {}
    for payment in payments:
        off, days = abs(payment.cents - plan.cents), (payment.day - plan.due_on).days
        named = payment.id in same_payee and _alike(payment.cents, plan.cents)
        # Somebody else's name on the bill: then the amount must be the same, to one percent
        if -_ONCE_APART <= days <= (_ONCE_LATE if named else _ONCE_APART) and (named or off * 100 <= abs(plan.cents)):
            ranks[(not named, off, abs(days), payment.id)] = payment
    return Track(plan, {0: ranks[min(ranks)]} if ranks else {}, early)


@dataclass(frozen=True)
class Found:
    plan: Plan
    payments: tuple[Payment, ...]


def _chain(start: Payment, calendar: _Calendar, every: int) -> list[Payment]:
    """From the latest payment back, until one is missing. A salary may be far higher once a year."""
    chain, taken, step, strict = [start], {start.id}, 1, start.cents < 0
    while True:
        due = add_months(start.day, -step * every)
        found = _closest(calendar, taken, due, chain[-1].cents, _REACH[every], (), strict)
        if found is None:
            return chain
        chain.append(found)
        taken.add(found.id)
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


def _too_many(start: Payment, calendar: _Calendar, every: int) -> bool:
    """So many similar payments lately that `_regular` refuses any chain from here: no need to look for one.

    Counted are the days that every chain long enough covers, and allowed is what the longest could bear."""
    least = _AT_LEAST[every]
    longest = months_between(calendar.payments[0].day, start.day) // every + 2
    first = add_months(start.day, -(least - 1) * every) + timedelta(days=_REACH[every])
    alike = set()
    for payment in reversed(calendar.between(first, start.day)):
        if _alike(payment.cents, start.cents):
            alike.add((payment.day, payment.cents))
            if 3 * (len(alike) - least) > longest:
                return True
    return False


def _regular(chain: Sequence[Payment], every: int, calendar: _Calendar, contract_like: bool | None) -> bool:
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
        p for p in calendar.between(first, last) if (p.day, p.cents) not in own and _alike(p.cents, chain[0].cents)
    ]
    return 3 * len(between) <= len(chain)


def find(payments: Sequence[Payment], known: date, contract_like: bool | None) -> list[Found]:
    """Regular payments among those of one payee, all in the same direction and sorted by day."""
    calendar, taken, found = _Calendar(payments), set(), []
    for every in INTERVALS:
        running = timedelta(days=_REACH[every]) + GRACE
        for start in reversed(payments):
            if start.id in taken:
                continue
            if add_months(start.day, every) + running < known:
                break
            if _too_many(start, calendar, every):
                continue
            chain = _chain(start, calendar, every)
            if not _regular(chain, every, calendar, contract_like):
                continue
            taken.update(payment.id for payment in chain)
            calendar = _Calendar(payment for payment in calendar.payments if payment.id not in taken)
            due = _due_day(chain, every)
            plan = Plan(_usual([p.cents for p in reversed(chain)]), every, add_months(due, every, day_of_month(due)))
            found.append(Found(plan, tuple(reversed(chain))))
    return found
