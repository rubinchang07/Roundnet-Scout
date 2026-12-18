import json
import subprocess
import sys
import unittest
from dataclasses import replace
from datetime import date

from scout.adapters.usar_history import read_history
from scout.dashboard import build_dashboard
from scout.imports import read_roster
from scout.pool_html import render_dashboard
from scout.reconcile import reconcile

DAY = date(2026, 12, 17)
BEFORE = date(2026, 12, 19)
ROSTER = read_roster("examples/roster.csv")
A, E, AGAIN = read_history("examples/history.csv", DAY)


def change(row, **updates):
    return replace(row, fields=row.fields | updates)


B = change(A, Player='Blair', Partner='Alex')
F = change(E, Player='Fran', Partner='Ellis')


def ledger(*rows):
    return reconcile({'one': rows}, ROSTER[1], DAY, BEFORE, 'winter26')


def dashboard(*rows):
    return build_dashboard(ROSTER, {'one': rows}, 't1', DAY, BEFORE)


class ReconciliationTests(unittest.TestCase):
    def test_four_views_repeated_scores_and_repeated_files(self):
        rows = [A, B, E, F, AGAIN]
        result = reconcile({'z': rows[::-1], 'a': rows}, ROSTER[1], DAY, BEFORE, 'winter26')
        self.assertEqual([g.rows for g in result.games], [(1, 2, 3, 4), (5,)])
        self.assertEqual(len(result.sources), 10)
        self.assertEqual(list(result.issues.values()).count('repeated_page'), 5)
        self.assertEqual(result.sources[1], ('a', 2))
        self.assertEqual(len(result.issues) + len(result.games), 10)

    def test_disagreeing_copies(self):
        with self.assertRaisesRegex(ValueError, 'Different copies'):
            reconcile({'a':[A], 'b':[A, AGAIN]}, ROSTER[1], DAY, BEFORE, 'winter26')
        result = ledger(A, change(E, PF='18'))
        self.assertEqual(result.games, [])
        self.assertEqual(result.issues, {1:'conflict', 2:'conflict'})

    def test_scope_and_quality(self):
        with self.assertRaises(ValueError):
            reconcile({}, {}, BEFORE, BEFORE, 'winter26')
        result = ledger(change(A, Tournament='WINTER26'), change(A, Date='2026-12-19'),
                        replace(A, problem='forfeit'), replace(A, problem='invalid_score'),
                        change(A, Partner='alex'), change(A, Player='Unknown'))
        self.assertEqual(list(result.issues.values()), ['target_event', 'late_game',
                         'unresolved_profile', 'forfeit', 'invalid_score', 'ambiguous_players'])
        self.assertFalse(result.games)

    def test_duplicate_names(self):
        result = reconcile({'a':[A, E]}, ROSTER[1] | {'another':'Alex'}, DAY, BEFORE, 'winter26')
        self.assertEqual(result.issues, {1:'unresolved_profile', 2:'ambiguous_players'})

    def test_round_and_division_separation(self):
        result = ledger(A, change(A, Division='Mixed'), change(A, Round='FINAL'))
        self.assertEqual(len(result.games), 3)


class DashboardTests(unittest.TestCase):
    def test_exact_and_partial(self):
        data = dashboard(A, B, E, F, AGAIN, change(A, Partner='Other', Round='FINAL'))
        west, south = data['opponents']
        self.assertEqual(data['meeting_counts'], {'exact':2, 'partial':1})
        self.assertEqual(west['pair']['stages']['bracket']['losses'], 3)
        self.assertEqual(west['meetings'][0]['pf'], 21)
        self.assertEqual(west['meetings'][-1]['left'], ['Alex', 'Other'])
        self.assertEqual(south['pair']['total'], 0)
        self.assertIsNone(south['pair']['last_played'])
        self.assertFalse(south['players'][0]['covered'])

    def test_shared_opponent_is_not_rematch(self):
        data = dashboard(change(A, Opponent1='One', Opponent2='Two'),
                         change(E, Opponent1='Two', Opponent2='One'),
                         change(F, Opponent1='Two', Opponent2='One'))
        west = data['opponents'][0]
        self.assertEqual(len(west['common']), 1)
        self.assertEqual(west['meetings'], [])

    def test_unknown_round_and_html(self):
        data = dashboard(replace(change(E, Round='', Opponent1='<script>'), stage=None))
        self.assertEqual(data['diagnostics']['unknown_rounds'], 1)
        page = render_dashboard(json.loads(json.dumps(data)), 'Cup <test>')
        self.assertIn('Round unknown', page)
        self.assertIn('&lt;script&gt;', page)
        self.assertNotIn('<script>', page)
        self.assertIn('Cup &lt;test&gt;', page)
        self.assertIn('Projected pool E', page)
        self.assertIn('No eligible results available', page)
        self.assertIn('No other teams', render_dashboard(data | {'opponents':[]}, 'Cup'))

    def test_cli(self):
        args = [sys.executable, '-m', 'scout', 'dashboard', '--roster', 'examples/roster.csv',
                '--team', 't1', '--history', 'examples/history.csv', '--observed-on', str(DAY)]
        def run(*extra):
            return subprocess.run(args + list(extra), capture_output=True, text=True)
        self.assertIn('viewport', run('--before', str(BEFORE)).stdout)
        result = run('--before', str(BEFORE), '--format', 'json')
        self.assertEqual(json.loads(result.stdout)['diagnostics']['games'], 2)
        error = run('--before', str(DAY))
        self.assertNotEqual(error.returncode, 0)
        self.assertEqual(error.stdout, '')
