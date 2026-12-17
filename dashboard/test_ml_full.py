"""Validation and dashboard projection for the full synthetic ML v6.1 run."""
import hashlib
import json
import unittest
from unittest.mock import patch

from dashboard import data, server, test_web


class FullMlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = data.read_report(data.ROOT, data.CATALOG["ml_full"][1])
        cls.routes = server.snapshot(data.ROOT)
        cls.detail = json.loads(cls.routes["/api/experiments/ml_full"])
        cls.source = json.loads(cls.text)

    def test_complete_source_and_preserved_older_source(self):
        self.assertEqual(self.detail["status"], "available")
        self.assertEqual(self.detail["dataset"], "synthetic_v6_1_full")
        self.assertEqual(self.detail["dataset_version"], "v6.1-full")
        self.assertEqual(set(self.detail["conditions"].split(", ")), set(data.ML_FULL_CONDITIONS))
        self.assertEqual(json.loads(self.routes["/api/experiments/benchmark"])["status"], "available")
        self.assertEqual(data.CATALOG["benchmark"][1], "dashboard/data_v6/synthetic.json")
        records = self.detail["records"]
        self.assertEqual({r["dimensions"]["budget"] for r in records}, {"short", "full"})
        self.assertEqual({r["dimensions"]["method"] for r in records}, set(data.ML_FULL_MODELS))
        self.assertEqual({r["dimensions"]["policy"] for r in records}, {"raw", "calibrated"})
        self.assertEqual({r["metric"] for r in records}, {
            "accuracy", "macro_f1", "coverage", "abstention_rate", "selective_accuracy",
            "selective_error", "confusion", "precision", "recall", "f1"})
        self.assertEqual(len([r for r in records if r["metric"] == "accuracy"]), 72)
        for row in records:
            if row["metric"] == "accuracy":
                self.assertLessEqual(row["low"], row["value"])
                self.assertLessEqual(row["value"], row["high"])

    def test_integrity_and_internal_metric_checks(self):
        self.assertEqual(len(list(data.records("ml_full", self.text))), len(self.detail["records"]))
        changed = json.loads(self.text)
        changed["results"]["short"]["conditions"]["id"]["models"]["centroid"]["raw"]["correct"] += 1
        changed.pop("sha256")
        digest = hashlib.sha256(json.dumps(changed, sort_keys=True, allow_nan=False, indent=2).encode()).hexdigest()
        with patch.object(data, "ML_FULL_SHA256", digest):
            with self.assertRaises(ValueError):
                list(data.ml_full_rows(json.dumps(dict(changed, sha256=digest))))
        with self.assertRaises(ValueError):
            list(data.ml_full_rows(self.text.replace('"sha256":', '"sha256":"bad", "unused":', 1)))

    def test_exports_are_versioned_and_aggregate_only(self):
        prefix = "/downloads/ml_full"
        exported = json.loads(self.routes[prefix+".json"])
        self.assertEqual(exported["dataset"], "synthetic_v6_1_full")
        self.assertEqual(exported["dataset_version"], "v6.1-full")
        self.assertEqual(exported["records"], self.detail["records"])
        self.assertNotIn("source_sha256", str(exported))
        self.assertNotIn("sha256", str(exported))
        self.assertEqual(len(self.routes[prefix+".csv"].splitlines()), len(self.detail["records"])+1)

    def test_frontend_defaults_to_full_benchmark_and_renders_filters(self):
        run = test_web.WebTests.javascript(self, "#ml_full")
        self.assertEqual(run('sections.find(([label])=>label==="ML")[1][0]'), "ml_robust")
        run("globalThis.panel=fullMlPanel("+json.dumps(self.detail["records"])+")")
        self.assertIn("macro F1", run("panel.text"))
        self.assertIn("whole-session bootstrap", run("panel.text"))
        self.assertIn("Nearest Centroid", run("panel.text"))
        self.assertIn("Logistic Regression", run("panel.text"))
        self.assertIn("Random Forest", run("panel.text"))
        self.assertIn("Statistical detector", run("panel.text"))
        self.assertIn("XGBoost", run("panel.text"))
        self.assertIn("Macro-F1 confidence intervals were not included", run("panel.text"))
        for name in ("Nearest Centroid · raw", "Logistic Regression · calibrated",
                     "Random Forest · raw", "XGBoost · calibrated", "Statistical detector · raw"):
            run('panel.find("select","Model variant").value='+json.dumps(name)+
                '; panel.find("select","Model variant").change()')
            self.assertIn(name+" · confusion counts", run("panel.text"))
        for budget in ("short", "full"):
            run(f'panel.find("select","Budget").value="{budget}"; panel.find("select","Budget").change()')
            for condition in data.ML_FULL_CONDITIONS:
                run(f'panel.find("select","Stress condition").value="{condition}"; panel.find("select","Stress condition").change()')
                text = run("panel.text")
                self.assertIn(condition.replace("_", " "), text)
                self.assertIn("confusion counts", text)


if __name__ == "__main__":
    unittest.main()
