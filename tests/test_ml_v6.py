import unittest
from collections import Counter
from unittest.mock import patch

from scripts import loss_patterns as lp
from pathlens import ml_v6 as ml


class GroupedFixtures(unittest.TestCase):
    def test_manifest(self):
        ml.validate_groups(ml.TRAIN, ml.DEV, ml.HELD)
        seeds = [seed for s in (*ml.TRAIN, *ml.DEV, *ml.HELD)
                 for seed in ml.seeds(s)]
        self.assertEqual(seeds, list(range(900000, 900260)))
        self.assertTrue(set(seeds).isdisjoint(
            seed for s in range(78) for seed in lp.seeds(s)))
        self.assertEqual(Counter(map(ml.condition, ml.HELD)),
                         dict(id=20, weak=20, burst=20, route_mix=20))

    def test_fail_before_first_row(self):
        for bad in ([], [1000, 1000], [1000, 1040], [1050], [40],
                    [True], [1000.0], [-1], [1130]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                next(ml.trials("train", bad))
        with self.assertRaises(ValueError):
            next(ml.trials("test"))
        for pair in ((900000, 900000), (73080, 900001)):
            with patch.object(ml, "seeds", return_value=pair), self.assertRaises(ValueError):
                ml.validate_groups([1000], [], [])

    def test_replay_and_inputs(self):
        for split, s in (("train", 1000), ("development", 1040)):
            batch = list(ml.trials(split, [s]))
            self.assertEqual(batch, list(ml.trials(split, [s])))
            self.assertEqual(len(batch), 20)
            self.assertEqual({(t.seed, t.label, t.budget) for t in batch},
                             {(seed, y, b) for seed in ml.seeds(s)
                              for y in lp.LABELS for b in ("short", "full")})
            for t in batch:
                self.assertEqual(t.x, lp.features(t.rows))
                self.assertEqual(len(t.x), 6)
                self.assertTrue(all(0 <= x <= 1 for x in t.x))
                self.assertEqual((t.session, t.condition), (s, "id"))

    def test_fixture_profiles_and_prefixes(self):
        # Unit-only draw outside every experiment.
        def fixture(case):
            return {(y, b): rows for y, b, rows in ml._paired(case, 42)}

        normal = fixture("id")
        for case in ("id", "weak", "burst", "route_mix"):
            pairs = fixture(case)
            for y in lp.LABELS:
                short, full = pairs[y, "short"], pairs[y, "full"]
                self.assertEqual((len(short), len(full)), (192, 1536))
                for p, k in lp.CELLS:
                    def cell(rows):
                        return [v for a, b, v in rows if (a, b) == (p, k)]
                    n = 256
                    if case == "route_mix":
                        n = 448 if (p == "upper") == (k == "probe") else 64
                    self.assertEqual(len(cell(full)), n)
                    self.assertEqual(cell(short), cell(full)[:n // 8])
                    high = y in ("both_paths", k) or (y == "lower_only" and p == "lower")
                    ref = "both_paths" if high else "baseline"
                    self.assertEqual(cell(full), cell(pairs[ref, "full"]))
            if case == "weak":
                self.assertLess(sum(lp.features(pairs["both_paths", "full"])),
                                sum(lp.features(normal["both_paths", "full"])))
            if case == "burst":
                values = [v for _, _, v, _ in ml._uniforms(case, 42)]
                self.assertGreater(sum(a == b for a, b in zip(values, values[1:])), 1000)
