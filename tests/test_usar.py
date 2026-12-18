from datetime import date
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scout.adapters.usar import read_open_rankings

HEADER = '"Name","Rank","Rating"\n'
SAMPLE = HEADER + '"ÉCHO, A ",1,1320.45\n"ÉCHO, A",NA,1180.2\n'


class OpenRankingTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "Open Rankings.csv"

    def read(self, text):
        self.path.write_text(text, encoding="utf-8")
        return read_open_rankings(self.path, observed_on=date(2026, 12, 18))

    def test_same_name_and_unranked_rating(self):
        snapshot = self.read(SAMPLE)
        first, second = snapshot.rows
        self.assertEqual(snapshot.observed_on, date(2026, 12, 18))
        self.assertEqual((first.name, first.rank, first.rating), ("ÉCHO, A", 1, 1320.45))
        self.assertEqual(first.name, second.name)
        self.assertEqual((second.source_row, second.rank, second.rating), (3, None, 1180.2))

    def test_missing_and_zero(self):
        rows = self.read("\ufeffRating,Name,Rank\n0,A,NA\n,B,2\nNA,C,\n").rows
        self.assertEqual([r.rating for r in rows], [0, None, None])
        self.assertEqual([r.rank for r in rows], [None, 2, None])

    def test_reject_bad_snapshot(self):
        for data in ("", HEADER, "Name,Rating\nA,1", "Name,Rank,Rating,Rank\nA,1,2,3"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.read(data)
        for row in ("A,1", "A,1,2,3", ",1,2", "A,0,2", "A,x,2", "A,1,inf", "A,1,nan", "A,1,x"):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "csv:2:"):
                self.read(HEADER + row)

    def test_cli(self):
        def run(data):
            self.path.write_text(data, encoding="utf-8")
            return subprocess.run([sys.executable, "-m", "scout", "usar-open", self.path,
                                   "--observed-on", "2026-12-18"], capture_output=True, text=True)

        ok = run(SAMPLE)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        snapshot = json.loads(ok.stdout)
        self.assertEqual(snapshot["observed_on"], "2026-12-18")
        self.assertEqual((snapshot["row_count"], snapshot["ranked"], snapshot["rated"]), (2, 1, 2))
        self.assertIsNone(snapshot["rows"][1]["rank"])
        bad = run(HEADER + "A,1,nan")
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse(bad.stdout)
        self.assertIn("csv:2:", bad.stderr)
