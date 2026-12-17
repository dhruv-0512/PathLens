import unittest
from collections import Counter

from scripts import loss_patterns as lp


class LossPatterns(unittest.TestCase):
    def test_grouping(self):
        self.assertTrue(set(lp.TRAIN).isdisjoint(lp.TEST))
        seeds = [s for group in (*lp.TRAIN, *lp.TEST) for s in lp.seeds(group)]
        self.assertEqual(len(seeds), len(set(seeds)))
        counts = Counter((b, y) for b, _, y in lp.trials([0]))
        self.assertEqual(counts, {(b, y): 2 for b in ("first32_per_cell", "full")
                                  for y in lp.LABELS})

    def test_endpoint_boundary(self):
        rows = [(p, k, i == 1) for i, (p, k) in enumerate(lp.CELLS)]
        self.assertEqual(lp.features(rows + rows[:2]), (0, 1, 0, 0, 0, 0))
        for bad in (rows[:-1], rows + [("upper", "probe", False, "id")],
                    rows + [("lower", "queue", True)]):
            with self.assertRaises(ValueError):
                lp.features(bad)

    def test_training_only(self):
        model = lp.fit(((i / 4, 0), y) for i, y in enumerate(lp.LABELS))
        self.assertEqual(model.center, (.5, 0))
        self.assertAlmostEqual(model.scale[0], .125 ** .5)
        self.assertEqual(model.scale[1], 1)
        self.assertEqual(model.predict((.99, 1)), lp.LABELS[-1])
        self.assertEqual(model.center, (.5, 0))

    def test_statistical_mapping(self):
        for case, label in lp.PATTERNS.items():
            self.assertEqual(lp.statistical(lp.endpoints(case, 1)), label)
        rows = [(p, k, k != "probe") for p, k in lp.CELLS for _ in range(32)]
        self.assertEqual(lp.statistical(rows), "unresolved")
        counts = Counter((y, y) for y in lp.LABELS)
        counts["bulk", "unresolved"] += 1
        self.assertEqual(lp.metrics(counts)["accuracy"], 5 / 6)
        self.assertEqual(lp.metrics(counts)["recall"]["bulk"], .5)

    def test_test_support(self):
        for pair in lp.report()["test"].values():
            for result in pair.values():
                self.assertEqual(result["n"], 200)
                for row in result["actual_by_prediction"].values():
                    self.assertEqual(sum(row.values()), 40)
