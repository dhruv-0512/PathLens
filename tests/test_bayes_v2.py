import unittest

from pathlens.bayes_v2 import BayesV2, STATES
from pathlens.bayes_v2_score import calibration


def sample(upper, lower):
    model = BayesV2()
    for branch, (lost, sent) in zip(("upper", "lower"), (upper, lower)):
        for i in range(sent):
            model.update(branch, i < lost)
    return model.predict()


class BayesTests(unittest.TestCase):
    def test_empty_and_invalid(self):
        model = BayesV2()
        pred = model.predict()
        self.assertIsNone(pred["detection"])
        for state in STATES:
            self.assertAlmostEqual(pred["posterior"][state], pred["priors"][state])
        for priors in ({}, dict.fromkeys(STATES, .2),
                       dict(pred["priors"], healthy=float("nan")),
                       dict(healthy=0, shared=.5, upper=.25, lower=.25)):
            with self.assertRaises(ValueError):
                BayesV2(priors=priors)
        for args in [("shared", True), ("lower", 1)]:
            with self.assertRaises(ValueError):
                model.update(*args)

    def test_sparse_hand_likelihood(self):
        model = BayesV2(priors=dict.fromkeys(STATES, .25), base=.1, bad=.4)
        model.update("lower", True)
        pred = model.predict()
        for state, p in zip(STATES, (.1, .4, .1, .4)):
            self.assertAlmostEqual(pred["posterior"][state], p)
        self.assertEqual(pred["detection"], "fault")
        self.assertEqual(pred["localization_abstain"], "missing branch")
        self.assertIsNone(pred["group_choice"])
        self.assertEqual(pred["group_ties"], ["shared", "lower"])
        model.update("upper", False)
        self.assertAlmostEqual(model.predict()["posterior"]["lower"], .36 / (.09 + .24 + .06 + .36))

    def test_zero_loss_and_underflow(self):
        for n in (8, 10000):
            pred = sample((0, n), (0, n))
            self.assertEqual(pred["detection"], "healthy")
            self.assertIsNone(pred["group_choice"])
            self.assertAlmostEqual(sum(pred["group_given_fault"].values()), 1)
            self.assertAlmostEqual(sum(pred["posterior"].values()), 1)

    def test_ties(self):
        model = BayesV2(base=.25, bad=.75)
        model.update("upper", True)
        model.update("upper", False)
        self.assertIsNone(model.predict()["detection"])
        # Equal branch likelihood ratios below one, strong prior on fault.
        model = BayesV2(priors=dict(healthy=.1, shared=.3, upper=.3, lower=.3))
        for branch in ("upper", "lower"):
            for i in range(17):
                model.update(branch, i == 0)
        pred = model.predict()
        self.assertEqual(pred["detection"], "fault")
        self.assertEqual(pred["group_ties"], ["upper", "lower"])
        self.assertIsNone(pred["group_choice"])

    def test_locations(self):
        for group in STATES[1:]:
            pred = sample((0 if group == "lower" else 5, 20),
                          (0 if group == "upper" else 5, 20))
            self.assertEqual(pred["group_choice"], group)

    def test_calibration_includes_abstentions(self):
        pred = BayesV2().predict()
        report = calibration([(pred, "healthy"), (pred, "upper")])
        self.assertAlmostEqual(report["detection"]["brier"], .25)
        self.assertEqual(report["detection"]["bins"][0]["frequency"], .5)
        self.assertAlmostEqual(report["state_brier"], 2/3)
        self.assertEqual(report["location_given_fault"]["bins"][0]["count"], 3)
        self.assertIsNone(calibration([(pred, "healthy")])["location_given_fault"]["brier"])
