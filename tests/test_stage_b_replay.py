"""Offline prediction boundaries for measured FIFO and simulated batches."""
import json
import unittest

from pathlens.measured import BATCH_POLICIES, ComparisonSession, replay
from pathlens.measured_import import score_frozen
from pathlens.offline_comparison import METHODS, predict, simulate


def probes(n, affected=()):
    return [dict(branch=b, lost=b in affected, kind="probe")
            for _ in range(n // 2) for b in ("upper", "lower")]


class StageBReplayTests(unittest.TestCase):
    def test_controls_and_identifiability(self):
        for state, affected in (("healthy", ()), ("upper", ("upper",)),
                                ("lower", ("lower",)), ("shared", ("upper", "lower"))):
            frozen = dict(stable=True, policies=replay(probes(64, affected)))
            stored = json.dumps(frozen)
            scores = score_frozen(json.loads(stored), state)["recorded"]["64"]
            self.assertTrue(scores["detection_correct"])
            predictions = frozen["policies"]["recorded"]["snapshots"]["64"]["predictions"]
            self.assertEqual(set(predictions), set(METHODS))
            for name, pred in predictions.items():
                self.assertIsNone(pred["exact_choice"])
                if state == "healthy":
                    self.assertIsNone(pred["group_choice"])
                    self.assertIsNone(scores["groups"][name]["correct"])
                elif name in ("bayes_v2", "weighted_ls_v1", "path_rate_v1"):
                    self.assertTrue(scores["groups"][name]["correct"])
                    self.assertEqual(len(pred["compatible_links"]), 2)
            self.assertEqual(json.dumps(frozen), stored)

    def test_missing_coverage(self):
        rows = probes(16, ("upper",))[::2]
        snap = replay(rows)["recorded"]["snapshots"]["8"]
        for name in ("bayes_v2", "weighted_ls_v1", "path_rate_v1"):
            self.assertEqual(snap["predictions"][name]["localization_abstain"],
                             "missing branch")

    def test_measured_metadata_and_future(self):
        rows = probes(128)
        altered = [dict(r, intervention="upper", kernel_drops=42, queue="bad",
                        trial=17, post_control=True, lost=i >= 32)
                   for i, r in enumerate(rows)]
        first, second = replay(rows), replay(altered)
        for policy in ("recorded", *BATCH_POLICIES):
            for budget in ("8", "16"):
                a = first[policy]["snapshots"][budget]
                b = second[policy]["snapshots"][budget]
                self.assertEqual(a["predictions"], b["predictions"])
                self.assertEqual(a["features"], b["features"])
            if policy in ("adaptive", "joint_v1", "coverage_v1"):
                self.assertEqual(a["planner_model"], "single_fault_v1")
        for key in ("intervention", "kernel_drops", "queue", "post_control"):
            with self.assertRaisesRegex(ValueError, "endpoints"):
                ComparisonSession("uniform", 1).observe([dict(rows[0], **{key: 1})])

    def test_simulated_prefix_and_measured_agreement(self):
        traces, _ = simulate()
        for policy, rows in traces[0].items():
            original, _ = predict(policy, rows, 73000)
            changed = [dict(r, lost=not r["lost"]) if i >= 56 else r
                       for i, r in enumerate(rows)]
            revised, _ = predict(policy, changed, 73000)
            recorded = replay(rows)["recorded"]["snapshots"]
            for budget in original:
                self.assertEqual(original[budget], recorded[budget]["predictions"])
                if budget != "64":
                    self.assertEqual(original[budget], revised[budget])
