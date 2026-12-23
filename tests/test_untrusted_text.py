"""Text the app did not write itself (a news feed's link, a name typed in
Settings or restored from a backup file) must stay text on the page: it never
becomes a link that runs script, or part of a button's script."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from backend import cash, datafiles, finances, github_sync, main, market

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
SETTINGS = (ROOT / "frontend" / "settings.html").read_text(encoding="utf-8")

HOSTILE = ["O'Brien", 'say "hi"', "back\\slash", "');window.pwned=1;//", "&#39;);pwned();//", "&quot;+pwned()+&quot;",
           '"><img src=x onerror=pwned()>', "</script><script>pwned()</script>", "a\u2028b", "${pwned()}", "\\');pwned();//"]


class NewsLinkTest(unittest.TestCase):
    def test_a_news_link_is_http_or_left_out(self):
        """Before: whatever Yahoo sent as the link was shown as a link, "javascript:..." too."""
        items = [{"content": {"title": "Fine", "canonicalUrl": {"url": "https://news.example/a"}, "provider": {"displayName": "N"}}},
                 {"content": {"title": "Script", "canonicalUrl": {"url": "javascript:alert(document.cookie)"}}},
                 {"title": "Data", "link": "data:text/html,<script>alert(1)</script>", "publisher": "P"},
                 {"title": "Spaces", "link": " JaVaScRiPt:alert(1)"},
                 {"title": "Old shape", "link": "http://news.example/b", "publisher": "P"},
                 {"title": "No link"}]
        yf = types.ModuleType("yfinance")
        yf.Ticker = lambda t: types.SimpleNamespace(news=items)
        with mock.patch.dict(sys.modules, {"yfinance": yf}), mock.patch.dict(market._news_cache, {}, clear=True):
            got = {n["title"]: n["url"] for n in market.news("TEST")}
        self.assertEqual(got, {"Fine": "https://news.example/a", "Script": "", "Data": "", "Spaces": "",
                               "Old shape": "http://news.example/b", "No link": ""})


class SettingsButtonsTest(unittest.TestCase):
    """The Save and Remove buttons in Settings carry the entry's name in their
    onclick. Before, the name was quoted by hand (only ' was escaped), so a
    name with a double quote or "&#39;" ended the script and ran as code."""

    def test_no_name_is_quoted_by_hand_any_more(self):
        self.assertNotIn(""".replace(/'/g,"\\\\'")""", SETTINGS)
        self.assertNotIn("${E(", SETTINGS)
        self.assertNotIn("onclick='", SETTINGS)
        self.assertNotRegex(SETTINGS, r"onclick=\"(saveAccount|delAccount|delFin|saveAsset|editIncome)\([^\"]*'\$\{(?!id\}|k\})")

    @unittest.skipIf(NODE is None, "node is not installed")
    def test_any_name_reaches_the_handler_as_that_name_and_nothing_runs(self):
        helper = re.search(r"^\s*const J=.*$", SETTINGS, re.M).group(0)
        script = helper + """
        const names = JSON.parse(process.argv[2]);
        // what the browser does with an attribute's text, once, left to right
        const NAMED = {quot: '"', lt: "<", gt: ">", amp: "&"};
        const decode = t => t.replace(/&(?:#(\\d+)|(quot|lt|gt|amp));/g, (m, n, w) => n ? String.fromCharCode(n) : NAMED[w]);
        const out = [];
        for (const name of names) {
          const attr = `delFin('loans',${J(name)})`;            // as written into onclick="..."
          const whole = `saveAsset(${J(name)},'id',${J(name)},${J("EUR")},${Number("1;pwned()")||0},${J(name)})`;
          const edit = `editIncome(${J({name, amount: 1})})`;
          let pwned = 0, got = [];
          const f = (...a) => got.push(a);
          for (const code of [attr, whole, edit]) {
            if (/["<>]/.test(code)) { pwned = "raw quote or tag in the attribute"; break; }
            new Function("delFin", "saveAsset", "editIncome", "pwned", "window", decode(code))(f, f, f, () => { pwned++; }, {set pwned(v) { pwned++; }});
          }
          out.push({pwned, got});
        }
        console.log(JSON.stringify(out));
        """
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "check.js"
            path.write_text(script, encoding="utf-8")
            run = subprocess.run([NODE, str(path), json.dumps(HOSTILE)], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        for name, r in zip(HOSTILE, json.loads(run.stdout)):
            self.assertEqual(r["pwned"], 0, name)
            self.assertEqual(r["got"], [["loans", name], [name, "id", name, "EUR", 0, name], [{"name": name, "amount": 1}]], name)


class CurrencyCodeTest(unittest.TestCase):
    """A currency is shown next to every amount. Before, any text was saved as one."""

    def setUp(self):
        from starlette.testclient import TestClient
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        data = Path(tmp.name)
        for p in (mock.patch.object(datafiles, "_SEARCH_DIRS", [data]), mock.patch.object(datafiles, "DATA_DIR", data),
                  mock.patch.object(cash, "DATA_DIR", data), mock.patch.object(finances, "DATA_DIR", data),
                  mock.patch.object(github_sync, "push_vault_async", lambda *a, **k: None),
                  mock.patch.object(main, "_DASH_PASS", "")):
            p.start()
            self.addCleanup(p.stop)
        datafiles.refresh()
        self.addCleanup(datafiles.refresh)
        self.client = TestClient(main.app, base_url="http://localhost:8000")

    def test_only_a_code_is_saved(self):
        for bad in ("<img src=x onerror=alert(1)>", "E U", "€", "12", "EURO!"):
            r = self.client.post("/api/cash", data={"name": "A", "balance": "1", "currency": bad})
            self.assertIn(r.status_code, (400, 422), bad)
            r = self.client.post("/api/finances/loans", data={"name": "L", "balance": "1", "currency": bad})
            self.assertIn(r.status_code, (400, 422), bad)
        r = self.client.post("/api/cash", data={"name": "A", "balance": "1", "currency": "gbp"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["accounts"][0]["currency"], "GBP")
        r = self.client.post("/api/finances/expenses", data={"name": "Rent", "monthly_eur": "5", "currency": "usd"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["expenses"][0]["currency"], "USD")

    def test_an_entry_with_a_slash_in_its_name_can_be_removed(self):
        """Before: "Car / bike" could be added but not removed (the address did not match)."""
        from urllib.parse import quote
        name = "Car / bike //"
        self.assertEqual(self.client.post("/api/cash", data={"name": name, "balance": "1"}).status_code, 200)
        self.assertEqual(self.client.post("/api/finances/loans", data={"name": name, "balance": "1"}).status_code, 200)
        r = self.client.delete("/api/cash/" + quote(name, safe=""))
        self.assertEqual((r.status_code, r.json()["accounts"]), (200, []))
        r = self.client.delete("/api/finances/loans/" + quote(name, safe=""))
        self.assertEqual((r.status_code, r.json()["loans"]), (200, []))


if __name__ == "__main__":
    unittest.main()
