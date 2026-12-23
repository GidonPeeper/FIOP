"""Requests the app sends out: where a redirect may lead, what travels along,
and how much of an answer is read.

No network: answers are canned, and the two servers in RedirectsTest run on
this computer for the length of one test.
"""

import http.server
import io
import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

import requests

from backend import insights, net
from backend.connectors import live
from backend.connectors.live import ConnectorError


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def redirect(old: str, new: str, **headers) -> urllib.request.Request | None:
    """What urllib would send next when `old` answers "go to `new`"."""
    req = urllib.request.Request(old, headers=headers)
    return net.SafeRedirects().redirect_request(req, io.BytesIO(), 302, "Found", {}, new)


class RedirectRulesTest(unittest.TestCase):
    def test_installed_for_the_whole_program(self):
        handlers = urllib.request._opener.handlers
        self.assertTrue(any(isinstance(h, net.SafeRedirects) for h in handlers))
        self.assertEqual(sum(isinstance(h, urllib.request.HTTPRedirectHandler) for h in handlers), 1)

    def test_secrets_stay_with_the_host_that_was_asked(self):
        sent = {"Authorization": "Bearer ghp_secret", "X-Api-Key": "k", "Cookie": "s=1", "Accept": "x/y"}
        other = redirect("https://api.github.com/repos/a/b", "https://elsewhere.example/b", **sent)
        self.assertEqual({k.lower() for k in other.headers}, {"accept"})        # before: all four went along
        same = redirect("https://api.github.com/repos/a/b", "https://api.github.com/repositories/1", **sent)
        self.assertEqual(same.get_header("Authorization"), "Bearer ghp_secret")
        port = redirect("https://api.github.com/repos/a/b", "https://api.github.com:8443/x", **sent)
        self.assertIsNone(port.get_header("Authorization"))

    def test_where_a_redirect_may_not_lead(self):
        for old, new in (("https://news.example.org/feed", "ftp://news.example.org/feed"),
                         ("https://news.example.org/feed", "file:///etc/passwd"),
                         ("https://news.example.org/feed", "http://news.example.org/feed"),       # https to http
                         ("https://93.184.216.34/feed", "https://127.0.0.1:8000/api/portfolio"),  # this computer
                         ("https://93.184.216.34/feed", "https://169.254.169.254/latest/meta-data/"),
                         ("https://93.184.216.34/feed", "https://192.168.1.1/"),
                         ("https://93.184.216.34/feed", "https://[::1]/")):
            with self.subTest(new=new), self.assertRaises(urllib.error.HTTPError) as cm:
                redirect(old, new)
            self.assertIn("redirect refused", str(cm.exception))

    def test_ordinary_redirects_are_followed(self):
        for old, new in (("http://93.184.216.34/feed", "https://93.184.216.34/feed"),
                         ("https://93.184.216.34/feed", "https://93.184.216.35/rss.xml"),
                         ("http://127.0.0.1:8001/a", "http://127.0.0.1:8002/b")):                 # a copy on your own network
            self.assertEqual(redirect(old, new).full_url, new)

    def test_public_and_private_addresses(self):
        for host in ("93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946", "[2606:2800:220:1:248:1893:25c8:1946]"):
            self.assertTrue(net.is_public(host), host)
        for host in ("127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1", "localhost", "0.0.0.0"):
            self.assertFalse(net.is_public(host), host)
        with mock.patch("socket.getaddrinfo", side_effect=OSError("no such name")):
            self.assertTrue(net.is_public("does-not-exist.example"))      # the request then fails by itself

    def test_an_answer_is_read_up_to_a_size(self):
        self.assertEqual(net.read(io.BytesIO(b"x" * 100), 100), b"x" * 100)
        with self.assertRaises(ValueError):
            net.read(io.BytesIO(b"x" * 101), 100)


class RedirectsTest(unittest.TestCase):
    """Two servers on this computer: the first sends every request on to the
    second, which notes the headers it gets."""

    def setUp(self):
        self.seen: list[dict] = []
        seen = self.seen

        class Second(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append({k.lower(): v for k, v in self.headers.items()})
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *a):
                pass

        self.second = http.server.HTTPServer(("127.0.0.1", 0), Second)
        target = f"http://127.0.0.1:{self.second.server_address[1]}/taken"

        class First(Second):
            def do_GET(self):
                self.send_response(302)
                self.send_header("Location", target)
                self.send_header("Content-Length", "0")
                self.end_headers()

        self.first = http.server.HTTPServer(("127.0.0.1", 0), First)
        for server in (self.first, self.second):
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{self.first.server_address[1]}/asked"
        env = mock.patch.dict(os.environ, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"})
        env.start()
        self.addCleanup(env.stop)

    def test_the_token_is_not_sent_on_to_another_server(self):
        req = urllib.request.Request(self.url, headers={"Authorization": "Bearer ghp_secret", "User-Agent": "fiop"})
        with urllib.request.urlopen(req, timeout=5) as r:
            self.assertEqual(r.read(), b"{}")
        self.assertEqual(len(self.seen), 1)
        self.assertNotIn("authorization", self.seen[0])          # before: "Bearer ghp_secret"
        self.assertEqual(self.seen[0]["user-agent"], "fiop")

    def test_a_broker_key_is_not_sent_on_to_another_server(self):
        with self.assertRaises(ConnectorError) as cm:
            live.request("Bitvavo", self.url, headers={"Bitvavo-Access-Key": "secret"})
        self.assertIn("another address", str(cm.exception))
        self.assertNotIn("127.0.0.1", str(cm.exception))
        self.assertEqual(self.seen, [])                           # before: the key arrived at the second server


def answer(status: int, location: str = "", body: bytes = b"{}") -> requests.Response:
    r = requests.Response()
    r.status_code, r._content = status, body
    if location:
        r.headers["Location"] = location
    return r


class BrokerRedirectsTest(unittest.TestCase):
    def get(self, answers: list, url="https://api.broker.example/v1/accounts"):
        calls = []

        def fake(url, **kw):
            calls.append((url, kw))
            return answers.pop(0)
        with mock.patch.object(live.requests, "get", fake):
            try:
                return live.request("Broker", url, headers={"X-Key": "secret"}, params={"a": "1"}), calls
            except ConnectorError as e:
                return e, calls

    def test_no_redirect(self):
        got, calls = self.get([answer(200)])
        self.assertEqual(got.status_code, 200)
        self.assertIs(calls[0][1]["allow_redirects"], False)

    def test_same_host_is_followed(self):
        got, calls = self.get([answer(308, "/v2/accounts?a=1"), answer(200)])
        self.assertEqual(got.status_code, 200)
        self.assertEqual(calls[1][0], "https://api.broker.example/v2/accounts?a=1")
        self.assertIsNone(calls[1][1]["params"])

    def test_another_host_or_plain_http_is_not(self):
        for target in ("https://elsewhere.example/v1/accounts", "http://api.broker.example/v1/accounts",
                       "//elsewhere.example/x", "https://api.broker.example.elsewhere.example/"):
            with self.subTest(target):
                got, calls = self.get([answer(302, target), answer(200)])
                self.assertIsInstance(got, ConnectorError)
                self.assertEqual(len(calls), 1)
                self.assertNotIn("secret", str(got))
                self.assertNotIn("elsewhere", str(got))

    def test_an_endless_chain_stops(self):
        got, calls = self.get([answer(302, "/again")] * 10)
        self.assertIsInstance(got, ConnectorError)
        self.assertEqual(len(calls), 4)


RSS = ('<?xml version="1.0" encoding="{enc}"?>{dtd}<rss><channel><item><title>Markets {what}</title>'
       '<link>https://news.example.org/1</link></item></channel></rss>')


class FeedsTest(unittest.TestCase):
    def fetch(self, body: bytes):
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse(body)):
            return insights._fetch_rss("X", "https://news.example.org/feed")

    def test_feed_in_utf16_is_read(self):
        body = RSS.format(enc="utf-16", dtd="", what="rise").encode("utf-16")
        self.assertEqual([i["title"] for i in self.fetch(body)], ["Markets rise"])

    def test_entities_are_refused_in_any_encoding(self):
        dtd = '<!DOCTYPE r [<!ENTITY a "aaaa">]>'
        for enc in ("utf-8", "utf-16", "utf-16-le", "utf-16-be"):
            body = RSS.format(enc=enc[:6], dtd=dtd, what="&a;").encode(enc)
            with self.subTest(enc), self.assertRaises(ValueError):       # before: UTF-16 was read, entity and all
                self.fetch(body)

    def test_newsapi_key_travels_in_a_header_not_in_the_address(self):
        body = json.dumps({"articles": [{"title": "T", "url": "https://n.example/1", "source": {"name": "S"}}]})
        with mock.patch.dict(os.environ, {"NEWSAPI_KEY": "k-secret-123"}), \
                mock.patch("urllib.request.urlopen", return_value=FakeResponse(body.encode())) as net_call:
            self.assertEqual([a["title"] for a in insights._newsapi()], ["T"])
        req = net_call.call_args[0][0]
        self.assertNotIn("k-secret-123", req.full_url)                    # before: ...&apiKey=k-secret-123
        self.assertEqual(req.get_header("X-api-key"), "k-secret-123")
        self.assertEqual(net_call.call_args[1]["timeout"], 10)

    def test_newsapi_answer_is_read_up_to_a_size(self):
        with mock.patch.dict(os.environ, {"NEWSAPI_KEY": "k"}), mock.patch.object(insights, "_MAX_FEED_BYTES", 50), \
                mock.patch("urllib.request.urlopen", return_value=FakeResponse(b'{"articles": [], "x": "' + b"x" * 100 + b'"}')):
            with self.assertRaises(ValueError):
                insights._newsapi()


if __name__ == "__main__":
    unittest.main()
