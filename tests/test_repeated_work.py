"""Work that was done again on every request and is now done once.

  * the country list looked through the folder of country files once for
    each of about 250 countries (30 ms a request, now under 1 ms);
  * the check-up read and parsed every uploaded statement on each visit
    (30 ms with 3,000 orders per broker; now once per version of a file).
"""

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend import checkup, countries, datafiles
from tests.test_checkup import ctx, ids, row


class CountriesTest(unittest.TestCase):
    def test_the_list_looks_in_the_folder_once(self):
        with mock.patch.object(countries, "_paths", wraps=countries._paths) as looked:
            rows = countries.all()
        self.assertGreater(len(rows), 200)
        self.assertEqual(looked.call_count, 1)                    # before: once per country, and once more

    def test_the_names_are_as_before(self):
        by_code = {r["code"]: r for r in countries.all()}
        for code, want in (("NL", "the Netherlands"), ("GB", "the United Kingdom"), ("JP", "Japan"),
                           ("US", "the United States"), ("DE", "Germany")):
            self.assertEqual(by_code[code]["in_name"], want)
            self.assertEqual(countries.in_name(code), want)
        self.assertTrue(all(r["in_name"] == countries.in_name(r["code"]) for r in by_code.values()))


class StatementDatesTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = mock.patch.object(datafiles, "_SEARCH_DIRS", [self.dir])
        p.start()
        self.addCleanup(p.stop)
        datafiles.refresh()
        self.addCleanup(datafiles.refresh)
        checkup._dates_in.cache_clear()
        self.addCleanup(checkup._dates_in.cache_clear)
        self.path = self.dir / "trading212_statement.json"

    def write(self, end: str, at: int) -> None:
        self.path.write_text(json.dumps({"overview": {"period": ["2025-01-01", end]},
                                         "trades": [{"date": "2025-02-01 10:00"}], "positions": [{"symbol": "AAA"}],
                                         "_generated": "2026-07-01 10:00"}), encoding="utf-8")
        os.utime(self.path, (at, at))

    def check(self) -> list[dict]:
        return checkup._check_statements(ctx(rows=[row(broker="Trading212")]))

    def test_a_statement_is_read_once_until_it_changes(self):
        self.write("2026-06-30", 1_800_000_000)
        with mock.patch("json.loads", wraps=json.loads) as parsed:
            first = self.check()
            self.assertEqual(parsed.call_count, 1)
            for _ in range(5):
                self.assertEqual(self.check(), first)
            self.assertEqual(parsed.call_count, 1)                # before: 6
            self.assertEqual(ids(first), {"statement_old:trading212_statement.json"})
            self.assertIn("30 Jun 2026", first[0]["title"])

            self.write("2026-11-20", 1_800_000_100)               # a newer statement was uploaded
            self.assertEqual(self.check(), [])
            self.assertEqual(parsed.call_count, 2)

    def test_a_file_that_is_gone_is_no_error(self):
        self.write("2026-06-30", 1_800_000_000)
        self.check()
        with mock.patch.object(datafiles, "resolve", return_value=(self.dir / "gone.json", True)):
            self.assertEqual(self.check(), [])


if __name__ == "__main__":
    unittest.main()
