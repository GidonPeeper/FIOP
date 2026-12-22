"""The pages (/, /settings, /login): compressed once, not on every visit, and
a browser that has the current page gets a short "not changed" answer."""

import gzip
import unittest
from pathlib import Path
from unittest import mock

from starlette.testclient import TestClient

from backend import main

ROOT = Path(__file__).resolve().parents[1]


class PagesTest(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.object(main, "_DASH_PASS", ""), mock.patch.dict(main._pages, {}, clear=True)):
            p.start()
            self.addCleanup(p.stop)
        self.client = TestClient(main.app, base_url="http://localhost:8000")

    def test_each_page_is_the_file_itself(self):
        for path, name in (("/", "index.html"), ("/settings", "settings.html"), ("/login", "login.html")):
            want = (ROOT / "frontend" / name).read_bytes()
            r = self.client.get(path)                                  # the client asks for gzip and unpacks it
            self.assertEqual((r.status_code, r.content), (200, want), path)
            self.assertEqual(r.headers["content-encoding"], "gzip")
            self.assertTrue(r.headers["content-type"].startswith("text/html"))
            self.assertEqual(r.headers["x-stock-overview"], "1")       # the service worker looks for it
            r = self.client.get(path, headers={"Accept-Encoding": "identity"})
            self.assertEqual((r.status_code, r.content), (200, want), path)
            self.assertNotIn("content-encoding", r.headers)

    def test_a_page_is_compressed_once_and_again_only_after_it_changed(self):
        """Before: every visit compressed the 270 KB page again."""
        real, calls = gzip.compress, []

        def counted(data, *a, **k):
            calls.append(len(data))
            return real(data, *a, **k)
        with mock.patch.object(gzip, "compress", counted):
            for _ in range(5):
                self.assertEqual(self.client.get("/").status_code, 200)
            self.assertEqual(len(calls), 1)
            stamp, raw, packed, etag = main._pages["index.html"]
            main._pages["index.html"] = ((0, 0), raw, packed, etag)     # as if the file changed on disk
            self.assertEqual(self.client.get("/").status_code, 200)
            self.assertEqual(len(calls), 2)

    def test_a_browser_that_has_the_page_gets_not_changed(self):
        first = self.client.get("/")
        etag = first.headers["etag"]
        self.assertEqual(first.headers["cache-control"], "no-cache")   # always ask: an update shows at once
        again = self.client.get("/", headers={"If-None-Match": etag})
        self.assertEqual((again.status_code, again.content), (304, b""))
        self.assertEqual(again.headers["x-frame-options"], "DENY")
        other = self.client.get("/", headers={"If-None-Match": '"an-older-page"'})
        self.assertEqual(other.status_code, 200)
        self.assertNotEqual(self.client.get("/settings").headers["etag"], etag)


if __name__ == "__main__":
    unittest.main()
