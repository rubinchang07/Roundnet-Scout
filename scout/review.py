"""Assemble an identity review for one roster and one exact USAR download."""

from collections import Counter
from datetime import date
from hashlib import sha256
from pathlib import Path

from .adapters.usar import read_open_rankings
from .identity import Confirmation, resolve
from .imports import _rows, read_roster


def _confirmations(path, snapshot_id, before):
    fields = "snapshot_id player_id source_row verified_on evidence"
    for line, row in _rows(path, fields):
        if row["snapshot_id"] != snapshot_id:
            raise ValueError(f"{path}:{line}: confirmation belongs to another snapshot")
        day = date.fromisoformat(row["verified_on"])
        if day >= before:
            raise ValueError(f"{path}:{line}: confirmation must precede cutoff")
        yield Confirmation(row["player_id"], int(row["source_row"]), day, row["evidence"])


def review(roster, rankings, observed_on, before, confirmations=None):
    entries, names = read_roster(roster)
    if not entries:
        raise ValueError("Empty roster")
    first = next(iter(entries.values()))
    if max(first.snapshot_date, observed_on) >= before:
        raise ValueError("Both snapshots must precede cutoff")
    snapshot = read_open_rankings(rankings, observed_on=observed_on)
    # Row numbers identify observations only within these exact inputs.
    digest = sha256(observed_on.isoformat().encode())
    for path in (roster, rankings):
        digest.update(sha256(Path(path).read_bytes()).digest())
    snapshot_id = digest.hexdigest()
    links = _confirmations(confirmations, snapshot_id, before) if confirmations else ()
    results = resolve(names, snapshot.rows, links)
    teams = [
        dict(team_id=e.team_id, team_name=e.team_name, pool=e.pool, seed=e.seed,
             roster_rating=e.rating, players=[
                 dict(player_id=p, name=names[p], **results[p]) for p in e.players])
        for e in sorted(entries.values(), key=lambda e: (e.pool, e.seed is None, e.seed, e.team_id))
    ]
    counts = Counter(r["status"] for r in results.values())
    return dict(schema_version=1, event_id=first.event_id, division=first.division,
                pool_status=first.pool_status, snapshot_date=first.snapshot_date.isoformat(),
                source="usar_open", observed_on=observed_on.isoformat(), snapshot_id=snapshot_id,
                before=before.isoformat(), counts={k: counts[k] for k in
                ("confirmed", "candidate", "ambiguous", "unresolved")}, teams=teams)
