from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scout.adapters.usar import Ranking
from scout.identity import Confirmation, resolve
from scout.review import review

DAY = date(2026, 12, 18)
BEFORE = date(2026, 12, 19)
ROW = Ranking(2, "ÉCHO   TEST", None, 1200)


class IdentityTests(unittest.TestCase):
    def test_candidates_are_not_links(self):
        results = resolve({"1": " E\u0301cho Test ", "2": "Echo Test"}, (ROW,))
        self.assertEqual(results["1"]["status"], "candidate")
        self.assertNotIn("ranking", results["1"])
        self.assertIsNone(results["1"]["candidates"][0]["rank"])
        self.assertEqual(results["2"]["status"], "unresolved")

    def test_duplicate_names_on_either_side(self):
        result = resolve({"a": ROW.name, "b": ROW.name}, (ROW,))
        self.assertTrue(all(r["status"] == "ambiguous" for r in result.values()))
        duplicate = Ranking(3, ROW.name, 1, 2000)
        match = resolve({"a": ROW.name}, (ROW, duplicate))["a"]
        self.assertEqual(match["status"], "ambiguous")
        self.assertEqual(len(match["candidates"]), 2)

    def test_explicit_alias_and_conflicts(self):
        names = {"a": "Alias", "b": ROW.name}
        link = Confirmation("a", 2, DAY, "Verified by organizer")
        result = resolve(names, (ROW,), [link])
        self.assertEqual(result["a"]["ranking"]["rating"], 1200)
        self.assertEqual(result["b"]["status"], "ambiguous")
        for pid, row, note in [("b", 2, "duplicate"), ("x", 2, "unknown"),
                               ("a", 9, "missing"), ("a", 2, "")]:
            with self.assertRaises(ValueError):
                resolve(names, (ROW,), [link, Confirmation(pid, row, DAY, note)])

    def test_review_cli_and_snapshot_binding(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "open.csv"
            links = Path(folder) / "links.csv"
            roster = "examples/roster.csv"
            path.write_text("Name,Rank,Rating\nAlex,NA,1200\n")
            result = subprocess.run([sys.executable, "-m", "scout", "resolve",
                                     "--roster", roster, "--rankings", path,
                                     "--observed-on", str(DAY), "--before", str(BEFORE)],
                                    capture_output=True, check=True, text=True)
            data = json.loads(result.stdout)
            self.assertEqual(data["counts"]["candidate"], 1)
            self.assertEqual(data["counts"]["unresolved"], 5)
            for observed, cutoff in [(BEFORE, BEFORE), (DAY, date(2026, 12, 17))]:
                with self.assertRaises(ValueError):
                    review(roster, path, observed, cutoff)
            header = "snapshot_id,player_id,source_row,verified_on,evidence\n"
            for when in (BEFORE, DAY):
                links.write_text(header + f"{data['snapshot_id']},a,2,{when},Organizer check\n")
                if when == BEFORE:
                    with self.assertRaises(ValueError):
                        review(roster, path, DAY, BEFORE, links)
            checked = review(roster, path, DAY, BEFORE, links)
            self.assertEqual(checked["counts"]["confirmed"], 1)
            path.write_text("Name,Rank,Rating\nOther,NA,1200\n")
            with self.assertRaisesRegex(ValueError, "another snapshot"):
                review(roster, path, DAY, BEFORE, links)
