import os
import unittest

from btd6tools import guide, strategy


class StrategyTests(unittest.TestCase):
    def test_editorial_coverage(self):
        rows = strategy.read_reviews()
        self.assertEqual(len(rows), 405)
        self.assertEqual(len({owner for owner, _ in rows}), 27)
        self.assertEqual(len({v['why'] for v in rows.values()}), 405)
        for owner in {owner for owner, _ in rows}:
            self.assertEqual({code for n, code in rows if n == owner}, set(guide.main_codes()))

    def test_individual_purchase_rounding(self):
        self.assertEqual(strategy.price(200, 'easy'), 170)
        self.assertEqual(strategy.price(200, 'hard'), 215)
        self.assertEqual(strategy.price(175, 'easy'), 150)
        self.assertEqual(strategy.price(200, 'impoppable'), 240)
        self.assertEqual(strategy.price(200, 'chimps'), strategy.price(200, 'halfCash'))

    @unittest.skipUnless(os.getenv('BTD6_SNAPSHOT'), 'Requires local snapshot')
    def test_all_reviewed_builds(self):
        snap = guide.Snapshot(os.environ['BTD6_SNAPSHOT'])
        count = 0
        for owner, tower in snap.towers.items():
            builds = tower['builds']
            for code in guide.main_codes():
                b = builds[code]
                r = b['strategy']
                self.assertFalse(r['stale'], (owner, code))
                self.assertIn(r['preferred'], b['options'])
                self.assertIn(r['alternative'], b['options'])
                self.assertFalse([k for k,v in b['base'].items() if v=='Pass' and builds[r['preferred']]['base'][k]!='Pass'])
                for candidate in b['options']:
                    row = builds[candidate]
                    self.assertEqual(row['totals']['medium'], row['total'])
                    for d in strategy.DIFFICULTIES:
                        self.assertGreaterEqual(row['totals'][d], b['totals'][d])
                count += 1
        self.assertEqual(count, 405)
        b = snap.towers['Wizard Monkey']['builds']
        self.assertEqual(b['1-2-0']['totals']['easy'], 1300)  # each purchase rounded
        old = strategy.fingerprint(b, '0-2-0')
        b['0-2-0']['desc'] += ' revised'
        self.assertNotEqual(strategy.fingerprint(b, '0-2-0'), old)

