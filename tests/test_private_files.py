"""The data folder holds broker keys and statements: nothing in it may be
readable by other users of the computer. Before, only claude.json was closed;
connections.json (the keys) and the rest were written rw-r--r--."""

import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend import appstate, cash, connections, datafiles, finances, github_sync, main, prefs, watch


def mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


@unittest.skipUnless(os.name == "posix", "file permissions as on Mac and Linux")
class PrivateFilesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / "data"
        for p in (mock.patch.object(datafiles, "_SEARCH_DIRS", [self.data]),
                  mock.patch.object(datafiles, "DATA_DIR", self.data),
                  mock.patch.object(cash, "DATA_DIR", self.data),
                  mock.patch.object(finances, "DATA_DIR", self.data),
                  mock.patch.object(watch, "DATA_DIR", self.data),
                  mock.patch.object(prefs, "DATA_DIR", self.data),
                  mock.patch.object(github_sync, "push_vault_async", lambda *a, **k: None),
                  mock.patch.object(main, "_DASH_PASS", "")):
            p.start()
            self.addCleanup(p.stop)
        datafiles.refresh()
        self.addCleanup(datafiles.refresh)

    def test_a_new_file_is_for_this_user_only(self):
        self.data.mkdir()
        datafiles.write_atomic(self.data / "x.json", "{}")
        self.assertEqual(mode(self.data / "x.json"), 0o600)

    def test_a_file_that_was_open_to_others_is_closed_when_saved_again(self):
        """Before: a save kept the old file's permissions, so rw-r--r-- stayed for ever."""
        self.data.mkdir()
        old = self.data / "connections.json"
        old.write_text("{}", encoding="utf-8")
        old.chmod(0o644)
        datafiles.write_atomic(old, '{"connections": []}')
        self.assertEqual(mode(old), 0o600)

    def test_everything_the_app_saves_is_private(self):
        from starlette.testclient import TestClient
        c = TestClient(main.app, base_url="http://localhost:8000")
        self.assertEqual(c.post("/api/cash", data={"name": "Savings", "balance": "10"}).status_code, 200)
        self.assertEqual(c.post("/api/finances/loans", data={"name": "Loan", "balance": "5"}).status_code, 200)
        self.assertEqual(c.post("/api/prefs", json={"currency": "EUR"}).status_code, 200)
        sample = (datafiles.SAMPLE_DIR / "degiro_account.sample.csv").read_bytes()
        self.assertEqual(c.post("/api/upload/degiro", files={"file": ("a.csv", sample, "text/csv")}).status_code, 200)
        with mock.patch.object(watch, "load", lambda: {}):
            self.assertEqual(c.post("/api/watchlist", data={"ticker": "AAPL"}).status_code, 200)
        with mock.patch.object(connections, "_file", lambda name: self.data / name):
            connections._write(connections.FILE, {"connections": [{"id": "x", "secret": "made-up"}]})
        appstate.put("checked", 1)
        files = sorted(p for p in self.data.rglob("*") if p.is_file())
        self.assertGreaterEqual({p.name for p in files},
                                {"cash_accounts.json", "finances.json", "settings.json", "degiro_account.csv",
                                 "watchlist.json", "connections.json", "app_state.json"})
        for p in files:
            self.assertEqual(mode(p), 0o600, p.name)
        self.assertEqual(mode(self.data), 0o700)

    def test_files_left_by_an_older_version_are_closed_at_start(self):
        self.data.mkdir(mode=0o755)
        self.data.chmod(0o755)
        (self.data / "before-restore-2026-01-01").mkdir()
        names = ("connections.json", "degiro_account.csv", "vault.enc", "before-restore-2026-01-01/finances.json",
                 "cash_accounts.sample.json")
        for name in names:
            (self.data / name).write_text("x", encoding="utf-8")
            (self.data / name).chmod(0o644)
        (self.data / "before-restore-2026-01-01").chmod(0o755)
        self.assertEqual(datafiles.make_private(), 6)
        for name in names[:-1]:
            self.assertEqual(mode(self.data / name), 0o600, name)
        self.assertEqual(mode(self.data), 0o700)
        self.assertEqual(mode(self.data / "before-restore-2026-01-01"), 0o700)
        self.assertEqual(mode(self.data / "cash_accounts.sample.json"), 0o644)   # ships with the app
        self.assertEqual(datafiles.make_private(), 0)                             # nothing left to do
        self.assertEqual(datafiles.make_private(self.data / "missing"), 0)

    def test_a_link_out_of_the_folder_is_not_followed(self):
        self.data.mkdir()
        outside = self.data.parent / "outside.txt"
        outside.write_text("x", encoding="utf-8")
        outside.chmod(0o644)
        (self.data / "link.json").symlink_to(outside)
        datafiles.make_private()
        self.assertEqual(mode(outside), 0o644)


if __name__ == "__main__":
    unittest.main()
