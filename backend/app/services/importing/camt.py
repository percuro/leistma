"""CAMT.052 and CAMT.053: account reports and statements as XML (ISO 20022), any version."""

from datetime import date
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree
from xml.parsers import expat

from app.services.importing.types import (
    MAX_ROWS,
    LeftOut,
    ParsedBalance,
    ParsedBooking,
    ParsedFile,
    RowError,
    UnreadableFile,
)
from app.services.importing.values import read_day, read_iban, tidy, to_cents

# Balances of what is booked: closing (or as of now) and opening (or the day before)
_CLOSING = ("CLBD", "ITBD")
_OPENING = ("OPBD", "PRCD")
_NO_REFERENCE = {"", "NONREF", "NOTPROVIDED"}


class _HasDoctype(Exception):
    pass


def looks_like_xml(data: bytes) -> bool:
    return (
        data.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"<")
        or data[:2] in (b"\xff\xfe", b"\xfe\xff")
        and (b"<" in data[:8])
    )


def _refuse_doctype(data: bytes) -> None:
    """A bank's file has no document type. One could define entities that grow to gigabytes or
    name other files, so nothing is parsed further once it appears."""

    def found(*_args):
        raise _HasDoctype

    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = found
    parser.Parse(data, True)


def _parse(data: bytes) -> ElementTree.Element:
    try:
        _refuse_doctype(data)
        root = ElementTree.fromstring(data)
    except (_HasDoctype, expat.ExpatError, ElementTree.ParseError, ValueError, LookupError) as exc:
        raise UnreadableFile("file_unreadable", "This XML file cannot be read") from exc
    for element in root.iter():
        # Every version has its own namespace; the names below are the same in all of them
        if isinstance(element.tag, str):
            element.tag = element.tag.rpartition("}")[2]
    return root


def _text(element: ElementTree.Element | None, *paths: str) -> str:
    """The first of the paths that holds text."""
    if element is not None:
        for path in paths:
            value = (element.findtext(path) or "").strip()
            if value:
                return value
    return ""


def _day(element: ElementTree.Element | None) -> date | None:
    text = _text(element, "Dt", "DtTm")
    return read_day(text[:10]) if text else None


def _amount(element: ElementTree.Element) -> int:
    """In cents, negative for a debit."""
    amount = element.find("Amt")
    if amount is None or not (amount.text or "").strip():
        raise RowError("amount")
    if amount.get("Ccy", "EUR") != "EUR":
        raise RowError("currency")
    try:
        cents = to_cents(Decimal(amount.text.strip()))
    except InvalidOperation as exc:
        raise RowError("amount") from exc
    direction = _text(element, "CdtDbtInd")
    if direction not in ("CRDT", "DBIT"):
        raise RowError("amount")
    return cents if direction == "CRDT" else -cents


def _booking(entry: ElementTree.Element, line: int) -> ParsedBooking:
    cents = _amount(entry)
    booked_on = _day(entry.find("BookgDt")) or _day(entry.find("ValDt"))
    if booked_on is None:
        raise RowError("date")
    details = entry.findall("NtryDtls/TxDtls")
    # A collective booking is one movement on the account; its parts have no single payee
    single = details[0] if len(details) == 1 else None
    side, account = ("Dbtr", "DbtrAcct") if cents >= 0 else ("Cdtr", "CdtrAcct")
    parties = single.find("RltdPties") if single is not None else None
    purpose = " ".join(
        part.text.strip() for part in (single.iterfind("RmtInf/Ustrd") if single is not None else ()) if part.text
    )
    info = _text(entry, "AddtlNtryInf")
    reference = _text(entry, "AcctSvcrRef")
    return ParsedBooking(
        line=line,
        booked_on=booked_on,
        value_on=_day(entry.find("ValDt")),
        amount_cents=cents,
        counterparty=tidy(_text(parties, f"{side}/Nm", f"{side}/Pty/Nm"), 200),
        counterparty_iban=read_iban(_text(parties, f"{account}/Id/IBAN")),
        purpose=tidy(purpose or _text(single, "AddtlTxInf") or info, 2000),
        booking_type=tidy(info, 80),
        bank_ref=reference[:80] if reference.upper() not in _NO_REFERENCE else None,
    )


def _balances(statement: ElementTree.Element) -> list[ParsedBalance]:
    found: dict[str, ParsedBalance] = {}
    for balance in statement.findall("Bal"):
        code = _text(balance, "Tp/CdOrPrtry/Cd")
        try:
            day = _day(balance.find("Dt"))
            if code in _CLOSING + _OPENING and day is not None:
                found[code] = ParsedBalance(day, _amount(balance))
        except RowError:
            continue
    closing = next((found[code] for code in _CLOSING if code in found), None)
    # The opening balance names the day it opens: at the end of the day before it was the same
    opening = found.get("PRCD")
    if opening is None and "OPBD" in found:
        first = found["OPBD"]
        opening = ParsedBalance(date.fromordinal(first.day.toordinal() - 1), first.amount_cents)
    return [balance for balance in (opening, closing) if balance is not None]


def read_camt(data: bytes) -> ParsedFile:
    root = _parse(data)
    statements = root.findall("BkToCstmrStmt/Stmt") + root.findall("BkToCstmrAcctRpt/Rpt")
    if not statements:
        raise UnreadableFile("format_unknown", "This XML file is not an account statement (CAMT.052 or CAMT.053)")
    ibans = {read_iban(_text(statement, "Acct/Id/IBAN")) for statement in statements}
    if len(ibans) > 1:
        raise UnreadableFile("several_accounts", "The file holds statements of several accounts")
    parsed = ParsedFile(format="camt", bank="other", iban=ibans.pop())
    line = 0
    for statement in statements:
        parsed.balances += _balances(statement)
        for entry in statement.findall("Ntry"):
            line += 1
            if line > MAX_ROWS:
                raise UnreadableFile("too_many_rows", f"More than {MAX_ROWS} bookings in one file")
            text = tidy(" ".join(entry.itertext()), 300)
            if _text(entry, "Sts", "Sts/Cd") == "PDNG":
                parsed.left_out.append(LeftOut(line, "skipped", "pending", text))
                continue
            try:
                parsed.bookings.append(_booking(entry, line))
            except RowError as exc:
                parsed.left_out.append(LeftOut(line, "error", exc.reason, text))
    return parsed
