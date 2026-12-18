"""Pool view of provisional history. Keep every event's original division."""
from collections import Counter, defaultdict
from dataclasses import asdict

from . import analytics
from .models import STAGES
from .reconcile import reconcile


def _result(ledger, obs, left, right):
    game = obs.game
    return dict(id=game.game_id, event=game.event_id, date=game.played_on.isoformat(),
                division=game.division, stage=game.stage, round=game.round,
                left=[ledger.names[p] for p in left.players],
                right=[ledger.names[p] for p in right.players],
                pf=left.score, pa=right.score, rows=list(obs.rows))


def _summary(results):
    return {stage: analytics.record([r['pf'] - r['pa'] for r in results if r['stage'] == stage])
            for stage in STAGES}


def _history(results):
    events = defaultdict(list)
    for r in results:
        events[r['date'], r['event'], r['division'], tuple(r['left'])].append(r)
    return dict(total=len(results), last_played=results[0]['date'] if results else None,
                event_count=len({r['event'] for r in results}), stages=_summary(results),
                events=[dict(date=d, event=e, division=div, players=list(players),
                             stages=_summary(group), games=group)
                        for (d, e, div, players), group in events.items()])


def _card(team, opponent, ledger):
    history, _ = analytics.pair_history(opponent, ledger.games)
    pair = [_result(ledger, *item) for item in history]
    meetings, common = [], []
    individual = {p: [] for p in opponent.players}
    # Compare only the same opposing pair at the same event and division.
    ours = defaultdict(list)
    for obs in ledger.games:
        g = obs.game
        for kind, a, b in analytics.meetings(team.players, opponent.players, obs):
            meetings.append(dict(kind=kind, **_result(ledger, obs, a, b)))
        x, y = g.sides
        for a, b in ((x, y), (y, x)):
            if set(a.players) & set(team.players) and not set(opponent.players) & set(a.players + b.players):
                ours[g.event_id, g.played_on, g.division, b.players].append(_result(ledger, obs, a, b))
            if a.players != opponent.players:
                for pid in set(a.players) & set(opponent.players):
                    individual[pid].append(_result(ledger, obs, a, b))
    for obs, a, b in history:
        g = obs.game
        matches = ours.get((g.event_id, g.played_on, g.division, b.players))
        if matches:
            common.append(dict(ours=matches, theirs=_result(ledger, obs, a, b)))
    return dict(team_id=opponent.team_id, name=opponent.team_name, seed=opponent.seed,
                rating=opponent.rating, meetings=meetings, common=common, pair=_history(pair),
                players=[dict(id=p, name=ledger.names[p], covered=p in ledger.profiles,
                              other=_history(results)) for p, results in individual.items()])


def build_dashboard(roster, tables, team_id, observed_on, before):
    entries, names = roster
    team, _, _ = analytics.eligible(entries, team_id, [], before)
    ledger = reconcile(tables, names, observed_on, before, team.event_id)
    cards = [_card(team, e, ledger) for e in analytics.opponents(team, entries)]
    return dict(schema_version=1, team=asdict(team) | {'snapshot_date': team.snapshot_date.isoformat()},
                players=[names[p] for p in team.players], observed_on=observed_on.isoformat(),
                before=before.isoformat(), opponents=cards,
                meeting_counts=dict(Counter(m['kind'] for c in cards for m in c['meetings'])),
                diagnostics=dict(rows=len(ledger.sources), games=len(ledger.games),
                                 sources={str(i): ref for i, ref in ledger.sources.items()},
                                 issues=ledger.issues,
                                 counts=dict(Counter(ledger.issues.values())),
                                 missing=[n for p,n in names.items() if p not in ledger.profiles],
                                 unknown_rounds=sum(o.game.stage=='unknown' for o in ledger.games)))
