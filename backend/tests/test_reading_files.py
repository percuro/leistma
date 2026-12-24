"""The files of the banks: every booking with the right day, sign and amount, and nothing lost."""

import unittest
from datetime import date

from app.services.importing import read_file
from app.services.importing.payee import fingerprint, payee_key, words
from app.services.importing.types import Mapping, RowError, UnknownCsv, UnreadableFile
from app.services.importing.values import read_cents, read_day, read_iban
from app.services.merchants import MERCHANTS
from tests.bank_files import (
    DKB_CARD,
    GIRO_IBAN,
    N26,
    N26_OLDER,
    OTHER_BANK,
    OTHER_IBAN,
    TRADE_REPUBLIC,
    camt,
    camt_balance,
    camt_entry,
    dkb_giro,
)

DAY = date(2026, 11, 3)


def lines(parsed) -> list[tuple]:
    return [(b.booked_on, b.amount_cents, b.counterparty, b.purpose) for b in parsed.bookings]


class ValuesTest(unittest.TestCase):
    def test_amounts(self):
        for text, decimal, cents in (
            ("-1.234,56 €", ",", -123456),
            ("1234,5", ",", 123450),
            ("1.000", ",", 100000),
            ("0,01", ",", 1),
            ("−7,40", ",", -740),
            ("12,00-", ",", -1200),
            ("+3,00 EUR", ",", 300),
            ("1,234.56", ".", 123456),
            ("-0.1", ".", -10),
            ("5.000000", ".", 500),
        ):
            with self.subTest(text=text):
                self.assertEqual(read_cents(text, decimal), cents)

    def test_what_is_no_amount_is_refused_and_never_guessed(self):
        for text, decimal in (("", ","), ("1.23", ","), ("1,23", "."), ("12,345", ","), ("abc", ","), ("1,2,3", ",")):
            with self.subTest(text=text), self.assertRaises(RowError):
                read_cents(text, decimal)
        with self.assertRaises(RowError):
            read_cents("10000000000,00", ",")

    def test_days(self):
        for text in ("2026-11-03", "03.11.2026", "3.11.26", "03/11/2026"):
            self.assertEqual(read_day(text), DAY)
        for text in ("", "31.02.2026", "11-03-2026", "heute"):
            with self.subTest(text=text), self.assertRaises(RowError):
                read_day(text)

    def test_iban(self):
        self.assertEqual(read_iban("de02 1203 0000 0000 2020 51"), GIRO_IBAN)
        self.assertIsNone(read_iban("DE03120300000000202051"))
        self.assertIsNone(read_iban("Zusatz"))


class PayeeTest(unittest.TestCase):
    def test_the_same_shop_in_different_words(self):
        for name in ("REWE Markt GmbH-Zw.Nr 4711//Berlin/DE", "REWE SAGT DANKE. 40123", "Rewe"):
            self.assertEqual(payee_key(name, ""), "rewe")

    def test_the_shop_behind_paypal(self):
        self.assertEqual(payee_key("PayPal Europe S.a.r.l.", "1234 Ihr Einkauf bei Musterladen, 99"), "musterladen")
        self.assertEqual(payee_key("PayPal Europe S.a.r.l.", "ohne Angabe"), "")

    def test_spaces_make_no_other_booking(self):
        first = fingerprint(DAY, -100, "REWE  Markt", "Danke fuer den Einkauf")
        self.assertEqual(first, fingerprint(DAY, -100, "Rewe Markt", "Danke fuer den Ein kauf"))
        self.assertNotEqual(first, fingerprint(DAY, -101, "Rewe Markt", "Danke fuer den Einkauf"))

    def test_the_list_of_names_is_written_as_names_are_compared(self):
        self.assertEqual([name for name, _ in MERCHANTS if " ".join(words(name)) != name], [])


class DkbTest(unittest.TestCase):
    def test_giro(self):
        parsed = read_file(
            dkb_giro(
                (DAY, -123456, "Hausverwaltung", "Miete 11/26"),
                (date(2026, 11, 2), 250000, "Arbeitgeber", "Gehalt"),
                balance=(date(2026, 11, 4), 126544),
                partner_iban=OTHER_IBAN,
                pending=(date(2026, 11, 4), -990, "Kiosk", ""),
            )
        )
        self.assertEqual((parsed.format, parsed.bank, parsed.iban), ("csv:dkb-giro", "dkb", GIRO_IBAN))
        self.assertEqual(
            lines(parsed),
            [(DAY, -123456, "Hausverwaltung", "Miete 11/26"), (date(2026, 11, 2), 250000, "Arbeitgeber", "Gehalt")],
        )
        self.assertEqual(parsed.bookings[0].counterparty_iban, OTHER_IBAN)
        self.assertEqual([(b.day, b.amount_cents) for b in parsed.balances], [(date(2026, 11, 4), 126544)])
        self.assertEqual([(line.status, line.reason) for line in parsed.left_out], [("skipped", "pending")])
        self.assertIn("Kiosk", parsed.left_out[0].text)

    def test_a_line_that_cannot_be_read_is_kept_with_its_number(self):
        data = dkb_giro((DAY, -100, "A", "a"), (DAY, -200, "B", "b")).replace(b"-2,00", b"zwei")
        parsed = read_file(data)
        self.assertEqual(len(parsed.bookings), 1)
        self.assertEqual([(line.line, line.status, line.reason) for line in parsed.left_out], [(5, "error", "amount")])

    def test_card(self):
        parsed = read_file(DKB_CARD)
        self.assertEqual(parsed.format, "csv:dkb-card")
        self.assertEqual(
            lines(parsed),
            [
                (date(2026, 10, 29), -740, "Cafe Rosa", ""),
                (date(2026, 10, 28), -8000, "Bergbahn", "-75,20 CHF"),
            ],
        )
        self.assertEqual([(b.day, b.amount_cents) for b in parsed.balances], [(date(2026, 10, 30), -8740)])
        self.assertEqual(len(parsed.left_out), 1)


class N26Test(unittest.TestCase):
    def test_both_layouts(self):
        parsed = read_file(N26)
        self.assertEqual((parsed.format, parsed.bank), ("csv:n26", "n26"))
        self.assertEqual(
            lines(parsed),
            [
                (date(2026, 11, 2), -2345, "REWE Markt", ""),
                (DAY, -8130, "Bergbahn, Zermatt", "Tageskarte (-75.20 CHF)"),
                (date(2026, 11, 5), 145000, "Sam Muster", "Anteil Miete"),
            ],
        )
        self.assertEqual(parsed.bookings[2].counterparty_iban, OTHER_IBAN)
        self.assertEqual(lines(read_file(N26_OLDER)), [(date(2026, 11, 2), -2345, "REWE Markt", "")])


class TradeRepublicTest(unittest.TestCase):
    def setUp(self):
        self.parsed = read_file(TRADE_REPUBLIC)

    def test_fee_and_tax_belong_to_the_amount(self):
        self.assertEqual([b.amount_cents for b in self.parsed.bookings], [50000, -25100, 736, 10850, 0])
        self.assertEqual([b.bank_ref for b in self.parsed.bookings], ["t-1", "t-2", "t-3", "t-4", "t-5"])
        self.assertEqual([line.reason for line in self.parsed.left_out], ["no_money"])

    def test_securities_that_came_and_went(self):
        trades = [(b.trade.isin, b.trade.shares) if b.trade else None for b in self.parsed.bookings]
        fund = "IE00B4L5Y983"
        # A dividend names the shares, but none change hands
        self.assertEqual(trades, [None, (fund, "2.5"), None, (fund, "-1"), ("DE0007164600", "1")])


class OtherBankTest(unittest.TestCase):
    MAPPING = Mapping("Buchungstag", "Betrag", "Auftraggeber/Empfänger", "Verwendungszweck")

    def test_unknown_columns_are_asked_for_with_a_guess(self):
        with self.assertRaises(UnknownCsv) as raised:
            read_file(OTHER_BANK)
        self.assertEqual(raised.exception.columns[0], "Buchungstag")
        self.assertEqual(len(raised.exception.samples), 2)
        self.assertEqual(
            raised.exception.guess,
            {
                "booked_on": "Buchungstag",
                "amount": "Betrag",
                "counterparty": "Auftraggeber/Empfänger",
                "purpose": "Verwendungszweck",
                "counterparty_iban": None,
            },
        )

    def test_with_a_mapping(self):
        parsed = read_file(OTHER_BANK, self.MAPPING)
        self.assertEqual(parsed.format, "csv:own")
        self.assertEqual(
            lines(parsed),
            [(DAY, 150000, "Alex Muster", "Übertrag"), (date(2026, 11, 4), -38950, "Autohaus Beispiel", "Inspektion")],
        )

    def test_a_mapping_for_other_columns_asks_again(self):
        with self.assertRaises(UnknownCsv):
            read_file(OTHER_BANK, Mapping("Datum", "Betrag"))

    def test_known_layouts_need_no_mapping(self):
        self.assertEqual(read_file(N26, self.MAPPING).format, "csv:n26")


class CamtTest(unittest.TestCase):
    def test_statement_with_balances(self):
        data = camt(
            camt_entry(DAY, -4990, "Stromwerk", "Abschlag November", "ref-1"),
            camt_entry(DAY, 1000, "Sam Muster", "Danke", "NONREF"),
            camt_entry(DAY, -100, "Kiosk", "", status="PDNG"),
            camt_entry(DAY, -100, "Laden", "", currency="CHF"),
            balances=camt_balance("OPBD", DAY, 10000) + camt_balance("CLBD", DAY, 6010),
        )
        parsed = read_file(data)
        self.assertEqual((parsed.format, parsed.iban), ("camt", GIRO_IBAN))
        self.assertEqual(
            lines(parsed), [(DAY, -4990, "Stromwerk", "Abschlag November"), (DAY, 1000, "Sam Muster", "Danke")]
        )
        self.assertEqual([b.bank_ref for b in parsed.bookings], ["ref-1", None])
        self.assertEqual([b.counterparty_iban for b in parsed.bookings], [OTHER_IBAN, OTHER_IBAN])
        # The opening balance is that of the evening before
        self.assertEqual([(b.day, b.amount_cents) for b in parsed.balances], [(date(2026, 11, 2), 10000), (DAY, 6010)])
        self.assertEqual([line.reason for line in parsed.left_out], ["pending", "currency"])

    def test_report_of_another_version(self):
        parsed = read_file(camt(camt_entry(DAY, -100, "Kiosk", "x"), version="052.001.02"))
        self.assertEqual(len(parsed.bookings), 1)

    def test_several_accounts_in_one_file(self):
        two = camt(camt_entry(DAY, -100, "a", "a")).decode()
        statement = two[two.index("<Stmt>") : two.index("</BkToCstmrStmt>")]
        data = two.replace("</BkToCstmrStmt>", statement.replace(GIRO_IBAN, OTHER_IBAN) + "</BkToCstmrStmt>")
        self.assert_refused(data.encode(), "several_accounts")

    def assert_refused(self, data: bytes, code: str):
        with self.assertRaises(UnreadableFile) as raised:
            read_file(data)
        self.assertEqual(raised.exception.code, code)

    def test_entities_are_refused_before_they_grow(self):
        bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]><Document>&b;</Document>'
        self.assert_refused(bomb, "file_unreadable")
        outside = b'<!DOCTYPE x [<!ENTITY a SYSTEM "file:///etc/passwd">]><Document>&a;</Document>'
        self.assert_refused(outside, "file_unreadable")
        self.assert_refused(outside.decode().encode("utf-16"), "file_unreadable")

    def test_other_files(self):
        self.assert_refused(b"<html><body>Login</body></html>", "format_unknown")
        self.assert_refused(b"<Document", "file_unreadable")
        self.assert_refused(b"%PDF-1.7\n%\x00\x01\x02", "file_unreadable")
        self.assert_refused(b"PK\x03\x04\x00\x00", "file_unreadable")
        self.assert_refused(b"", "format_unknown")
        self.assert_refused(b"nur ein Satz", "format_unknown")


if __name__ == "__main__":
    unittest.main()
