from datetime import date

from .models import Entry, Issue, Observation, Pair


def eligible(entries, team_id: str, candidates, before: date):
    if team_id not in entries:
        raise ValueError("selected team missing from roster")
    team = entries[team_id]
    if team.snapshot_date >= before:
        raise ValueError("snapshot must precede cutoff")

    def reason(g, check_division=True):
        if g.event_id == team.event_id:
            return "target_event"
        if check_division and g.division and g.division != team.division:
            return "other_division"
        if g.played_on is None or g.available_on is None:
            return "invalid_date"
        if g.played_on >= before:
            return "late_game"
        if g.available_on >= before:
            return "late_result"
        return None

    reasons = [reason(g) for g in candidates]
    eligible_keys = {(g.event_id, g.game_id) for g, r in zip(candidates, reasons) if r is None}
    kept, issues = [], []
    for g, r in zip(candidates, reasons):
        # A copy tagged with another division still disputes an eligible copy of
        # the same game, so pass it on for deduplicate() to flag as a conflict.
        if r == "other_division" and (g.event_id, g.game_id) in eligible_keys:
            r = reason(g, check_division=False)
        if r is None:
            kept.append(g)
        else:
            issues.append(Issue(g.row, g.event_id, g.game_id, r))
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
