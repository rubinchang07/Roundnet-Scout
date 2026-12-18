import json
from datetime import date
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scout.adapters.usar_history import read_history
from scout.history import ingest
from scout.imports import read_games, read_roster
from scout.report import build_report

DAY = date(2026, 12, 17)
BEFORE = date(2026, 12, 19)
SOURCE = Path("examples/history.csv")
LINKS = Path("examples/history_reviews.csv")
HEADER, FIRST, SECOND, THIRD = SOURCE.read_text().splitlines()


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "copy.tsv"
        self.links = Path(tmp.name) / "links.csv"
        self.out = Path(tmp.name) / "games.csv"

    def write(self, *rows):
        self.source.write_text("\n".join((HEADER, *rows)).replace(",", "\t"))

    def test_copied_table(self):
        self.write(FIRST, FIRST.replace("ROUND OF 16", "CONS_9_16 MATCH 4"),
                   FIRST.replace("ROUND OF 16", ""), FIRST.replace("ROUND OF 16", "POOL"))
        result = ingest(self.source, DAY, BEFORE, "alex")
        self.assertEqual(result["counts"], {"needs_review": 4})
        self.assertEqual([r["suggested_stage"] for r in result["rows"]],
                         ["bracket", "placement", None, "pool"])
        self.assertEqual(result["rows"][0]["fields"]["Win Prob."], "50%")
        with self.assertRaisesRegex(ValueError, "unexpected player"):
            ingest(self.source, DAY, BEFORE, "Ellis")

    def test_third_place(self):
        self.write(FIRST.replace("ROUND OF 16", "3RD PLACE"))
        self.assertEqual(read_history(self.source, DAY)[0].stage, "placement")

    def test_suspect_observations(self):
        self.write(FIRST.replace("Win", "Loss"), FIRST.replace("21,17", "0,-2"),
                   FIRST.replace("21,17", "13,217"), FIRST.replace("2025", "2027"),
                   FIRST.replace("Alex", ""), FIRST.replace("2025", "bad"))
        self.assertEqual(ingest(self.source, DAY, BEFORE)["counts"],
                         dict(result_mismatch=1, forfeit=1, invalid_score=1,
                              future_game=1, missing_field=1, invalid_date=1))

    def test_validation_and_cutoffs(self):
        for bad in ("", "Date,Player", HEADER + "\nshort,row", HEADER + ",PF"):
            self.source.write_text(bad)
            with self.assertRaises(ValueError):
                read_history(self.source, DAY)
        with self.assertRaises(ValueError):
            ingest(SOURCE, BEFORE, BEFORE)
        with self.assertRaises(ValueError):
            ingest(SOURCE, DAY, date(2026, 12, 18), reviews=LINKS)
        self.write(FIRST.replace("Alex", "Someone"), SECOND, THIRD)
        with self.assertRaisesRegex(ValueError, "snapshot"):
            ingest(self.source, DAY, BEFORE, reviews=LINKS, games_out=self.out)
        self.assertFalse(self.out.exists())

    def test_disputed_score(self):
        self.write(FIRST, SECOND.replace("17,21", "17,22"), THIRD)
        old = read_history(SOURCE, DAY)[1].key
        new = read_history(self.source, DAY)[1].key
        self.links.write_text(LINKS.read_text().replace(old, new))
        ingest(self.source, DAY, BEFORE, reviews=self.links, games_out=self.out)
        report = build_report(read_roster("examples/roster.csv"), read_games(self.out), "t1", BEFORE)
        self.assertEqual(report["diagnostics"]["counts"], {"conflict": 2})
        self.assertEqual(report["diagnostics"]["eligible_games"], 1)

    def test_reviewed_problem_keeps_reason(self):
        # Regression: a reviewed invalid score used to reach the report as not_played.
        self.write(FIRST.replace("21,17", "13,217"))
        key = read_history(self.source, DAY)[0].key
        link = LINKS.read_text().splitlines()[1].split(",", 1)[1]
        self.links.write_text("\n".join((LINKS.read_text().splitlines()[0], f"{key},{link}")))
        ingest(self.source, DAY, BEFORE, reviews=self.links, games_out=self.out)
        report = build_report(read_roster("examples/roster.csv"), read_games(self.out), "t1", BEFORE)
        self.assertEqual(report["diagnostics"]["counts"], {"invalid_score": 1})

    def test_cli_to_report(self):
        cmd = [sys.executable, "-m", "scout", "usar-history", SOURCE, "--observed-on",
               str(DAY), "--before", str(BEFORE), "--reviews", LINKS, "--games-out", self.out]
        run = subprocess.run(cmd, check=True, capture_output=True, text=True)
        audit = json.loads(run.stdout)
        self.assertEqual(audit["reviewed_rows"], 3)
        self.assertEqual(audit["rows"][1]["games_line"], 3)
        games = read_games(self.out)
        self.assertEqual(games[0].available_on, date(2026, 12, 18))
        report = build_report(read_roster("examples/roster.csv"), games, "t1", BEFORE)
        self.assertEqual(report["diagnostics"]["counts"], {"duplicate": 1})
        west = report["opponents"][0]
        self.assertEqual(west["exact_record"]["wins"], 2)
        self.assertEqual([m["game_id"] for m in west["meetings"]], ["g4", "g5"])
        bad = subprocess.run(cmd, capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse(bad.stdout)
