"""Two headers the browser acts on: which features a page may use, and
whether it may go on using its copy of the app's own files."""

import unittest

from starlette.testclient import TestClient

from backend import main
from tests.test_mcp import sample_world

HERE = "http://localhost:8000"


class BrowserHeadersTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sample_world(cls)
        cls.client = TestClient(main.app, base_url=HERE, raise_server_exceptions=False)

    def test_permissions_policy_names_only_features_browsers_know(self):
        policy = self.client.get("/login").headers["permissions-policy"]
        features = {part.split("=")[0].strip() for part in policy.split(",")}
        self.assertEqual(features, {"accelerometer", "camera", "geolocation", "gyroscope", "magnetometer",
                                    "microphone", "payment", "usb"})    # before: also browsing-topics, which Chrome reports as unknown
        self.assertTrue(all(part.strip().endswith("=()") for part in policy.split(",")))

    def test_the_apps_own_files_are_checked_for_a_newer_copy_each_time(self):
        for path in ("/accounts.js", "/colors.js", "/sw.js", "/favicon.svg", "/vendor/inter.css", "/manifest.webmanifest"):
            with self.subTest(path):
                r = self.client.get(path)
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.headers.get("cache-control"), "no-cache")         # before: no header at all
                again = self.client.get(path, headers={"If-None-Match": r.headers["etag"]})
                self.assertEqual((again.status_code, again.headers.get("cache-control")), (304, "no-cache"))
        self.assertEqual(self.client.get("/api/prefs").headers["cache-control"], "no-store")   # your numbers: never kept


if __name__ == "__main__":
    unittest.main()
