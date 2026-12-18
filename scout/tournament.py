"""Review supplied roster pairs against registrations without altering either source."""
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import date

from .identity import name_key


def review_roster(event, roster, before: date):
    entries, names = roster
    if not entries:
        raise ValueError("Empty roster")
    first = next(iter(entries.values()))
    if first.event_id != event.event_id:
        raise ValueError("Roster event does not match Fwango URL")
    if first.snapshot_date >= before or date.fromisoformat(event.observed_on) >= before:
        raise ValueError("Both snapshots must precede cutoff")
    divisions = [d for d in event.divisions if name_key(d.name) == name_key(first.division)]
    if len(divisions) != 1:
        raise ValueError("Expected one matching roster division")
    division, = divisions
    by_pair = defaultdict(list)
    frequencies = Counter()
    for row in division.entries:
        if row.pair_candidate:
            key = tuple(sorted(map(name_key, row.pair_candidate)))
            by_pair[key].append(row)
            frequencies.update(key)
    roster_names = Counter(map(name_key, names.values()))
    results = []
    for team in entries.values():
        key = tuple(sorted(name_key(names[p]) for p in team.players))
        matches = by_pair[key]
        if any(roster_names[n] > 1 or frequencies[n] > 1 for n in key):
            status = "ambiguous"
        elif matches:
            status = "candidate"
        else:
            status = "unresolved"
        results.append(dict(team_id=team.team_id, pool=team.pool, pool_status=team.pool_status,
                            status=status, source_lines=[r.source_line for r in matches]))
    return dict(division=division.name, roster_date=first.snapshot_date.isoformat(),
                counts=dict(Counter(r['status'] for r in results)), teams=results)


def tournament_report(event, before: date, roster=None):
    if date.fromisoformat(event.observed_on) >= before:
        raise ValueError("Observation must precede cutoff")
    result = dict(schema_version=1, source="fwango_teams", before=before.isoformat(),
                  division_count=len(event.divisions),
                  listing_count=sum(d.listed_count for d in event.divisions),
                  **asdict(event))
    if roster is not None:
        result["roster_review"] = review_roster(event, roster, before)
    return result
