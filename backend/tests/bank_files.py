# ruff: noqa: E501
"""Files the way banks write them, with invented bookings (docs/imports.md has the formats)."""

from datetime import date

# Check digits are right, the accounts do not exist
GIRO_IBAN = "DE02120300000000202051"
OTHER_IBAN = "DE89370400440532013000"
THIRD_IBAN = "DE02500105170137075030"

_DKB_COLUMNS = (
    "Buchungsdatum",
    "Wertstellung",
    "Status",
    "Zahlungspflichtige*r",
    "Zahlungsempfänger*in",
    "Verwendungszweck",
    "Umsatztyp",
    "IBAN",
    "Betrag (€)",
    "Gläubiger-ID",
    "Mandatsreferenz",
    "Kundenreferenz",
)


def _line(cells) -> str:
    return ";".join(f'"{cell}"' for cell in cells)


def euros(cents: int) -> str:
    """-123456 as "-1.234,56"."""
    whole, rest = divmod(abs(cents), 100)
    return f"{'-' if cents < 0 else ''}{whole:,}".replace(",", ".") + f",{rest:02}"


def dkb_giro(
    *bookings: tuple[date, int, str, str],
    balance: tuple[date, int] | None = None,
    iban: str = GIRO_IBAN,
    partner_iban: str = "",
    pending: tuple[date, int, str, str] | None = None,
) -> bytes:
    """Bookings as (day, cents, name, purpose)."""
    lines = [_line(["Girokonto", iban]), '""']
    if balance:
        lines += [_line([f"Kontostand vom {balance[0]:%d.%m.%Y}:", f"{euros(balance[1])} EUR"]), '""']
    lines.append(_line(_DKB_COLUMNS))
    for (day, cents, name, purpose), status in [(b, "Gebucht") for b in bookings] + (
        [(pending, "Vorgemerkt")] if pending else []
    ):
        payer, payee = (name, "Alex Muster") if cents >= 0 else ("Alex Muster", name)
        kind = "Eingang" if cents >= 0 else "Ausgang"
        when = f"{day:%d.%m.%y}"
        lines.append(
            _line([when, when, status, payer, payee, purpose, kind, partner_iban, f"{euros(cents)} €", "", "", ""])
        )
    return ("\ufeff" + "\r\n".join(lines) + "\r\n").encode()


DKB_CARD = """\ufeff"Karte";"Visa Kreditkarte";"4930 •••• •••• 1234"
""
"Saldo vom 30.10.2026:";"-87,40 EUR"
""
"Belegdatum";"Wertstellung";"Status";"Beschreibung";"Umsatztyp";"Betrag (€)";"Fremdwährungsbetrag"
"28.10.26";"29.10.26";"Gebucht";"Cafe Rosa";"Im Geschäft";"-7,40 €";""
"27.10.26";"28.10.26";"Gebucht";"Bergbahn";"Im Geschäft";"-80,00 €";"-75,20 CHF"
"30.10.26";"";"Vorgemerkt";"Tankstelle";"Im Geschäft";"-50,00 €";""
""".encode()

N26 = b""""Booking Date","Value Date","Partner Name","Partner Iban",Type,"Payment Reference","Account Name","Amount (EUR)","Original Amount","Original Currency","Exchange Rate"
2026-11-02,2026-11-02,"REWE Markt","",Presentment,"",Hauptkonto,-23.45,-23.45,EUR,1.0
2026-11-03,2026-11-03,"Bergbahn, Zermatt","",Presentment,"Tageskarte",Hauptkonto,-81.30,-75.20,CHF,0.925
2026-11-05,2026-11-05,"Sam Muster",DE89370400440532013000,"Credit Transfer","Anteil Miete",Hauptkonto,1450.00,,,
"""

N26_OLDER = """"Datum","Empfänger","Kontonummer","Transaktionstyp","Verwendungszweck","Betrag (EUR)","Betrag (Fremdwährung)","Fremdwährung","Wechselkurs"
"2026-11-02","REWE Markt","","MasterCard Zahlung","","-23.45","-23.45","EUR","1.0"
""".encode()

_TR_COLUMNS = (
    "datetime,date,account_type,category,type,asset_class,name,symbol,shares,price,amount,fee,tax,currency,"
    "original_amount,original_currency,fx_rate,description,transaction_id,value_date,counterparty_name,"
    "counterparty_iban,payment_reference"
)
_TR_ROWS = """
2026-11-02T08:00:00Z,2026-11-02,DEFAULT,CASH,CUSTOMER_INPAYMENT,,,,,,500.00,,,EUR,,,,Einzahlung,t-1,2026-11-02,Alex Muster,DE02120300000000202051,Sparen
2026-11-03T09:00:00Z,2026-11-03,DEFAULT,TRADING,BUY,FUND,Welt ETF,IE00B4L5Y983,2.5,100.00,-250.00,-1.00,,EUR,,,,Kauf,t-2,2026-11-05,,,
2026-11-10T09:00:00Z,2026-11-10,DEFAULT,CASH,DIVIDEND,FUND,Welt ETF,IE00B4L5Y983,2.5,,10.00,,-2.64,EUR,,,,Ausschüttung,t-3,2026-11-10,,,
2026-11-12T09:00:00Z,2026-11-12,DEFAULT,TRADING,SELL,FUND,Welt ETF,IE00B4L5Y983,-1,110.00,110.00,-1.00,-0.50,EUR,,,,Verkauf,t-4,2026-11-14,,,
2026-11-13T09:00:00Z,2026-11-13,DEFAULT,DELIVERY,FREE_RECEIPT,STOCK,Muster AG,DE0007164600,1,,,,,EUR,,,,Geschenk,t-5,2026-11-13,,,
2026-11-14T09:00:00Z,2026-11-14,DEFAULT,CASH,INFO,,,,,,,,,EUR,,,,Nur ein Hinweis,t-6,2026-11-14,,,
"""
TRADE_REPUBLIC = (_TR_COLUMNS + _TR_ROWS).encode()

OTHER_BANK = """Umsätze Tagesgeld
Buchungstag;Valuta;Auftraggeber/Empfänger;Verwendungszweck;Betrag;Saldo
03.11.2026;03.11.2026;Alex Muster;Übertrag;1.500,00;1.500,00
04.11.2026;04.11.2026;Autohaus Beispiel;Inspektion;-389,50;1.110,50
""".encode("cp1252")


def camt(*entries: str, balances: str = "", iban: str = GIRO_IBAN, version: str = "053.001.08") -> bytes:
    kind = ("BkToCstmrStmt", "Stmt") if version.startswith("053") else ("BkToCstmrAcctRpt", "Rpt")
    return (
        f'<?xml version="1.0" encoding="UTF-8"?><Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.{version}">'
        f"<{kind[0]}><{kind[1]}><Acct><Id><IBAN>{iban}</IBAN></Id></Acct>{balances}{''.join(entries)}"
        f"</{kind[1]}></{kind[0]}></Document>"
    ).encode()


def camt_balance(code: str, day: date, cents: int) -> str:
    direction = "CRDT" if cents >= 0 else "DBIT"
    return (
        f"<Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp><Amt Ccy='EUR'>{abs(cents) / 100:.2f}</Amt>"
        f"<CdtDbtInd>{direction}</CdtDbtInd><Dt><Dt>{day}</Dt></Dt></Bal>"
    )


def camt_entry(
    day: date, cents: int, name: str, purpose: str, ref: str = "", status: str = "BOOK", currency: str = "EUR"
) -> str:
    direction, side = ("CRDT", "Dbtr") if cents >= 0 else ("DBIT", "Cdtr")
    return (
        f"<Ntry><Amt Ccy='{currency}'>{abs(cents) / 100:.2f}</Amt><CdtDbtInd>{direction}</CdtDbtInd>"
        f"<Sts><Cd>{status}</Cd></Sts><BookgDt><Dt>{day}</Dt></BookgDt><ValDt><Dt>{day}</Dt></ValDt>"
        f"<AcctSvcrRef>{ref}</AcctSvcrRef><NtryDtls><TxDtls><RltdPties><{side}><Pty><Nm>{name}</Nm></Pty></{side}>"
        f"<{side}Acct><Id><IBAN>{OTHER_IBAN}</IBAN></Id></{side}Acct></RltdPties>"
        f"<RmtInf><Ustrd>{purpose}</Ustrd></RmtInf></TxDtls></NtryDtls><AddtlNtryInf>SEPA</AddtlNtryInf></Ntry>"
    )
