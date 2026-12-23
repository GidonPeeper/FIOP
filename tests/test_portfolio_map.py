"""The Overview's portfolio map (frontend/index.html, between the portfolio-map
markers), run in node: block sizes and colours."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tests import NODE_ENV

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")


def run_js(body: str):
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    start = html.index("/* portfolio-map:start")
    end = html.index("/* portfolio-map:end */")
    js = "const pct=n=>String(n);\n" + html[start:end] + "\nconsole.log(JSON.stringify((()=>{" + body + "})()));"
    out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30, env=NODE_ENV)
    if out.returncode:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


@unittest.skipIf(NODE is None, "node is not installed")
class SquarifyTest(unittest.TestCase):
    def layout(self, values, w, h):
        vals = sorted(values, reverse=True)
        return vals, run_js(f"return squarify({json.dumps([{'v': v, 'i': i} for i, v in enumerate(vals)])},{w},{h});")

    def test_each_block_gets_its_share_of_the_area(self):
        # 50% / 30% / 15% / 5% of a 400 x 300 box (120,000 px²): 60,000 / 36,000 / 18,000 / 6,000.
        vals, blocks = self.layout([50, 30, 15, 5], 400, 300)
        self.assertEqual(len(blocks), 4)
        for b in blocks:
            share = vals[b["it"]["i"]] / sum(vals)
            self.assertAlmostEqual(b["w"] * b["h"], share * 400 * 300, delta=0.5)

    def test_blocks_fill_the_box_without_overlap(self):
        vals, blocks = self.layout([31, 17, 12, 9, 8, 7, 5, 4, 3, 2, 1, 0.5, 0.2], 900, 420)
        self.assertEqual(len(blocks), len(vals))
        self.assertAlmostEqual(sum(b["w"] * b["h"] for b in blocks), 900 * 420, delta=1)
        for b in blocks:
            self.assertGreaterEqual(b["x"], -1e-6)
            self.assertGreaterEqual(b["y"], -1e-6)
            self.assertLessEqual(b["x"] + b["w"], 900 + 1e-6)
            self.assertLessEqual(b["y"] + b["h"], 420 + 1e-6)
        for i, a in enumerate(blocks):
            for b in blocks[i + 1:]:
                ox = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
                oy = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
                self.assertFalse(ox > 1e-6 and oy > 1e-6, f"{a} overlaps {b}")

    def test_blocks_stay_close_to_square(self):
        # Ten equal holdings in a 2:1 box: squarified, no block is a thin strip.
        _, blocks = self.layout([10] * 10, 600, 300)
        worst = max(max(b["w"] / b["h"], b["h"] / b["w"]) for b in blocks)
        self.assertLess(worst, 2.5)

    def test_one_holding_fills_the_box(self):
        _, blocks = self.layout([100], 320, 280)
        self.assertEqual([(b["x"], b["y"], b["w"], b["h"]) for b in blocks], [(0, 0, 320, 280)])

    def test_nothing_to_draw(self):
        self.assertEqual(run_js("return squarify([],300,200);"), [])
        self.assertEqual(run_js("return squarify([{v:1}],0,200);"), [])


@unittest.skipIf(NODE is None, "node is not installed")
class ShadeTest(unittest.TestCase):
    N, UP, DOWN = "#243040", "#34c77b", "#f2707b"   # dark theme --panel3, --green, --red

    def shade(self, p):
        return run_js(f"return mapShade({json.dumps(p)},{json.dumps(self.N)},{json.dumps(self.UP)},{json.dumps(self.DOWN)});")

    def test_unknown_and_flat_are_the_neutral_grey(self):
        self.assertEqual(self.shade(None)["bg"], self.N)
        self.assertEqual(self.shade(0)["bg"], self.N)
        self.assertEqual(self.shade(0.004)["bg"], self.N)

    def test_three_percent_or_more_is_full_colour(self):
        self.assertEqual(self.shade(3)["bg"], self.UP)
        self.assertEqual(self.shade(7.5)["bg"], self.UP)
        self.assertEqual(self.shade(-3)["bg"], self.DOWN)

    def test_bigger_moves_are_stronger(self):
        # distance from the neutral grey grows with the size of the move
        def dist(c):
            a = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
            b = [int(self.N[i:i + 2], 16) for i in (1, 3, 5)]
            return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5
        ups = [dist(self.shade(p)["bg"]) for p in (0.1, 0.5, 1, 2, 3)]
        downs = [dist(self.shade(-p)["bg"]) for p in (0.1, 0.5, 1, 2, 3)]
        self.assertEqual(ups, sorted(ups))
        self.assertEqual(downs, sorted(downs))
        self.assertGreater(ups[0], 0)

    def test_text_is_readable_on_every_fill(self):
        def lum(c):
            def lin(v):
                v /= 255
                return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
            r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
            return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
        for theme in (("#243040", "#34c77b", "#f2707b"), ("#e4e9f0", "#0c7445", "#c8323f")):
            self.N, self.UP, self.DOWN = theme
            for p in (None, 0, 0.3, -0.3, 1, -1, 2, -2, 3, -3):
                s = self.shade(p)
                a, b = lum(s["bg"]), lum(s["ink"])
                ratio = (max(a, b) + 0.05) / (min(a, b) + 0.05)
                self.assertGreaterEqual(ratio, 4.5, f"{theme} {p} {s}")

    def test_label_drops_the_exchange_suffix(self):
        self.assertEqual(run_js('return [mapLabel({ticker:"PACW.L",name:"x"}),mapLabel({ticker:"ASML",name:"x"}),mapLabel({ticker:null,name:"Fund"})];'),
                         ["PACW", "ASML", "Fund"])


if __name__ == "__main__":
    unittest.main()
