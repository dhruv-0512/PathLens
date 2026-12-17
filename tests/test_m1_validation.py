"""Offline M1 acceptance checks using fixtures for all network commands.

Run from the repository root with PYTHONPATH=src python -m unittest discover
-s tests -p test_m1_validation.py."""

import json
import signal
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from pathlens import lab
from pathlens.lab import validate as validation


class Acceptance(unittest.TestCase):
    def test_bounds(self):
        for losses in (0, 1, 59, 60, 80, 101, 102, 399, 400):
            samples = {k: dict(sent=400, lost=0) for k in validation.PHASES}
            samples["impaired"]["lost"] = losses
            self.assertEqual(validation.accepted(samples), 60 <= losses <= 101)
            for phase in validation.PHASES:
                samples[phase]["sent"] = 399
                self.assertFalse(validation.accepted(samples))
                samples[phase]["sent"] = 400

    def test_cleanup_continues(self):
        with patch.object(lab, "active", return_value={"a", "b", "other"}), \
             patch.object(lab, "run", side_effect=[RuntimeError("busy"), ""]) as run:
            with self.assertRaisesRegex(RuntimeError, "busy"):
                lab.cleanup(["a", "b"])
            self.assertEqual([c.args[0][-1] for c in run.call_args_list], ["b", "a"])

    def fixture(self, fault=None):
        existing = {"other"}
        impaired = False

        def fake(args, allowed=(0,)):
            nonlocal impaired
            if args[1:3] == ["netns", "add"]:
                existing.add(args[3])
            elif args[1:3] == ["netns", "del"]:
                existing.remove(args[3])
            elif "veth" in args and fault == "setup":
                raise RuntimeError("veth failed")
            elif "route" in args and "show" in args:
                i = 1 if args[3].endswith("host-a") else 2
                return json.dumps([dict(dst=f"10.77.{3-i}.0/24", dev="eth0",
                                        gateway=f"10.77.{i}.1")])
            elif "sysctl" in args and "-n" in args:
                return "0" if fault == "forwarding" else "1"
            elif "qdisc" in args:
                if "show" in args:
                    if impaired and fault != "queue":
                        return "qdisc netem 10: root refcnt 2 limit 1000 loss 20%"
                    return "qdisc noqueue 0: root refcnt 2"
                impaired = "replace" in args
            elif "ping" in args:
                if fault == "signal":
                    signal.raise_signal(signal.SIGTERM)
                return f"400 packets transmitted, {320 if impaired else 400} received"
            return ""

        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(lab, "STATE", Path(tmp) / "state"), \
             patch.object(lab, "active", existing.copy), \
             patch.object(validation, "active", existing.copy), \
             patch.object(validation, "locked", nullcontext), \
             patch.object(lab, "run", fake):
            report = validation.validate()
            self.assertEqual(existing, {"other"})
            self.assertFalse(lab.STATE.exists())
            return report

    def test_lifecycle(self):
        report = self.fixture()
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["samples"]["impaired"]["lost"], 80)

    def test_failure_cleanup(self):
        for fault in ("setup", "forwarding", "queue", "signal"):
            with self.subTest(fault=fault):
                report = self.fixture(fault)
                self.assertFalse(report["passed"])
                self.assertIn("error", report)
