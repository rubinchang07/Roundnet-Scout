import copy
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from scout.imports import read_games, read_roster
from scout.render import render_html
from scout.report import build_report

ARGS = ["--roster", "examples/roster.csv", "--games", "examples/games.csv",
        "--team", "t1", "--before", "2026-12-19"]


def sample():
    return build_report(read_roster("examples/roster.csv"), read_games("examples/games.csv"),
                        "t1", date(2026, 12, 19))


class RenderTests(unittest.TestCase):
    def test_summary_first(self):
        page = render_html(sample())
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("Projected pool from the Dec 17, 2026 snapshot", page)
        self.assertIn("before Dec 19, 2026", page)
        self.assertIn("You are <b>2–0 (+8)</b> against this exact pair over 2 games", page)
        self.assertIn("Last met Aug 16, 2025", page)
        self.assertIn("but Alex faced them in 1 game. Latest Jun 15, 2024", page)
        self.assertIn("Unrated with history", page)
        self.assertIn("Pool 2–1 (+5), 3 games", page)
        # Opponents stay in seed order and details stay collapsed.
        self.assertLess(page.index("West"), page.index("South"))
        self.assertNotIn("<details open", page)
        self.assertLess(page.index("Opponents by seed"), page.index("Data checks"))
        self.assertIn("Result published on or after the cutoff", page)
        # A teammate with no roster name falls back to the stable ID.
        self.assertIn(">Alex &amp; x</td>", page)

    def test_escapes_imported_text(self):
        report = sample()
        hostile = '<script>alert("x")</script>'
        report["team_name"] = hostile
        report["opponents"][0]["team_name"] = hostile
        report["player_names"]["e"] = "<img src=x onerror=1>"
        page = render_html(report)
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img", page)
        self.assertIn("&lt;script&gt;", page)

    def test_empty_pool_and_no_history(self):
        report = sample()
        empty = copy.deepcopy(report)
        empty["opponents"] = []
        self.assertIn("No other teams are listed in this pool yet.", render_html(empty))
        quiet = copy.deepcopy(report)
        for opp in quiet["opponents"]:
            opp.update(meetings=[], pair_games=[], last_played=None, event_count=0,
                       exact_record=dict(games=0, wins=0, losses=0, differential=0,
                                         win_rate=None, average_margin=None))
            for stage in opp["stages"].values():
                stage.update(games=0, wins=0, losses=0, differential=0)
        page = render_html(quiet)
        self.assertEqual(page.count("No prior meetings with your players"), 2)
        self.assertIn("None before the cutoff.", page)

    def test_does_not_change_report(self):
        report = sample()
        before = json.dumps(report, sort_keys=True)
        render_html(report)
        self.assertEqual(json.dumps(report, sort_keys=True), before)

    def test_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, "-m", "scout", *args],
                                  capture_output=True, text=True)
        html = run("report", *ARGS, "--format", "html")
        self.assertEqual(html.returncode, 0)
        self.assertEqual(html.stdout, render_html(sample()))
        with tempfile.TemporaryDirectory() as folder:
            saved = Path(folder) / "report.json"
            saved.write_text(run("report", *ARGS).stdout)
            self.assertEqual(run("render", str(saved)).stdout, html.stdout)
            saved.write_text("[]")
            bad = run("render", str(saved))
            self.assertNotEqual(bad.returncode, 0)
            self.assertFalse(bad.stdout)


if __name__ == "__main__":
    unittest.main()
