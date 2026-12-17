import os
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from pathlens import lab


class LabTests(unittest.TestCase):
    def test_paths(self):
        commands = list(lab.setup("example"))
        a, router, b = lab.names("example")
        assert sum("veth" in c for c in commands) == 2
        assert [
            "ip",
            "-n",
            a,
            "route",
            "add",
            "10.77.2.0/24",
            "via",
            "10.77.1.1",
        ] in commands
        assert [
            "ip",
            "-n",
            b,
            "route",
            "add",
            "10.77.1.0/24",
            "via",
            "10.77.2.1",
        ] in commands
        assert commands[-1][3] == router
        assert all(c[1] in ("netns", "-n") for c in commands)
        assert lab.loss("example")[3] == router
        assert lab.loss("example")[-3:] == ["netem", "loss", "20%"]
        assert lab.probe("example", 200)[3] == a

    def test_total_loss(self):
        self.check_counts(0)

    def test_partial_loss(self):
        self.check_counts(161)

    def test_no_loss(self):
        self.check_counts(200)

    def check_counts(self, received):
        data = lab.parse(f"200 packets transmitted, {received} received, 0% packet loss")
        self.assertEqual(data["loss_rate"], (200 - received) / 200)

    def test_empty(self):
        self.assertRaises(ValueError, lab.parse, "")

    def test_zero_sent(self):
        self.assertRaises(ValueError, lab.parse, "0 packets transmitted, 0 received")

    def test_extra_replies(self):
        self.assertRaises(ValueError, lab.parse, "2 packets transmitted, 3 received")

    def test_rollback(self):
        existing = {"unrelated"}

        def fake(args):
            if args[1:3] == ["netns", "add"]:
                existing.add(args[3])
            elif args[1:3] == ["netns", "del"]:
                existing.remove(args[3])
            elif "veth" in args:
                raise RuntimeError("veth unavailable")

        with TemporaryDirectory() as tmp, patch.object(lab, "STATE", Path(tmp)/"state"), \
             patch.object(lab, "active", existing.copy), patch.object(lab, "run", fake):
            with self.assertRaisesRegex(RuntimeError, "veth"):
                lab.up()
            self.assertEqual(existing, {"unrelated"})
            self.assertFalse(lab.STATE.exists())

    @unittest.skipUnless(os.getenv("PATHLENS_LIVE") == "1", "opt-in Linux VM only")
    def test_live(self):
        import json
        from pathlens.lab.validate import validate

        report = validate()
        print(json.dumps(report, indent=2))
        assert report["passed"], report.get("error", report.get("samples"))
