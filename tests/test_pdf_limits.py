"""A PDF may not unpack into more than a statement does (importers/pdf_limits.py).

Before, a file of 0.6 MB took 1.3 GB of memory while it was read. The PDFs
here are made by hand: a page packed with zlib, as real ones are.
"""

import unittest
import zlib
from unittest import mock

from backend.importers import degiro_pdf, pdf_limits, traderepublic_pdf, trading212_pdf
from tests.test_slow_patterns import Quick


def make_pdf(objects: list[bytes]) -> bytes:
    out, offsets = b"%PDF-1.4\n", []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)


def one_page(content: bytes, packed: bool = True) -> bytes:
    """A one-page PDF whose page is `content` (packed with zlib, as PDFs are)."""
    body = zlib.compress(content, 9) if packed else content
    return make_pdf([b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                     b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources "
                     b"<< /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>",
                     b"<< /Length %d%s >>\nstream\n" % (len(body), b" /Filter /FlateDecode" if packed else b"")
                     + body + b"\nendstream"])


def pages(n: int) -> bytes:
    kids = b" ".join(b"%d 0 R" % (i + 3) for i in range(n))
    return make_pdf([b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [" + kids + b"] /Count %d >>" % n]
                    + [b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>"] * n)


class PdfLimitsTest(Quick):
    BOMB = one_page(b" " * (pdf_limits.MAX_PART + 5_000_000))       # 35 kB that unpack to 35 MB

    def test_an_ordinary_packed_page_is_read(self):
        with pdf_limits.open_pdf(one_page(b"BT /F1 12 Tf 72 700 Td (Koop 3 ASML) Tj ET")) as pdf:
            words = [w["text"] for w in pdf.pages[0].extract_words()]
        self.assertEqual(words, ["Koop", "3", "ASML"])

    def test_a_page_that_unpacks_too_far_is_refused(self):
        self.assertLess(len(self.BOMB), 100_000)
        for convert in (degiro_pdf.convert, traderepublic_pdf.convert, trading212_pdf.convert):
            with self.subTest(convert.__module__), self.assertRaises(pdf_limits.PdfTooLarge) as cm:
                self.quick(convert, self.BOMB, limit=5)
            self.assertIn("unpacks to far more than a statement", str(cm.exception))

    def test_a_damaged_page_that_unpacks_too_far_is_refused(self):
        # a wrong checksum sends pdfminer to its second reader, which had no limit either
        cut = self.BOMB.index(b"\nendstream")
        damaged = self.BOMB[:cut - 4] + b"XXXX" + self.BOMB[cut:]
        with self.assertRaises(pdf_limits.PdfTooLarge):
            self.quick(degiro_pdf.convert, damaged, limit=20)

    def test_many_parts_together_are_refused(self):
        with mock.patch.object(pdf_limits, "MAX_TOTAL", 1000), self.assertRaises(pdf_limits.PdfTooLarge):
            with pdf_limits.open_pdf(one_page(b"BT /F1 12 Tf (" + b"a" * 2000 + b") Tj ET")) as pdf:
                pdf.pages[0].extract_words()

    def test_too_many_pages_are_refused(self):
        with mock.patch.object(pdf_limits, "MAX_PAGES", 20):
            with pdf_limits.open_pdf(pages(20)) as pdf:
                self.assertEqual(len(pdf.pages), 20)
            with self.assertRaises(pdf_limits.PdfTooLarge) as cm:
                with pdf_limits.open_pdf(pages(21)):
                    pass
        self.assertIn("more than 20 pages", str(cm.exception))

    def test_a_file_that_is_no_pdf_is_a_plain_error(self):
        for junk in (b"%PDF-1.4\n", b"%PDF-1.4\n" + bytes(range(256)) * 40):
            with self.subTest(len(junk)), self.assertRaises(ValueError) as cm:
                degiro_pdf.convert(junk)                                # before: the library's own error, a 500
            self.assertIn("could not be read", str(cm.exception))

    def test_no_limit_outside_the_importers(self):
        from pdfminer import pdftypes
        with pdf_limits.open_pdf(one_page(b"BT ET")):
            pass
        big = b" " * (pdf_limits.MAX_PART + 1000)
        self.assertEqual(len(pdftypes.zlib.decompress(zlib.compress(big))), len(big))
        self.assertIsNone(getattr(pdf_limits._state, "left", None))


if __name__ == "__main__":
    unittest.main()
