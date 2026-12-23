"""The pages never put text from outside into the script of a click handler,
and never into the page's HTML without esc().

A ticker, a name or a headline comes from a statement, a broker or a feed. Put
into onclick="open('…')" it runs as code as soon as it holds a quote: escaping
for HTML does not help there, the browser undoes it before the script runs.
Such text goes into a data-… attribute and the handler reads this.dataset.

Put into the page as `<p>${p}</p>` it becomes HTML: a holding called
<img src=x onerror=…> ran as script in the summary at the top of the page, in
the correlation card and next to every price (its currency). Every field of
an answer goes through esc(), numbers too: they can be text in a restored
backup. A link from an answer is an http(s) address or it is not a link.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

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
            for line, script in handlers((FRONTEND / name).read_text()):
                for expr in INTERPOLATION.findall(script):
                    if expr.strip() not in OWN_VALUES:
                        bad.append(f"{name}:{line}: ${{{expr}}} in {script[:80]}")
        self.assertEqual(bad, [], "use a data-… attribute and this.dataset instead")

    def test_the_check_sees_the_old_mistake(self):
        old = '''`<div onclick="openDetail('${esc(r.isin||r.ticker)}')">`'''
        found = [INTERPOLATION.findall(s) for _, s in handlers(old)]
        self.assertEqual(found, [["esc(r.isin||r.ticker)"]])


def interpolations(text: str):
    """(line, expression) of every ${…} in the file, nested ones too."""
    i = text.find("${")
    while i >= 0:
        depth, j = 1, i + 2
        while j < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            j += 1
        yield text.count("\n", 0, i) + 1, text[i + 2:j - 1].strip()
        i = text.find("${", i + 2)


# a field of something: r.name, c.pair[0], out.connection.label
FIELD = re.compile(r"[A-Za-z_$][\w$]*(?:\.[\w$]+|\[[^\]]*\])+")
# the page's own tables of words and colours
OWN_TABLES = ("TYPE_META[", "TYPE_LABEL[", "LV[", "LV.")
# Fields that may stand bare, each looked at by hand. Text: the template is
# shown with textContent, confirm() or a chart label, or the whole of it goes
# through esc() further on. Own: made by the page (a colour it worked out, a
# row of its own fee table, an index).
BARE = {
    "index.html": {
        "text": {"c.in_name", "from.in_name", "v.short", "c.label", "h.name", "own.name", "a.rate"},
        "own": {"b.it.i", "sh.bg", "sh.ink", "m.color", "m.label", "r.name", "r.sub"},
    },
    "settings.html": {
        "text": {"done.safety_copy", "rep.cash_balance_eur", "rep.merged_after", "m.app", "m.dir", "m.python",
                 "v.release", "v.short", "v.repo"},
        "own": {"a.dataset.doc", "a.fill", "a.on", "a.text", "g.bg", "g.panel2", "z.text", "p.base", "p.secondary",
                "t[0]", "t[1]", "f.level"},
    },
    "accounts.js": {
        "text": {"b.dataset.label", "bank.aspsp", "c.label", "inst.name", "out.connection.label",
                 "out.connection.summary", "rep.dividends", "rep.fills", "rep.orders", "rep.rows", "rep.skipped",
                 "rep.trades", "rep.used", "sel.value", "t.label"},
        "own": set(),
    },
}


def bare_fields(name: str, text: str):
    allowed = set().union(*BARE.get(name, {}).values())
    for line, expr in interpolations(text):
        if FIELD.fullmatch(expr) and not expr.endswith(".length") and not expr.startswith(OWN_TABLES) \
                and expr not in allowed:
            yield f"{name}:{line}: ${{{expr}}}"


class BareTextTest(unittest.TestCase):
    def test_every_field_of_an_answer_goes_through_esc(self):
        bad = [b for name in BARE for b in bare_fields(name, (FRONTEND / name).read_text())]
        self.assertEqual(bad, [], "write ${esc(…)}; if it is shown as text only, add it to BARE with the reason")

    def test_the_list_of_exceptions_has_nothing_left_over(self):
        for name, kinds in BARE.items():
            used = {expr for _, expr in interpolations((FRONTEND / name).read_text())}
            self.assertEqual(sorted(set().union(*kinds.values()) - used), [], name)

    def test_the_check_sees_the_old_mistakes(self):
        old = ('el.innerHTML=b.summary.map(p=>`<p>${p}</p>`)+`<b>${c.best_diversifier.pair.join(" and ")}</b>'
               ' ${r.price} <span class="tiny">${r.currency}</span> ${rows.length} ${esc(r.name)}`')
        self.assertEqual(list(bare_fields("x.html", old)), ["x.html:1: ${r.price}", "x.html:1: ${r.currency}"])

    def test_text_that_is_not_a_field_is_escaped_where_it_was_not(self):
        """What the check above cannot see (a plain name, a call): the places that were wrong."""
        page = (FRONTEND / "index.html").read_text()
        for wrong in ("${p}</p>", '.pair.join(" and ")}</b>', "${h.disclaimer||", "${h.message||", "${n}</div>`",
                      '${t.price??"—"}', 'href="${esc(n.url)}"', 'href="${esc(t.link)}"', 'href="${esc(p.link)}"',
                      '+" "+q.currency; }', "if(c.help) "):
            self.assertFalse(wrong in page, wrong)
        self.assertFalse("if (c.help) " in (FRONTEND / "settings.html").read_text())
        self.assertTrue("if (!https(out.url))" in (FRONTEND / "accounts.js").read_text())


@unittest.skipIf(NODE is None, "node is not installed")
class LinkTest(unittest.TestCase):
    """A link built from an answer: an http(s) address, a page of this app, or nothing."""

    def run_js(self, helper: str, values: list) -> list:
        html = (FRONTEND / "index.html").read_text()
        lines = [l for l in html.splitlines() if l.strip().startswith(("const esc=", f"const {helper}="))]
        js = "\n".join(lines) + f"\nconsole.log(JSON.stringify({json.dumps(values)}.map({helper})));"
        out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30, env={"PATH": ""})
        if out.returncode:
            raise AssertionError(out.stderr)
        return json.loads(out.stdout)

    HOSTILE = ["javascript:alert(1)", " JaVaScRiPt:alert(1)", "data:text/html,<script>alert(1)</script>",
               "//evil.example/x", "vbscript:x", "", None]

    def test_a_link_in_a_tip(self):
        self.assertEqual(self.run_js("safeHref", self.HOSTILE), ["#"] * len(self.HOSTILE))
        self.assertEqual(self.run_js("safeHref", ["https://www.gov.uk/a?b=1&c=2", "/settings#cash", "#income", 'https://x/"y']),
                         ["https://www.gov.uk/a?b=1&amp;c=2", "/settings#cash", "#income", "https://x/&quot;y"])

    def test_a_news_link(self):
        self.assertEqual(self.run_js("lkSafeUrl", self.HOSTILE + ["/settings"]), ["#"] * (len(self.HOSTILE) + 1))
        self.assertEqual(self.run_js("lkSafeUrl", ["http://news.example/b"]), ["http://news.example/b"])


class LoginPageTest(unittest.TestCase):
    """The login page is the one page a stranger can open. It runs its own four
    small scripts and nothing else: each is named by its checksum in the
    page's Content-Security-Policy, so no 'unsafe-inline' applies there."""

    PAGE = (FRONTEND / "login.html").read_text()

    def policy(self) -> str:
        m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)"', self.PAGE)
        self.assertIsNotNone(m, "login.html has no Content-Security-Policy of its own")
        return m.group(1)

    def test_the_policy_names_exactly_the_scripts_in_the_page(self):
        import base64
        import hashlib
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", self.PAGE, re.S)
        want = "script-src " + " ".join(
            "'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'" for s in scripts)
        self.assertEqual(self.policy(), want, "a script changed: put this line in the page's policy")

    def test_nothing_else_can_run(self):
        self.assertNotIn("unsafe", self.policy())
        self.assertNotIn("'self'", self.policy())
        self.assertLess(self.PAGE.index("Content-Security-Policy"), self.PAGE.index("<script"))
        self.assertEqual(re.findall(r"<script[^>]*\bsrc=", self.PAGE), [], "a script file would be refused")
        self.assertEqual(re.findall(r"\bon[a-z]+\s*=", self.PAGE), [], "an on…= handler would be refused")
        self.assertNotIn("javascript:", self.PAGE)


@unittest.skipIf(NODE is None, "node is not installed")
class EscapeTest(unittest.TestCase):
    def esc(self, page: str, text: str) -> str:
        html = (FRONTEND / page).read_text()
        line = next(l for l in html.splitlines() if l.strip().startswith("const esc="))
        js = line + f"\nconsole.log(JSON.stringify(esc({json.dumps(text)})));"
        out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30, env={"PATH": ""})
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
