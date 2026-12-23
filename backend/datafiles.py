"""Locate the user's private data files across deployment styles.

Locally the real files live in `data/`. On Render, Secret Files are mounted at
the service root and `/etc/secrets/` — NOT inside `data/` — which silently sent
deployments into demo mode. This resolver checks every sensible location and
reports what it found, so the UI can show which sources are live vs sample.
"""

from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The example files that ship with the app.
SAMPLE_DIR = ROOT / "data"
# Where the user's own files are kept: data/ next to the code, or the folder in
# FIOP_DATA_DIR (the downloadable app sets it to the user's own app-data folder,
# because the app's own files can't be written to).
DATA_DIR = Path(os.environ["FIOP_DATA_DIR"]).expanduser() if os.environ.get("FIOP_DATA_DIR") else SAMPLE_DIR

# The data folder holds broker keys, bank-link keys and statements. Whatever
# this program creates is for its own user only: files rw-------, folders
# rwx------ (on Mac and Linux; Windows keeps a user's folders private itself).
# Before, files were readable by every user of the computer.
if os.name == "posix":
    os.umask(0o077)


def make_private(folder: Path | None = None) -> int:
    """Close the data folder and the files already in it to other users of
    this computer (files written by an older version were readable by all).
    The example files that ship with the app are left alone. Returns how many
    were changed; never raises."""
    if os.name != "posix":
        return 0
    folder = Path(folder or DATA_DIR)
    changed = 0

    def close(path: Path, mode: int) -> None:
        nonlocal changed
        try:
            st = path.lstat()
            if path.is_symlink() or st.st_uid != os.getuid() or st.st_mode & 0o777 == mode:
                return
            os.chmod(path, mode)
            changed += 1
        except OSError:
            pass

    try:
        if not folder.is_dir():
            return 0
        close(folder, 0o700)
        for p in folder.iterdir():
            if p.is_dir() and not p.is_symlink():
                close(p, 0o700)
                for q in p.iterdir():
                    if q.is_file():
                        close(q, 0o600)
            elif p.is_file() and ".sample." not in p.name:
                close(p, 0o600)
    except OSError:
        pass
    return changed

_SEARCH_DIRS = [
    Path(os.environ["STOCK_DATA_DIR"]) if os.environ.get("STOCK_DATA_DIR") else None,
    DATA_DIR,                # local development
    ROOT,                    # Render secret files (repo root)
    Path("/etc/secrets"),    # Render secret files (canonical mount)
]


def _find_real(name: str) -> Path | None:
    """The user's own file for `name` in any search location, or None.
    Matching is forgiving: exact name first, then any file in the search dirs
    whose (lowercased) name contains the expected stem — so `Degiro_Account (1).csv`
    or an oddly-renamed secret file still gets picked up."""
    stem, suffix = name.rsplit(".", 1)
    for d in _SEARCH_DIRS:
        if d is not None and (d / name).exists():
            return d / name
    for d in _SEARCH_DIRS:
        if d is None or not d.is_dir():
            continue
        try:
            for p in d.iterdir():
                n = p.name.lower()
                if (p.is_file() and stem.lower() in n and n.endswith("." + suffix)
                        and ".sample." not in n):
                    return p
        except OSError:
            continue
    return None


# Files that hold the user's own data. Once any of them exists (or a broker key
# is set), the sample files are never used: a friend who only uses Trading 212
# must not see the sample DeGiro account added to their totals.
_OWN_FILES = ("degiro_account.csv", "trades_trade_republic.json", "income_trade_republic.json",
              "trading212_statement.json", "connections.json", "cash_accounts.json",
              "finances.json", "manual_holdings.json")
_T212_ENV = re.compile(r"^T212_(?:[A-Z0-9_]+?_)?API_KEY$")
_own: list = [0.0, None]   # [checked at (monotonic), result]


def has_own_data() -> bool:
    """True once the user has added any data of their own. Checked at most
    every few seconds (it looks at the disk)."""
    now = time.monotonic()
    if _own[1] is None or now - _own[0] > 5:
        own = any(v.strip() for k, v in os.environ.items() if _T212_ENV.match(k)) \
            or any(_find_real(n) for n in _OWN_FILES)
        _own[0], _own[1] = now, own
    return bool(_own[1])


def demo() -> bool:
    """Demo mode: nothing of the user's own yet, so the sample data is shown."""
    return not has_own_data()


def refresh() -> None:
    """Re-check has_own_data() on the next call (after a file was written)."""
    _own[1] = None


def resolve(name: str) -> tuple[Path, bool]:
    """Return (path, is_real). Without a real file: the bundled sample
    (data/<stem>.sample.<suffix>) in demo mode, else a path that does not exist
    (the source then simply has no data)."""
    found = _find_real(name)
    if found is not None:
        return found, True
    if demo():
        stem, suffix = name.rsplit(".", 1)
        return SAMPLE_DIR / f"{stem}.sample.{suffix}", False
    return DATA_DIR / name, False


EXPECTED = [("degiro", "degiro_account.csv"),
            ("trade_republic", "trades_trade_republic.json"),
            ("tr_income", "income_trade_republic.json"),
            ("t212_statement", "trading212_statement.json")]


def status() -> dict:
    """Which data sources are real vs sample — surfaced at /api/datastatus.
    Includes a directory listing of the search locations (names only) so a
    misnamed upload/secret file is diagnosable from the UI."""
    out: dict = {}
    for key, fname in EXPECTED:
        path, real = resolve(fname)
        # removable: the file was uploaded into data/ (not placed elsewhere by hand)
        out[key] = {"real": real, "path": str(path), "expected": fname,
                    "removable": (DATA_DIR / fname).is_file()}
    from .connectors.trading212 import accounts  # lazy: avoids an import cycle

    labels = [a.label for a in accounts()]
    live = bool(labels)
    out["trading212"] = {
        # live API (one or more accounts), or the imported activity statement
        "real": live or out["t212_statement"]["real"],
        "live": live,
        "accounts": labels,
        "path": "API: " + ", ".join(labels) if live else out["t212_statement"]["path"],
        "removable": out["t212_statement"]["removable"],     # the statement, not the keys
        "expected": "T212_API_KEY + T212_API_SECRET (or T212_<NAME>_API_KEY/SECRET per account), "
                    "or trading212_statement.json",
    }
    from .connections import load_all  # accounts added in Settings ("Add an account")

    conns = [c.get("label") or c["id"] for c in load_all()]
    out["connections"] = {"real": bool(conns), "accounts": conns, "path": "connections.json",
                          "expected": "accounts added in Settings → Add an account"}
    seen: dict[str, list[str]] = {}
    for d in _SEARCH_DIRS:
        if d is None or not d.is_dir():
            continue
        try:
            names = sorted(p.name for p in d.iterdir()
                           if p.is_file() and p.suffix in (".csv", ".json")
                           and ".sample." not in p.name)[:20]
            if names:
                seen[str(d)] = names
        except OSError:
            continue
    out["_files_seen"] = seen
    out["_demo"] = demo()
    return out


def save_upload(kind: str, content: bytes) -> Path:
    """Persist an uploaded statement to data/ (kind = key from EXPECTED).
    On free hosting the disk is ephemeral (re-upload after a redeploy), but it
    takes effect instantly — no dashboard fiddling."""
    fname = dict(EXPECTED).get(kind)
    if not fname:
        raise ValueError(f"unknown upload kind: {kind}")
    return save_file(fname, content)


# What "remove this statement" deletes, per upload slot. A Trade Republic
# upload fills two files (trades, and dividends and interest).
_REMOVES = {"degiro": ("degiro_account.csv",),
            "trade_republic": ("trades_trade_republic.json", "income_trade_republic.json"),
            "tr_income": ("income_trade_republic.json",),
            "t212_statement": ("trading212_statement.json",),
            "trading212": ("trading212_statement.json",)}


def remove_upload(kind: str) -> list[str]:
    """Delete an uploaded statement from data/, so its account no longer
    counts. Returns the names removed (none when there was nothing to
    remove). Keys and accounts added in Settings are not touched."""
    names = _REMOVES.get(kind)
    if not names:
        raise ValueError(f"unknown upload kind: {kind}")
    gone = []
    for name in names:
        path = DATA_DIR / name
        if path.is_file():
            path.unlink()
            gone.append(name)
    refresh()
    return gone


def save_file(fname: str, content: bytes) -> Path:
    DATA_DIR.mkdir(mode=0o700, exist_ok=True)
    dest = DATA_DIR / fname
    write_atomic(dest, content)
    refresh()
    return dest


# ------------------------------------------------------- safe reads and writes
class DataFileError(ValueError):
    """One of the user's data files exists but cannot be read (damaged, cut
    off half-way, or not the shape the app writes). The message says which
    file and what to do; main.py sends it to the browser as the card's error."""

    def __init__(self, path: Path, why: str):
        self.path = Path(path)
        super().__init__(
            f"Your file {self.path.name} could not be read ({why}). Nothing was changed. "
            f"Restore it from a backup, or move it out of the data folder to start that part again.")


# A statement or a broker can hold "NaN", "Infinity" or "1e999" where a number
# belongs. Added to a total, one of those turns the whole total into nothing
# (shown as a dash), without an error. They are refused where they come in.
MAX_NUMBER = 1e15       # far above any share count, price or balance


class UnusableNumber(ValueError):
    """A file holds a number the app cannot add up."""

    def __init__(self, value):
        super().__init__(f"That file holds a number the app cannot use ({str(value)[:24]}): it is not a "
                         "number, or far too large. Nothing was saved. Check it is the file your broker made.")


def usable_number(value) -> bool:
    """A number the app can add up: not NaN or infinity, and not absurdly large."""
    try:
        return isinstance(value, (int, float)) and abs(value) <= MAX_NUMBER      # False for NaN
    except OverflowError:
        return False


def check_numbers(value) -> None:
    """Raise UnusableNumber when `value` (dicts, lists and plain values, as
    read from JSON) holds a number that is not usable_number()."""
    todo = [value]
    while todo:
        v = todo.pop()
        if isinstance(v, dict):
            todo.extend(v.values())
        elif isinstance(v, (list, tuple)):
            todo.extend(v)
        elif isinstance(v, (int, float)) and not usable_number(v):
            raise UnusableNumber(v)


def write_atomic(path: Path, content: bytes | str) -> None:
    """Write `path` so a reader (or a crash, or a full disk) never sees half a
    file: write a temporary file next to it, then rename it over the old one."""
    path = Path(path)
    data = content.encode() if isinstance(content, str) else content
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        # created for this user only (0600), also when the file it replaces was open to others
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def read_text(path: Path) -> str:
    """The text of one of the user's files. The app writes UTF-8. A file that
    an older version wrote on Windows is in that computer's own encoding, so
    that is tried next instead of calling the file damaged."""
    return _decode(Path(path).read_bytes())


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        import locale
        return raw.decode(locale.getpreferredencoding(False), errors="replace")


def read_json(path: Path, default, lists: tuple[str, ...] = ()):
    """The JSON in `path`, or a copy of `default` when there is no file.
    Raises DataFileError when the file is there but damaged: not JSON, not
    the same kind of value as `default` (an object, a list), or one of the
    keys in `lists` is not a list of objects. Callers then show an error
    instead of an empty (zero) value, and never save over the damaged file."""
    import copy
    import json

    path = Path(path)
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return copy.deepcopy(default)
    except OSError as e:
        raise DataFileError(path, f"it cannot be opened: {e.strerror or type(e).__name__}") from None
    try:
        data = json.loads(_decode(raw))
    except (ValueError, RecursionError):      # RecursionError: brackets nested thousands deep
        raise DataFileError(path, "it is empty or cut off" if len(raw.strip()) < 2 or raw.strip()[-1:] not in b"}]"
                            else "it is not valid JSON") from None
    if not isinstance(data, type(default)):
        raise DataFileError(path, f"expected {'an object' if isinstance(default, dict) else 'a list'}, "
                                  f"found {type(data).__name__}")
    for key in lists:
        if key not in data:
            continue
        rows = data[key]
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise DataFileError(path, f'"{key}" is not a list of entries')
    return data
