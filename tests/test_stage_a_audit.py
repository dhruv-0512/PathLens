"""Small offline combinatorial checks for the independent evidence analysis."""
from itertools import combinations
import unittest

from scripts import audit_stage_a as audit
from scripts import confirmatory_design as design


class IndependentAudit(unittest.TestCase):
    def test_runs_against_enumeration(self):
        for n in range(3, 10):
            for k in range(1, n):
                sequences = [[int(i in items) for i in range(n)] for items in combinations(range(n), k)]
                runs = [1+sum(a != b for a, b in zip(x,x[1:])) for x in sequences]
                for x, r in zip(sequences, runs):
                    expected = min(1, 2*min(sum(v<=r for v in runs),sum(v>=r for v in runs))/len(runs))
                    self.assertAlmostEqual(audit.exact_runs(x),expected)
        self.assertIsNone(audit.exact_runs([0]*8))

    def test_tails_and_adjustment(self):
        self.assertAlmostEqual(audit.exact_rate(0, 8, 50), 2/256)
        self.assertAlmostEqual(audit.fisher(1,10,11,14), .0027594561852200836)
        rows = [dict(p=p) for p in (.04,None,.01,.015)]
        audit.holm(rows,"p","q")
        self.assertEqual([r["q"] for r in rows], [.04,None,.03,.03])
        self.assertEqual(audit.summary([0]*5)["longest_loss_run"],0)

    def test_order_templates(self):
        orders = design.orders()
        self.assertEqual(len(set(map(tuple, orders))), 10)
        for order in orders:
            self.assertCountEqual(order, design.POLICIES)
        self.assertAlmostEqual(design.power(6, 1, 1), 1.)
        self.assertEqual(design.power(5, 1, 1), 0.)
