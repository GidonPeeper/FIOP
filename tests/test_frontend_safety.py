"""The pages never put text from outside into the script of a click handler.

A ticker, a name or a headline comes from a statement, a broker or a feed. Put
into onclick="open('…')" it runs as code as soon as it holds a quote: escaping
for HTML does not help there, the browser undoes it before the script runs.
Such text goes into a data-… attribute and the handler reads this.dataset.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from tests import NODE_ENV

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
NODE = shutil.which("node")
PAGES = ["index.html", "login.html", "accounts.js"]

# on…="…" inside a template string, with what it interpolates
HANDLER = re.compile(r'\bon[a-z]+=\\?"([^"]*)"')
INTERPOLATION = re.compile(r"\$\{([^}]*)\}")
# values made by the page itself (a hash, an element id, a range name), never text from outside
OWN_VALUES = {"key", "id", "rng"}


def handlers(text: str):
    for m in HANDLER.finditer(text):
        yield text.count("\n", 0, m.start()) + 1, m.group(1)


class HandlerTest(unittest.TestCase):
    def test_no_outside_text_in_a_handlers_script(self):
        bad = []
        for name in PAGES:
            for line, script in handlers((FRONTEND / name).read_text(encoding="utf-8")):
                for expr in INTERPOLATION.findall(script):
                    if expr.strip() not in OWN_VALUES:
                        bad.append(f"{name}:{line}: ${{{expr}}} in {script[:80]}")
        self.assertEqual(bad, [], "use a data-… attribute and this.dataset instead")

    def test_the_check_sees_the_old_mistake(self):
        old = '''`<div onclick="openDetail('${esc(r.isin||r.ticker)}')">`'''
        found = [INTERPOLATION.findall(s) for _, s in handlers(old)]
        self.assertEqual(found, [["esc(r.isin||r.ticker)"]])


@unittest.skipIf(NODE is None, "node is not installed")
class EscapeTest(unittest.TestCase):
    def esc(self, page: str, text: str) -> str:
        html = (FRONTEND / page).read_text(encoding="utf-8")
        line = next(l for l in html.splitlines() if l.strip().startswith("const esc="))
        js = line + f"\nconsole.log(JSON.stringify(esc({json.dumps(text)})));"
        out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30, env=NODE_ENV)
        if out.returncode:
            raise AssertionError(out.stderr)
        return json.loads(out.stdout)

    def test_quotes_of_every_kind_are_escaped(self):
        for page in ("index.html", "settings.html"):
            got = self.esc(page, """<b a="1" b='2' c=`3`>&""")
            for ch in "<>\"'`":
                self.assertNotIn(ch, got, page)
            self.assertEqual(got, "&lt;b a=&quot;1&quot; b=&#39;2&#39; c=&#96;3&#96;&gt;&amp;")

    def test_plain_text_is_unchanged(self):
        self.assertEqual(self.esc("index.html", "Vanguard FTSE All-World (VWRL.L) 5%"),
                         "Vanguard FTSE All-World (VWRL.L) 5%")


if __name__ == "__main__":
    unittest.main()
