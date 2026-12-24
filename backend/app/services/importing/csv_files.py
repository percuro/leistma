"""CSV files: the layouts of DKB, N26 and Trade Republic, and any other one with a mapping.

A layout is recognised by the names in its header, wherever the header stands and whatever
separates the columns; a new column more or less does no harm.
"""

import csv
import io
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from app.services.importing.types import (
    MAX_ROWS,
    LeftOut,
    Mapping,
    ParsedBalance,
    ParsedBooking,
    ParsedFile,
    ParsedTrade,
    RowError,
    UnknownCsv,
    UnreadableFile,
)
from app.services.importing.values import read_cents, read_day, read_decimal, read_iban, tidy, to_cents

# Banks write a few lines about the account before the header
_LINES_BEFORE_HEADER = 20
_DELIMITERS = (";", ",", "\t")

Row = dict[str, str]


class _Skip(Exception):
    """A line that is no booking, with the reason."""


@dataclass(frozen=True)
class Layout:
    format: str
    bank: str
    needs: frozenset[str]
    read: Callable[[Row, int], ParsedBooking]


def _get(row: Row, *names: str) -> str:
    return next((row[name] for name in names if row.get(name)), "")


# ---------- DKB ----------


def _dkb_status(row: Row) -> None:
    status = _get(row, "status")
    if status and status.casefold() != "gebucht":
        raise _Skip("pending")


def _dkb_giro(row: Row, line: int) -> ParsedBooking:
    _dkb_status(row)
    cents = read_cents(_get(row, "betrag (€)", "betrag"), ",")
    payer, payee = _get(row, "zahlungspflichtige*r"), _get(row, "zahlungsempfänger*in")
    return ParsedBooking(
        line=line,
        booked_on=read_day(_get(row, "buchungsdatum")),
        value_on=_day_or_none(_get(row, "wertstellung")),
        amount_cents=cents,
        counterparty=tidy(payer if cents >= 0 else payee, 200),
        counterparty_iban=read_iban(_get(row, "iban")),
        purpose=tidy(_get(row, "verwendungszweck"), 2000),
        booking_type=tidy(_get(row, "umsatztyp"), 80),
    )


def _dkb_card(row: Row, line: int) -> ParsedBooking:
    _dkb_status(row)
    # The day the card was used comes first; the balance follows the value day
    return ParsedBooking(
        line=line,
        booked_on=read_day(_get(row, "wertstellung", "belegdatum")),
        value_on=_day_or_none(_get(row, "belegdatum")),
        amount_cents=read_cents(_get(row, "betrag (€)", "betrag"), ","),
        counterparty=tidy(_get(row, "beschreibung"), 200),
        purpose=tidy(_get(row, "fremdwährungsbetrag"), 2000),
        booking_type=tidy(_get(row, "umsatztyp"), 80),
    )


# ---------- N26 ----------


def _n26(row: Row, line: int) -> ParsedBooking:
    foreign = _get(row, "original amount", "amount (foreign currency)", "betrag (fremdwährung)")
    currency = _get(row, "original currency", "type foreign currency", "fremdwährung")
    purpose = _get(row, "payment reference", "verwendungszweck")
    if foreign and currency and currency != "EUR":
        purpose = f"{purpose} ({foreign} {currency})"
    return ParsedBooking(
        line=line,
        booked_on=read_day(_get(row, "booking date", "date", "datum")),
        value_on=_day_or_none(_get(row, "value date")),
        amount_cents=read_cents(_get(row, "amount (eur)", "betrag (eur)"), "."),
        counterparty=tidy(_get(row, "partner name", "payee", "empfänger"), 200),
        counterparty_iban=read_iban(_get(row, "partner iban", "account number", "kontonummer")),
        purpose=tidy(purpose, 2000),
        booking_type=tidy(_get(row, "type", "transaction type", "transaktionstyp"), 80),
    )


# ---------- Trade Republic ----------


def _optional(row: Row, name: str) -> int:
    text = _get(row, name)
    return to_cents(read_decimal(text, ".")) if text else 0


def _trade_republic(row: Row, line: int) -> ParsedBooking:
    if _get(row, "currency") not in ("EUR", ""):
        raise RowError("currency")
    # The amount is without fee and tax, which carry their own sign; together they move the balance
    cents = _optional(row, "amount") + _optional(row, "fee") + _optional(row, "tax")
    name = _get(row, "name")
    counterparty = _get(row, "counterparty_name") or name
    kind = _get(row, "type")
    booking = ParsedBooking(
        line=line,
        booked_on=read_day(_get(row, "date") or _get(row, "datetime")[:10]),
        value_on=_day_or_none(_get(row, "value_date")),
        amount_cents=cents,
        counterparty=tidy(counterparty or "Trade Republic", 200),
        counterparty_iban=read_iban(_get(row, "counterparty_iban")),
        purpose=tidy(_get(row, "payment_reference") or _get(row, "description"), 2000),
        booking_type=tidy(kind, 80),
        bank_ref=_get(row, "transaction_id")[:80] or None,
        trade=_trade(row),
    )
    if cents == 0 and booking.trade is None:
        raise _Skip("no_money")
    return booking


def _trade(row: Row) -> ParsedTrade | None:
    """What came into the depot or left it. Dividends name shares too, but none change hands."""
    kind, shares, isin = _get(row, "type"), _get(row, "shares"), _get(row, "symbol")
    if not shares or not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", isin):
        return None
    count = read_decimal(shares, ".")
    if _get(row, "category") == "TRADING":
        count = -abs(count) if kind == "SELL" else abs(count)
    elif _get(row, "category") not in ("CORPORATE_ACTION", "DELIVERY"):
        return None
    if count == 0:
        return None
    return ParsedTrade(isin=isin, name=tidy(_get(row, "name") or isin, 160), shares=f"{count:f}")


LAYOUTS = (
    Layout(
        "csv:dkb-giro",
        "dkb",
        frozenset({"buchungsdatum", "zahlungspflichtige*r", "zahlungsempfänger*in", "verwendungszweck"}),
        _dkb_giro,
    ),
    Layout("csv:dkb-card", "dkb", frozenset({"belegdatum", "wertstellung", "beschreibung", "umsatztyp"}), _dkb_card),
    Layout("csv:n26", "n26", frozenset({"booking date", "partner name", "amount (eur)"}), _n26),
    Layout("csv:n26", "n26", frozenset({"date", "payee", "amount (eur)"}), _n26),
    Layout("csv:n26", "n26", frozenset({"datum", "empfänger", "betrag (eur)"}), _n26),
    Layout(
        "csv:trade-republic",
        "trade_republic",
        frozenset({"datetime", "category", "type", "amount", "transaction_id"}),
        _trade_republic,
    ),
)


# ---------- Any other bank ----------

_GUESSES: dict[str, tuple[str, ...]] = {
    "booked_on": ("buchungstag", "buchungsdatum", "buchung", "datum", "booking date", "date"),
    "amount": ("betrag", "umsatz", "amount"),
    "counterparty": (
        "beguenstigter/zahlungspflichtiger",
        "name zahlungsbeteiligter",
        "auftraggeber/empfänger",
        "empfänger",
        "zahlungsempfänger",
        "auftraggeber",
        "name",
        "payee",
        "partner",
    ),
    "purpose": ("verwendungszweck", "buchungstext", "beschreibung", "purpose", "reference", "description"),
    "counterparty_iban": ("kontonummer/iban", "iban zahlungsbeteiligter", "iban"),
}


def _guess(columns: list[str]) -> dict[str, str | None]:
    """The column whose name fits best: the same word first, then one that begins with it."""
    guess: dict[str, str | None] = {}
    for target, words in _GUESSES.items():
        by_name = {column.casefold(): column for column in reversed(columns)}
        exact = next((by_name[word] for word in words if word in by_name), None)
        guess[target] = exact or next(
            (column for word in words for column in columns if column.casefold().startswith(word)), None
        )
    return guess


def _mapped(mapping: Mapping) -> Callable[[Row, int], ParsedBooking]:
    def column(row: Row, name: str | None) -> str:
        return row.get(name.casefold(), "") if name else ""

    def read(row: Row, line: int) -> ParsedBooking:
        return ParsedBooking(
            line=line,
            booked_on=read_day(column(row, mapping.booked_on)[:10]),
            amount_cents=read_cents(column(row, mapping.amount), mapping.decimal),
            counterparty=tidy(column(row, mapping.counterparty), 200),
            counterparty_iban=read_iban(column(row, mapping.counterparty_iban)),
            purpose=tidy(column(row, mapping.purpose), 2000),
        )

    return read


# ---------- The file ----------


def _day_or_none(text: str) -> date | None:
    try:
        return read_day(text)
    except RowError:
        return None


def _decode(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        encodings = ("utf-16",)
    else:
        encodings = ("utf-8-sig", "cp1252")
    for encoding in encodings:
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        if "\0" not in text:
            return text
    raise UnreadableFile("file_unreadable", "This is not a text file")


def _table(text: str, delimiter: str) -> list[tuple[int, list[str]]]:
    """Every line that is not empty, with its number in the file."""
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows: list[tuple[int, list[str]]] = []
    try:
        for cells in reader:
            if any(cell.strip() for cell in cells):
                rows.append((reader.line_num, [cell.strip() for cell in cells]))
            if len(rows) > MAX_ROWS + _LINES_BEFORE_HEADER:
                raise UnreadableFile("too_many_rows", f"More than {MAX_ROWS} bookings in one file")
    except csv.Error as exc:
        raise UnreadableFile("file_unreadable", "This CSV file cannot be read") from exc
    return rows


def _balances_before(lines: list[tuple[int, list[str]]]) -> list[ParsedBalance]:
    """DKB: "Kontostand vom 25.08.2023:";"1234,56 EUR" (a card: "Saldo vom …")."""
    for _, cells in lines:
        named = re.match(r"(?:Kontostand|Saldo) vom (\S+?):?$", cells[0])
        if named and len(cells) > 1:
            try:
                return [ParsedBalance(read_day(named[1]), read_cents(cells[1], ","))]
            except RowError:
                return []
    return []


def _iban_before(lines: list[tuple[int, list[str]]]) -> str | None:
    return next((iban for _, cells in lines for cell in cells if (iban := read_iban(cell))), None)


def _read_rows(parsed: ParsedFile, header: list[str], lines: list[tuple[int, list[str]]], read) -> ParsedFile:
    names = [name.casefold() for name in header]
    for line, cells in lines:
        text = tidy(" · ".join(cell for cell in cells if cell), 300)
        try:
            if len(cells) < 2:
                raise RowError("columns")
            row = {name: cell for name, cell in zip(names, cells, strict=False) if name}
            booking = read(row, line)
        except _Skip as exc:
            parsed.left_out.append(LeftOut(line, "skipped", str(exc), text))
        except RowError as exc:
            parsed.left_out.append(LeftOut(line, "error", exc.reason, text))
        else:
            parsed.bookings.append(booking)
    return parsed


def _header_of_unknown(rows: list[tuple[int, list[str]]]) -> int | None:
    """The first line with several names, followed by a line just as wide."""
    for index in range(min(len(rows) - 1, _LINES_BEFORE_HEADER)):
        cells, following = rows[index][1], rows[index + 1][1]
        if len(cells) >= 3 and len(cells) == len(following) and sum(1 for cell in cells if cell) >= 3:
            return index
    return None


def read_csv(data: bytes, mapping: Mapping | None = None) -> ParsedFile:
    text = _decode(data)
    unknown: tuple[int, list[tuple[int, list[str]]]] | None = None
    for delimiter in _DELIMITERS:
        rows = _table(text, delimiter)
        for index, (_, cells) in enumerate(rows[:_LINES_BEFORE_HEADER]):
            names = {cell.casefold() for cell in cells}
            layout = next((layout for layout in LAYOUTS if layout.needs <= names), None)
            if layout is not None:
                before = rows[:index]
                parsed = ParsedFile(layout.format, layout.bank, _iban_before(before), balances=_balances_before(before))
                return _read_rows(parsed, cells, rows[index + 1 :], layout.read)
        at = _header_of_unknown(rows)
        # The right separator is the one that makes the most columns
        if at is not None and (unknown is None or len(rows[at][1]) > len(unknown[1][unknown[0]][1])):
            unknown = (at, rows)
    if unknown is None:
        raise UnreadableFile("format_unknown", "This file is neither CAMT nor a CSV with a header")
    at, rows = unknown
    header = rows[at][1]
    if mapping is None:
        raise UnknownCsv(header, [cells for _, cells in rows[at + 1 : at + 4]], _guess(header))
    present = {name.casefold() for name in header}
    named = (mapping.booked_on, mapping.amount, mapping.counterparty, mapping.purpose, mapping.counterparty_iban)
    if any(name is not None and name.casefold() not in present for name in named):
        raise UnknownCsv(header, [cells for _, cells in rows[at + 1 : at + 4]], _guess(header))
    parsed = ParsedFile("csv:own", "other", _iban_before(rows[:at]))
    return _read_rows(parsed, header, rows[at + 1 :], _mapped(mapping))
