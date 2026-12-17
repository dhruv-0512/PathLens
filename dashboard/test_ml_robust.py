"""Integrity and dashboard projection checks for synthetic ML robustness V1."""
import hashlib
import json
import unittest

from dashboard import data, server, test_web


class RobustMlDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = data.read_report(data.ROOT, data.CATALOG["ml_robust"][1])
        cls.records = list(data.ml_robust_rows(cls.text))
        cls.routes = server.snapshot(data.ROOT)
        cls.detail = json.loads(cls.routes["/api/experiments/ml_robust"])
        cls.source = json.loads(cls.text)

    def test_versioned_synthetic_dataset_is_default_and_separate(self):
        self.assertEqual(self.detail["status"], "available")
        self.assertEqual(self.detail["dataset"], "synthetic_ml_robust")
        self.assertEqual(self.detail["dataset_version"], "v1")
        self.assertEqual(data.CATALOG["ml_robust"][0], "synthetic")
        model_rows = [r for r in self.records if "method" in r["dimensions"]]
        self.assertEqual({r["dimensions"]["budget"] for r in model_rows}, {"short", "full"})
        self.assertEqual({r["dimensions"]["condition"] for r in model_rows
                          if "condition" in r["dimensions"]}, set(data.ROBUST_CONDITIONS))
        self.assertEqual({r["dimensions"]["method"] for r in model_rows}, set(data.ROBUST_METHODS))
        self.assertEqual(json.loads(self.routes["/api/experiments/ml_full"])["status"], "available")
        self.assertEqual(json.loads(self.routes["/api/experiments/benchmark"])["status"], "available")

    def test_counts_metrics_bootstrap_and_raw_session_confusions_validate(self):
        self.assertEqual(len(self.records), 25616)
        self.assertEqual(len([r for r in self.records if r["metric"].startswith("fit_")]), 128)
        for budget, block in self.source["results"].items():
            for condition, group in block["conditions"].items():
                self.assertEqual(len(group["session_ids"]), 20)
                for methods in group["models"].values():
                    for regimes in methods.values():
                        for transforms in regimes.values():
                            for report in transforms.values():
                                self.assertEqual(report["eligible"], 200)
                                self.assertEqual(sum(sum(row) for row in report["confusion"]), 200)
                                self.assertEqual(sum(sum(sum(row) for row in s["confusion"])
                                    for s in report["session_confusion"]), 200)

    def test_exports_are_aggregate_only_and_keep_session_matrices_private(self):
        exported = json.loads(self.routes["/downloads/ml_robust.json"])
        self.assertEqual(exported["dataset_version"], "v1")
        self.assertEqual(exported["records"], self.detail["records"])
        self.assertNotIn("session_confusion", str(exported))
        self.assertNotIn("source_sha256", str(exported))
        self.assertNotIn("sha256", str(exported))
        self.assertEqual(len(self.routes["/downloads/ml_robust.csv"].splitlines()),
                         len(self.detail["records"])+1)

    def test_tampering_is_rejected_even_with_recomputed_payload_checksum(self):
        altered = json.loads(self.text)
        altered["results"]["full"]["conditions"]["weak_iid"]["models"]["hybrid"]\
            ["multi_intensity"]["anscombe_z"]["hybrid"]["correct"] += 1
        altered.pop("sha256")
        canonical = json.dumps(altered, sort_keys=True, allow_nan=False, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode()).hexdigest()
        with self.assertRaises(ValueError):
            list(data.ml_robust_rows(json.dumps(dict(altered, sha256=digest))))

    def test_interactive_dashboard_exposes_generalization_confusion_and_uncertainty(self):
        run = test_web.WebTests.javascript(self, "#ml_robust")
        self.assertEqual(run('sections.find(([label])=>label==="ML")[1][0]'), "ml_robust")
        selected = [r for r in self.records
                    if r["dimensions"].get("condition") == "weak_iid"]
        run("globalThis.panel=robustMlPanel("+json.dumps(selected)+")")
        run('panel.find("select","Condition").value="weak_iid"; panel.find("select","Condition").change()')
        run('panel.find("select","Budget").value="full"; panel.find("select","Budget").change()')
        self.assertIn("Generalization comparison", run("panel.text"))
        self.assertIn("95% session CI", run("panel.text"))
        self.assertIn("Interactive confusion matrix", run("panel.text"))
        self.assertIn("Per-class recall", run("panel.text"))
        self.assertIn("Hybrid detector", run("panel.text"))


if __name__ == "__main__":
    unittest.main()
