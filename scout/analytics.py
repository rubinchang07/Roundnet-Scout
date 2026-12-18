from datetime import date

from .models import Entry, Issue, Observation, Pair


def eligible(entries, team_id: str, candidates, before: date):
    if team_id not in entries:
        raise ValueError("selected team missing from roster")
    team = entries[team_id]
    if team.snapshot_date >= before:
        raise ValueError("snapshot must precede cutoff")
    kept, issues = [], []
    for g in candidates:
        if g.event_id == team.event_id:
            reason = "target_event"
        elif g.division and g.division != team.division:
            reason = "other_division"
        elif g.played_on is None or g.available_on is None:
            reason = "invalid_date"
        elif g.played_on >= before:
            reason = "late_game"
        elif g.available_on >= before:
            reason = "late_result"
        else:
            kept.append(g)
            continue
        issues.append(Issue(g.row, g.event_id, g.game_id, reason))
    return team, kept, issues


def opponents(team: Entry, entries):
    pool = (e for e in entries.values() if e.pool == team.pool and e != team)
    return sorted(pool, key=lambda e: (e.seed is None, e.seed, e.team_id))


def record(margins: list[int]):
    n = len(margins)
    wins = sum(m > 0 for m in margins)
    return dict(games=n, wins=wins, losses=n - wins, differential=sum(margins),
                win_rate=wins / n if n else None, average_margin=sum(margins) / n if n else None)


def meetings(ours: Pair, theirs: Pair, obs: Observation):
    # Both orientations matter when today's teammates were on opposite sides.
    a, b = obs.game.sides
    split = all(set(ours).intersection(s.players) for s in (a, b))
    for left, right in ((a, b), (b, a)):
        if set(ours).intersection(left.players) and set(theirs).intersection(right.players):
            if split:
                kind = "teammates_opposed"
            elif left.players == ours and right.players == theirs:
                kind = "exact"
            else:
                kind = "partial"
            yield kind, left, right
            return


def pair_history(entry: Entry, games):
    history = []
    for obs in games:
        a, b = obs.game.sides
        if b.players == entry.players:
            a, b = b, a
        if a.players == entry.players:
            history.append((obs, a, b))
    flag = None
    if entry.rating is None:
        flag = "Unrated with history" if history else "No verified pair history"
    return history, flag
