import json
from datetime import date
import subprocess
import sys
import unittest

from scout.adapters.fwango import Division, Registration, Tournament
from scout.adapters.usar import OpenRankings, Ranking
from scout.projection import compare, project, snake_pool
from scout.projection_html import render_projection

DAY = date(2026, 10, 10)
BEFORE = date(2026, 10, 11)


def event(*pairs):
    rows = tuple(Registration(n, f'<Team {n}>', '', pair, None) for n, pair in enumerate(pairs, 1))
    return Tournament('cup', 'https://fwango.io/cup', str(DAY), 'abc', 'Cup', str(BEFORE),
                      'Morning', 'Field', 'Closed', (Division('Open', len(rows), rows),))


def rankings(*ratings):
    return OpenRankings(DAY, tuple(Ranking(n, name, None, rating)
                                   for n, (name, rating) in enumerate(ratings, 2)))


class ProjectionTests(unittest.TestCase):
    def test_snake(self):
        self.assertEqual(''.join(snake_pool(i, 6) for i in range(1, 37)),
                         'ABCDEFFEDCBA' * 3)
        self.assertEqual(''.join(snake_pool(i, 3) for i in range(1, 9)), 'ABCCBAAB')

    def test_missing_and_unranked(self):
        e = event(('Alex', 'Blair'), ('Casey', 'Drew'), ('Ellis', 'Fran'))
        r = rankings(('ALEX', 1201), ('Casey', 1250), ('Drew', 1251))
        data = project(e, r, 'open', 2, BEFORE)
        full, half, empty = data['teams']
        self.assertEqual(data['identities'], {'candidate': 3, 'unresolved': 3})
        self.assertEqual(full['display_value'], 1251)
        self.assertEqual(half['players'][1]['suggestion'], 601)
        self.assertEqual(half['seed_value'], 901)
        self.assertIsNone(half['rating'])
        self.assertIsNone(empty['rating'])
        self.assertEqual(empty['display_value'], 0)
        self.assertEqual(data['pool_status'], 'projected')

    def test_sort_before_display_rounding(self):
        e = event(('A', 'B'), ('C', 'D'), ('E', 'F'))
        r = rankings(('A', 1500), ('B', 900), ('C', 1200.2), ('D', 1200),
                     ('E', 1199), ('F', 1201))
        teams = project(e, r, 'Open', 1, BEFORE)['teams']
        self.assertEqual([t['display_value'] for t in teams], [1200]*3)
        self.assertEqual([t['source_line'] for t in teams], [2, 1, 3])

    def test_ambiguity_and_source_order(self):
        e = event(('A', 'B'), ('C', 'D'), ('A', 'E'))
        r = rankings(('A', 1250), ('B', 1300), ('b', 1220), ('C', None))
        data = project(e, r, 'Open', 2, BEFORE)
        self.assertEqual(data['identities']['ambiguous'], 3)
        self.assertTrue(all(t['source_order_tie'] for t in data['teams']))
        self.assertEqual([t['source_line'] for t in data['teams']], [1, 2, 3])

    def test_reference_independent_and_escaped(self):
        data = project(event(('A','B')), rankings(), 'Open', 1, BEFORE)
        row = dict(snapshot_id='abc', seed=1, pool='A', display_value=987, source_line=1,
                   note='<script>')
        data['comparison'] = compare(data, [row])
        self.assertEqual(data['comparison']['matches'], dict(seed=1, pool=1, display_value=0))
        self.assertEqual(data['teams'][0]['display_value'], 0)
        html = render_projection(data)
        self.assertIn('&lt;Team 1&gt;', html)
        self.assertNotIn('<script>', html)
        for invalid in ([], [row, row], [row | {'snapshot_id':'wrong'}], [row | {'pool':'B'}]):
            with self.assertRaises(ValueError):
                compare(data, invalid)

    def test_bad_inputs(self):
        e = event(('A','B'))
        for source, r, div, pools, cutoff in [
            (e, rankings(), 'Open', 1, DAY),
            (e, OpenRankings(BEFORE, ()), 'Open', 1, BEFORE),
            (e, rankings(), 'Other', 1, BEFORE),
            (e, rankings(), 'Open', 2, BEFORE),
            (event(None), rankings(), 'Open', 1, BEFORE),
        ]:
            with self.assertRaises(ValueError):
                project(source, r, div, pools, cutoff)

    def test_cli(self):
        args = [sys.executable, '-m', 'scout', 'project', 'examples/projection.txt',
                '--url', 'https://fwango.io/winter26', '--division', 'Open', '--pools', '2',
                '--rankings', 'examples/projection.csv', '--observed-on', str(DAY),
                '--rankings-on', str(DAY), '--before', str(BEFORE)]
        result = subprocess.run(args, capture_output=True, text=True, check=True)
        self.assertEqual([t['pool'] for t in json.loads(result.stdout)['teams']], list('ABBA'))
