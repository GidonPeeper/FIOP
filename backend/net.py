"""Rules for the requests the app sends with urllib: GitHub (the saved copy
and the update check) and the news feeds.

Python follows a redirect wherever it points, and sends every header of the
first request along. So an address the app asked could send it on to
another one with the GitHub token, or to an address only this computer can
reach (a router, another program on it). With the rules below, installed
for every `urllib.request.urlopen` in this program, a redirect is followed
only:

  * to an http or https address (not ftp or anything else);
  * not from https back to http;
  * not to this computer or a private network, unless the first address was
    one too;
  * and Authorization, X-Api-Key and Cookie are sent only to the host (and
    port) that was asked first.

`read` reads an answer up to a size, so an endless answer cannot fill memory.
"""

from __future__ import annotations

import ipaddress
import socket
import urllib.error
import urllib.request
from urllib.parse import urlsplit

SECRET_HEADERS = ("authorization", "x-api-key", "cookie", "proxy-authorization")


def is_public(host: str) -> bool:
    """Does `host` (a name or an address) lead only to addresses on the
    internet? A name that cannot be looked up counts as public: the request
    to it then fails by itself."""
    host = (host or "").strip("[]")
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            addresses = [ipaddress.ip_address(info[4][0].split("%")[0])
                         for info in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)]
        except (OSError, ValueError):
            return True
    return all(a.is_global for a in addresses)


def _host(parts) -> tuple:
    return ((parts.hostname or "").lower(), parts.port or (443 if parts.scheme == "https" else 80))


class SafeRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        def refuse(why: str):
            return urllib.error.HTTPError(req.full_url, code, f"redirect refused: {why}", headers, fp)

        old, new = urlsplit(req.full_url), urlsplit(newurl)
        if new.scheme not in ("http", "https"):
            raise refuse("not an http address")
        if old.scheme == "https" and new.scheme != "https":
            raise refuse("from https to http")
        if not is_public(new.hostname or "") and is_public(old.hostname or ""):
            raise refuse("to a private address")
        out = super().redirect_request(req, fp, code, msg, headers, newurl)
        if out is not None and _host(new) != _host(old):
            for store in (out.headers, out.unredirected_hdrs):
                for name in [n for n in store if n.lower() in SECRET_HEADERS]:
                    del store[name]
        return out


def install() -> None:
    """Use the rules above for every urllib.request.urlopen in this program."""
    urllib.request.install_opener(urllib.request.build_opener(SafeRedirects))


def read(response, limit: int) -> bytes:
    """The answer's body, or ValueError when it is larger than `limit` bytes."""
    body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError("the answer is larger than expected")
    return body


install()
