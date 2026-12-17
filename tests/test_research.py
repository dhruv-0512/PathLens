from dataclasses import asdict
import unittest
from pathlens.inference import Flow, Model, Observation, assess
from pathlens.simulation import routes
from pathlens.lab import diamond, udp
from pathlens.evaluation import interval


class ResearchTests(unittest.TestCase):
    def test_route_scope(self):
        n = diamond.nodes("preview")
        commands = list(diamond.setup(n))
        assert sum("veth" in c for c in commands) == 6
        assert sum("net.ipv4.ip_forward=1" in c for c in commands) == 4
        assert all(c[:2] == ["ip", "-n"] or c[:2] == ["ip", "netns"] for c in commands)
        assert commands[-1].count("nexthop") == 2
        assert diamond.queue(n, "u", 25)[3] == n["u"]

    def test_plan(self):
        a = udp.plans(42, 8, 5)
        assert a == udp.plans(42, 8, 5)
        assert len({p["sport"] for p in a}) == 8
        assert a[0]["sport"] == a[8]["sport"]

    def test_calibration(self):
        data = {
            phase: [
                dict(sport=i, kind="probe", lost=(phase in dropped))
                for i, dropped in enumerate(
                    [
                        {"block_upper", "impaired"},
                        {"block_lower"},
                        {"block_upper", "block_lower"},
                    ]
                )
            ]
            for phase in diamond.PHASES
        }
        result = diamond.analyze(data)
        assert result["diverse"] and result["labels"][2] == "unknown"
        assert result["loss"] == dict(upper=1, lower=0, unknown=0)

    def test_invalid_distribution(self):
        with self.assertRaises(ValueError):
            Flow("broken", ((("a",), 0.7),))

    def test_marginal(self):
        flows = routes(0.25, "diamond")
        model = Model(flows)
        self.assertAlmostEqual(model.rates[flows[0]]["lu"], 0.25 * 0.75 + 0.005 * 0.25)
        assert model.predict()["bayes"]["abstain"] == "no losses"
        for _ in range(80):
            model.update(Observation(flows[0], True, "probe"))
            model.update(Observation(flows[1], False, "probe"))
        self.assertAlmostEqual(sum(model.posterior().values()), 1)
        assert model.posterior()["lu"] == model.posterior()["ur"]

    def test_identifiable(self):
        flows = routes(0, "extended")
        model = Model(flows)
        for f in flows:
            for i in range(100):
                model.update(Observation(f, bool(f.exposure("lu") and i % 4 == 0), "probe"))
        assert model.posterior()["lu"] > 0.99
        assert "faults" not in asdict(Observation(flows[0], True, "probe"))

    def test_gain(self):
        a = Flow("common", ((("a", "b"), 1.0),))
        b = Flow("specific", ((("a",), 1.0),))
        m = Model([a, b])
        self.assertAlmostEqual(m.gain(a, m.posterior()), 0)
        assert m.gain(b, m.posterior()) > 0

    def test_selective_bulk(self):
        self.check_selectivity("bulk", "class-dependent degradation")

    def test_selective_application(self):
        self.check_selectivity("application", "probe/application inconsistency")

    def check_selectivity(self, k, label):
        f = routes(0, "diamond")[0]
        rows = [Observation(f, True, k), Observation(f, False, "probe")] * 40
        assert assess(rows)["label"] == label

    def test_unmatched(self):
        f, g = routes(0, "diamond")
        rows = [Observation(f, True, "bulk"), Observation(g, False, "probe")] * 40
        assert assess(rows)["label"] == "insufficient evidence"

    def test_interval(self):
        assert interval([True, False])["rate"] == 0.5
