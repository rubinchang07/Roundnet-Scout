"""Read USAR's Open Rankings download before any player identity matching."""

import csv
from dataclasses import dataclass
from datetime import date
import math


@dataclass(frozen=True)
class Ranking:
    source_row: int
    name: str
    rank: int | None
    rating: float | None


@dataclass(frozen=True)
class OpenRankings:
    observed_on: date
    rows: tuple[Ranking, ...]


def _parse(row: dict, line: int) -> Ranking:
    if None in row or None in row.values():
        raise ValueError("wrong number of columns")
    name = row["Name"].strip()
    if not name or name == "NA":
        raise ValueError("missing player name")

    rank_text = row["Rank"].strip()
    rating_text = row["Rating"].strip()
    rank = None if rank_text in ("", "NA") else int(rank_text)
    rating = None if rating_text in ("", "NA") else float(rating_text)
    if rank is not None and rank < 1:
        raise ValueError("rank must be positive")
    if rating is not None and not math.isfinite(rating):
        raise ValueError("rating must be finite")
    return Ranking(line, name, rank, rating)


def read_open_rankings(path, *, observed_on: date) -> OpenRankings:
    """Keep each row independent, even when two display names coincide."""
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not {"Name", "Rank", "Rating"} <= set(fields):
            raise ValueError(f"{path}: expected unique columns including Name, Rank, Rating")
        try:
            for row in reader:
                rows.append(_parse(row, reader.line_num))
        except (ValueError, csv.Error) as exc:
            raise ValueError(f"{path}:{reader.line_num}: {exc}") from exc
    if not rows:
        raise ValueError(f"{path}: empty rankings snapshot")
    return OpenRankings(observed_on, tuple(rows))
