"""Which category a booking belongs to. All of it happens here on the server, nothing is asked outside.

In this order, and never over a choice made by hand:

1. to or from an account of the household: a transfer; purchases of securities: investing
2. a rule somebody wrote ("always sort this payee there"), the personal ones first
3. what people did before: the same payee sorted by hand at least twice, nearly always alike
4. a short list of well-known names, and of purposes that leave no doubt (services/merchants.py)

Otherwise the booking waits in the review list. A shared account learns only from shared accounts:
what somebody sorts on a private account shows nowhere else.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from app.models.money import (
    BY_HAND,
    BY_LEARNING,
    BY_LIST,
    BY_RULE,
    BY_TRANSFER,
    SHARED,
    Booking,
    MoneyAccount,
    SortingRule,
)
from app.services import categories
from app.services.importing.payee import shop, words
from app.services.merchants import ENDINGS, MERCHANTS, PURPOSES

# How often a payee was sorted by hand, and how alike, until it goes without asking
LEARNED_AFTER = 2
LEARNED_SHARE = 0.8

# At the beginning or the end of a word: "Gehaltszahlung", "Novembergehalt", but no "Belohnung"
_SALARY = re.compile(r"\b(?:lohn|gehalt|bezüge|bezuege|salary|verdienst)|(?:lohn|gehalt|bezüge|bezuege)\b")
_BENEFITS = ("familienkasse", "kindergeld", "elterngeld", "arbeitslosengeld")
# Booking types of Trade Republic (docs/imports.md)
_BY_TYPE = {
    "BUY": categories.INVESTING,
    "SELL": categories.INVESTING,
    "DIVIDEND": categories.RETURNS,
    "DISTRIBUTION": categories.RETURNS,
    "DIVIDEND_EQUIVALENT_PAYMENT": categories.RETURNS,
    "INTEREST_PAYMENT": categories.RETURNS,
    "EARNINGS": "taxes",
    "PRE_DETERMINED_TAX_BASE": "taxes",
    "TAX_OPTIMIZATION": "taxes",
    "CARD_ORDERING_FEE": categories.FEES,
}


def _from_list(booking: Booking) -> str | None:
    if booking.amount_cents == 0:
        return categories.INVESTING
    by_type = _BY_TYPE.get(booking.booking_type)
    if by_type is not None:
        return by_type
    text = f"{booking.counterparty} {booking.purpose}".casefold()
    if booking.amount_cents > 0:
        if any(word in text for word in _BENEFITS):
            return categories.BENEFITS
        if _SALARY.search(booking.purpose.casefold()):
            return categories.SALARY
    found = _look_up(shop(booking.counterparty, booking.purpose), MERCHANTS)
    if found is None and booking.amount_cents < 0:
        found = _look_up(booking.purpose, PURPOSES)
    return found


def contract_category(name: str, incoming: bool) -> str | None:
    """For a contract typed in before its first payment: what its name says ("Hausratversicherung")."""
    if incoming:
        text = name.casefold()
        return categories.BENEFITS if any(word in text for word in _BENEFITS) else _salary(text)
    found = _look_up(name, MERCHANTS) or _look_up(name, PURPOSES)
    return found or next((category for part in words(name) for end, category in ENDINGS if part.endswith(end)), None)


def _salary(text: str) -> str | None:
    return categories.SALARY if _SALARY.search(text) else None


def _look_up(text: str, entries: tuple[tuple[str, str], ...]) -> str | None:
    plain = f" {' '.join(words(text))} "
    return next((category for entry, category in entries if f" {entry} " in plain), None)


def learned_choices(counts: Counter[str]) -> tuple[str | None, bool]:
    """The category a payee was given most often, and whether that is enough to go without asking."""
    if not counts:
        return None, False
    category, most = counts.most_common(1)[0]
    total = counts.total()
    return category, total >= LEARNED_AFTER and most / total >= LEARNED_SHARE


def by_hand(db: Session, accounts: ColumnElement[bool]) -> dict[str, Counter[str]]:
    """How often each payee was sorted where, by hand. All payees at once: they are few."""
    found: dict[str, Counter[str]] = defaultdict(Counter)
    for key, category, count in db.execute(
        select(Booking.payee_key, Booking.category, func.count())
        .join(MoneyAccount, MoneyAccount.id == Booking.account_id)
        .where(
            accounts,
            Booking.category_source == BY_HAND,
            Booking.category.is_not(None),
            Booking.removed_at.is_(None),
            Booking.payee_key != "",
        )
        .group_by(Booking.payee_key, Booking.category)
    ):
        found[key][category] = count
    return found


class Sorter:
    """Sorts the bookings of one account."""

    def __init__(self, db: Session, account: MoneyAccount):
        self.db = db
        self.account = account
        own = MoneyAccount.owner_id == account.owner_id
        # Whose choices count here: never more than everybody who sees the account may know
        self._neighbours = MoneyAccount.visibility == SHARED
        if account.visibility != SHARED:
            self._neighbours = or_(own, self._neighbours)
        # Every account of the household, private ones too: what a partner pays into the shared account
        # is no income. It shows nothing but that the IBAN on the booking belongs to the household.
        self._ibans = set(db.scalars(select(MoneyAccount.iban).where(MoneyAccount.iban.is_not(None)))) - {account.iban}
        rules = select(SortingRule).where(SortingRule.owner_id.is_(None))
        if account.visibility != SHARED:
            rules = select(SortingRule).where(
                or_(SortingRule.owner_id.is_(None), SortingRule.owner_id == account.owner_id)
            )
        # The personal ones first, among them the newest
        self._rules = sorted(db.scalars(rules), key=lambda rule: (rule.owner_id is None, -rule.id))
        self._learned: dict[str, Counter[str]] = {}

    def choices(self, payee_keys: Iterable[str]) -> dict[str, Counter[str]]:
        """How often each payee was sorted where, by hand."""
        missing = {key for key in payee_keys if key and key not in self._learned}
        if missing:
            found = by_hand(self.db, self._neighbours)
            self._learned |= {key: found.get(key, Counter()) for key in missing}
        return self._learned

    def sort(self, bookings: Iterable[Booking]) -> int:
        """Gives a category to what has none by hand; returns how many changed."""
        waiting = [booking for booking in bookings if booking.category_source != BY_HAND]
        learned = self.choices({booking.payee_key for booking in waiting})
        changed = 0
        for booking in waiting:
            category, source = self._decide(booking, learned)
            if (category, source) != (booking.category, booking.category_source):
                booking.category, booking.category_source = category, source
                changed += 1
        return changed

    def _decide(self, booking: Booking, learned: dict[str, Counter[str]]) -> tuple[str | None, str | None]:
        if booking.counterparty_iban and booking.counterparty_iban in self._ibans:
            return categories.TRANSFER, BY_TRANSFER
        text = f"{booking.counterparty} {booking.purpose}".casefold()
        for rule in self._rules:
            if rule.words.casefold() in text:
                return rule.category, BY_RULE
        category, enough = learned_choices(learned.get(booking.payee_key, Counter()))
        if enough:
            return category, BY_LEARNING
        category = _from_list(booking)
        return (category, BY_LIST) if category else (None, None)


def _resort(db: Session, *conditions) -> Counter[int]:
    """Sorts anew whatever was not sorted by hand; returns how many changed in which account."""
    by_account: dict[int, list[Booking]] = defaultdict(list)
    not_by_hand = or_(Booking.category_source.is_(None), Booking.category_source != BY_HAND)
    for booking in db.scalars(select(Booking).where(Booking.removed_at.is_(None), not_by_hand, *conditions)):
        by_account[booking.account_id].append(booking)
    return Counter({key: Sorter(db, db.get(MoneyAccount, key)).sort(bookings) for key, bookings in by_account.items()})


def resort_accounts(db: Session, *conditions: ColumnElement[bool]) -> Counter[int]:
    """After a rule or a visibility changed; the conditions choose the accounts."""
    return _resort(db, Booking.account_id.in_(select(MoneyAccount.id).where(*conditions)))


def resort_payees(db: Session, payee_keys: Iterable[str]) -> Counter[int]:
    """After somebody sorted by hand: other bookings of the same payee may follow, in every account
    that may learn from it."""
    keys = {key for key in payee_keys if key}
    return _resort(db, Booking.payee_key.in_(keys)) if keys else Counter()


def resort_iban(db: Session, *ibans: str | None) -> None:
    """After an account got an IBAN, changed it or went: what is a transfer changes in all accounts."""
    known = {iban for iban in ibans if iban}
    if known:
        _resort(db, Booking.counterparty_iban.in_(known))
