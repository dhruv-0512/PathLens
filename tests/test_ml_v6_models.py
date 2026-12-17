import unittest
from math import isclose

from pathlens.ml_v6 import models as m
from pathlens.ml_v6.evaluation import metrics, common_decisions

A, B, C, D, E = m.LABELS
U = m.ABSTAIN


class Evaluation(unittest.TestCase):
    def test_counts(self):
        r = metrics([A,A,B,B,C,D,E], [A,B,B,U,C,D,E])
        self.assertEqual(r["confusion"][B][U], 1)
        self.assertEqual(r["per_class"][A]["precision"], 1)
        self.assertEqual(r["per_class"][A]["recall"], .5)
        self.assertEqual(r["per_class"][B]["precision"], .5)
        self.assertAlmostEqual(r["macro_f1"], (2/3 + .5 + 3)/5)
        self.assertEqual(r["accuracy"], 5/7)
        self.assertEqual(r["coverage"], 6/7)
        self.assertEqual(r["abstentions"], 1)
        self.assertEqual(r["wrong_decisions"], 1)
        self.assertEqual(r["selective_error"], 1/6)
        self.assertEqual(r["selective_accuracy"], 5/6)

    def test_overlap(self):
        r = common_decisions([A,B,C], [U,B,C], [A,A,U])
        self.assertEqual(r["common"], 1)
        self.assertEqual(r["left"]["accuracy"], 1)
        self.assertEqual(r["right"]["accuracy"], 0)
        self.assertIsNone(metrics([A], [U])["selective_error"])
        self.assertIsNone(metrics([], [])["accuracy"])
        with self.assertRaises(ValueError):
            metrics([A], [])

    def test_threshold(self):
        self.assertEqual(m.calibrate([1,2,2,3], 2)["accepted"], 3)
        self.assertEqual(m.calibrate([1], 0)["accepted"], 0)


class Models(unittest.TestCase):
    def test_softmax(self):
        self.assertEqual(m.softmax([10000,10000,-10000]), [.5,.5,0])
        self.assertTrue(isclose(sum(m.softmax([-2000,-2001])), 1))

    def test_training(self):
        for budget in ("short", "full"):
            suite = m.train(budget, [1000], [1040])
            rows = [r for r in m.trials("train", [1000]) if r.budget == budget]
            self.assertEqual(suite.centroid, m.lp.fit((r.x,r.label) for r in rows))
            raw = suite.predict(rows, calibrated=False)
            self.assertEqual(raw["centroid"], [suite.centroid.predict(r.x) for r in rows])
            self.assertEqual(raw["statistical"], [m.lp.statistical(r.rows) for r in rows])
            self.assertEqual(raw["logistic"], [r.label for r in rows])
            self.assertEqual(set(raw) | set(suite.unavailable),
                             {"statistical","centroid","logistic","random_forest","xgboost"})
            dev = [r for r in m.trials("development", [1040]) if r.budget == budget]
            predictions = suite.predict(dev)
            for name, info in suite.calibration.items():
                self.assertEqual(info["accepted"], 10-predictions[name].count(U))
                self.assertEqual(info["detector"], 10-predictions["statistical"].count(U))

    def test_split(self):
        for train, dev in [([1040],[1041]), ([1000],[1050])]:
            with self.assertRaises(ValueError):
                m.train("short", train, dev)
