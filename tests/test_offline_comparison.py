"""Offline comparison fixtures."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pathlens import offline_comparison as comparison


class ComparisonTests(unittest.TestCase):
    def test_freeze_and_truth_free_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "run"
            args = ["comparison", str(root)]
            original = comparison.score

            def check_freeze(frozen, costs, labels):
                self.assertEqual((root / "predictions.json").read_text(), frozen)
                return original(frozen, costs, labels)

            with patch("sys.argv", args), patch.object(comparison, "score", check_freeze):
                comparison.main()
            report = json.loads((root / "report.json").read_text())
            self.assertEqual(set(report), set(comparison.BATCH_POLICIES))
            for budgets in report.values():
                self.assertEqual(set(budgets), set(map(str, comparison.BUDGETS)))
                for budget, result in budgets.items():
                    cost = result["mean_cost"]
                    self.assertEqual(cost["upper"] + cost["lower"], int(budget))
                    self.assertGreaterEqual(cost["planner_ns"], 0)
                    self.assertEqual(result["calibration"]["count"], 8)
                    self.assertEqual(len(result["localization"]), 6)
                    self.assertEqual(result["detection"]["healthy"]["n"], 2)
            (root / "truth.json").unlink()
            with patch("sys.argv", args + ["--replay"]), patch.object(
                    comparison, "score", side_effect=AssertionError):
                comparison.main()
                (root / "predictions.json").write_text("[]")
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    comparison.main()

    def test_reject_metadata_and_plan_drift(self):
        rows = comparison.simulate()[0][0]["uniform"]
        rows[0]["target"] = "shared"
        with self.assertRaisesRegex(ValueError, "endpoints"):
            comparison.predict("uniform", rows, 73000)
        del rows[0]["target"]
        rows[0]["branch"] = "lower" if rows[0]["branch"] == "upper" else "upper"
        with self.assertRaisesRegex(ValueError, "branch plan"):
            comparison.predict("uniform", rows, 73000)

    def test_errors_and_abstentions(self):
        rows = []
        for detection, choice in [("fault", "shared"), ("healthy", None),
                                  (None, None), ("fault", "lower")]:
            row = {m: dict(group_choice=choice) for m in comparison.METHODS}
            row["bayes_v2"] = dict(comparison.BayesV2().predict(),
                                   detection=detection, group_choice=choice)
            rows.append(row)
        result = comparison.metrics(rows, comparison.STATES)
        self.assertEqual(result["detection"]["false_positive"], 1)
        self.assertEqual(result["detection"]["false_negative"], 1)
        self.assertEqual(result["detection"]["fault"]["abstained"], 1)
        self.assertEqual(result["macro_accuracy"]["bayes_v2"], 1/3)
        self.assertEqual(result["localization"]["vote"]["upper"]["abstained"], 1)
        self.assertEqual(result["calibration"]["detection"]["brier"], .25)
