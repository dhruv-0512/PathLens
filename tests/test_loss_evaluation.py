import json
import unittest
from unittest.mock import patch

from scripts import loss_evaluation as ev, loss_patterns as lp, security_analysis as security


class Evaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = ev.report()
        json.dumps(cls.report, allow_nan=False)

    def test_session_and_draw_overlap(self):
        ev.check_groups(lp.TRAIN, ev.DEV, lp.TEST, ev.STRESS)
        for groups in [([0], [0]), ([1, 1],)]:
            with self.assertRaises(ValueError):
                ev.check_groups(*groups)
        with patch.object(lp, "seeds", return_value=[42]):
            with self.assertRaises(ValueError):
                ev.check_groups([0], [1])

    def test_fit_and_calibration_sources(self):
        original = lp.trials
        calls = []

        def track(group):
            calls.append(list(group))
            return original(group)

        with patch.object(lp, "trials", side_effect=track), patch.object(
                ev, "stress_trials", return_value=[]), patch.object(lp, "TEST", []):
            isolated = ev.report()
        self.assertEqual(calls, [list(lp.TRAIN), list(ev.DEV)])
        self.assertEqual(isolated["calibration"], self.report["calibration"])
        self.assertEqual(isolated["calibration"]["first32_per_cell"]["eligible"], 100)

    def test_common_is_row_intersection(self):
        rows = [(1, "bulk", "bulk", ev.ABSTAIN),
                (2, "bulk", ev.ABSTAIN, "bulk")]
        result = ev.compare(rows)
        self.assertEqual(result["common_fraction"], 0)
        for m in result["common_decisions"].values():
            self.assertIsNone(m["selective_accuracy"])
            self.assertIsNone(m["error_rate"])
        self.assertEqual(ev.paired_interval(rows), [-1, 1])
        balanced = [(s, *r[1:]) for s in (1, 2) for r in rows]
        self.assertEqual(ev.paired_interval(balanced), [0, 0])
        self.assertIsNone(ev.paired_interval(rows[:1]))

    def test_historical_and_threshold(self):
        results = self.report["comparisons"]
        short = results["first32_per_cell"]
        for policy, expected in [("forced", (198, 200, 189, 187, 132)),
                                 ("threshold", (193, 195, 184, 182, 127))]:
            all_rows = short[policy]["all_eligible"]
            a, b = all_rows["centroid"], all_rows["statistical"]
            self.assertEqual((b["correct"], b["errors"], b["abstentions"],
                              b["wrong_decisions"]), (132, 68, 11, 57))
            self.assertEqual(b["selective_accuracy"], 132/189)
            self.assertEqual(b["coverage"], 189/200)
            common = short[policy]["common_decisions"]
            c, d = common["centroid"], common["statistical"]
            self.assertEqual((a["correct"], a["decisions"], c["eligible"],
                              c["correct"], d["correct"]), expected)
            self.assertEqual(d["eligible"], c["eligible"])
        for m in results["full"]["forced"]["all_eligible"].values():
            self.assertEqual((m["correct"], m["eligible"]), (200, 200))

    def test_stress(self):
        for name, hits in [("weak_bulk", (1, 0)), ("baseline_drift", (16, 10)),
                           ("allocation_shift", (13, 16)), ("burst_clean", (16, 16))]:
            result = self.report["comparisons"][name]["threshold"]
            self.assertEqual(result["sessions"], 8)
            for method, n in zip(("centroid", "statistical"), hits):
                m = result["all_eligible"][method]
                self.assertEqual((m["eligible"], m["correct"]), (16, n))
        self.assertEqual(self.report["burst_clean_alarms"]["eligible"], 16)
        for name, n in [("upper_only", 0), ("dual_gap", 3), ("mixed", 8)]:
            counts = self.report["unknown_known_calls"][name]
            self.assertEqual(counts["forced_known"], 16)
            self.assertEqual(counts["threshold_known"], n)
            self.assertEqual(counts["threshold_abstentions"], 16-n)

    def test_path_alarm_types(self):
        cases = security.report()["cases"]
        for name, expected in [("route_mix", [(0, 0, 0), (100, 0, 0)]),
                               ("benign_qos", [(100, 100, 0)] * 2)]:
            self.assertEqual(cases[name]["trials"], 100)
            for path, counts in zip(security.PATHS, expected):
                alarms = cases[name]["alarms_by_path"][path]
                self.assertEqual(tuple(alarms[k] for k in ("excess", "bulk", "application")),
                                 counts)
        self.assertEqual(cases["benign_qos"], cases["class_dependent"])
