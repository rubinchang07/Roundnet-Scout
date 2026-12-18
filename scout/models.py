from dataclasses import dataclass
from datetime import date

STAGES = ("pool", "bracket", "placement")
Pair = tuple[str, str]


def pair(a: str, b: str) -> Pair:
    if not a or not b or a == b:
        raise ValueError("Expected two distinct player IDs")
    return min(a, b), max(a, b)


@dataclass(frozen=True)
class Entry:
    event_id: str
    division: str
    pool: str
    pool_status: str
    snapshot_date: date
    team_id: str
    team_name: str
    seed: int | None
    rating: float | None
    players: Pair


@dataclass(frozen=True)
class Side:
    players: Pair
    score: int


@dataclass(frozen=True)
class Game:
    event_id: str
    game_id: str
    played_on: date
    division: str
    stage: str
    round: str
    sides: tuple[Side, Side]


@dataclass(frozen=True)
class Observation:
    game: Game
    available_on: date
    rows: tuple[int, ...]


@dataclass(frozen=True)
class Issue:
    row: int
    event_id: str
    game_id: str
    reason: str


@dataclass(frozen=True)
class Candidate:
    row: int
    event_id: str
    game_id: str
    division: str
    played_on: date | None
    available_on: date | None
    game: Game | None
    problem: str | None
