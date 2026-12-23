"""Write the list of other projects' software that the downloadable app
contains, with their licences, from the installed packages' own metadata.

    python desktop/notices.py                 THIRD_PARTY_NOTICES.md: the table (kept in the repo)
    python desktop/notices.py --full FILE     the table and every licence text (put inside the app
                                              by desktop/build.py, for the system it is built on)

Run it in the environment the app is built from (pip install --require-hashes
-r desktop/requirements.txt). Packages that desktop/requirements.txt pins for
another system (Windows-only on a Mac, and so on) are looked up on PyPI for
the table; pass --offline to leave them out.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "desktop" / "requirements.txt"
OUT = ROOT / "THIRD_PARTY_NOTICES.md"
NOT_IN_THE_APP = {"pip", "setuptools", "wheel", "uv"}          # tools of the build, not parts of the app
LICENCE_FILE = re.compile(r"(^|/)(licen[cs]e|copying|notice|authors)[^/]*$", re.I)
VENDORED = [("Chart.js", "4.6.1", "MIT", "https://www.chartjs.org", "frontend/vendor/LICENSE-chartjs.txt"),
            ("Inter (font)", "v20 subsets", "OFL-1.1", "https://rsms.me/inter/", "frontend/vendor/LICENSE-inter.txt")]


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def licence_of(meta) -> str:
    """The licence a package states: the SPDX expression, else its short
    licence field, else its "License ::" classifiers."""
    expr = (meta.get("License-Expression") or "").strip()
    if expr:
        return expr
    short = (meta.get("License") or "").strip()
    if short and "\n" not in short and len(short) <= 60:
        return short
    found = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    return ", ".join(dict.fromkeys(found)) or (short.splitlines()[0][:60] if short else "see the package")


def home_of(meta) -> str:
    for line in meta.get_all("Project-URL") or []:
        label, _, url = line.partition(",")
        if label.strip().lower() in ("homepage", "home", "source", "repository", "source code", "github"):
            return url.strip()
    return (meta.get("Home-page") or "").strip() or f"https://pypi.org/project/{meta.get('Name')}/"


def installed() -> dict[str, dict]:
    out = {}
    for dist in metadata.distributions():
        meta = dist.metadata
        name = meta.get("Name")
        if not name or norm(name) in NOT_IN_THE_APP:
            continue
        texts = []
        for f in dist.files or []:
            if ".dist-info/" in str(f) and LICENCE_FILE.search(str(f).split(".dist-info/", 1)[1]):
                try:
                    texts.append((str(f).split(".dist-info/", 1)[1],
                                  Path(f.locate()).read_text(encoding="utf-8", errors="replace")))
                except OSError:
                    pass
        out[norm(name)] = {"name": name, "version": dist.version, "licence": licence_of(meta),
                           "home": home_of(meta), "texts": texts, "only": ""}
    return out


def pinned() -> list[tuple[str, str, str]]:
    """(name, version, marker) of every package desktop/requirements.txt pins."""
    out = []
    for line in LOCK.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Za-z0-9_.-]+)==([^ ;\\]+)(?: ; ([^\\]+?))?\s*\\?$", line)
        if m:
            out.append((m.group(1), m.group(2), (m.group(3) or "").strip()))
    return out


def from_pypi(name: str, version: str) -> dict | None:
    try:
        with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=20) as r:
            info = json.load(r)["info"]
    except Exception:
        return None
    licence = (info.get("license_expression") or "").strip()
    if not licence:
        short = (info.get("license") or "").strip()
        found = [c.split("::")[-1].strip() for c in info.get("classifiers") or [] if c.startswith("License ::")]
        licence = short if short and "\n" not in short and len(short) <= 60 else ", ".join(dict.fromkeys(found)) or "see the package"
    urls = info.get("project_urls") or {}
    home = next((u for k, u in urls.items() if k.lower() in ("homepage", "home", "source", "repository")), None)
    return {"name": info.get("name") or name, "version": version, "licence": licence,
            "home": home or info.get("home_page") or f"https://pypi.org/project/{name}/", "texts": []}


def where(marker: str) -> str:
    if "win32" in marker and "!=" not in marker:
        return "Windows only"
    if "darwin" in marker:
        return "Mac only"
    return ""


def collect(offline: bool) -> list[dict]:
    have = installed()
    rows = dict(have)
    for name, version, marker in pinned():
        key = norm(name)
        if key in have:
            have[key]["only"] = have[key]["only"] or where(marker)
            continue
        if offline or "emscripten" in marker and "win32" not in marker and "!=" not in marker:
            continue                        # the app is not built for that system
        found = from_pypi(name, version)
        if found:
            rows[key] = {**found, "only": where(marker)}
    return sorted(rows.values(), key=lambda r: r["name"].lower())


def python_itself() -> tuple[str, str]:
    version = ".".join(map(str, sys.version_info[:3]))
    for p in (Path(sys.base_prefix) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE",
              Path(sys.base_prefix) / "lib" / f"python{sys.version_info[0]}.{sys.version_info[1]}" / "LICENSE.txt"):
        if p.is_file():
            return version, p.read_text(encoding="utf-8", errors="replace")
    return version, "See https://docs.python.org/3/license.html"


def table(rows: list[dict]) -> str:
    lines = ["# Other projects' software in Fiop", "",
             "Fiop itself is free software under the [AGPL-3.0](LICENSE). The downloadable app (Mac and",
             "Windows) also contains the software below, each under its own licence. A copy run from the",
             "source code installs the same packages from `requirements.txt`.", "",
             "This file is made by `desktop/notices.py` from the packages' own information; do not edit it",
             "by hand. Each download holds the full licence texts in `THIRD_PARTY_NOTICES.txt`.", "",
             "## In the pages", "", "| Software | Version | Licence | Text |", "|---|---|---|---|"]
    lines += [f"| [{n}]({home}) | {v} | {lic} | [{Path(text).name}]({text}) |" for n, v, lic, home, text in VENDORED]
    lines += ["", "## In the app", "", "| Software | Version | Licence | |", "|---|---|---|---|",
              "| [Python](https://www.python.org) | 3.12 | PSF-2.0 | |"]
    lines += [f"| [{r['name']}]({r['home']}) | {r['version']} | {r['licence']} | {r['only']} |" for r in rows]
    return "\n".join(lines) + "\n"


def full(rows: list[dict]) -> str:
    rule = "=" * 78
    parts = [table(rows).replace("](LICENSE)", "]"), rule, "LICENCE TEXTS", rule, ""]
    for n, v, lic, _home, text in VENDORED:
        parts += [rule, f"{n} {v} ({lic})", rule, (ROOT / text).read_text(encoding="utf-8"), ""]
    version, text = python_itself()
    parts += [rule, f"Python {version}", rule, text, ""]
    for r in rows:
        for fname, text in r["texts"]:
            parts += [rule, f"{r['name']} {r['version']} ({r['licence']}): {fname}", rule, text, ""]
        if not r["texts"]:
            parts += [rule, f"{r['name']} {r['version']} ({r['licence']})", rule,
                      f"No licence file in the package; see {r['home']}", ""]
    return "\n".join(parts)


def main(argv: list[str]) -> None:
    offline = "--offline" in argv
    rows = collect(offline or "--full" in argv)
    if "--full" in argv:
        out = Path(argv[argv.index("--full") + 1])
        out.write_text(full([r for r in rows if r["texts"] or r["name"]]), encoding="utf-8")
    else:
        out = OUT
        out.write_text(table(rows), encoding="utf-8")
    print(f"Wrote {out} ({len(rows)} packages)")


if __name__ == "__main__":
    main(sys.argv[1:])
