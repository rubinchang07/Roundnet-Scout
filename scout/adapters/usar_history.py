"""Read permitted copies of USAR Player Pages, one observation per table row."""

import csv
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import re

from ..identity import name_key
from ..imports import valid_score

FIELDS = "Date Tournament Division Round Player Partner Opponent1 Opponent2 Result PF PA".split()


@dataclass(frozen=True)
class HistoryRow:
    line: int
    key: str
    fields: dict[str, str]
    stage: str | None
    problem: str | None


def _stage(label):
    label = label.upper()
    if label in ("POOL", "POOL PLAY"):
        return "pool"
    if label == "3RD PLACE" or re.fullmatch(r"(?:P\d+: .+|CONS_\d+_\d+ MATCH \d+)", label):
        return "placement"
    if re.fullmatch(r"(?:ROUND OF \d+|QUARTER-FINAL|SEMI-FINAL|FINAL)", label):
        return "bracket"
    return None


def _problem(row, observed_on):
    if any(not row[k] for k in FIELDS if k != "Round"):
        return "missing_field"
    try:
        played = date.fromisoformat(row["Date"])
    except ValueError:
        return "invalid_date"
    if played > observed_on:
        return "future_game"
    try:
        pf, pa = int(row["PF"]), int(row["PA"])
    except ValueError:
        return "invalid_score"
    if sorted((pf, pa)) in ([-1, 0], [-2, 0]):
        return "forfeit"
    if not valid_score(pf, pa):
        return "invalid_score"
    if row["Result"].casefold() != ("win" if pf > pa else "loss"):
        return "result_mismatch"
    return None


def read_history(path, observed_on: date, expected_player=None):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as stream:
        delimiter = "\t" if "\t" in stream.readline() else ","
        stream.seek(0)
        reader = csv.DictReader(stream, delimiter=delimiter, strict=True)
        header = reader.fieldnames or []
        missing = set(FIELDS) - set(header)
        if missing or len(set(header)) != len(header):
            raise ValueError(f"Duplicate columns or missing history fields {sorted(missing)}")
        for raw in reader:
            line = reader.line_num
            if None in raw or None in raw.values():
                raise ValueError(f"{path}:{line}: wrong column count")
            fields = {k: v.strip() for k, v in raw.items()}
            if not any(fields.values()):  # DataTables can copy a blank spacer row.
                continue
            if expected_player and name_key(fields["Player"]) != name_key(expected_player):
                raise ValueError(f"{path}:{line}: unexpected player, check table refresh")
            # Bind a review to this observation, never use this as a game ID.
            payload = json.dumps([observed_on.isoformat(), line, fields], sort_keys=True)
            key = sha256(payload.encode()).hexdigest()
            rows.append(HistoryRow(line, key, fields, _stage(fields["Round"]),
                                   _problem(fields, observed_on)))
    if not rows:
        raise ValueError("Empty Player Pages table")
    return rows
