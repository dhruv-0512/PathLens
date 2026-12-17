import json
import tempfile
import unittest
from math import comb, log
from pathlib import Path
from unittest.mock import patch

from pathlens import bench, replay
from pathlens.inference import Model, Observation, assess
from pathlens.lab import diamond, udp
from pathlens.simulation import routes
from pathlens.stats import fisher, upper_tail, wilson


class Pipeline(unittest.TestCase):
    def test_exact(self):
        self.assertAlmostEqual(fisher([1, 9], [11, 3]), .0027594561852200836)
        self.assertEqual(fisher([10, 0], [10, 0]), 1)
        self.assertAlmostEqual(wilson(0, 10)[1], .2775327998628892)
        for n in range(1, 15):
            for k in range(n+1):
                self.assertAlmostEqual(upper_tail(k, n, .25),
                                       sum(comb(n, i)*3**(n-i) for i in range(k, n+1))/4**n)

    def test_gain_by_enumeration(self):
        flows = routes(.1, "extended")
        model = Model(flows)
        model.update(Observation(flows[0], True, "probe"))
        prior = model.posterior()
        for f in flows:
            expected = 0
            for lost in (True, False):
                joint = {k: prior[k]*(p if lost else 1-p) for k, p in model.rates[f].items()}
                expected += sum(v*log(v/sum(joint.values())/prior[k]) for k, v in joint.items())
            self.assertAlmostEqual(model.gain(f, prior), expected)

    def test_same_mixture(self):
        a, b = routes(.5, "diamond")
        rows = [Observation(a, True, "bulk"), Observation(b, False, "probe")] * 20
        self.assertEqual(assess(rows)["label"], "class-dependent degradation")

    def test_refuse_host(self):
        with self.assertRaises(RuntimeError):
            udp.send(1, 2, 1, "00"*8, "host")
        with patch("os.path.samefile", return_value=False), self.assertRaises(RuntimeError):
            udp.receive(1, 2, 1, "00"*8, "pathlens-1234567890-b")

    def test_frozen_vote_scores(self):
        flows = routes(0, "diamond")
        model = Model(flows)
        old = model.predict()["vote"]["scores"]
        model.update(Observation(flows[0], True, "probe"))
        self.assertEqual(sum(old.values()), 0)

    def test_join(self):
        sent = [dict(p, tag="sample", start_ns=0) for p in udp.plans(1, 2, 1)]
        event = dict(sent[0], received_utc="fixture", received_ns=1_100_000_000)
        rows, counts = udp.join(sent, [event, event, dict(event, tag="previous")])
        self.assertEqual(counts, dict(duplicates=1, unmatched=1, late=1))
        self.assertEqual([r["lost"] for r in rows], [False, True])
        self.assertNotIn("lost", sent[0])

    def test_repeated_controls(self):
        data = {
            phase: [dict(sport=i, kind="probe", lost=(
                phase in ("block_"+branch, "repeat_"+branch)
                or (phase == "impaired" and i == 0 and j % 4 == 0)))
                    for i, branch in enumerate(("upper", "lower")) for j in range(20)]
            for phase in diamond.PHASES
        }
        self.assertTrue(diamond.analyze(data)["passed"])
        data["repeat_upper"][0]["lost"] = False
        self.assertFalse(diamond.analyze(data)["passed"])

    def test_replay_without_truth(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"sample"
            with patch("sys.argv", ["bench", str(root), "--suite", "all", "--trials", "1",
                                    "--budgets", "16", "40", "--failures", "2"]):
                bench.main()
            report = json.loads((root/"report.json").read_text())
            self.assertTrue(all("brier" not in row for row in report["localization"]))
            self.assertEqual(len(report["security"]), 9)
            for d in root.iterdir():
                if d.is_dir():
                    (d/"truth.json").unlink()
                    self.assertNotIn("faults", json.loads((d/"manifest.json").read_text()))
                    replay.verify(d)
            (root/"0-adaptive"/"observations.jsonl").write_text("")
            with self.assertRaisesRegex(ValueError, "Digest"):
                replay.verify(root/"0-adaptive")
