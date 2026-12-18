import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from scout.imports import read_games, read_roster
from scout.report import build_report

ROSTER = Path("examples/roster.csv").read_text()
GAMES = Path("examples/games.csv").read_text()
HEADER, FIRST, SECOND, MIRROR = GAMES.splitlines()[:4]
CUTOFF = date(2026, 12, 19)


class ReportTests(unittest.TestCase):
    def report(self, games=GAMES, roster=ROSTER, team="t1"):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.csv"
            path.write_text(roster)
            entries = read_roster(path)
            path.write_text(games)
            return build_report(entries, read_games(path), team, CUTOFF)

    def rows(self, *rows):
        return self.report("\n".join((HEADER, *rows)))

    def test_north(self):
        result = self.report()
        self.assertEqual((result["pool"], result["pool_status"]), ("E", "projected"))
        west, south = result["opponents"]
        self.assertEqual([west["team_name"], south["team_name"]], ["West", "South"])
        self.assertEqual(west["exact_record"]["wins"], 2)
        self.assertEqual(west["stages"]["bracket"]["losses"], 2)
        self.assertEqual([(m["game_id"], m["for"]["score"], m["against"]["score"])
                          for m in west["meetings"]], [("g4", 21, 17), ("g5", 21, 17)])
        self.assertEqual(west["stages"]["pool"]["games"], 0)
        self.assertIsNone(west["stages"]["pool"]["average_margin"])
        self.assertIsNone(south["rating"])
        self.assertEqual(south["flag"], "Unrated with history")
        self.assertEqual(south["event_count"], 2)
        self.assertEqual(south["last_played"], "2024-10-12")
        self.assertEqual(south["stages"]["pool"], dict(games=3, wins=2, losses=1,
                         differential=5, average_margin=1.67, win_rate=0.6667))
        self.assertEqual(south["exact_record"]["games"], 0)
        m, = south["meetings"]
        self.assertEqual(m["kind"], "partial")
        self.assertEqual([p["id"] for p in m["for"]["players"]], ["a", "x"])
        self.assertEqual((m["for"]["score"], m["against"]["score"]), (21, 18))
        d = result["diagnostics"]
        self.assertEqual((d["input_rows"], d["eligible_games"]), (9, 5))
        self.assertEqual(d["counts"], dict(duplicate=1, forfeit=1, late_result=1, target_event=1))

    def test_copies_and_cutoff(self):
        early = MIRROR.replace("10-13", "10-12")
        conflict = SECOND.replace("21,15", "21,16")
        result = self.rows(SECOND, early, SECOND, MIRROR,
                           conflict.replace("2024-10-13", "2026-12-19"))
        game, = result["opponents"][1]["pair_games"]
        self.assertEqual(game["available_on"], "2024-10-12")
        self.assertEqual(game["rows"], [2, 3, 4, 5])
        self.assertEqual(result["diagnostics"]["counts"], dict(duplicate=3, late_result=1))
        result = self.rows(MIRROR, conflict)
        self.assertEqual(result["diagnostics"]["counts"], dict(conflict=2))
        self.assertEqual(result["opponents"][1]["flag"], "No verified pair history")

    def test_bad_rows(self):
        rows = [FIRST.replace("18,21", s) for s in ("13,217", "0,0", "1,0", "9,9", "x,2")]
        result = self.rows(*rows, FIRST.replace(",x,", ",a,"), FIRST.replace(",x,", ",,"),
                           FIRST.replace("pool", "unknown"), FIRST.replace("played", "incomplete"),
                           FIRST.replace("played", "result_mismatch"))
        self.assertEqual(result["diagnostics"]["counts"], dict(invalid_score=5, result_mismatch=1,
                         invalid_players=1, missing_field=1, unknown_stage=1, not_played=1))

    def test_scope_and_names(self):
        roster = ROSTER.replace("Casey", "Alex").replace("E,projected,2026-12-17,t3", "F,projected,2026-12-17,t3")
        south, = self.report(roster=roster)["opponents"]
        self.assertEqual(south["stages"]["pool"]["games"], 3)
        self.assertEqual(len(south["meetings"]), 1)
        result = self.rows(FIRST.replace("Contender", "Elite"),
                           FIRST.replace("2024-06-15", "2026-12-19"))
        self.assertEqual(result["diagnostics"]["counts"], dict(other_division=1, late_game=1))

    def test_conflict_across_division_tags(self):
        # Regression: the other-division copy used to be dropped before
        # deduplication, leaving the reversed result uncontested.
        retagged = SECOND.replace("Contender", "Elite").replace("21,15", "15,21")
        result = self.rows(SECOND, retagged)
        self.assertEqual(result["diagnostics"]["counts"], dict(conflict=2))
        self.assertEqual(result["diagnostics"]["eligible_games"], 0)

    def test_split_and_same_side(self):
        split = FIRST.replace("c,d,a,x", "a,c,b,d")
        same = FIRST.replace("c,d,a,x", "a,c,y,x").replace("g1", "g2")
        south = self.rows(split, same)["opponents"][1]
        meeting, = south["meetings"]
        self.assertEqual(meeting["kind"], "teammates_opposed")
        self.assertEqual(south["exact_record"]["games"], 0)
        self.assertIsNone(south["stages"]["pool"]["win_rate"])

    def test_zero_and_unknown_seed(self):
        roster = ROSTER.replace("8,1265", ",0")
        south, west = self.report(roster=roster)["opponents"]
        self.assertEqual(west["rating"], 0)
        self.assertIsNone(west["flag"])

    def test_fatal_input(self):
        for old, new in [("t2", "t1"), ("c,Casey", "a,Casey"), ("projected", "maybe"),
                         ("12-17", "12-19"), ("12-17", "12-20"), ("12-17", "13-01"),
                         ("seed", "unknown"), ("17,t2", "16,t2"), ("1265", "nan")]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                self.report(roster=ROSTER.replace(old, new))
        with self.assertRaises(ValueError):
            self.report(team="missing")

    def test_cli(self):
        def run(team):
            return subprocess.run([sys.executable, "-m", "scout", "report", "--roster",
                                   "examples/roster.csv", "--games", "examples/games.csv",
                                   "--before", "2026-12-19", "--team", team],
                                  capture_output=True, text=True)
        ok = run("t1")
        self.assertEqual(ok.returncode, 0)
        self.assertEqual(json.loads(ok.stdout), self.report())
        self.assertEqual(ok.stdout, run("t1").stdout)
        bad = run("missing")
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse(bad.stdout)
        self.assertIn("missing", bad.stderr)

    def test_disputed_status_and_target_priority(self):
        disputed = FIRST.replace("played", "forfeit")
        target = disputed.replace("spring24", "winter26")
        result = self.rows(FIRST, disputed, target)
        self.assertEqual(result["diagnostics"]["counts"], dict(conflict=2, target_event=1))
        self.assertEqual(result["diagnostics"]["eligible_games"], 0)
