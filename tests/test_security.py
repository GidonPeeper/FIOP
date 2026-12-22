"""Signing in, sessions and the browser's safety headers (backend/security.py).

Each test is a way in that was open before: locking the owner out with wrong
guesses, a faked X-Forwarded-For, a password with an accent crashing the
login, a cookie that still works after signing out, and so on."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from starlette.testclient import TestClient

from backend import datafiles, main, security


def request(host="203.0.113.9", **headers):
    return SimpleNamespace(client=SimpleNamespace(host=host), headers=headers)


class WithPassword(unittest.TestCase):
    """The app with a password set and an empty data folder."""

    USER, PASSWORD = "admin", "correct horse battery"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        for p in (mock.patch.object(datafiles, "DATA_DIR", self.data),
                  mock.patch.object(main, "_DASH_PASS", self.PASSWORD),
                  mock.patch.object(main, "_DASH_USER", self.USER),
                  mock.patch.object(main, "_logins", security.LoginLimiter()),
                  mock.patch.object(security, "_ended", None),
                  mock.patch.dict(os.environ, {"RENDER": ""})):
            p.start()
            self.addCleanup(p.stop)

    def browser(self, base_url="http://localhost:8000") -> TestClient:
        return TestClient(main.app, base_url=base_url, follow_redirects=False)

    def sign_in(self, client, username=None, password=None, **headers):
        return client.post("/login", data={"username": self.USER if username is None else username,
                                           "password": self.PASSWORD if password is None else password},
                           headers=headers)


class LoginTest(WithPassword):
    def test_the_right_password_signs_in_and_a_wrong_one_does_not(self):
        c = self.browser()
        self.assertEqual(c.get("/api/prefs").status_code, 401)
        self.assertEqual(self.sign_in(c, password="wrong").headers["location"], "/login?e=1")
        self.assertEqual(c.get("/api/prefs").status_code, 401)
        self.assertEqual(self.sign_in(c, username="someone").headers["location"], "/login?e=1")
        self.assertEqual(self.sign_in(c).headers["location"], "/")
        self.assertEqual(c.get("/api/prefs").status_code, 200)

    def test_any_characters_are_a_wrong_password_not_a_crash(self):
        """Before: "é" in the name or password made the comparison raise (500)."""
        c = self.browser()
        for name, word in (("admin", "pässwörd"), ("ädmin", "x"), ("admin", "密码"), ("", "")):
            r = self.sign_in(c, username=name, password=word)
            self.assertEqual((r.status_code, r.headers["location"]), (303, "/login?e=1"), (name, word))
        self.assertFalse(security.same_text("\ud800", "pw"))         # half a character, as some clients send
        self.assertTrue(security.same_text("pässwörd", "pässwörd"))

    def test_a_password_with_an_accent_works(self):
        with mock.patch.object(main, "_DASH_PASS", "mañana-ça-va"):
            c = self.browser()
            self.assertEqual(self.sign_in(c, password="mañana-ça-va").headers["location"], "/")

    def test_after_five_wrong_tries_the_wait_grows(self):
        lim = security.LoginLimiter()
        for i in range(4):
            lim.failed("a", False, 1000.0 + i)
            self.assertEqual(lim.wait("a", False, 1000.0 + i), 0)
        lim.failed("a", False, 1004.0)
        self.assertEqual(lim.wait("a", False, 1004.0), 60)         # 1 minute
        self.assertEqual(lim.wait("b", False, 1004.0), 0)          # someone else
        self.assertEqual(lim.wait("a", False, 1064.0), 0)
        lim.failed("a", False, 1064.0)
        self.assertEqual(lim.wait("a", False, 1064.0), 120)        # then 2
        lim.failed("a", False, 1184.0)
        self.assertEqual(lim.wait("a", False, 1184.0), 240)        # then 4
        t = 1184.0
        for _ in range(10):                                         # ... and never more than an hour
            t += 3600
            lim.failed("a", False, t)
        self.assertEqual(lim.wait("a", False, t), 3600)
        lim.succeeded("a")
        self.assertEqual(lim.wait("a", False, t), 0)
        # a count is forgotten a day after its last wrong try
        for i in range(4):
            lim.failed("c", True, 5000.0)
        lim.failed("c", True, 5000.0 + lim.FORGET + 1)
        self.assertEqual(lim.wait("c", True, 5000.0 + lim.FORGET + 1), 0)

    def test_a_blocked_visitor_is_told_how_long_and_the_password_is_not_checked(self):
        c = self.browser()
        for _ in range(5):
            self.sign_in(c, password="wrong")
        r = self.sign_in(c)                                         # the right one, but too soon
        self.assertEqual(r.headers["location"], "/login?e=2&m=1")
        self.assertEqual(c.get("/api/prefs").status_code, 401)

    def test_a_faked_forwarded_address_does_not_buy_more_tries(self):
        """Before: every new X-Forwarded-For value was a new visitor."""
        c = self.browser()
        for i in range(5):
            self.sign_in(c, password="wrong", **{"X-Forwarded-For": f"198.51.100.{i}"})
        r = self.sign_in(c, password="wrong", **{"X-Forwarded-For": "198.51.100.77"})
        self.assertTrue(r.headers["location"].startswith("/login?e=2"))
        self.assertEqual(security.client_address(request(**{"x-forwarded-for": "1.2.3.4"})), "203.0.113.9")

    def test_on_render_the_address_comes_from_the_platform(self):
        with mock.patch.dict(os.environ, {"RENDER": "true"}):
            r = request("10.0.0.1", **{"x-forwarded-for": "6.6.6.6, 198.51.100.4", "cf-connecting-ip": "198.51.100.4"})
            self.assertEqual(security.client_address(r), "198.51.100.4")
            # the caller's own entry comes first; the platform adds the real one last
            r = request("10.0.0.1", **{"x-forwarded-for": "6.6.6.6, 198.51.100.4"})
            self.assertEqual(security.client_address(r), "198.51.100.4")
            self.assertEqual(security.client_address(request("10.0.0.1")), "10.0.0.1")

    def test_guessing_from_elsewhere_never_locks_out_a_browser_that_signed_in_before(self):
        """Before: 50 wrong logins by anyone closed the login for everyone."""
        owner = self.browser("https://dash.example")
        self.assertEqual(self.sign_in(owner).headers["location"], "/")
        self.assertIn(security.DEVICE_COOKIE, owner.cookies)
        owner.post("/logout")
        most = security.LoginLimiter.STRANGERS[0][1]
        with mock.patch.dict(os.environ, {"RENDER": "true"}):      # each guess from another address
            for i in range(most + 5):
                self.sign_in(self.browser(), password=f"guess{i}", **{"CF-Connecting-IP": f"198.51.100.{i}"})
            stranger = self.sign_in(self.browser(), **{"CF-Connecting-IP": "192.0.2.50"})
            self.assertTrue(stranger.headers["location"].startswith("/login?e=2"))   # new browsers wait
            self.assertEqual(self.sign_in(owner, **{"CF-Connecting-IP": "192.0.2.51"}).headers["location"], "/")
        self.assertEqual(owner.get("/api/prefs").status_code, 200)

    def test_new_browsers_together_get_a_budget_per_15_minutes_and_per_day(self):
        lim = security.LoginLimiter()
        (short, few), (day, many) = lim.STRANGERS
        for i in range(few):
            self.assertEqual(lim.wait(f"v{i}", False, 1000.0), 0)
            lim.failed(f"v{i}", False, 1000.0)
        self.assertEqual(lim.wait("new", False, 1001.0), short - 1)
        self.assertEqual(lim.wait("known", True, 1001.0), 0)
        self.assertEqual(lim.wait("new", False, 1000.0 + short), 0)
        t, n = 1000.0 + short, few
        while n < many:                                             # slow guessing, under the short limit
            t += short / few + 1
            self.assertEqual(lim.wait(f"w{n}", False, t), 0)
            lim.failed(f"w{n}", False, t)
            n += 1
        self.assertGreater(lim.wait("new", False, t + 1), 3600)
        self.assertEqual(lim.wait("known", True, t + 1), 0)

    def test_a_made_up_device_cookie_counts_as_a_new_browser(self):
        key = security.derive_key("s3cret", "device")
        good = security.new_device(key)
        self.assertEqual(security.device_id(good, key), good.split(".")[0])
        for bad in (None, "", "abc", "abc.def", good[:-1] + ("0" if good[-1] != "0" else "1"),
                    good.split(".")[0] + ".", "é.ü", "x" * 500):
            self.assertIsNone(security.device_id(bad, key), bad)
        self.assertIsNone(security.device_id(good, security.derive_key("other", "device")))

    def test_the_memory_used_for_counting_is_bounded(self):
        lim = security.LoginLimiter()
        with mock.patch.object(lim, "MAX_KEYS", 50):
            for i in range(500):
                lim.failed(f"k{i}", True, 1000.0 + i)
            self.assertLessEqual(len(lim._by_key), 50)

    def test_only_the_login_page_and_its_files_are_open_without_signing_in(self):
        c = self.browser()
        for path in ("/login", "/healthz", "/vendor/inter.css", "/vendor/chart.umd.min.js", "/favicon.svg", "/manifest.webmanifest"):
            self.assertEqual(c.get(path).status_code, 200, path)
        for path in ("/", "/settings", "/index.html", "/settings.html", "/accounts.js",
                     # before: "/vendor/.." walked out of the open folder to the pages behind the login
                     "/vendor/../index.html", "/vendor/../settings.html", "/vendor/%2e%2e/accounts.js", "/vendor/..%2fsettings.html",
                     "/docs", "/redoc", "/openapi.json"):
            r = c.get(path)
            self.assertIn(r.status_code, (307, 401, 404), path)
            self.assertNotIn("<title>Fiop</title>", r.text, path)
            self.assertNotIn("Settings · Fiop", r.text, path)
        for path in ("/api/portfolio", "/api/backup", "/api/connections", "/api/datastatus", "/api/session", "/api/chat/status"):
            self.assertEqual(c.get(path).status_code, 401, path)
        self.sign_in(c)
        for path in ("/docs", "/redoc", "/openapi.json"):       # switched off: nothing uses them
            self.assertEqual(c.get(path).status_code, 404, path)


class SessionTest(WithPassword):
    def cookie(self, client) -> str:
        return client.cookies.get("session")

    def test_signing_out_ends_the_session_also_for_a_copy_of_the_cookie(self):
        """Before: signing out only cleared the cookie in that browser; a copy kept working for a week."""
        c = self.browser()
        self.sign_in(c)
        stolen = self.cookie(c)
        thief = self.browser()
        thief.cookies.set("session", stolen)
        self.assertEqual(thief.get("/api/prefs").status_code, 200)
        self.assertEqual(c.post("/logout").headers["location"], "/login")
        self.assertEqual(c.get("/api/prefs").status_code, 401)
        thief = self.browser()
        thief.cookies.set("session", stolen)
        self.assertEqual(thief.get("/api/prefs").status_code, 401)
        # ... and after a restart (the list is kept in data/app_state.json)
        with mock.patch.object(security, "_ended", None):
            thief = self.browser()
            thief.cookies.set("session", stolen)
            self.assertEqual(thief.get("/api/prefs").status_code, 401)
        # a new login works as before
        self.sign_in(c)
        self.assertEqual(c.get("/api/prefs").status_code, 200)

    def test_a_login_ends_after_a_week_even_when_used_every_day(self):
        """Before: each visit renewed the cookie for another 7 days, without end."""
        session = {}
        security.start_session(session, now=1_000_000)
        self.assertTrue(security.signed_in(session, now=1_000_000 + security.SESSION_MAX - 60))
        self.assertFalse(security.signed_in(session, now=1_000_000 + security.SESSION_MAX + 60))
        self.assertLessEqual(security.SESSION_IDLE, 24 * 3600)

    def test_a_session_from_before_this_version_is_not_enough(self):
        for old in ({"auth": True}, {"auth": True, "sid": 5, "since": 1}, {"auth": "yes", "sid": "a", "since": 1},
                    {"sid": "a", "since": 1}, {}):
            self.assertFalse(security.signed_in(old, now=2), old)

    def test_the_cookie_is_not_signed_with_the_secret_that_encrypts_the_vault(self):
        import itsdangerous
        self.assertNotEqual(main._SESSION_KEY, main._DASH_SECRET)
        self.assertNotEqual(main._SESSION_KEY, main._DEVICE_KEY)
        self.assertNotEqual(security.derive_key("a", "session"), security.derive_key("b", "session"))
        import base64, json
        forged = itsdangerous.TimestampSigner(main._DASH_SECRET).sign(
            base64.b64encode(json.dumps({"auth": True, "sid": "x", "since": 9e9}).encode())).decode()
        c = self.browser()
        c.cookies.set("session", forged)
        self.assertEqual(c.get("/api/prefs").status_code, 401)

    def test_signing_in_starts_a_new_session(self):
        c = self.browser()
        self.sign_in(c)
        first = self.cookie(c)
        self.sign_in(c)
        self.assertNotEqual(self.cookie(c), first)

    def test_over_https_the_cookies_are_secure(self):
        """Before: the login cookie was sent over plain http too."""
        c = self.browser("https://dash.example")
        r = self.sign_in(c)
        cookies = r.headers.get_list("set-cookie")
        self.assertEqual(len(cookies), 2)
        for cookie in cookies:
            self.assertIn("; secure", cookie.lower())
            self.assertIn("httponly", cookie.lower())
            self.assertIn("samesite=lax", cookie.lower())
        # behind a host's proxy the app itself is reached over http
        r = self.sign_in(self.browser(), **{"X-Forwarded-Proto": "https"})
        self.assertTrue(all("; secure" in v.lower() for v in r.headers.get_list("set-cookie")))
        # on your own computer (http) they must not be, or you could never sign in
        r = self.sign_in(self.browser())
        self.assertFalse(any("secure" in v.lower() for v in r.headers.get_list("set-cookie")))


class HeadersTest(WithPassword):
    WANT = {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "same-origin",
            "cross-origin-opener-policy": "same-origin"}

    def test_every_answer_carries_the_safety_headers(self):
        c = self.browser()
        self.sign_in(c)
        for path, status in (("/login", 200), ("/", 200), ("/settings", 200), ("/api/prefs", 200),
                             ("/healthz", 200), ("/vendor/inter.css", 200), ("/no-such-page", 404)):
            r = c.get(path)
            self.assertEqual(r.status_code, status, path)
            for name, value in self.WANT.items():
                self.assertEqual(r.headers.get(name), value, (path, name))
            csp = r.headers["content-security-policy"]
            for part in ("default-src 'self'", "frame-ancestors 'none'", "object-src 'none'", "base-uri 'none'",
                         "form-action 'self'", "connect-src 'self'"):
                self.assertIn(part, csp, path)
            self.assertNotIn("unsafe-eval", csp)
            self.assertNotIn("*", csp)
            self.assertIn("camera=()", r.headers["permissions-policy"])
            self.assertNotIn("strict-transport-security", r.headers, path)       # plain http

    def test_refusals_carry_them_too(self):
        c = self.browser()
        for r in (c.get("/api/prefs"), c.get("/"), c.post("/api/prefs", json={}, headers={"Origin": "https://evil.example"})):
            self.assertIn(r.status_code, (401, 403, 307))
            self.assertEqual(r.headers.get("x-frame-options"), "DENY")

    def test_https_only_is_asked_for_over_https_alone(self):
        r = self.browser("https://dash.example").get("/login")
        self.assertEqual(r.headers["strict-transport-security"], "max-age=31536000")
        r = self.browser().get("/login", headers={"X-Forwarded-Proto": "https"})
        self.assertIn("strict-transport-security", r.headers)

    def test_your_numbers_are_not_kept_by_the_browser_or_a_proxy(self):
        c = self.browser()
        self.sign_in(c)
        self.assertEqual(c.get("/api/prefs").headers["cache-control"], "no-store")
        self.assertEqual(c.get("/api/cash").headers["cache-control"], "no-store")
        self.assertNotEqual(c.get("/vendor/inter.css").headers.get("cache-control"), "no-store")


class UploadSizeTest(WithPassword):
    """Before: an upload of any size was read in full, and only then measured."""

    def run_app(self, chunks, limit=100, declared=None):
        import asyncio
        read, sent = [], []

        async def app(scope, receive, send):
            while True:
                m = await receive()
                if m["type"] == "http.disconnect":
                    raise RuntimeError("client went away")          # what a form parser does
                read.append(len(m["body"]))
                if not m.get("more_body"):
                    break
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        todo = list(chunks)

        async def receive():
            body = todo.pop(0)
            return {"type": "http.request", "body": body, "more_body": bool(todo)}

        async def send(message):
            sent.append(message)

        headers = [] if declared is None else [(b"content-length", str(declared).encode())]
        limited = security.BodyLimit(app, limits=(("/big/", limit, "Too large."),), default=10)
        limited.SLACK = 0
        asyncio.run(limited({"type": "http", "method": "POST", "path": "/big/x", "headers": headers}, receive, send))
        return sent[0]["status"], sum(read), len(todo)

    def test_a_body_within_the_limit_passes(self):
        self.assertEqual(self.run_app([b"a" * 40, b"b" * 60]), (200, 100, 0))

    def test_a_declared_size_over_the_limit_is_refused_before_anything_is_read(self):
        self.assertEqual(self.run_app([b"a" * 40] * 50, declared=2000), (413, 0, 50))

    def test_reading_stops_once_the_limit_is_passed(self):
        status, read, unread = self.run_app([b"a" * 40] * 50)        # 2000 bytes, size not declared
        self.assertEqual(status, 413)
        self.assertLessEqual(read, 100)
        self.assertEqual(unread, 47)

    def test_a_statement_over_12_mb_is_refused_in_plain_words(self):
        c = self.browser()
        self.sign_in(c)
        r = c.post("/api/upload/degiro", files={"file": ("big.csv", b"x" * (main.MAX_STATEMENT + 200_000), "text/csv")})
        self.assertEqual(r.status_code, 413)
        self.assertIn("larger than 12 MB", r.json()["detail"])
        self.assertEqual(r.headers.get("x-frame-options"), "DENY")
        r = c.post("/api/prefs", content=b"{" + b" " * 2_000_000 + b"}", headers={"Content-Type": "application/json"})
        self.assertEqual(r.status_code, 413)

    def test_statements_are_read_off_the_event_loop(self):
        """A PDF takes seconds to read; as an `async` endpoint that held up every other request."""
        import inspect
        self.assertFalse(inspect.iscoroutinefunction(main.upload_statement))


if __name__ == "__main__":
    unittest.main()
