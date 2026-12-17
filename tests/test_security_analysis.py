import unittest

from scripts import security_analysis as s


class EndpointControls(unittest.TestCase):
    def test_same_evidence(self):
        self.assertEqual(list(s.endpoints("class_dependent", 1)),
                         list(s.endpoints("benign_qos", 1)))

    def test_matching(self):
        rows = list(s.endpoints("clean", 2))
        with self.assertRaises(ValueError):
            s.analyze([r for r in rows if r[:2] != ("lower", "probe")])
        with self.assertRaises(ValueError):
            s.analyze([(*rows[0], "truth")])

    def test_route_confounding(self):
        rows = []
        for path in s.PATHS:
            for kind in s.KINDS:
                n = 400 if (path == "upper") == (kind == "probe") else 100
                rows.extend((path, kind, path == "lower" and i % 2 == 0)
                            for i in range(n))
        def pooled(kind):
            losses = sum(x for _, k, x in rows if k == kind)
            return losses, 500-losses
        self.assertLess(s.fisher(pooled("probe"), pooled("application")), .001)
        for result in s.analyze(rows).values():
            for kind in ("application", "bulk"):
                self.assertEqual(result["tests"][kind]["p"], 1)
                self.assertEqual(result["tests"][kind]["minus_probe"], 0)

    def test_family_and_signals(self):
        self.assertEqual(s.FAMILY, 36)
        self.assertFalse(s.test_result(.002)["alarm"])
        self.assertTrue(s.test_result(.001)["alarm"])
        for kinds, expected in [((), set()), (s.KINDS, {"excess"}),
                                (("bulk",), {"excess", "bulk"}),
                                (("application",), {"excess", "application"})]:
            rows = ((p, k, k in kinds and i < 60)
                    for p in s.PATHS for k in s.KINDS for i in range(100))
            for result in s.analyze(rows).values():
                tests = result["tests"]
                self.assertEqual({k for k, t in tests.items() if t["alarm"]}, expected)
                self.assertIn("wilson95", result["cells"]["probe"])
