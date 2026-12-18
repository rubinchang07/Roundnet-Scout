"""Provisional two-player Elo seeding. Inputs are dated, already parsed snapshots."""
from collections import Counter
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import re
from unicodedata import normalize

from .identity import name_key, resolve


def _round(value):
    return int(value.to_integral_value(rounding=ROUND_HALF_UP))


def _tie_key(players):
    # Pool Maker hashes matched names, using MANUAL for suggested values.
    # If the hash also ties, Python's stable sort preserves the supplied order.
    labels = []
    for player in players:
        label = player['matched_name'] or 'MANUAL'
        plain = re.sub(r'[\u0300-\u036f]', '', normalize('NFD', label)).upper()
        labels.append(re.sub('[^A-Z0-9]+', ' ', plain).strip())
    value = 2166136261
    for char in '|'.join(sorted(labels)):
        value = ((value ^ ord(char)) * 16777619) & 0xffffffff
    return value


def _score(players):
    values = [Decimal(str(p['rating'])) if p['rating'] is not None else None for p in players]
    known = [v for v in values if v is not None]
    suggestion = min(3000, max(0, _round(known[0] / 2))) if known else 0
    used = []
    for player, value in zip(players, values):
        player['suggestion'] = suggestion if value is None else None
        used.append(value if value is not None else Decimal(suggestion))
    return sum(used) / 2, max(used), ('none', 'one', 'both')[len(known)]


def snake_pool(seed, pool_count):
    row, offset = divmod(seed - 1, pool_count)
    column = pool_count - 1 - offset if row % 2 else offset
    return chr(ord('A') + column)


def project(event, rankings, division, pool_count, before):
    if max(date.fromisoformat(event.observed_on), rankings.observed_on) >= before:
        raise ValueError('Both snapshots must precede cutoff')
    selected = [d for d in event.divisions if name_key(d.name) == name_key(division)]
    if len(selected) != 1:
        raise ValueError('Select one existing division')
    group, = selected
    if not 1 <= pool_count <= min(26, len(group.entries)):
        raise ValueError('Pool count must be 1–26 and cannot exceed team count')
    names = {}
    for entry in group.entries:
        if not entry.pair_candidate:
            raise ValueError(f'Line {entry.source_line}: review incomplete pair before seeding')
        for slot, name in enumerate(entry.pair_candidate, 1):
            names[entry.source_line, slot] = name
    links = resolve(names, rankings.rows)
    teams = []
    for entry in group.entries:
        players = []
        for slot in (1, 2):
            key = entry.source_line, slot
            link = links[key]
            candidate = link['candidates'][0] if link['status'] == 'candidate' else {}
            rating = candidate.get('rating')
            players.append(dict(name=names[key], slot=slot, **link, rating=rating,
                                matched_name=candidate.get('name') if rating is not None else None))
        mean, high, coverage = _score(players)
        teams.append(dict(team_name=entry.team_name, source_line=entry.source_line, players=players,
                          coverage=coverage, seed_value=float(mean), display_value=_round(mean),
                          rating=float(mean) if coverage == 'both' else None,
                          order=(-mean, -high, _tie_key(players))))
    teams.sort(key=lambda t: t['order'])
    ties = Counter(t['order'] for t in teams)
    for seed, team in enumerate(teams, 1):
        team['source_order_tie'] = ties[team.pop('order')] > 1
        team.update(seed=seed, pool=snake_pool(seed, pool_count))
    return dict(schema_version=1, event_id=event.event_id, name=event.name, division=group.name,
                pool_status='projected', pool_count=pool_count, before=before.isoformat(),
                source_url=event.source_url, snapshot_id=event.snapshot_id,
                roster_observed_on=event.observed_on, rankings_observed_on=rankings.observed_on.isoformat(),
                identities=dict(Counter(v['status'] for v in links.values())),
                coverage=dict(Counter(t['coverage'] for t in teams)), teams=teams)


def compare(projection, rows):
    """Compare after seeding. Reference entries never supply a rating or break a tie."""
    by_line = {}
    seeds = set()
    for row in rows:
        if row['snapshot_id'] != projection['snapshot_id']:
            raise ValueError('Reference belongs to a different roster snapshot')
        line, seed = int(row['source_line']), int(row['seed'])
        if line in by_line or seed in seeds:
            raise ValueError('Repeated reference registration or seed')
        pool = row['pool']
        if len(pool) != 1 or not 'A' <= pool <= chr(64 + projection['pool_count']):
            raise ValueError('Invalid reference pool')
        seeds.add(seed)
        by_line[line] = dict(seed=seed, pool=pool, display_value=int(row['display_value']),
                             note=row.get('note', ''))
    teams = projection['teams']
    if seeds != set(range(1, len(teams)+1)) or by_line.keys() != {t['source_line'] for t in teams}:
        raise ValueError('Reference must cover each team and seed exactly once')
    matches = {key: sum(t[key] == by_line[t['source_line']][key] for t in teams)
               for key in ('seed', 'pool', 'display_value')}
    return dict(matches=matches, teams={str(line): r for line, r in by_line.items()})
