"""Independent ordered-outcome oracle for the diamond."""
import unittest
from itertools import product
from math import fsum, log, prod
from unittest.mock import patch

from pathlens.batch_planning import batch_gains
from pathlens.measured import BATCH_POLICIES, GROUPS, Session


def entropy(weights):
    return -fsum(p*log(p) for p in weights if p)


def enumerate_gain(prior, upper):
    branches = ["upper"]*upper + ["lower"]*(8-upper)
    expected = []
    for bits in product((False, True), repeat=8):
        masses = []
        for group, weight in prior.items():
            rates = [.25 if group in ("shared", b) else .005 for b in branches]
            masses.append(weight * prod(p if lost else 1-p
                                        for p, lost in zip(rates, bits)))
        marginal = fsum(masses)
        expected.append(marginal * entropy(x/marginal for x in masses))
    return entropy(prior.values()) - fsum(expected)


class BatchPlanning(unittest.TestCase):
    def test_all_splits(self):
        for weights, optimum in [((1, 1, 1), 4), ((1, 1, 0), 0),
                                 ((1, 0, 1), 8), ((2, 7, 3), None),
                                 ((1, 0, 0), 4)]:
            prior = dict(zip(GROUPS, (w/sum(weights) for w in weights)))
            expected = [enumerate_gain(prior, n) for n in range(9)]
            for policy, floor in (("joint_v1", 0), ("coverage_v1", 1)):
                with self.subTest(weights=weights, policy=policy):
                    s = Session(policy, 42)
                    for group, links in GROUPS.items():
                        for link in links:
                            s.model.logp[link] = log(prior[group]) if prior[group] else -1000
                    before = s.model.posterior()
                    for actual, oracle in zip(batch_gains(s.model, s.flows), expected, strict=True):
                        self.assertAlmostEqual(actual, oracle, places=12)
                    names = s.plan(8)
                    self.assertEqual(len(names), 8)
                    n = names.count("upper")
                    self.assertTrue(floor <= n <= 8-floor)
                    self.assertAlmostEqual(expected[n], max(expected[floor:9-floor]), places=12)
                    if optimum is not None:
                        self.assertEqual(n, min(8-floor, max(floor, optimum)))
                    self.assertEqual(before, s.model.posterior())
                    with self.assertRaises(ValueError):
                        s.plan(1)

    def test_timing_and_repeatability(self):
        for policy in BATCH_POLICIES:
            s = Session(policy, 9)
            with patch("pathlens.measured.perf_counter_ns", side_effect=[1, 5, 10, 17]):
                plans = [s.plan(8), s.plan(8)]
            self.assertEqual(s.snapshot()["planner_ns"], 11)
            self.assertEqual(s.update_ns, 0)
            other = Session(policy, 9)
            self.assertEqual(plans, [other.plan(8), other.plan(8)])
