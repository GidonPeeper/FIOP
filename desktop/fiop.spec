# PyInstaller recipe for the downloadable app. Run it through desktop/build.py.
# Only files that git tracks (or would track) are bundled: everything in
# .gitignore, such as your own data/ files and .env, can never end up inside.
import subprocess
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent
RELEASE = (ROOT / "backend" / "build.json").is_file()


def git_files():
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [line for line in out.splitlines() if (ROOT / line).is_file()]


def wanted(name):
    if name.startswith("frontend/"):
        return True
    if name.startswith("backend/") and not name.endswith((".py", ".md")):
        return True
    if name.startswith("data/") and ".sample." in name:
        return True
    return name in ("LICENSE", "DISCLAIMER.md", "THIRD_PARTY_NOTICES.md", "desktop/icon-64.png")


datas = [(str(ROOT / f), str(Path(f).parent)) for f in git_files() if wanted(f)]
if RELEASE:
    datas.append((str(ROOT / "backend" / "build.json"), "backend"))
if (ROOT / "THIRD_PARTY_NOTICES.txt").is_file():        # written by desktop/build.py for this build
    datas.append((str(ROOT / "THIRD_PARTY_NOTICES.txt"), "."))
datas += collect_data_files("pdfminer")

hidden = collect_submodules("backend") + collect_submodules("uvicorn")
if sys.platform == "win32":
    hidden += ["pystray._win32"]

a = Analysis(
    [str(ROOT / "desktop" / "fiop_app.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=hidden,
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "PyQt5", "PyQt6", "PySide6", "notebook"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Fiop",
    console=False,
    icon=str(ROOT / "desktop" / ("Fiop.icns" if sys.platform == "darwin" else "Fiop.ico")),
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Fiop", upx=False)

def mac_min_version(binaries):
    """The newest macOS that any bundled library needs, so an older Mac says
    "needs macOS X" instead of failing to start."""
    import re
    best = (11, 0)
    for _dest, src, _kind in binaries:
        try:
            out = subprocess.run(["otool", "-l", src], capture_output=True, text=True, timeout=30).stdout
        except Exception:
            continue
        old = False
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("cmd "):
                old = line == "cmd LC_VERSION_MIN_MACOSX"
            m = re.match(r"^(?:minos|version) (\d+)\.(\d+)", line)
            if m and (line.startswith("minos") or old):
                best = max(best, (int(m.group(1)), int(m.group(2))))
    return f"{best[0]}.{best[1]}"


if sys.platform == "darwin":
    import json
    release = json.loads((ROOT / "backend" / "build.json").read_text())["release"] if RELEASE else "0.0.0"
    min_mac = mac_min_version(a.binaries)
    print(f"Fiop.app needs macOS {min_mac} or newer")
    app = BUNDLE(
        coll,
        name="Fiop.app",
        icon=str(ROOT / "desktop" / "Fiop.icns"),
        bundle_identifier="io.github.gidonpeeper.fiop",
        info_plist={
            "CFBundleName": "Fiop",
            "CFBundleDisplayName": "Fiop",
            "CFBundleShortVersionString": release,
            "CFBundleVersion": release,
            "LSMinimumSystemVersion": min_mac,
            "NSHighResolutionCapable": True,
            "NSHumanReadableCopyright": "Fiop: finances in one place. Free software under the AGPL-3.0.",
        },
    )
