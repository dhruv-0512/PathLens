"""Invariants for the fresh synthetic ML generalization experiment."""
from collections import Counter
from random import Random
import unittest

from pathlens.ml_robust_v1 import (BASELINE, CONDITIONS, EVAL_RANGES, GRID,
    features, seed_pair, trials, validate_splits)
from pathlens.ml_robust_models import (ABSTAIN, apply_cutoff, calibrate,
    fit, hybrid)
from pathlens.ml_robust_evaluation import confusion, paired_delta, summarize


class RobustMlTests(unittest.TestCase):
    def test_disjoint_splits_and_seed_allocation(self):
        self.assertTrue(validate_splits())
        self.assertEqual(len(set(seed for session in range(2000, 2264) for seed in seed_pair(session))), 528)
        self.assertEqual(sum(len(r) for r in EVAL_RANGES.values()), 120)
        self.assertEqual(set().union(*(set(r) for r in EVAL_RANGES.values())), set(range(2144, 2264)))


    def test_factorial_training_is_balanced_and_conditions_are_explicit(self):
        rows = list(trials("train_multi", budget="short"))
        counts = Counter((t.elevated, t.background, t.rho) for t in rows)
        self.assertEqual(set(counts), set(GRID))
        self.assertEqual(set(counts.values()), {3*2*5})
        self.assertEqual(set(CONDITIONS), {"id_iid", "weak_iid", "moderate_iid", "background_shift",
                                   "weak_correlated", "id_correlated"})
        self.assertEqual(len(list(trials("train_id", budget="full"))), len(BASELINE)*2*5)


    def test_feature_transforms_use_only_endpoint_counts_and_exposures(self):
        trial = next(trials("train_id", budget="full"))
        raw = features(trial.rows, "rate_z")
        stabilized = features(trial.rows, "anscombe_z")
        self.assertEqual(len(raw), 6)
        self.assertTrue(all(0 <= value <= 1 for value in raw))
        self.assertNotEqual(raw, stabilized)
        with self.assertRaises(ValueError):
            features(trial.rows, "label")


    def test_calibration_ties_are_reported_and_abstention_is_explicit(self):
        cutoff = calibrate([.9, .8, .8, .2], 2)
        self.assertEqual(cutoff, {"eligible": 4, "target": 2, "cutoff": .8, "accepted": 3})
        self.assertEqual(apply_cutoff(["a", "b", "c", "d"], [.9, .8, .8, .2], .8),
            ["a", "b", "c", ABSTAIN])
        self.assertEqual(apply_cutoff(["a"], [.9], None), [ABSTAIN])


    def test_endpoint_only_models_train_and_predict_without_trial_metadata(self):
        samples = [(features(t.rows, "anscombe_z"), t.label)
                   for t in trials("train_multi", budget="short")][:90]
        model = fit("centroid", "anscombe_z", samples)
        held = list(trials("held_out", range(2144, 2145), budget="short"))
        predictions, confidence = model.predict(held)
        self.assertEqual(len(predictions), 10)
        self.assertTrue(set(predictions) <= {"baseline", "both_paths", "lower_only", "bulk", "application"})


    def test_hybrid_preserves_detector_decisions_and_only_fills_unresolved(self):
        got = hybrid(["baseline", ABSTAIN, ABSTAIN], ["bulk", "bulk", "application"],
                     [.1, .9, .2], .5)
        self.assertEqual(got, ["baseline", "bulk", ABSTAIN])


    def test_clustered_metrics_and_paired_delta_reconstruct_confusion(self):
        samples = list(trials("held_out", range(2144, 2146), budget="short"))
        predicted = [t.label for t in samples]
        matrix = confusion(samples, predicted)
        report = summarize(matrix, 200, Random(19))
        self.assertEqual(report["eligible"], 20)
        self.assertEqual(report["correct"], 20)
        self.assertEqual(report["metrics"]["accuracy"]["value"], 1)
        self.assertEqual(len(report["session_confusion"]), 2)
        worse = ["baseline"] * len(samples)
        left, right = confusion(samples, predicted), confusion(samples, worse)
        delta = paired_delta(left, right, 200, Random(20))
        self.assertLess(delta["accuracy"]["value"], 0)
        self.assertLessEqual(delta["accuracy"]["ci95"][0], delta["accuracy"]["value"])
        self.assertLessEqual(delta["accuracy"]["value"], delta["accuracy"]["ci95"][1])


if __name__ == "__main__":
    unittest.main()
