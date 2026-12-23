"""Build the downloadable Fiop app on this computer (Mac or Windows).

    pip install --require-hashes -r desktop/requirements.txt
    python desktop/build.py 0.2.0

Makes, in desktop/dist/:
  Mac with Apple silicon   Fiop-Mac.dmg
  Mac with Intel           Fiop-Mac-Intel.dmg
  Windows                  Fiop-Windows-Setup.exe (needs Inno Setup 6: https://jrsoftware.org)

GitHub builds all three by itself for every release (.github/workflows/desktop.yml),
so you only need this to try a change. The file names must match
backend/version.py ASSETS: the app links to them when an update is out.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop"
DIST = DESKTOP / "dist"
BUILD_JSON = ROOT / "backend" / "build.json"
NOTICES = ROOT / "THIRD_PARTY_NOTICES.txt"     # other projects' licences, put inside the app (desktop/notices.py)


def run(*cmd: str, **kw) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def commit() -> str | None:
    sha = os.environ.get("GITHUB_SHA")
    if not sha:
        try:
            sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                 text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            sha = None
    return sha


def pyinstaller() -> None:
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--distpath", str(DIST), "--workpath", str(DESKTOP / "build"), str(DESKTOP / "fiop.spec"))


def mac_dmg() -> Path:
    name = "Fiop-Mac.dmg" if platform.machine() == "arm64" else "Fiop-Mac-Intel.dmg"
    stage = DESKTOP / "build" / "dmg"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    run("ditto", str(DIST / "Fiop.app"), str(stage / "Fiop.app"))   # ditto keeps the app's signature intact
    (stage / "Applications").symlink_to("/Applications")
    out = DIST / name
    out.unlink(missing_ok=True)
    run("hdiutil", "create", "-volname", "Fiop", "-srcfolder", str(stage), "-ov",
        "-format", "UDZO", str(out))
    return out


def windows_setup(release: str) -> Path:
    iscc = shutil.which("iscc") or shutil.which("ISCC")
    for guess in (r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe", r"C:\Program Files\Inno Setup 6\ISCC.exe"):
        if not iscc and Path(guess).is_file():
            iscc = guess
    if not iscc:
        sys.exit("Inno Setup 6 is needed to make the installer: https://jrsoftware.org/isdl.php")
    run(iscc, f"/DAppVersion={release}", str(DESKTOP / "installer.iss"))
    return DIST / "Fiop-Windows-Setup.exe"


def main() -> None:
    if len(sys.argv) != 2 or not re.match(r"^v?\d+(\.\d+){1,3}$", sys.argv[1]):
        sys.exit("Usage: python desktop/build.py 0.2.0")
    release = sys.argv[1].lstrip("v")
    if sys.platform not in ("darwin", "win32"):
        sys.exit("The app is built on a Mac or on Windows. On Linux, run ./run.sh.")
    BUILD_JSON.write_text(json.dumps({"release": release, "commit": commit(),
                                      "date": date.today().isoformat()}) + "\n", encoding="utf-8")
    try:
        run(sys.executable, str(DESKTOP / "notices.py"), "--full", str(NOTICES))
        pyinstaller()
    finally:
        BUILD_JSON.unlink(missing_ok=True)   # a source checkout reads its version from git
        NOTICES.unlink(missing_ok=True)
    out = mac_dmg() if sys.platform == "darwin" else windows_setup(release)
    print(f"Made {out} ({out.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
