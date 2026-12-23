"""The downloadable app (desktop/): its own data folder, the version it carries
in backend/build.json, the daily check for a newer release (a faked GitHub;
never the network), and the launcher's choices. The app itself is built and
started by .github/workflows/desktop.yml."""

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend import appstate, checkup, datafiles, prefs, version
from desktop import fiop_app

ROOT = Path(__file__).resolve().parents[1]


class FakeResponse:
    def __init__(self, body: bytes):
        self.body = body

    def read(self, n: int = -1):
        return self.body if n < 0 else self.body[:n]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def release_answer(tag="v0.3.0", day="2027-01-10"):
    return FakeResponse(json.dumps({"tag_name": tag, "published_at": day + "T09:00:00Z",
                                    "html_url": f"https://github.com/Someone/repo/releases/tag/{tag}"}).encode())


class DataFolderTest(unittest.TestCase):
    def run_py(self, code: str, **env) -> str:
        e = {k: v for k, v in os.environ.items() if k != "FIOP_DATA_DIR"}
        e.update(env)
        return subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=e, capture_output=True,
                              text=True, encoding="utf-8", check=True).stdout.strip()

    def test_own_folder_for_data_and_samples_from_the_app(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        out = self.run_py("from backend import datafiles as d, vault, income, prefs;"
                          "p, real = d.resolve('degiro_account.csv');"
                          "print(d.DATA_DIR, vault.DATA_DIR, income.DATA_DIR, prefs.DATA_DIR, p.parent, real, sep='|')",
                          FIOP_DATA_DIR=d)
        data, vault_dir, income_dir, prefs_dir, sample_dir, real = out.split("|")
        self.assertEqual({data, vault_dir, income_dir, prefs_dir}, {d})
        self.assertEqual(Path(sample_dir), ROOT / "data")          # the example files ship with the app
        self.assertEqual(real, "False")

    def test_without_it_data_stays_next_to_the_code(self):
        out = self.run_py("from backend import datafiles as d; print(d.DATA_DIR)")
        self.assertEqual(Path(out), ROOT / "data")


class BuildVersionTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        (self.dir / "backend").mkdir()
        p = mock.patch.dict(os.environ, {"RENDER_GIT_COMMIT": "", "RENDER_GIT_REPO_SLUG": ""})
        p.start()
        self.addCleanup(p.stop)

    def test_release_from_build_json(self):
        (self.dir / "backend" / "build.json").write_text(json.dumps(
            {"release": "v0.2.0", "commit": "A" * 40, "date": "2026-12-01"}), encoding="utf-8")
        v = version.read(self.dir)
        self.assertEqual((v["source"], v["release"], v["commit"], v["short"], v["date"]),
                         ("release", "0.2.0", "a" * 40, "aaaaaaa", "2026-12-01"))
        self.assertEqual(v["repo"], version.DEFAULT_REPO)

    def test_a_bad_build_json_is_ignored(self):
        (self.dir / "backend" / "build.json").write_text('{"release": "latest"}', encoding="utf-8")
        self.assertEqual(version.read(self.dir)["source"], "unknown")
        (self.dir / "backend" / "build.json").write_text("not json", encoding="utf-8")
        self.assertIsNone(version.read(self.dir)["release"])

    def test_this_checkout_has_no_build_json(self):
        self.assertFalse(version.BUILD_FILE.exists(), "build.py removes it after a build")


class ReleaseCheckTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        for p in (mock.patch.object(datafiles, "DATA_DIR", self.dir), mock.patch.object(prefs, "DATA_DIR", self.dir),
                  mock.patch.object(prefs, "_cache", [None, None]), mock.patch.object(version, "_last", [None]),
                  mock.patch.dict(os.environ, {"FIOP_DESKTOP": "1"}),
                  mock.patch.object(version, "_info", {"commit": "a" * 40, "short": "aaaaaaa", "date": "2026-12-01",
                                                       "branch": None, "source": "release", "repo": "Someone/repo",
                                                       "default_branch": "main", "release": "0.9.0"})):
            p.start()
            self.addCleanup(p.stop)

    def test_on_by_default_in_the_app(self):
        self.assertIs(prefs.value("update_check"), True)
        prefs.update({"update_check": False})
        self.assertIs(prefs.value("update_check"), False)
        with mock.patch.dict(os.environ, {"FIOP_DESKTOP": ""}):
            self.assertIs(prefs._KEYS["update_check"][1](), False)    # a copy run from source: off

    def test_newer_release(self):
        with mock.patch("urllib.request.urlopen", return_value=release_answer("v0.10.0")) as net:
            self.assertTrue(version.check_now()["ok"])
        req = net.call_args[0][0]
        self.assertEqual(req.full_url, "https://api.github.com/repos/Someone/repo/releases/latest")
        self.assertNotIn("Authorization", req.headers)
        st = version.status()
        self.assertEqual((st["newer"], st["latest_release"], st["where"]), (True, "0.10.0", "app"))
        self.assertEqual(appstate.get("update")["latest_release"], "0.10.0")
        found = checkup._check_version(None)
        self.assertEqual(found[0]["title"], "Fiop 0.10.0 is available")
        self.assertIn("0.9.0", found[0]["why"])

    def test_same_or_older_release_is_not_newer(self):
        for tag in ("v0.9.0", "0.8.5"):
            with mock.patch("urllib.request.urlopen", return_value=release_answer(tag)):
                version.check_now()
            self.assertIs(version.status()["newer"], False, tag)
        self.assertEqual(checkup._check_version(None), [])

    def test_an_old_commit_check_does_not_break_the_app(self):
        version._last[0] = {"checked_at": 1, "ok": True, "latest": "b" * 40, "latest_date": "2027-01-01"}
        self.assertIsNone(version.status()["newer"])

    def test_download_link_and_steps_per_computer(self):
        cases = [("darwin", "arm64", "Fiop-Mac.dmg", "Applications"),
                 ("darwin", "x86_64", "Fiop-Mac-Intel.dmg", "Applications"),
                 ("win32", "AMD64", "Fiop-Windows-Setup.exe", "installs over")]
        for plat, machine, asset, words in cases:
            with mock.patch.object(sys, "platform", plat), mock.patch("platform.machine", return_value=machine):
                self.assertEqual(version.download_url(),
                                 f"https://github.com/Someone/repo/releases/latest/download/{asset}")
                self.assertIn(words, version.how_to_update())


class AssetNamesTest(unittest.TestCase):
    def test_workflow_builds_what_the_app_links_to(self):
        flow = (ROOT / ".github" / "workflows" / "desktop.yml").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"file: (\S+)", flow)), set(version.ASSETS.values()))
        build = (ROOT / "desktop" / "build.py").read_text(encoding="utf-8")
        iss = (ROOT / "desktop" / "installer.iss").read_text(encoding="utf-8")
        for name in version.ASSETS.values():
            self.assertIn(name.replace(".exe", ""), build + iss)


class LauncherTest(unittest.TestCase):
    def test_data_folder_per_computer(self):
        env = {k: v for k, v in os.environ.items() if k != "FIOP_DATA_DIR"}
        with mock.patch.dict(os.environ, env, clear=True):
            with mock.patch.object(sys, "platform", "darwin"):
                self.assertEqual(fiop_app.data_dir(), Path.home() / "Library" / "Application Support" / "Fiop")
            with mock.patch.object(sys, "platform", "win32"), mock.patch.dict(os.environ, {"APPDATA": "C:/Users/a/AppData/Roaming"}):
                self.assertEqual(fiop_app.data_dir(), Path("C:/Users/a/AppData/Roaming") / "Fiop")
            with mock.patch.dict(os.environ, {"FIOP_DATA_DIR": "/tmp/elsewhere"}):
                self.assertEqual(fiop_app.data_dir(), Path("/tmp/elsewhere"))

    def test_busy_port_is_skipped(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.listen()
        self.addCleanup(s.close)
        busy = s.getsockname()[1]
        with mock.patch.object(fiop_app, "PORTS", range(busy, busy + 2)), \
                mock.patch.object(fiop_app, "_fiop_at", return_value=False), \
                mock.patch.object(fiop_app, "_free", side_effect=lambda p: p != busy):
            self.assertEqual(fiop_app.pick_port(), (busy + 1, False))

    def test_running_fiop_is_reused(self):
        with mock.patch.object(fiop_app, "_fiop_at", side_effect=lambda p: p == 8001), \
                mock.patch.object(fiop_app, "_free", return_value=False):
            self.assertEqual(fiop_app.pick_port(), (8001, True))


if __name__ == "__main__":
    unittest.main()
