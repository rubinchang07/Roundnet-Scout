"""Provisional reconciliation for overlapping copies of one Player Pages snapshot.

Keep this separate from reviewed imports, where real game IDs take precedence.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

from .identity import name_key
from .models import Game, Observation, Side, pair


@dataclass
class Ledger:
    games: list[Observation]
    names: dict[str, str]
    profiles: set[str]
    sources: dict[int, tuple[str, int]]
    issues: dict[int, str]


def reconcile(tables, roster_names, observed_on: date, before: date, target: str) -> Ledger:
    """Accept {source label: HistoryRow sequence}. Row IDs index source and line."""
    if observed_on >= before:
        raise ValueError("history observation must precede cutoff")
    names = dict(roster_names)
    candidates = defaultdict(list)
    for pid, label in names.items():
        candidates[name_key(label)].append(pid)

    sources, issues, pages = {}, {}, {}
    for source, rows in sorted(tables.items()):
        groups = defaultdict(list)
        for row in rows:
            ref = len(sources) + 1
            sources[ref] = (source, row.line)
            f = row.fields
            if name_key(f['Tournament']) == name_key(target):
                issues[ref] = 'target_event'
            elif not row.problem and date.fromisoformat(f['Date']) >= before:
                issues[ref] = 'late_game'
            elif len(candidates[name_key(f['Player'])]) != 1:
                issues[ref] = 'unresolved_profile'
            else:
                owner, = candidates[name_key(f['Player'])]
                groups[owner].append((ref, row))
        for owner, page in groups.items():
            if owner in pages:
                # Compare multisets, so two identical games on a page still count twice.
                if _contents(page) != _contents(pages[owner]):
                    raise ValueError(f"Different copies of profile {owner}. Review the snapshot.")
                issues.update((ref, 'repeated_page') for ref, _ in page)
            else:
                pages[owner] = page

    # Only link roster candidates with a supplied profile. Other names are
    # comparison labels local to an event, never persistent player identities.
    labels = {}
    buckets = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for owner, page in pages.items():
        for ref, row in page:
            f = row.fields
            if row.problem:
                issues[ref] = row.problem
                continue
            event = f['Tournament']
            people = []
            for column in ('Player', 'Partner', 'Opponent1', 'Opponent2'):
                label = f[column]
                key = name_key(label)
                matches = candidates[key]
                if len(matches) > 1:
                    break
                if matches and matches[0] in pages:
                    pid = matches[0]
                else:
                    pid = labels.setdefault((event, key), f'guest:{len(labels)}')
                    if pid in roster_names:
                        raise ValueError("Roster ID collides with a temporary label")
                    names[pid] = label.title() if label.isupper() else label
                people.append(pid)
            if len(set(people)) != 4:
                issues[ref] = 'ambiguous_players'
                continue
            sides = sorted([(pair(*people[:2]), int(f['PF'])), (pair(*people[2:]), int(f['PA']))])
            (a, sa), (b, sb) = sides
            fixture = (date.fromisoformat(f['Date']), event, f['Division'], row.stage or 'unknown',
                       f['Round'], a, b)
            buckets[fixture][owner][sa, sb].append(ref)

    games = []
    for fixture, views in buckets.items():
        played, event, division, stage, rnd, a, b = fixture
        # Different score sets could be contradictory copies. Without a game ID
        # we cannot decide which side is right. Hold the whole round for review.
        if len({frozenset(view) for view in views.values()}) > 1:
            for view in views.values():
                for refs in view.values():
                    issues.update((ref, 'conflict') for ref in refs)
            continue
        for sa, sb in next(iter(views.values())):
            copies = [view[sa, sb] for view in views.values()]
            for i in range(max(map(len, copies))):
                refs = tuple(sorted(group[i] for group in copies if i < len(group)))
                issues.update((ref, 'duplicate_view') for ref in refs[1:])
                game = Game(event, f'G{refs[0]}', played, division, stage, rnd,
                            (Side(a, sa), Side(b, sb)))
                games.append(Observation(game, observed_on, refs))
    games.sort(key=lambda o: (o.game.played_on, o.game.event_id), reverse=True)
    return Ledger(games, names, set(pages), sources, issues)


def _contents(page):
    return Counter(tuple(sorted(row.fields.items())) for _, row in page)
