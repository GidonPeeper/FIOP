"""Signing in and the browser's safety headers.

What is here, and why:

* Keys. DASHBOARD_SECRET also encrypts the saved data (vault.py). The login
  cookie is signed with a key worked out from the secret, never with the
  secret itself, so a leaked cookie key does not open the vault.
* Wrong passwords. Each visitor gets a few tries, then waits: one minute,
  then two, four, up to an hour. A browser that signed in before keeps a
  "known device" cookie and is counted by itself, so someone guessing from
  elsewhere cannot lock the owner out. Browsers never seen before share one
  budget (20 wrong tries in 15 minutes, 100 a day), which holds whatever
  address a guesser claims to come from.
* Sessions. A login ends after a day without use, after a week in any case,
  and at once when you sign out (the session is refused from then on, also
  for a copy of the cookie).
* Headers on every answer: no other site may frame the app or load its
  files, scripts and connections stay on this address, and over https the
  browser is told to keep using https and the cookies are marked Secure.
"""

from __future__ import annotations

import functools
import hashlib
import hmac
import json
import os
import secrets
import threading
import time

from . import appstate

# ------------------------------------------------------------------ keys
_KEY_ROUNDS = 200_000    # slows down guessing a short secret from a cookie
SHORT_SECRET = 32        # characters; shorter gets a warning (main.py, checkup.py)


@functools.lru_cache(maxsize=4)
def _stretched(secret: str) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), b"fiop keys v1", _KEY_ROUNDS)


def derive_key(secret: str, purpose: str) -> str:
    """A key for one purpose ("session", "device"), worked out from the
    secret. Different purposes give unrelated keys; none gives the secret."""
    return hmac.new(_stretched(secret), purpose.encode(), hashlib.sha256).hexdigest()


def same_text(given: str, expected: str) -> bool:
    """Compare two texts without telling, by the time it takes, where they
    differ or how long the expected one is. Any characters are fine."""
    a = hashlib.sha256(given.encode("utf-8", "surrogatepass")).digest()
    b = hashlib.sha256(expected.encode("utf-8", "surrogatepass")).digest()
    return hmac.compare_digest(a, b)


# ------------------------------------------------------------ who is asking
def client_address(request) -> str:
    """The address a login attempt is counted under.

    Normally the address of the connection itself. A caller can write
    anything in X-Forwarded-For, so that header is not believed. On Render
    every request arrives through Render's own proxy (behind Cloudflare),
    which sets CF-Connecting-IP and appends the real address at the end of
    X-Forwarded-For; there those are used. (uvicorn already replaces the
    connection's address by the forwarded one for proxies it is told to
    trust, FORWARDED_ALLOW_IPS.)"""
    if os.getenv("RENDER"):
        cf = (request.headers.get("cf-connecting-ip") or "").strip()
        if cf:
            return cf
        last = (request.headers.get("x-forwarded-for") or "").split(",")[-1].strip()
        if last:
            return last
    return request.client.host if request.client else "?"


def is_https(scope) -> bool:
    """Did the browser reach the app over https? Directly, or through a
    proxy that says so. (Believing a false "https" only marks cookies
    Secure, which is harmless.)"""
    if scope.get("scheme") in ("https", "wss") or os.getenv("RENDER"):
        return True
    for name, value in scope.get("headers") or ():
        if name == b"x-forwarded-proto":
            return value.split(b",")[0].strip().lower() == b"https"
    return False


# ----------------------------------------------------------- wrong passwords
class LoginLimiter:
    """Counts wrong logins. Times are seconds (time.time()), passed in."""

    FREE = 5                  # wrong tries before the first wait
    FIRST_WAIT = 60           # then 1, 2, 4... minutes
    MAX_WAIT = 3600           # at most an hour
    FORGET = 24 * 3600        # a count is forgotten a day after its last wrong try
    # wrong tries by browsers never seen before, all of them together
    STRANGERS = ((15 * 60, 20), (24 * 3600, 100))
    MAX_KEYS = 5000

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_key: dict[str, list[float]] = {}    # key -> [wrong tries, last one, wait until]
        self._strangers: list[float] = []            # times of wrong tries by unknown browsers

    def clear(self) -> None:
        with self._lock:
            self._by_key.clear()
            self._strangers.clear()

    def _tidy(self, now: float) -> None:
        for k in [k for k, (_, last, until) in self._by_key.items()
                  if now - last > self.FORGET and now >= until]:
            del self._by_key[k]
        longest = max(w for w, _ in self.STRANGERS)
        self._strangers = [t for t in self._strangers if now - t < longest]

    def wait(self, key: str, known: bool, now: float) -> int:
        """Seconds this visitor must wait before the next try (0: may try)."""
        with self._lock:
            self._tidy(now)
            until = self._by_key.get(key, (0, 0.0, 0.0))[2]
            if not known:
                for window, most in self.STRANGERS:
                    recent = [t for t in self._strangers if now - t < window]
                    if len(recent) >= most:
                        until = max(until, recent[-most] + window)
            return max(0, int(until - now + 0.999))

    def failed(self, key: str, known: bool, now: float) -> None:
        with self._lock:
            self._tidy(now)
            if key not in self._by_key and len(self._by_key) >= self.MAX_KEYS:
                del self._by_key[min(self._by_key, key=lambda k: self._by_key[k][1])]
            count = self._by_key.get(key, (0, 0.0, 0.0))[0] + 1
            until = 0.0
            if count >= self.FREE:
                until = now + min(self.MAX_WAIT, self.FIRST_WAIT * 2 ** min(count - self.FREE, 20))
            self._by_key[key] = [count, now, until]
            if not known:
                self._strangers.append(now)

    def succeeded(self, key: str) -> None:
        with self._lock:
            self._by_key.pop(key, None)


# ------------------------------------------------------------ known devices
DEVICE_COOKIE = "fiop_device"
DEVICE_DAYS = 400


def new_device(key: str) -> str:
    """The value of the "known device" cookie given after a good login."""
    ident = secrets.token_urlsafe(12)
    return ident + "." + hmac.new(key.encode(), ident.encode(), hashlib.sha256).hexdigest()


def device_id(value: str | None, key: str) -> str | None:
    """The device a cookie value names, or None when we did not issue it."""
    ident, _, sig = (value or "").partition(".")
    if not ident or len(value or "") > 200:
        return None
    good = hmac.new(key.encode(), ident.encode("utf-8", "replace"), hashlib.sha256).hexdigest()
    return ident if hmac.compare_digest(sig.encode("utf-8", "replace"), good.encode()) else None


# ----------------------------------------------------------------- sessions
SESSION_IDLE = 24 * 3600          # signed out after a day without use
SESSION_MAX = 7 * 24 * 3600       # and a week after signing in, used or not
_ENDED = "ended_sessions"         # in data/app_state.json: {session id: forget after}
_ended_lock = threading.Lock()
_ended: dict[str, float] | None = None


def _ended_sessions() -> dict[str, float]:
    global _ended
    if _ended is None:
        saved = appstate.get(_ENDED, {})
        _ended = {k: float(v) for k, v in saved.items()
                  if isinstance(v, (int, float))} if isinstance(saved, dict) else {}
    return _ended


def start_session(session: dict, now: float | None = None) -> None:
    """Mark this browser as signed in (a fresh session, whatever was there)."""
    session.clear()
    session.update({"auth": True, "sid": secrets.token_urlsafe(12), "since": int(now or time.time())})


def signed_in(session: dict, now: float | None = None) -> bool:
    """Is this session a login that is still good?"""
    now = now or time.time()
    sid, since = session.get("sid"), session.get("since")
    if session.get("auth") is not True or not isinstance(sid, str) or not isinstance(since, (int, float)):
        return False
    if not -300 <= now - since <= SESSION_MAX:
        return False
    with _ended_lock:
        return sid not in _ended_sessions()


def end_session(session: dict, now: float | None = None) -> None:
    """Sign out: this session is refused from now on, also for a copy of its
    cookie. Remembered in data/app_state.json until it would have ended anyway."""
    now = now or time.time()
    sid, since = session.get("sid"), session.get("since")
    session.clear()
    if not isinstance(sid, str) or not isinstance(since, (int, float)):
        return
    with _ended_lock:
        ended = _ended_sessions()
        for k in [k for k, forget in ended.items() if forget < now]:
            del ended[k]
        ended[sid[:64]] = float(since) + SESSION_MAX + 300
        appstate.put(_ENDED, dict(ended))


# ------------------------------------------------------------------ headers
# Scripts and styles are written inside the pages, so 'unsafe-inline' is needed
# for both. Everything else is this address only: no other site can be loaded,
# framed, posted to or sent data.
CONTENT_SECURITY_POLICY = "; ".join((
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self'",
    "manifest-src 'self'",
    "worker-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
))

HEADERS = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    # same-origin, not no-referrer: with no-referrer browsers send "Origin: null"
    # on the login form, which the check against other websites refuses
    (b"referrer-policy", b"same-origin"),
    (b"cross-origin-opener-policy", b"same-origin"),
    (b"cross-origin-resource-policy", b"same-origin"),
    (b"permissions-policy", b"accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), "
                            b"microphone=(), payment=(), usb=(), browsing-topics=()"),
    (b"content-security-policy", CONTENT_SECURITY_POLICY.encode()),
)
HSTS = (b"strict-transport-security", b"max-age=31536000")


class SecurityHeaders:
    """Adds the headers above to every answer. Over https it also adds
    Strict-Transport-Security and marks every cookie Secure. Answers under
    /api/ are never kept by the browser or a proxy (they hold your numbers)."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        https = is_https(scope)
        api = scope.get("path", "").startswith("/api/")

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                have = {name.lower() for name, _ in headers}
                if https:
                    headers = [(n, v + b"; Secure") if n.lower() == b"set-cookie" and b"secure" not in v.lower()
                               else (n, v) for n, v in headers]
                for name, value in HEADERS + ((HSTS,) if https else ()):
                    if name not in have:
                        headers.append((name, value))
                if api and b"cache-control" not in have:
                    headers.append((b"cache-control", b"no-store"))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)


# -------------------------------------------------------------- upload sizes
class BodyLimit:
    """Refuses a request whose body is larger than its address allows, while
    it arrives: before, a file of any size was first read in full (into
    memory, or onto the disk) and only then measured.

    `limits`: ((path prefix, most bytes, what to say), ...), first match wins;
    `default` for every other address."""

    SLACK = 64 * 1024       # the form around an uploaded file

    def __init__(self, app, limits=(), default: int = 1_000_000) -> None:
        self.app, self.limits, self.default = app, tuple(limits), default

    def _limit(self, path: str) -> tuple[int, str]:
        for prefix, most, text in self.limits:
            if path.startswith(prefix):
                return most + self.SLACK, text
        return self.default, "That is more than this app accepts here."

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") in ("GET", "HEAD", "OPTIONS"):
            await self.app(scope, receive, send)
            return
        limit, text = self._limit(scope.get("path", ""))
        seen = 0
        too_big = started = False

        async def refuse():
            nonlocal started
            started = True
            body = json.dumps({"detail": text}).encode()
            await send({"type": "http.response.start", "status": 413,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode()), (b"connection", b"close")]})
            await send({"type": "http.response.body", "body": body})

        for name, value in scope.get("headers") or ():
            if name == b"content-length":
                try:
                    declared = int(value)
                except ValueError:
                    declared = 0
                if declared > limit:
                    await refuse()
                    return

        async def counted_receive():
            nonlocal seen, too_big
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body") or b"")
                if seen > limit:
                    too_big = True
                    return {"type": "http.disconnect"}      # the app stops reading
            return message

        async def guarded_send(message):
            nonlocal started
            if too_big:                  # whatever the app answers now, the answer is "too large"
                if not started:
                    await refuse()
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, counted_receive, guarded_send)
        except Exception:
            if not too_big:
                raise
        if too_big and not started:
            await refuse()
