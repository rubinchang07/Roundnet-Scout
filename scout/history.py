"""Bridge reviewed Player Pages observations to the existing games CSV."""

import csv
from collections import Counter
from datetime import date

from .adapters.usar_history import read_history
from .imports import GAMES, _rows
from .models import STAGES

REVIEW = "key event_id game_id division stage round a1 a2 b1 b2 status verified_on evidence"


def _reviews(path, before):
    links = {}
    for line, row in _rows(path, REVIEW):
        if any(not row[k] for k in REVIEW.split()) or row["key"] in links:
            raise ValueError(f"{path}:{line}: incomplete or repeated review")
        if len({row[k] for k in ("a1", "a2", "b1", "b2")}) != 4 or row["stage"] not in STAGES:
            raise ValueError(f"{path}:{line}: invalid players or stage")
        if date.fromisoformat(row["verified_on"]) >= before:
            raise ValueError(f"{path}:{line}: review must precede cutoff")
        links[row["key"]] = row
    return links


def ingest(path, observed_on, before, player=None, reviews=None, games_out=None):
    if observed_on >= before:
        raise ValueError("History observation must precede cutoff")
    if games_out and not reviews:
        raise ValueError("--games-out requires --reviews")
    rows = read_history(path, observed_on, player)
    links = _reviews(reviews, before) if reviews else {}
    audit, games = [], []
    for source in rows:
        raw = source.fields
        link = links.pop(source.key, None)
        reason = source.problem or "needs_review"
        item = dict(source_row=source.line, key=source.key, fields=raw,
                    suggested_stage=source.stage)
        if link:
            # Keep suspect copies in the validation pipeline so a disputed
            # observation cannot leave an apparently uncontested win behind.
            status = source.problem or link["status"]
            reason = "reviewed" if status == "played" else status
            available = max(observed_on, date.fromisoformat(link["verified_on"]))
            games.append(dict(link, played_on=raw["Date"], available_on=available.isoformat(),
                              score_a=raw["PF"], score_b=raw["PA"], status=status))
            item.update(review=link, games_line=len(games) + 1)
        item["disposition"] = reason
        audit.append(item)
    if links:
        raise ValueError("Review does not match this history snapshot")
    if games_out:
        if not games:
            raise ValueError("No reviewed rows to export")
        with open(games_out, "x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=GAMES.split(), extrasaction="ignore")
            writer.writeheader()
            writer.writerows(games)
    return dict(schema_version=1, source="usar_player_pages", observed_on=observed_on.isoformat(),
                before=before.isoformat(), input_rows=len(rows), reviewed_rows=len(games),
                counts=dict(Counter(r["disposition"] for r in audit)), rows=audit)
