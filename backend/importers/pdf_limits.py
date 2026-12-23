"""Limits while an uploaded PDF is read.

A PDF keeps its pages packed (zlib), and a small file can unpack into
gigabytes: 0.6 MB took 1.3 GB of memory, a 12 MB upload would take far more
than a small server has. So while one of the importers reads a PDF:

  * one packed part unpacks to at most MAX_PART bytes, all parts together to
    at most MAX_TOTAL;
  * the file has at most MAX_PAGES pages.

A statement of many years stays far below all three (a page of text is some
tens of kB unpacked). A file over a limit is refused with PdfTooLarge, a
ValueError, which the upload shows as its message.

How: pdfminer (under pdfplumber) unpacks with `zlib.decompress`, with no
limit. `open_pdf` gives pdfminer's module a stand-in for `zlib` that counts
what it unpacks; outside `open_pdf` the stand-in behaves as zlib itself.
"""

from __future__ import annotations

import contextlib
import io
import threading
import zlib

MAX_PART = 30_000_000
MAX_TOTAL = 200_000_000
MAX_PAGES = 5000

# .left: bytes this thread's PDF may still unpack (unset: no limit); .over: a limit was passed
_state = threading.local()


class PdfTooLarge(ValueError):
    def __init__(self, what: str = "unpacks to far more than a statement does"):
        _state.over = True
        super().__init__(f"That PDF {what}, so it was not read. Nothing was saved. "
                         "Download the statement again from your broker and upload the new file.")


def _room() -> int | None:
    left = getattr(_state, "left", None)
    return None if left is None else min(MAX_PART, left)


def _spend(n: int) -> None:
    left = getattr(_state, "left", None)
    if left is not None:
        _state.left = left - n
        if n > MAX_PART or _state.left < 0:
            raise PdfTooLarge()


class _Unpacker:
    """zlib.decompressobj() that counts (pdfminer's reader for damaged parts)."""

    def __init__(self, *args, **kwargs):
        self._d = zlib.decompressobj(*args, **kwargs)
        self._out = 0

    def decompress(self, data, *args):
        out = self._d.decompress(data, *args)
        self._out += len(out)
        if self._out > MAX_PART:
            raise PdfTooLarge()
        _spend(len(out))
        return out

    def __getattr__(self, name):
        return getattr(self._d, name)


class _Zlib:
    """Stands in for the zlib module inside pdfminer.pdftypes."""

    def __getattr__(self, name):
        return getattr(zlib, name)

    @staticmethod
    def decompress(data, wbits=zlib.MAX_WBITS, *args, **kwargs):
        room = _room()
        if room is None:
            return zlib.decompress(data, wbits, *args, **kwargs)
        d = zlib.decompressobj(wbits)
        out = d.decompress(data, room + 1)          # stops unpacking there: the rest is never made
        if len(out) > room:
            raise PdfTooLarge()
        if not d.eof:                               # as zlib.decompress: pdfminer then tries its other reader
            raise zlib.error("incomplete or truncated stream")
        _spend(len(out))
        return out

    @staticmethod
    def decompressobj(*args, **kwargs):
        return _Unpacker(*args, **kwargs) if _room() is not None else zlib.decompressobj(*args, **kwargs)


def _bounded(decode, ratio: int):
    """`decode` (pdfminer's LZW or run-length reader, which has no limit and
    cannot be stopped half-way), refused for input that could unpack past
    the room left: `ratio` is the most one byte of it can become."""
    def run(data, *args, **kwargs):
        room = _room()
        if room is not None and len(data) * ratio > room:
            raise PdfTooLarge()
        out = decode(data, *args, **kwargs)
        _spend(len(out))
        return out
    run._fiop_bounded = True
    return run


def _install() -> None:
    from pdfminer import pdftypes
    if not isinstance(pdftypes.zlib, _Zlib):
        pdftypes.zlib = _Zlib()
    for name, ratio in (("lzwdecode", 1400), ("rldecode", 64)):
        fn = getattr(pdftypes, name, None)
        if fn is not None and not getattr(fn, "_fiop_bounded", False):
            setattr(pdftypes, name, _bounded(fn, ratio))


@contextlib.contextmanager
def open_pdf(source):
    """pdfplumber.open(source) (bytes or a path) with the limits above."""
    import pdfplumber  # heavy import kept local: only needed when importing a PDF

    _install()
    before = getattr(_state, "left", None)
    _state.left, _state.over = MAX_TOTAL, False
    try:
        with pdfplumber.open(io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source) as pdf:
            doc = getattr(pdf, "doc", None)
            if doc is not None:     # counted before pdfplumber builds a page object for each
                from pdfminer.pdfpage import PDFPage
                for n, _ in enumerate(PDFPage.create_pages(doc), start=1):
                    if n > MAX_PAGES:
                        raise PdfTooLarge(f"has more than {MAX_PAGES} pages")
            yield pdf
    except PdfTooLarge:
        raise
    except Exception as e:
        if _state.over:             # pdfplumber wraps the error in its own; the caller gets ours
            raise PdfTooLarge() from None
        if type(e).__module__.split(".")[0] in ("pdfplumber", "pdfminer"):
            raise ValueError("That PDF could not be read: it is damaged, or not a PDF at all. Download the "
                             "statement again from your broker and upload the new file.") from None
        raise
    else:
        if _state.over:             # a reader swallowed the error and went on with half a file
            raise PdfTooLarge()
    finally:
        _state.left = before
