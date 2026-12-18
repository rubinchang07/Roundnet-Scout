"""Review roster-to-ranking links without treating names as identifiers."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import date
from unicodedata import normalize

from .adapters.usar import Ranking


def name_key(name: str) -> str:
    return " ".join(normalize("NFC", name).casefold().split())


@dataclass(frozen=True)
class Confirmation:
    player_id: str
    source_row: int
    verified_on: date
    evidence: str


def resolve(names: dict[str, str], rows: tuple[Ranking, ...], confirmations=()):
    by_name = defaultdict(list)
    by_row = {}
    for row in rows:
        by_name[name_key(row.name)].append(row)
        by_row[row.source_row] = row
    frequency = Counter(name_key(name) for name in names.values())
    verified = {}
    claimed = set()
    for link in confirmations:
        if link.player_id not in names or link.source_row not in by_row or not link.evidence.strip():
            raise ValueError("Unknown player, missing USAR row or missing evidence")
        if link.player_id in verified or link.source_row in claimed:
            raise ValueError("Conflicting identity confirmations")
        verified[link.player_id] = link
        claimed.add(link.source_row)

    results = {}
    for player, name in names.items():
        key = name_key(name)
        matches = by_name[key]
        if player in verified:
            link = verified[player]
            results[player] = dict(status="confirmed", ranking=asdict(by_row[link.source_row]),
                                   verified_on=link.verified_on.isoformat(), evidence=link.evidence)
            continue
        if not matches:
            status = "unresolved"
        elif len(matches) > 1 or frequency[key] > 1 or matches[0].source_row in claimed:
            status = "ambiguous"
        else:
            status = "candidate"
        results[player] = dict(status=status, candidates=[asdict(row) for row in matches])
    return results
