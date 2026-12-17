"""Small synthetic fixtures only."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import confirmatory_dry_run as dry
from scripts import confirmatory_report as report
from pathlens.bayes_v2 import BayesV2
from pathlens.bayes_v2_score import calibration


class ReportTests(unittest.TestCase):
    def test_paired_and_holm(self):
        rows = []
        for state in ["upper"]*6 + ["lower", "shared"]:
            calls = {"a": {"m": {"group_choice": "upper"}},
                     "b": {"m": {"group_choice": None}}}
            rows.append((0, state, calls))
        score = report.paired(rows, ("a", "m"), ("b", "m"), True)
        self.assertEqual(score["difference"], 1/3)
        self.assertEqual(score["both_miss"], 2)
        self.assertEqual(score["p"], 2/64)
        family = {i: dict(p=p) for i, p in enumerate([.01, .011, .1, .2, .3, 1])}
        report.holm(family)
        self.assertEqual([round(r["holm_p"], 3) for r in family.values()],
                         [.06, .06, .4, .6, .6, 1])

    def test_session_resampling(self):
        result = report.uncertainty([1, 1, 1])
        self.assertEqual(result["percentile95"], [1, 1])
        self.assertEqual(result["sign_flip_p"], .25)
        self.assertEqual(report.uncertainty([-1, 1])["percentile95"], [-1, 1])
        self.assertIsNone(report.uncertainty([0]))

    def test_calibration_and_abstention(self):
        pred = BayesV2().predict()
        data = [(s, pred) for s in dry.STATES]
        study = report.calibration(data)
        prior = report.calibration(data, True)
        self.assertAlmostEqual(study["state_brier"], 5/6)
        self.assertAlmostEqual(prior["state_brier"], 2/3)
        self.assertAlmostEqual(study["detection_brier"], .25)
        self.assertAlmostEqual(study["location_given_fault_brier"], 2/3)
        self.assertEqual(len(study["bins"]["upper"]), 5)
        self.assertEqual(study["bins"]["upper"][1]["n"], 3)
        self.assertEqual(report.detection(data)["undecided"]["count"], 4)
        self.assertIsNone(report.localization(data)["conditional_accuracy"]["rate"])
        self.assertIsNone(report.calibration(data[1:], True))

    def test_mismatch_fixed_endpoints(self):
        model = BayesV2()
        for i in range(8):
            model.update("upper", i == 2)
        pred = model.predict()
        low, high = [report.sensitivity(pred, bad) for bad in report.RATES]
        self.assertNotEqual(low["posterior"], high["posterior"])
        self.assertEqual(low["sent"], high["sent"])
        self.assertEqual(pred["bad"], .25)
        self.assertIsNone(low["group_choice"])

    def test_partial_fixture(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)/"synthetic"
            seeds = dict(order=71401, endpoint=71402, policy=71403)
            dry.generate(root, seeds)
            builds, ledger = dry.schedule(seeds)
            for state in dry.STATES:
                b = next(b for b in builds if ledger[b["id"]]["condition"] == state)
                dry.attempt(root, b, dry.fixture(b["endpoint"], state))
            result = report.evaluate(root)
            json.dumps(result, allow_nan=False)
            self.assertTrue(result["synthetic"])
            self.assertEqual(len(result["exposures"]), 4)
            for exposure in result["exposures"].values():
                self.assertEqual(exposure["uniform"]["branches"]["8"]["sent"]["upper"], 4)
            self.assertEqual(len(result["failures"]), 476)
            for b in ("8", "16", "32", "64"):
                item = result["budgets"][b]
                self.assertEqual(item["primary"]["n"], 3)
                uniform = item["policies"]["uniform"]
                self.assertEqual(uniform["branches"]["upper"]["sent"], 2*int(b))
                self.assertEqual(uniform["healthy_detection"]["fault"]["n"], 1)
                self.assertEqual(len(uniform["methods"]), 6)
                self.assertEqual(set(item["assumed_bad"]), {"0.2", "0.3"})
                self.assertEqual("secondary" in item, b == "64")
            final = result["budgets"]["64"]
            self.assertIsNone(final["uncertainty"])
            self.assertEqual(len(final["secondary"]), 6)
            reference = dry.evaluate(root)
            self.assertEqual(final["bounds"], reference["bounds"])
            for key, value in reference["paired"].items():
                self.assertEqual(final["primary"][key], value)

    def test_conditional_fault_unit(self):
        pred = BayesV2().predict()
        pairs = [(pred, "healthy"), (pred, "upper")]
        standalone = calibration(pairs)["location_given_fault"]
        study = report.calibration([(y, p) for p, y in pairs])
        # Uniform conditional probabilities give (2/3)^2 + 2*(1/3)^2.
        self.assertAlmostEqual(standalone["brier"], 2/3)
        self.assertAlmostEqual(study["location_given_fault_brier"], 2/3)

    def test_empty_analysis(self):
        result = report.analyze([], "64")
        json.dumps(result, allow_nan=False)
        self.assertIsNone(result["primary"]["difference"])
        self.assertIsNone(result["primary"]["p"])
        self.assertEqual(result["bounds"], [-1, 1])
        self.assertEqual(len(result["secondary"]), 6)
        for item in result["secondary"].values():
            self.assertIsNone(item["holm_p"])
        self.assertEqual(result["status"], "inconclusive")
        self.assertIsNone(result["uncertainty"])

    def test_no_eligible_faults(self):
        for data in ([], [("healthy", BayesV2().predict())]):
            study = report.calibration(data)
            standalone = calibration((p, y) for y, p in data)
            for result in (standalone, study):
                json.dumps(result, allow_nan=False)
                location = result["location_given_fault"]
                self.assertEqual(location["excluded_healthy"], len(data))
                self.assertEqual(location["eligible"], 0)
                self.assertEqual(location["denominator"], 0)
                self.assertIsNone(location["brier"])
            self.assertIsNone(study["location_given_fault_brier"])
            self.assertIsNone(report.calibration(data, True))
            if not data:
                self.assertIsNone(study["state_brier"])
                self.assertIsNone(study["detection_brier"])

    def test_unequal_counts_and_prior_mass(self):
        # Conditional forecast (upper, lower, shared) = (.5, .25, .25).
        # Errors are 3/8 on upper and 7/8 on each other fault.
        pred = BayesV2(priors=dict(healthy=.5, upper=.25, lower=.125, shared=.125)).predict()
        data = [(y, pred) for y in ("healthy", "upper", "upper", "lower", "shared")]
        for result in (calibration((p, y) for y, p in data), report.calibration(data)):
            score = result["location_given_fault"]
            self.assertEqual(score["eligible"], 4)
            self.assertEqual(score["excluded_healthy"], 1)
            self.assertEqual(score["denominator"], 4)
            self.assertAlmostEqual(score["numerator"], 20/8)
            self.assertAlmostEqual(score["brier"], 5/8)
        prior = report.calibration(data, True)["location_given_fault"]
        self.assertAlmostEqual(prior["numerator"], 17/48)
        self.assertAlmostEqual(prior["denominator"], .5)
        self.assertAlmostEqual(prior["brier"], 17/24)

    def test_invalid_probabilities_and_truth(self):
        pred = BayesV2().predict()
        for y, p in [("unresolved", pred), ("upper", dict(pred, group_given_fault={})),
                     ("lower", dict(pred, fault_probability=float("nan")))]:
            with self.assertRaises(ValueError):
                calibration([(p, y)])
            with self.assertRaises(ValueError):
                report.calibration([(y, p)])

    def test_healthy_only_analysis(self):
        pred = BayesV2().predict()
        snapshots = {p: {m: pred for m in (*report.METHODS, "0.2", "0.3")}
                     for p in dry.POLICIES}
        result = report.analyze([(0, "healthy", snapshots)], "64")
        self.assertEqual(result["primary"]["n"], 0)
        self.assertEqual(result["status"], "inconclusive")
        self.assertIsNone(result["primary"]["p"])
        self.assertTrue(all(s["holm_p"] is None for s in result["secondary"].values()))
        self.assertEqual(result["policies"]["uniform"]["healthy_detection"]["undecided"]["n"], 1)

    def test_no_completed_builds(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)/"synthetic"
            dry.generate(root, dict(order=71401, endpoint=71402, policy=71403))
            result = report.evaluate(root)
            json.dumps(result, allow_nan=False)
            self.assertEqual(len(result["failures"]), 480)
            for item in result["budgets"].values():
                self.assertEqual(item["status"], "inconclusive")
                self.assertEqual(item["primary"]["n"], 0)
                self.assertIsNone(item["policies"]["uniform"]["calibration"]["state_brier"])

    def test_abstention_and_resolved_forecasts_share_denominator(self):
        model = BayesV2()
        model.update("upper", True)
        missing = model.predict()
        model.update("lower", False)
        resolved = model.predict()
        self.assertIsNone(missing["group_choice"])
        self.assertEqual(resolved["group_choice"], "upper")
        pairs = [(missing, "upper"), (resolved, "upper")]
        scores = calibration(pairs)["location_given_fault"]
        self.assertEqual(scores["eligible"], 2)
        self.assertEqual(scores["denominator"], 2)
        self.assertEqual(scores["brier"], report.calibration(
            [(y, p) for p, y in pairs])["location_given_fault_brier"])
        loc = report.localization([(y, p) for p, y in pairs])
        self.assertEqual(loc["group_hit"]["rate"], .5)
        self.assertEqual(loc["conditional_accuracy"]["rate"], 1)

    def test_incomplete_holm_family(self):
        family = {"a": dict(p=.01), "b": dict(p=None)}
        report.holm(family)
        self.assertTrue(all(item["holm_p"] is None for item in family.values()))
