import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dashboard import data


class AdapterTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def put(self, name, content):
        path = self.root / data.CATALOG[name][1]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content))
        return path

    def get(self, name):
        report = data.load_dashboard(self.root)
        self.assertEqual(report["schema_version"], 1)
        json.dumps(report, allow_nan=False)
        return next(s for s in report["sources"] if s["id"] == name)

    def test_missing_and_unreadable(self):
        self.assertEqual(self.get("pilot")["status"], "missing")
        with patch.object(data.os, "open", side_effect=PermissionError("sensitive")):
            result = self.get("pilot")
        self.assertEqual(result["status"], "unreadable")
        self.assertNotIn("sensitive", str(result))

    def test_links_and_paths(self):
        (self.root / "docs").symlink_to(self.root)
        self.assertEqual(self.get("stage_a")["status"], "unreadable")
        with self.assertRaises(ValueError):
            data.read_report(self.root, "../report.json")

    def test_malformed(self):
        for text in ('{', '[]', '{"sent":2,"sent":1}', '{"sent":NaN}',
                     '{"sent":1e999}', ' '* (data.LIMIT + 1)):
            self.put("stage_a", text)
            self.assertEqual(self.get("stage_a")["status"], "invalid")
        for bad in (-1, True, 5, 1.5, "1"):
            self.put("stage_a", dict(sent=4, received=bad))
            self.assertEqual(self.get("stage_a")["status"], "invalid")

    def test_audit_partial_and_complete(self):
        doc = dict(sent=4, received=3, extra="<script>")
        self.put("stage_a", doc)
        result = self.get("stage_a")
        self.assertEqual(result["status"], "partial")
        self.assertNotIn("<script>", str(result))
        doc["diagnostic_queue_totals"] = dict(exposed=2, udp_lost=1)
        self.put("stage_a", doc)
        result = self.get("stage_a")
        self.assertEqual(result["status"], "available")
        self.assertEqual(result["evidence_kind"], "measured")
        self.assertEqual([r["value"] for r in result["records"]], [.75, .5])

    def test_deduplication(self):
        header = "condition,percent,lost,n,rate,low,high\n"
        row = "lower,12,1,4,.25,.1,.8\n"
        self.put("cells", header + row*2)
        self.assertEqual(len(self.get("cells")["records"]), 1)
        self.put("cells", header + row + "lower,12,2,4,.5,.1,.8\n")
        self.assertEqual(self.get("cells")["status"], "invalid")

    def test_pilot_and_replay(self):
        counts = dict(sent=dict(upper=4, lower=3), losses=dict(upper=1, lower=0))
        self.put("pilot", {"trial-0008": dict(target="ur", policies=dict.fromkeys(data.POLICIES, counts))})
        self.assertEqual(len(self.get("pilot")["records"]), 6)
        self.put("replay", dict.fromkeys(("recorded", *data.POLICIES),
                                         {"5": dict.fromkeys(data.METHODS, False)}))
        replay = self.get("replay")
        self.assertEqual(replay["status"], "available")
        self.assertEqual(replay["records"][0]["denominator"], 1)

    def test_exact_abstention_is_separate_from_calibration(self):
        estimate = dict(rate=0, low=0, high=.5, n=4)
        row = dict(method="bayes", policy="uniform", budget=8, correct=estimate,
                   abstain=estimate, exact=estimate,
                   calibration_decisions_only=[dict(accuracy=estimate)])
        doc = dict(source="live-udp-online", trials=4, metrics=[row])

        def scores():
            self.put("scores", doc)
            return self.get("scores")

        self.assertEqual([r["metric"] for r in scores()["records"]],
                         ["correct", "abstain", "exact"])
        row["exact_abstain"] = dict(rate=1, low=.5, high=1, n=4)
        self.assertEqual(scores()["records"][-1]["value"], 1)
        row["exact_abstain"]["n"] = 3
        self.assertEqual(scores()["status"], "partial")

    def test_scores_and_bounds(self):
        estimate = dict(rate=.5, low=.1, high=.9, n=4)
        row = dict(method="vote", policy="adaptive", budget=5,
                   correct=estimate, abstain=estimate, exact=estimate)
        doc = dict(source="live-udp-online", trials=4, metrics=[row])
        self.put("scores", doc)
        self.assertEqual(self.get("scores")["status"], "available")
        estimate["high"] = .4
        self.put("scores", doc)
        self.assertEqual(self.get("scores")["status"], "invalid")

    def test_security_table_denominator(self):
        lines = ["Counts out of 7 follow.", "",
                 "| Synthetic case | Excess | Bulk vs probe | Application vs probe |",
                 "|---|---|---|---|", "| Clean | 3 | 1 | 0 |"]
        self.put("security", "\n".join(lines))
        result = self.get("security")
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["records"][0]["value"], 3/7)

    def test_ml_denominators(self):
        self.put("ml", """## Short budget replay
| Policy | Decisions | Abstentions | Correct | Errors including abstentions | Wrong among decisions | Correct on common decisions |
|---|---|---|---|---|---|---|
| Forced centroid | 5/6 | 1/6 | 4/6 | 2/6 | 1/5 | 2/3 |
""")
        rows = self.get("ml")["records"]
        self.assertEqual([r["denominator"] for r in rows], [6, 6, 6, 6, 5, 3])

    def test_grouped_replay_and_sparse_full_budget(self):
        short = """Freeze before scoring historical sessions 4–5.
## Short budget replay
| Policy | Decisions | Abstentions | Correct | Errors including abstentions | Wrong among decisions | Correct on common decisions |
|---|---|---|---|---|---|---|
| Forced centroid | 6/6 | 0/6 | 5/6 | 1/6 | 1/6 | 3/4 |
| Detector paired with forced | 4/6 | 2/6 | 2/6 | 4/6 | 2/4 | 2/4 |
| Threshold centroid | 0/6 | 6/6 | 0/6 | 6/6 | 0/0 | 0/0 |
| Detector paired with threshold | 4/6 | 2/6 | 2/6 | 4/6 | 2/4 | 0/0 |

"""
        full = ("Full-budget forced and detector scores were 6/6 each. Thresholding\n"
                "abstained on 2/6 and both were correct on 4/4 common decisions.")
        self.put("ml", short + full)
        report = self.get("ml")
        self.assertEqual(report["status"], "available")
        self.assertEqual(report["test_sessions"], 2)
        rows = report["records"]
        self.assertTrue(all(r["denominator"] > 0 for r in rows))
        self.assertEqual([(r["metric"], r["denominator"]) for r in rows
                          if r["dimensions"]["budget"] == "full"],
                         [("correct", 6), ("correct", 6), ("abstain", 6),
                          ("common_correct", 4), ("common_correct", 4)])
        for suffix in ("", full.replace("4/4", "5/5"), full + full):
            self.put("ml", short.replace("4–5", "4–99") + suffix)
            result = self.get("ml")
            self.assertNotIn("test_sessions", result)
            self.assertEqual(len(result["records"]), 21)
        self.put("ml", short.replace("3/4", "3/3"))
        self.assertEqual(self.get("ml")["status"], "partial")
