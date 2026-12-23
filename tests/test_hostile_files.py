"""Files and forms made to break the totals: each test feeds one and checks the answer.

  * "nan", "inf" and "1e999" where a number belongs are refused, in a file
    and in a form, and never reach a total (before: saved, and every total
    they were added to showed as a dash);
  * brackets nested thousands deep, a "cell" of 200,000 characters, a list
    that is not a list: a plain 400, never a 500 or a saved file;
  * text is never taken for a file name.

No network, no real data: files are made here, in temporary folders.
"""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend import backup, cache, datafiles, sources
from backend.connectors import degiro
from backend.connectors.base import Holding
from backend.importers import generic_csv, traderepublic_csv, trading212_csv
from backend.positions import Trade
from tests.test_mcp import sample_world
from tests.test_slow_patterns import DEGIRO_HEAD, degiro_row

try:
    from starlette.testclient import TestClient
except Exception:  # pragma: no cover - the test client needs httpx
    TestClient = None

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = {"Origin": "http://localhost:8000"}
TR_HEAD = ("datetime,date,account_type,category,type,asset_class,name,symbol,shares,price,amount,fee,tax,"
           "currency,transaction_id\n")
T212_HEAD = ("Action,Time (UTC),ISIN,Ticker,Name,ID,No. of shares,Price / share,Currency (Price / share),"
             "Exchange rate,Result,Currency (Result),Total,Currency (Total),Withholding tax,"
             "Currency conversion fee\n")
BAD_NUMBERS = ("nan", "inf", "-inf", "1e999", "Infinity")


def tr_row(shares: str = "3", amount: str = "-1800") -> str:
    return (f"2024-01-02T10:00:00,2024-01-02,DEFAULT,TRADING,BUY,STOCK,ASML,NL0010273215,{shares},600,"
            f"{amount},-1,0,EUR,x1\n")


def t212_row(shares: str = "3", total: str = "1800") -> str:
    return f"Market buy,2024-01-02 10:00:00,NL0010273215,ASML,ASML,EOF1,{shares},600,EUR,1,,EUR,{total},EUR,,\n"


# ------------------------------------------------------------- the importers
class ImportersTest(unittest.TestCase):
    def test_usable_numbers(self):
        for good in (0, -3, 12.5, 1e15, True):
            self.assertTrue(datafiles.usable_number(good), good)
        for bad in (float("nan"), float("inf"), -float("inf"), 1.1e15, -2e15, 10 ** 400, None, "1"):
            self.assertFalse(datafiles.usable_number(bad), bad)
        datafiles.check_numbers({"a": [1, {"b": None, "c": "nan", "d": 2.5}]})
        for bad in ({"a": [float("nan")]}, [[1e16]], {"x": {"y": 10 ** 400}}):
            with self.assertRaises(datafiles.UnusableNumber):
                datafiles.check_numbers(bad)

    def test_degiro_statement_with_a_number_that_is_none(self):
        for bad in BAD_NUMBERS:
            with self.subTest(bad), self.assertRaises(datafiles.UnusableNumber) as cm:
                degiro.check_statement(DEGIRO_HEAD + degiro_row("Koop 3 @ 600 EUR", bad))
            self.assertIn(bad, str(cm.exception))
        with self.assertRaises(datafiles.UnusableNumber):
            degiro.check_statement(DEGIRO_HEAD + degiro_row("Koop 99999999999999999999 @ 600 EUR"))
        self.assertEqual(degiro.check_statement(DEGIRO_HEAD + degiro_row("Koop 3 @ 600 EUR"))["fills"], 1)

    def test_positions_file_with_a_number_that_is_none(self):
        self.assertIsNone(generic_csv.number("1e999"))
        self.assertIsNone(generic_csv.number("9" * 400))
        self.assertEqual(generic_csv.number("1,234.50"), 1234.5)
        got, report = generic_csv.parse(b"Symbol,Quantity,Price,Currency\nAAPL,1e999,10,USD\nMSFT,2,1e999,USD\n",
                                        generic_csv.detect(["Symbol", "Quantity", "Price", "Currency"]), "USD")
        self.assertEqual([(h["ticker"], h["quantity"], h["price"]) for h in got], [("MSFT", 2.0, None)])
        self.assertEqual(report["skipped"], 1)

    def test_text_is_never_taken_for_a_file_name(self):
        # before: text without a line break was opened as a file on the server
        with tempfile.TemporaryDirectory() as tmp:
            secret = Path(tmp) / "account_type transaction_id category.csv"
            secret.write_text(TR_HEAD + tr_row(), encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                traderepublic_csv.convert(str(secret))
            self.assertIn("missing columns", str(cm.exception))
            with self.assertRaises(ValueError):
                trading212_csv.convert(str(secret))
            trades, _, _ = traderepublic_csv.convert(secret)          # a Path is read
            self.assertEqual(len(trades["trades"]), 1)

    def test_backup_with_deep_nesting_or_an_overlong_cell(self):
        for name, data in (("cash_accounts.json", b'{"accounts":' + b"[" * 100_000 + b"]" * 100_000 + b"}"),
                           ("degiro_account.csv", b"Date," + b"x" * 200_000 + b"\n")):
            with self.subTest(name), self.assertRaises(backup.BackupError):
                backup._check_content(name, data)

    def test_own_file_with_deep_nesting_names_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "cash_accounts.json"
            p.write_bytes(b'{"accounts":' + b"[" * 100_000 + b"]" * 100_000 + b"}")
            with self.assertRaises(datafiles.DataFileError) as cm:
                datafiles.read_json(p, {})
            self.assertIn("cash_accounts.json", str(cm.exception))


# ---------------------------------------------------------------- the totals
class TotalsTest(unittest.TestCase):
    """A source that reports NaN or infinity is left out and named; before,
    every total it was added to became nothing, without a word."""

    def setUp(self):
        for d in (sources._problems, sources._last_good):
            d.clear()
            self.addCleanup(d.clear)

    def read(self, extra):
        good = Holding("Good", "AAA", "Alpha", 2.0, 10.0)
        with mock.patch.object(sources, "_holding_sources",
                               return_value=[("Good", lambda: [good]), ("Odd", lambda: [extra])]):
            return sources._uncached_holdings_each()

    def test_holdings_with_a_number_that_is_none(self):
        for field, value in (("quantity", float("nan")), ("buy_price", float("inf")), ("price", -float("inf")),
                             ("broker_profit_eur", float("nan")), ("quantity", 1e300)):
            with self.subTest(field=field, value=value):
                sources._problems.clear()
                h = Holding("Odd", "BBB", "Beta", 1.0, 5.0, price=6.0)
                setattr(h, field, value)
                self.assertEqual([x.name for x in self.read(h)], ["Alpha"])
                note = sources._problems["holdings:Odd"]["message"]
                self.assertIn("a number the app cannot use (for Beta", note)
                self.assertIn("left out of the totals", note)

    def test_ordinary_holdings_pass(self):
        got = self.read(Holding("Odd", "BBB", "Beta", 1.0, 5.0, price=None, broker_profit_eur=None))
        self.assertEqual([x.name for x in got], ["Alpha", "Beta"])
        self.assertEqual(sources._problems, {})

    def test_trades_with_a_number_that_is_none(self):
        ok = Trade("2024-01-02 10:00", "X", "Xenon", "BUY", 1.0, 10.0)
        self.assertEqual(sources._checked_trades([ok]), [ok])
        for bad in (Trade("2024-01-02", "X", "Xenon", "BUY", float("nan"), 10.0),
                    Trade("2024-01-02", "X", "Xenon", "BUY", 1.0, float("inf"))):
            with self.assertRaises(ValueError) as cm:
                sources._checked_trades([ok, bad])
            self.assertIn("Xenon on 2024-01-02", sources._why(cm.exception))


# ------------------------------------------------------------- through the app
@unittest.skipIf(TestClient is None, "starlette's test client is not available")
class AppCase(unittest.TestCase):
    """The app on an empty data folder of its own."""

    @classmethod
    def setUpClass(cls):
        sample_world(cls)
        from backend import cash, finances, main
        cls.main, cls.cash, cls.finances = main, cash, finances

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        for p in (mock.patch.object(datafiles, "_SEARCH_DIRS", [self.dir]),
                  mock.patch.object(datafiles, "DATA_DIR", self.dir),
                  mock.patch.object(self.cash, "DATA_DIR", self.dir),
                  mock.patch.object(self.finances, "DATA_DIR", self.dir),
                  mock.patch.object(self.main.github_sync, "push_vault_async", lambda: None)):
            p.start()
            self.addCleanup(p.stop)
        datafiles.refresh()
        cache.clear()
        self.addCleanup(datafiles.refresh)
        self.addCleanup(cache.clear)
        self.client = TestClient(self.main.app, base_url="http://localhost:8000", raise_server_exceptions=False)

    def upload(self, kind: str, raw, name: str = "file.csv"):
        raw = raw.encode("utf-8") if isinstance(raw, str) else raw
        return self.client.post(f"/api/upload/{kind}", files={"file": (name, raw, "text/csv")}, headers=ORIGIN)

    def refused(self, r, *words):
        self.assertEqual(r.status_code, 400, r.text[:300])
        for w in words:
            self.assertIn(w, r.json()["detail"])
        self.assertEqual(list(self.dir.iterdir()), [], "nothing may be saved")


class UploadsTest(AppCase):
    def test_good_files_are_still_taken(self):
        for kind, raw, saved in (("degiro", DEGIRO_HEAD + degiro_row("Koop 3 @ 600 EUR"), "degiro_account.csv"),
                                 ("trade_republic", TR_HEAD + tr_row(), "trades_trade_republic.json"),
                                 ("t212_statement", T212_HEAD + t212_row(), "trading212_statement.json"),
                                 ("trade_republic", json.dumps({"trades": [{"quantity": 1, "amount_eur": 2.5}]}),
                                  "trades_trade_republic.json")):
            with self.subTest(kind):
                r = self.upload(kind, raw)
                self.assertEqual(r.status_code, 200, r.text[:300])
                self.assertTrue((self.dir / saved).is_file())
                for f in self.dir.iterdir():
                    f.unlink()
                datafiles.refresh()

    def test_numbers_that_are_none_in_a_statement(self):
        for bad in BAD_NUMBERS:
            for kind, raw in (("trade_republic", TR_HEAD + tr_row(shares=bad)),
                              ("trade_republic", TR_HEAD + tr_row(amount=bad)),
                              ("t212_statement", T212_HEAD + t212_row(shares=bad)),
                              ("t212_statement", T212_HEAD + t212_row(total=bad)),
                              ("degiro", DEGIRO_HEAD + degiro_row("Koop 3 @ 600 EUR", bad))):
                with self.subTest(kind=kind, bad=bad):
                    self.refused(self.upload(kind, raw), "a number the app cannot use")

    def test_numbers_that_are_none_in_json(self):
        for number in ("NaN", "Infinity", "-Infinity", "1e999", "1" + "0" * 400):
            for kind, body in (("trade_republic", '{"trades": [{"quantity": %s, "amount_eur": 1}]}'),
                               ("tr_income", '{"income": [{"amount_eur": %s}]}'),
                               ("t212_statement", '{"trades": [], "positions": [{"quantity": %s}]}')):
                with self.subTest(kind=kind, number=number[:12]):
                    self.refused(self.upload(kind, body % number, "file.json"), "a number the app cannot use")

    def test_json_that_is_not_what_the_app_writes(self):
        deep = "[" * 100_000 + "]" * 100_000
        for kind, body in (("trade_republic", '{"trades": %s}' % deep),            # before: a 500
                           ("trade_republic", '{"trades": 5}'),                    # before: saved
                           ("trade_republic", '{"trades": ["x", 1, null]}'),
                           ("tr_income", '{"income": {"a": 1}}'),
                           ("t212_statement", '{"trades": [], "positions": "all"}'),
                           ("t212_statement", '{"positions": %s}' % deep)):
            with self.subTest(kind=kind, body=body[:30]):
                self.refused(self.upload(kind, body, "file.json"))

    def test_an_overlong_cell_or_no_line_breaks(self):
        self.refused(self.upload("degiro", DEGIRO_HEAD + degiro_row("Koop 3 @ 600 EUR" + "x" * 200_000)),
                     "could not be read as a table")                               # before: a 500
        self.refused(self.upload("trade_republic", (TR_HEAD + tr_row()).replace("\n", "\r")),
                     "could not be read as a table")                               # before: opened as a file name
        self.refused(self.upload("t212_statement", T212_HEAD + t212_row().replace("ASML,ASML", "x" * 200_000)),
                     "could not be read as a table")

    def test_positions_file_with_an_overlong_cell(self):
        r = self.client.post("/api/connections/csv/preview", headers=ORIGIN,
                             files={"file": ("p.csv", b"Symbol,Quantity\nAAPL," + b"1" * 200_000 + b"\n", "text/csv")})
        self.assertEqual(r.status_code, 400, r.text[:300])                          # before: a 500
        self.assertIn("far longer than a positions file", r.json()["detail"])
        r = self.client.post("/api/connections/csv/preview", headers=ORIGIN, data={"mapping": "[" * 100_000},
                             files={"file": ("p.csv", b"Symbol,Quantity\nAAPL,1\n", "text/csv")})
        self.assertEqual(r.status_code, 400, r.text[:300])

    def test_amounts_typed_in_a_form(self):
        for bad in BAD_NUMBERS + ("1e300",):
            with self.subTest(bad):
                r = self.client.post("/api/cash", headers=ORIGIN,
                                     data={"name": "Main", "balance": bad, "currency": "EUR"})
                self.refused(r, "not a number the app can use")                    # before: saved, total "null"
                r = self.client.post("/api/finances/loans", headers=ORIGIN,
                                     data={"name": "Loan", "balance": "10", "rate": bad})
                self.refused(r, "not a number the app can use")
        r = self.client.post("/api/cash", headers=ORIGIN, data={"name": "Main", "balance": "1250.50", "currency": "EUR"})
        self.assertEqual(r.status_code, 200, r.text[:300])
        self.assertEqual(json.loads((self.dir / "cash_accounts.json").read_text(encoding="utf-8"))
                         ["accounts"][0]["balance"], 1250.5)


class DamagedStatementTest(AppCase):
    """A statement file that is there but cannot be read counted as an empty
    account, without a word. The dashboard now says which file it is."""

    def portfolio(self, name: str, raw: bytes) -> dict:
        for f in self.dir.iterdir():
            f.unlink()
        (self.dir / name).write_bytes(raw)
        datafiles.refresh()
        cache.clear()
        for d in (sources._problems, sources._last_good):
            d.clear()
        return self.client.get("/api/portfolio").json()

    def test_a_damaged_statement_is_named_on_the_dashboard(self):
        for name, key in (("trades_trade_republic.json", "value"), ("trading212_statement.json", "value"),
                          ("income_trade_republic.json", "dividends")):
            good = (ROOT / "data" / name.replace(".json", ".sample.json")).read_bytes()
            with self.subTest(name):
                p = self.portfolio(name, good)
                self.assertGreater(p["totals"][key], 0)
                self.assertEqual(p["problems"], [])
                for raw in (good[:len(good) // 2], b"\x00\xff\xfe junk"):
                    p = self.portfolio(name, raw)
                    self.assertEqual(p["totals"][key], 0)
                    notes = [x["message"] for x in p["problems"]]
                    self.assertEqual(len(notes), 1, notes)                         # before: no note at all
                    self.assertIn(f"Your file {name} could not be read", notes[0])
                    self.assertIn("left out of the totals", notes[0])
                self.assertEqual(self.portfolio(name, good)["problems"], [])       # read again: the note goes
        self.addCleanup(sources._problems.clear)


if __name__ == "__main__":
    unittest.main()
