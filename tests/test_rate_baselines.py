"""Synthetic diagnostic prefixes only."""
import unittest

from pathlens.rate_baselines import RateBaselines


def sample(upper, lower):
    model = RateBaselines()
    for branch, (losses, sent) in zip(("upper", "lower"), (upper, lower)):
        for i in range(sent):
            model.update(branch, i < losses)
    return model.predict()


METHODS = ("path_rate_v1", "weighted_ls_v1")


class RateTests(unittest.TestCase):
    def test_input_and_prefixes(self):
        model = RateBaselines()
        for args in [("shared", True), ("upper", 1)]:
            with self.assertRaises(ValueError):
                model.update(*args)
        empty = model.predict()
        model.update("lower", True)
        sparse = model.predict()
        model.update("upper", False)
        self.assertIsNone(sparse["rates"]["upper"])
        self.assertEqual(sparse["sent"]["upper"], 0)
        for method in METHODS:
            self.assertEqual(model.predict()[method]["group_choice"], "lower")
            for pred, reason in [(empty, "no observations"), (sparse, "missing branch"),
                                 (sample((0, 2), (0, 7)), "no losses")]:
                self.assertIsNone(pred[method]["group_choice"])
                self.assertEqual(pred[method]["localization_abstain"], reason)

    def test_successes_change_location(self):
        for upper, lower, expected in [(4, 4, "shared"), (10, 4, "lower"), (4, 10, "upper")]:
            pred = sample((1, upper), (1, lower))
            for method in METHODS:
                self.assertEqual(pred[method]["group_choice"], expected)

    def test_weighting(self):
        # Both rates below threshold. The smaller sample costs less to
        # explain as impaired even though its observed rate is lower.
        pred = sample((10, 100), (0, 4))
        self.assertEqual(pred["path_rate_v1"]["localization_abstain"], "below threshold")
        fit = pred["weighted_ls_v1"]
        self.assertEqual(fit["group_choice"], "lower")
        for group, error in dict(shared=2.5, upper=2.2501, lower=1.1525).items():
            self.assertAlmostEqual(fit["weighted_sse"][group], error)

    def test_ties(self):
        fit = sample((1, 10), (1, 10))["weighted_ls_v1"]
        self.assertEqual(fit["group_ties"], ["upper", "lower"])
        self.assertIsNone(fit["group_choice"])
        for lower, ties in [((1, 4), ["shared", "lower"]),
                            ((51, 400), ["shared", "upper", "lower"])]:
            pred = sample((51, 400), lower)
            for method in METHODS:
                self.assertEqual(pred[method]["group_ties"], ties)
                self.assertIsNone(pred[method]["group_choice"])
        rule = sample((51, 400), (0, 4))["path_rate_v1"]
        self.assertEqual(rule["localization_abstain"], "threshold tie")
        self.assertIsNone(rule["group_choice"])
