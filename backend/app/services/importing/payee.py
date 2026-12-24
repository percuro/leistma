"""Who was paid, in a form that is the same every time.

"REWE Markt GmbH-Zw.Nr 4711//Berlin/DE" and "REWE SAGT DANKE. 40123" are both "rewe". Only for
recognising: what the bank wrote stays as it is.
"""

import hashlib
import re
from datetime import date

_THROUGH_PAYPAL = re.compile(r"einkauf bei\s+(.+?)(?:,|\s{2}|$)", re.IGNORECASE)
_BREAKS = re.compile(r"[\s,;:/()\[\]*_]+")
# Legal forms and the courtesies of cash registers
_NOISE = frozenset(
    "gmbh ag se kg kgaa ohg ug mbh co cie inc ltd llc sarl s.a.r.l bv b.v nv spa ev e.v eg ek e.k sagt danke zw nr "
    "zw.nr gmbh-zw.nr filiale fil markt vielen dank fuer für ihren einkauf und der die das & sepa lastschrift "
    "se&co kg-zw.nr eur".split()
)
_KEY_WORDS = 3


def words(text: str) -> list[str]:
    """The words of a name that say who it is."""
    # "//Berlin/DE" is the place of the register
    parts = _BREAKS.split(text.split("//", 1)[0].casefold())
    found = []
    for part in parts:
        word = part.strip(".-+'\"!")
        # A number is a branch, a register or a customer; "1&1", "o2" and "c&a" are names
        if sum(char.isdigit() for char in word) > 2 or word.isdigit():
            continue
        if len(word) > 1 and word not in _NOISE:
            found.append(word)
    return found


def shop(counterparty: str, purpose: str) -> str:
    """The shop behind a payment service, otherwise the counterparty itself."""
    if "paypal" in counterparty.casefold():
        named = _THROUGH_PAYPAL.search(purpose)
        return named[1] if named else ""
    return counterparty


def payee_key(counterparty: str, purpose: str) -> str:
    """Empty when nothing is left that could be recognised."""
    found = words(shop(counterparty, purpose))[:_KEY_WORDS]
    if not found and "paypal" in counterparty.casefold():
        # Without the shop, all payments through PayPal would look like one payee
        return ""
    return " ".join(found)[:80]


def _plain(text: str) -> str:
    return re.sub(r"[\W_]+", "", text).casefold()


def fingerprint(day: date, amount_cents: int, counterparty: str, purpose: str) -> str:
    """The same booking in two files of the same bank has the same one, however the texts are spaced."""
    parts = (day.isoformat(), str(amount_cents), _plain(counterparty), _plain(purpose))
    return hashlib.sha256("|".join(parts).encode()).hexdigest()
