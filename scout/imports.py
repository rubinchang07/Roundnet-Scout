import csv
import math
from collections import defaultdict
from datetime import date

from .models import STAGES, Candidate, Entry, Game, Issue, Observation, Side, pair

ROSTER = "event_id division pool pool_status snapshot_date team_id team_name seed rating p1_id p1_name p2_id p2_name"
# Non-played statuses that name a known problem keep that name in diagnostics.
# Reviewed Player Pages rows carry their source problem here (see history.py).
PROBLEM_STATUSES = ("forfeit", "invalid_score", "invalid_date", "missing_field",
                    "future_game", "result_mismatch")
GAMES = "event_id game_id played_on available_on division stage round a1 a2 b1 b2 score_a score_b status"


def _rows(path, columns):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        missing = set(columns.split()) - set(fields)
        if missing or len(fields) != len(set(fields)):
            raise ValueError(f"{path}: duplicate columns or missing {sorted(missing)}")
        for row in reader:
            if None in row:
                raise ValueError(f"{path}:{reader.line_num}: extra values")
            yield reader.line_num, {k: (v or "").strip() for k, v in row.items()}


def read_roster(path):
    entries, names = {}, {}
    snapshot = None
    for line, r in _rows(path, ROSTER):
        try:
            if any(not r[k] for k in ROSTER.split() if k not in ("seed", "rating")):
                raise ValueError("missing roster field")
            status = r["pool_status"]
            if status not in ("projected", "confirmed"):
                raise ValueError("invalid pool status")
            day = date.fromisoformat(r["snapshot_date"])
            current = (r["event_id"], r["division"], day, status)
            if snapshot and current != snapshot:
                raise ValueError("mixed snapshots")
            snapshot = current
            team = r["team_id"]
            if team in entries:
                raise ValueError("duplicate team ID")
            players = pair(r["p1_id"], r["p2_id"])
            if names.keys() & set(players):
                raise ValueError("player entered twice")
            seed = int(r["seed"]) if r["seed"] else None
            rating = float(r["rating"]) if r["rating"] else None
            if seed is not None and seed < 1:
                raise ValueError("invalid seed")
            if rating is not None and not math.isfinite(rating):
                raise ValueError("invalid rating")
            entries[team] = Entry(r["event_id"], r["division"], r["pool"], status,
                                  day, team, r["team_name"], seed, rating, players)
            for p in ("p1", "p2"):
                names[r[p + "_id"]] = r[p + "_name"]
        except ValueError as exc:
            raise ValueError(f"{path}:{line}: {exc}") from exc
    return entries, names


def valid_score(a: int, b: int) -> bool:
    return 0 <= a <= 50 and 0 <= b <= 50 and a != b and max(a, b) > 1


def _parse_game(r, played):
    if r["status"] != "played":
        raise ValueError(r["status"] if r["status"] in PROBLEM_STATUSES else "not_played")
    if any(not r[k] for k in GAMES.split()):
        raise ValueError("missing_field")
    if r["stage"] not in STAGES:
        raise ValueError("unknown_stage")
    if len({r[k] for k in ("a1", "a2", "b1", "b2")}) != 4:
        raise ValueError("invalid_players")
    try:
        a, b = int(r["score_a"]), int(r["score_b"])
    except ValueError:
        raise ValueError("invalid_score") from None
    if not valid_score(a, b):
        raise ValueError("invalid_score")
    left = Side(pair(r["a1"], r["a2"]), a)
    right = Side(pair(r["b1"], r["b2"]), b)
    sides = (left, right) if left.players < right.players else (right, left)
    return Game(r["event_id"], r["game_id"], played, r["division"],
                r["stage"], r["round"], sides)


def read_games(path):
    candidates = []
    for line, r in _rows(path, GAMES):
        played = available = game = problem = None
        try:
            played = date.fromisoformat(r["played_on"])
            available = date.fromisoformat(r["available_on"])
        except ValueError:
            problem = "invalid_date"
        else:
            try:
                game = _parse_game(r, played)
            except ValueError as exc:
                problem = str(exc)
        candidates.append(Candidate(line, r["event_id"], r["game_id"], r["division"],
                                    played, available, game, problem))
    return candidates


def deduplicate(candidates):
    groups = defaultdict(list)
    for row in candidates:
        groups[row.event_id, row.game_id].append(row)
    games, issues = [], []
    for (event, key), copies in groups.items():
        # A disputed result must not survive by discarding only the suspect copy.
        variants = {row.game for row in copies}
        if len(variants) > 1 or None in variants:
            for row in copies:
                reason = "conflict" if len(variants) > 1 else row.problem
                issues.append(Issue(row.row, event, key, reason))
            continue
        first = min(copies, key=lambda row: row.available_on)
        for row in copies:
            if row is not first:
                issues.append(Issue(row.row, event, key, "duplicate"))
        games.append(Observation(first.game, first.available_on, tuple(r.row for r in copies)))
    return games, issues
