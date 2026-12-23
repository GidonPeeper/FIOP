"""Rows made to keep a pattern busy are read in a moment.

A pattern that can read the same characters in many ways tries all of them
when the row does not fit: for a DEGIRO row of 70 characters that took hours,
and the upload (and every save after it) waited. Each test times one such row.
"""

import contextlib
import time
import unittest
from unittest import mock

from backend import degiro_lang as lang
from backend.connectors import degiro
from backend.importers import generic_csv, traderepublic_pdf, trading212_pdf

DEGIRO_HEAD = "Date,Time,Value date,Product,ISIN,Description,FX,Change,,Balance,,Order Id\n"


def degiro_row(desc: str, change: str = '"-1800,00"') -> str:
    return f'02-01-2024,10:00,02-01-2024,ASML HOLDING NV,NL0010273215,{desc},,EUR,{change},EUR,"3200,00",a1\n'


class Quick(unittest.TestCase):
    def quick(self, fn, *args, limit: float = 0.5):
        """Run fn(*args); it must answer within `limit` seconds."""
        start = time.perf_counter()
        try:
            return fn(*args)
        finally:
            took = time.perf_counter() - start
            self.assertLess(took, limit, f"{getattr(fn, '__name__', fn)} took {took:.1f} s")


class SlowPatternsTest(Quick):
    def test_degiro_price_with_no_break_spaces(self):
        # before: the time doubled with every "\u00a01" (24 of them: 3.5 s, 40: hours)
        row = "Koop 1 x@1" + "\u00a01" * 24 + " E"
        self.assertEqual(self.quick(lang.fill, row).qty, "1")
        self.assertIsNone(self.quick(lang.find_fill, row))

    def test_degiro_row_of_spaces(self):
        # before: 3 s for 2,000 spaces, and eight times that for twice as many
        self.assertEqual(self.quick(lang.fill, "Koop 1 " + " " * 2000 + "x").qty, "1")
        self.assertIsNone(self.quick(lang.find_fill, "Koop 1 x " * 20000))
        self.assertFalse(self.quick(lang.looks_like_fill, "x 1 " + "@ 1" * 20000))

    def test_degiro_rows_are_read_as_before(self):
        f = lang.fill("Koop 3 @ 600 EUR")
        self.assertEqual((f.side, f.qty, f.price, f.ccy), ("BUY", "3", "600", "EUR"))
        f = lang.fill("Buy 10 ACME  CORP @ 1\u00a0234,5 USD")
        self.assertEqual((f.qty, f.price, f.ccy), ("10", "1\u00a0234,5", "USD"))
        f = lang.fill("Vente 1 046,3825 Lyxor@12,5 EUR")
        self.assertEqual((f.side, f.qty, f.price), ("SELL", "1 046,3825", "12,5"))
        f = lang.fill("Kauf 5 zu je 20,5 EUR")
        self.assertEqual((f.qty, f.price, f.ccy), ("5", "20,5", "EUR"))
        f = lang.find_fill("PRODUCTWIJZIGING : Koop 500 @ 0,039 EUR")
        self.assertEqual((f.side, f.qty, f.price), ("BUY", "500", "0,039"))
        self.assertIsNone(lang.fill("Koop 3").price)            # a row cut short keeps its quantity

    def test_a_whole_statement_of_long_rows(self):
        text = DEGIRO_HEAD + degiro_row(("Koop 1 x " * 60)[:500]) * 4000
        self.assertEqual(self.quick(degiro.check_statement, text, limit=5)["fills"], 4000)

    def test_trade_republic_pdf_row(self):
        rows = [{"date": "2026-01-05", "type": "Trade", "text": "Buy US0378331005 " * 2000,   # before: over 8 s
                 "money": [10.0, 90.0], "page": 1},
                {"date": "2026-01-06", "type": "Trade", "text": "Buy trade US0378331005 Apple, quantity: 2",
                 "money": [20.0, 70.0], "page": 1}]
        with mock.patch.object(traderepublic_pdf, "_rows", return_value=rows), \
                mock.patch("pdfplumber.open", return_value=contextlib.nullcontext(object())):
            trades, _, _ = self.quick(traderepublic_pdf.convert, b"%PDF-", limit=2)
        self.assertEqual([t["quantity"] for t in trades["trades"]], [2.0])

    def test_trading212_pdf_line(self):
        ov = {}
        line = "covering from 01.01.2024 " * 20000          # before: over 8 s
        self.quick(trading212_pdf._parse_overview, [line, "covering from 01.02.2024 up to 29.02.2024"], ov)
        self.assertEqual(ov["period"], ["2024-02-01", "2024-02-29"])

    def test_positions_file_made_to_slow_the_separator_guess(self):
        for text in ("'a,'b;" * 20000, "'a' ,\"b\"; " * 20000):       # before: 7 s and more
            header, _, _ = self.quick(generic_csv.read_table, text.encode(), limit=2)
            self.assertTrue(header)

    def test_separator_is_still_guessed(self):
        for text, want in (("a;b;c\n1;2;3\n" * 50, ";"), ("a\tb\n1\t2\n" * 50, "\t"), ("x|y\n1|2\n", "|"),
                           ("Symbol,Quantity,Name\n" + 'AAPL,1,"Apple, Inc"\n' * 40, ","),
                           (("col;" * 300 + "\n") * 40, ";")):     # lines of 1,200 characters
            self.assertEqual(generic_csv._delimiter(text), want)


if __name__ == "__main__":
    unittest.main()
