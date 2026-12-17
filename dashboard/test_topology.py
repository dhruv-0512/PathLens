import json
import tempfile
import unittest
from pathlib import Path

from dashboard import data, server


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        path = self.root / data.CATALOG["replay"][1]
        path.parent.mkdir(parents=True)
        hits = dict.fromkeys(data.METHODS, False)
        path.write_text(json.dumps(dict.fromkeys(("recorded", *data.POLICIES),
                                                 {"4": hits, "6": hits})))
        self.path = self.root / data.FROZEN["replay"]
        self.first = dict(upper=dict(sent=4, lost=1, mean_delay_ms=0, secret="ignored"),
                          lower=dict(sent=0, lost=0))
        self.last = dict(upper=dict(sent=5, lost=1), lower=dict(sent=1, lost=0))
        self.pred = dict.fromkeys(data.METHODS, dict(group_choice=None))

    def detail(self):
        series = {"6": dict(features=self.last, predictions=self.pred),
                  "4": dict(features=self.first, predictions=self.pred)}
        policies = dict.fromkeys(("recorded", *data.POLICIES), dict(snapshots=series))
        self.path.write_text(json.dumps(dict(source="measured-udp-retrospective", policies=policies)))
        body = server.snapshot(self.root)["/api/experiments/replay"]
        self.assertNotIn(b"secret", body)
        return json.loads(body)

    def test_order_and_missing_delay(self):
        points = self.detail()["checkpoints"]
        self.assertEqual([p["budget"] for p in points[:2]], [4, 6])
        self.assertEqual(points[0]["branches"]["upper"]["mean_delay_ms"], 0)
        self.assertIsNone(points[1]["branches"]["upper"]["mean_delay_ms"])
        self.assertIsNone(points[1]["groups"]["bayes"])

    def test_reject_inconsistent_series_keep_summary(self):
        for field, value in [("lost", 0), ("sent", 4), ("mean_delay_ms", -1),
                             ("mean_delay_ms", True), ("mean_delay_ms", "unknown")]:
            with self.subTest(field=field, value=value):
                self.last["upper"] = dict(sent=5, lost=1)
                self.last["upper"][field] = value
                detail = self.detail()
                self.assertEqual(detail["checkpoints"], [])
                self.assertEqual(detail["unavailable_series"], ["replay"])
                self.assertTrue(detail["records"])
