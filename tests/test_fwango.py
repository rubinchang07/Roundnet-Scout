import json
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from scout.adapters.fwango import read_tournament
from scout.imports import read_roster
from scout.tournament import tournament_report

URL = "https://fwango.io/winter26"
DAY = date(2026, 12, 17)
BEFORE = date(2026, 12, 19)
EXAMPLE = Path("examples/fwango.txt")
ROSTER = read_roster("examples/roster.csv")


class FwangoTests(unittest.TestCase):
    def parse(self, old, new):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "event.txt"
            path.write_text(EXAMPLE.read_text().replace(old, new), encoding="utf-8-sig")
            return read_tournament(path, URL, DAY)

    def test_group_counts_and_evidence(self):
        event = read_tournament(EXAMPLE, URL + "/", DAY)
        self.assertEqual(event.source_url, URL)
        self.assertEqual(event.event_date, "2026-12-19")
        self.assertEqual([d.listed_count for d in event.divisions], [1, 3, 1, 0])
        north, _, south = event.divisions[1].entries
        self.assertEqual(north.team_name, "North and Friends")
        self.assertEqual(north.pair_candidate, ("BLAIR", "Alex"))
        self.assertEqual(north.source_line, 17)
        self.assertEqual(south.issue, "placeholder")
        self.assertIsNone(south.pair_candidate)
        self.assertEqual(event.divisions[2].entries[0].issue, "abbreviated")
        self.assertNotEqual(event.snapshot_id, self.parse("West", "East").snapshot_id)

    def test_no_invented_pairs(self):
        for label in ("Casey", "Casey and Casey", "Casey and Drew and Morgan"):
            row = self.parse("Casey and TBD TBD", label).divisions[1].entries[2]
            self.assertIsNone(row.pair_candidate)
            self.assertEqual(row.issue, "unclear_pair")

    def test_incomplete_copy_and_invalid_counts(self):
        for old, new in [("Beginner\n(0)", "Beginner\n(1)"), ("(3)", "(4)"),
                         ("(3)", "(2)"), ("4 divisions", "5 divisions"),
                         ("Beginner", "Mixed Club"), ("Teams", "Unexpected"),
                         ("December 19th", "December 32nd")]:
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                self.parse(old, new)

    def test_url_and_snapshot_scope(self):
        for url in ("https://fwango.io.example.org/winter26", URL + "?key=x", URL + "/other"):
            with self.assertRaises(ValueError):
                read_tournament(EXAMPLE, url, DAY)
        with self.assertRaisesRegex(ValueError, "event"):
            tournament_report(read_tournament(EXAMPLE, URL+"x", DAY), BEFORE, ROSTER)
        with self.assertRaisesRegex(ValueError, "division"):
            tournament_report(self.parse("Open Contender", "Mixed"), BEFORE, ROSTER)
        with self.assertRaisesRegex(ValueError, "cutoff"):
            tournament_report(read_tournament(EXAMPLE, URL, BEFORE), BEFORE)

    def test_review_is_scoped_and_provisional(self):
        report = tournament_report(read_tournament(EXAMPLE, URL, DAY), BEFORE, ROSTER)
        self.assertEqual(report["listing_count"], 5)
        review = report["roster_review"]
        self.assertEqual(review["counts"], {"candidate": 2, "unresolved": 1})
        north = review["teams"][0]
        self.assertEqual(north["pool_status"], "projected")
        self.assertEqual(north["source_lines"], [17])
        self.assertNotIn("seed", north)
        event = self.parse("Casey and TBD TBD", "Casey and Alex")
        review = tournament_report(event, BEFORE, ROSTER)["roster_review"]
        self.assertEqual(review["teams"][0]["status"], "ambiguous")

    def test_cli(self):
        args = [sys.executable, "-m", "scout", "fwango", str(EXAMPLE), "--url", URL,
                "--observed-on", str(DAY), "--before"]
        ok = subprocess.run(args+[str(BEFORE)], text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(ok.stdout)["division_count"], 4)
        bad = subprocess.run(args+[str(DAY)], text=True, capture_output=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertEqual(bad.stdout, "")
        self.assertIn("cutoff", bad.stderr)
