from collections import Counter
from dataclasses import asdict

from . import analytics
from .imports import deduplicate
from .models import STAGES


def _record(margins):
    result = analytics.record(margins)
    for key, digits in (("average_margin", 2), ("win_rate", 4)):
        if result[key] is not None:
            result[key] = round(result[key], digits)
    return result


def _evidence(obs, left, right, names):
    def side(s):
        return dict(players=[dict(id=p, name=names.get(p)) for p in s.players], score=s.score)

    g = obs.game
    return dict(event_id=g.event_id, game_id=g.game_id, played_on=g.played_on.isoformat(),
                available_on=obs.available_on.isoformat(), rows=list(obs.rows),
                stage=g.stage, round=g.round, **{"for": side(left), "against": side(right)})


def _opponent(team, entry, games, names):
    history, flag = analytics.pair_history(entry, games)
    stages = {
        stage: _record([a.score - b.score for obs, a, b in history if obs.game.stage == stage])
        for stage in STAGES
    }
    meetings, exact = [], []
    for obs in games:
        for kind, a, b in analytics.meetings(team.players, entry.players, obs):
            if kind == "exact":
                exact.append(a.score - b.score)
            meetings.append(dict(kind=kind,
                                 returning_team_players=sorted(set(team.players) & set(a.players)),
                                 returning_opponents=sorted(set(entry.players) & set(b.players)),
                                 **_evidence(obs, a, b, names)))
    return dict(team_id=entry.team_id, team_name=entry.team_name, seed=entry.seed,
                players=list(entry.players), rating=entry.rating, flag=flag,
                last_played=history[-1][0].game.played_on.isoformat() if history else None,
                event_count=len({obs.game.event_id for obs, _, _ in history}),
                stages=stages, pair_games=[_evidence(*game, names) for game in history],
                exact_record=_record(exact), meetings=meetings)


def build_report(roster, imported, team_id, before):
    entries, names = roster
    team, scoped, excluded = analytics.eligible(entries, team_id, imported, before)
    games, merged = deduplicate(scoped)
    games.sort(key=lambda o: (o.game.played_on, o.game.event_id, o.game.game_id))
    issues = sorted(excluded + merged, key=lambda i: i.row)
    diagnostics = dict(input_rows=len(imported), eligible_games=len(games),
                       counts=dict(Counter(i.reason for i in issues)),
                       issues=[asdict(i) for i in issues])
    return dict(schema_version=1, **asdict(team), before=before.isoformat(),
                player_names={p: names[p] for e in entries.values() if e.pool == team.pool
                              for p in e.players},
                opponents=[_opponent(team, e, games, names)
                           for e in analytics.opponents(team, entries)],
                diagnostics=diagnostics) | {"snapshot_date": team.snapshot_date.isoformat(),
                                            "players": list(team.players)}
