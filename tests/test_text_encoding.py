"""Text files are UTF-8 on every computer.

Python reads and writes text in the computer's own encoding unless told
otherwise. On Windows that is not UTF-8, so an account name with a letter
outside it could not be saved, and a backup moved to a Mac could not be read.
"""

import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend import datafiles

ROOT = Path(__file__).resolve().parents[1]
# datafiles.read_text() is the app's own reader; "def open(" is a method, not a file
CALL = re.compile(r"(?<!datafiles)\.read_text\(|\.write_text\(|(?<![\w.])(?<!def )open\(")


def call_text(src: str, start: int) -> str:
    """The call that starts at `start`, up to its closing bracket."""
    depth, i = 0, src.index("(", start)
    for j in range(i, len(src)):
        depth += {"(": 1, ")": -1}.get(src[j], 0)
        if depth == 0:
            return src[start:j + 1]
    return src[start:]


class EncodingTest(unittest.TestCase):
    def test_every_text_file_names_its_encoding(self):
        missing = []
        for folder in ("backend", "desktop"):
            for path in sorted((ROOT / folder).rglob("*.py")):
                src = path.read_text(encoding="utf-8")
                for m in CALL.finditer(src):
                    call = call_text(src, m.start())
                    binary = re.search(r"""["'][rwax]\+?b["']""", call)
                    if "encoding" not in call and not binary:
                        line = src.count("\n", 0, m.start()) + 1
                        missing.append(f"{path.relative_to(ROOT)}:{line}: {call[:60]}")
        self.assertEqual(missing, [])

    def test_utf8_is_read_with_or_without_a_mark(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "x.json"
            for raw in ('{"name": "Zürich · €"}'.encode("utf-8"), '{"name": "Zürich · €"}'.encode("utf-8-sig")):
                f.write_bytes(raw)
                self.assertEqual(datafiles.read_text(f), '{"name": "Zürich · €"}')

    def test_a_file_an_older_version_wrote_on_windows_is_still_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "connections.json"
            f.write_bytes('{"name": "Zürich · €"}'.encode("cp1252"))
            with mock.patch("locale.getpreferredencoding", return_value="cp1252"):
                self.assertEqual(datafiles.read_text(f), '{"name": "Zürich · €"}')
                self.assertEqual(datafiles.read_json(f, {}), {"name": "Zürich · €"})


if __name__ == "__main__":
    unittest.main()
