"""Hand-calculated paired fixtures. No study material."""
import unittest

from scripts import confirmatory_report as report
from scripts.confirmatory_statistics import simulate, validate_choices


def row(session, fault, difference):
    base = report.BayesV2().predict()
    snapshots = {}
    for policy in report.POLICIES:
        hit = ((policy == "coverage_v1" and difference == 1)
               or (policy == "uniform" and difference == -1))
        snapshots[policy] = {method: dict(base, group_choice=fault if hit else None)
                             for method in (*report.METHODS, "0.2", "0.3")}
    return session, fault, snapshots


def block(session, difference, repetitions=1):
    return [row(session, fault, difference) for fault in report.FAULTS for _ in range(repetitions)]


class StatisticalTests(unittest.TestCase):
    def test_reversal_one_session(self):
        rows = block(0, -1)
        rows[0] = row(0, report.FAULTS[0], 1)
        result = report.analyze(rows + [rows[0]]*2, "64")
        self.assertEqual(result["estimates"], dict(equal_fault=-1/3, pooled=1/5, complete=None))
        self.assertIn("direction_disagreement", result["limitations"])
        self.assertEqual(result["status"], "inconclusive")
        self.assertIsNone(result["available_uncertainty"])
        self.assertEqual(result["bounds"], [-354/360, 356/360])

    def test_empty_and_missing(self):
        empty = report.analyze([], "64")
        self.assertIn("no_pairs", empty["limitations"])
        self.assertEqual(empty["fault_sessions"]["absent"], list(range(12)))
        missing = report.analyze(block(0, 1)[:2]+block(1, 1)[:2], "64")
        self.assertIn("missing_fault", missing["limitations"])
        self.assertIsNone(missing["available_uncertainty"])
        self.assertIsNone(missing["estimates"]["equal_fault"])

    def test_single_complete(self):
        result = report.analyze(block(3, 1, 10), "64")
        self.assertEqual(result["fault_sessions"]["complete"], [3])
        self.assertEqual(result["estimates"]["complete"], 1)
        self.assertIsNone(result["uncertainty"])
        self.assertEqual(result["status"], "inconclusive")

    def test_partial_selection(self):
        rows = block(0, 1, 10)+block(1, -1, 9)+block(2, -1, 9)
        result = report.analyze(rows, "64")
        self.assertEqual(result["fault_sessions"]["partial"], [1, 2])
        self.assertIn("direction_disagreement", result["limitations"])
        self.assertEqual(result["sessions"][0]["leave_out"], -1)
        cluster = result["available_uncertainty"]
        self.assertEqual(cluster["difference"], -8/28)
        self.assertEqual(cluster["sign_flip_p"], 1)
        self.assertEqual(cluster["percentile95"], [-1, 1])
        self.assertEqual(cluster, report.analyze(rows, "64")["available_uncertainty"])

    def test_identical_pairs_different_units(self):
        result = report.analyze(block(0, 1, 10)+block(1, 1, 10), "64")
        self.assertEqual(result["primary"]["p"], 2/2**60)
        self.assertEqual(result["uncertainty"]["sign_flip_p"], .5)
        self.assertIn("inference_disagreement", result["limitations"])
        self.assertEqual(result["decision"], "inconclusive")

    def test_disjoint_strata(self):
        result = report.analyze(block(0, 1)[:1]+block(1, 1)[1:], "64")
        cluster = result["available_uncertainty"]
        self.assertEqual(cluster["sign_flip_p"], .5)
        self.assertGreater(cluster["undefined_draws"], 0)
        self.assertIsNone(cluster["percentile95"])
        self.assertEqual(result["status"], "inconclusive")

    def test_scenarios(self):
        args = dict(seed=783401, trials=3, effect=1, discordance=1, correlation=1,
                    drop=0, minimum_sessions=12, alpha=.05)
        self.assertEqual(simulate(**args, win_drop=0)["rejected"], 3)
        self.assertEqual(simulate(**args, win_drop=1)["eligible"], 0)
        mixed = dict(args, effect=.1, discordance=.4, correlation=.05, win_drop=.02)
        self.assertEqual(simulate(**mixed), simulate(**mixed))

    def test_gate(self):
        valid = dict(endpoint="v2_coverage_minus_uniform_equal_fault_64",
                     exclusions="require_all", minimum_sessions=12,
                     missing_strata="inconclusive", method="session_percentile",
                     population="complete_sessions", disagreement="inconclusive",
                     secondary="pooled_holm_sensitivity")
        validate_choices(valid)
        for key in valid:
            with self.assertRaises(ValueError):
                validate_choices(dict(valid, **{key: "unknown"}))
        with self.assertRaises(ValueError):
            validate_choices(dict(valid, minimum_sessions=11))
