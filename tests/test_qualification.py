"""Fixture-only qualification with no subprocesses."""
import json
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pathlens.lab import qualification as q


class QualificationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.active = {}
        self.drift = self.fail_measure = self.extra = False
        self.nodes = {r: r for r in "aud"}

        @contextmanager
        def topology(root, manifest):
            try:
                yield self.nodes, lambda: None
            finally:
                manifest["cleaned"] = True

        self.enterContext(patch.multiple(q, topology=topology, run=self.command,
                                         measure=self.measure))

    def command(self, cmd):
        key = (cmd[3], cmd[cmd.index("dev")+1])
        self.assertIn(key, q.EGRESS.values())
        if "add" in cmd:
            self.assertFalse(self.active)
            self.active[key] = [cmd[-1], 0, 0]
        elif "del" in cmd:
            self.active.pop(key)
        else:
            if key not in self.active:
                line = "qdisc noqueue 0: root refcnt 2"
                if "-s" in cmd:
                    line += "\n Sent 0 bytes 0 pkt (dropped 0, overlimits 0 requeues 0)"
                return line
            rate, sent, lost = self.active[key]
            line = f"qdisc netem 8001: root refcnt 2 limit 1000 loss {rate}"
            if "-s" in cmd:
                line += f"\n Sent 100 bytes {sent} pkt (dropped {lost}, overlimits 0 requeues 0)"
            return line

    def measure(self, n, options, root, phase):
        if self.fail_measure and phase == "diagnostic":
            raise RuntimeError("fixture failure")
        seed, count, repeats = map(int, options[:3])
        rows = q.plans(seed, count, repeats)
        upper = {p["sport"] for p in q.plans(seed, 32, 1)[:10]}
        ports = json.loads(options[4]) if len(options) > 4 else None
        for i, row in enumerate(rows):
            if ports:
                row["sport"] = ports[i]
            up = (row["sport"] in upper) ^ (self.drift and phase.startswith("post"))
            affected = ("a", "tol") in self.active or ("u" if up else "d", "tor") in self.active
            lost = affected and (not ports or i < 64)
            if affected:
                next(iter(self.active.values()))[2 if lost else 1] += 1
            row.update(tag=options[3], lost=lost)
        if ports and self.extra:
            self.active["d", "tor"][2] += 1
        return rows, dict(duplicates=0, unmatched=0, late=0)

    def test_matrix(self):
        cells = q.schedule(1, 2)
        self.assertEqual(len(cells), 26)
        for i, cell in enumerate(cells):
            root = self.root/str(i)
            q.attempt(root, **cell)
            report = json.loads((root/"report.json").read_text())
            data = json.loads((root/"endpoints.json").read_text())
            self.assertTrue(report["stable"] and report["cleaned"])
            for b, stats in data["branches"].items():
                self.assertEqual(stats["sent"], 256)
                self.assertEqual(stats["lost"], 32 if cell["condition"] in (b, "shared") else 0)
            if cell["condition"] == "shared":
                self.assertAlmostEqual(data["adjacent_pair_correlation"], 1)
                self.assertEqual(report["accounting"]["exposed"], 512)
            self.assertFalse(self.active)

    def test_lower(self):
        self.extra = True
        root = self.root/"lower"
        q.attempt(root, 1, "lower", 25)
        report = json.loads((root/"report.json").read_text())
        self.assertEqual(report["status"], "complete")
        self.assertEqual(report["accounting"]["excess_drops"], 1)
        self.assertIn("Queue and endpoint counts differ", report["review"])
        self.assertNotIn("Sent ", (root/"queue-config.json").read_text())
        self.assertIn("Sent ", (root/"queue-stats.json").read_text())

    def test_failure(self):
        self.fail_measure = True
        root = self.root/"failed"
        with self.assertRaisesRegex(RuntimeError, "fixture failure"):
            q.attempt(root, 1, "shared", 10)
        self.assertFalse(self.active)
        self.assertEqual(json.loads((root/"report.json").read_text())["status"], "failed")
        self.assertEqual(json.loads((root/"queue-config.json").read_text())[-1]["stage"], "cleared")

    def test_drift(self):
        self.drift = True
        with self.assertRaisesRegex(ValueError, "drift"):
            q.attempt(self.root/"drift", 1, "healthy", 0)

    def test_recovery_and_join_failures(self):
        for bad in ("recovery", "diagnostic"):
            def broken(*args):
                rows, diag = self.measure(*args)
                if args[-1] == bad:
                    if bad == "recovery":
                        rows[0]["lost"] = True
                    else:
                        diag["duplicates"] = 1
                return rows, diag

            with patch.object(q, "measure", broken), self.assertRaises(ValueError):
                q.attempt(self.root/bad, 2, "upper", 5)
            self.assertFalse(self.active)

    def test_dry_run(self):
        with patch("sys.argv", ["qualification", "--dry-run"]), patch("builtins.print") as out, \
             patch.object(q, "attempt") as attempt:
            q.main()
            attempt.assert_not_called()
            plan = json.loads(out.call_args.args[0])
            self.assertEqual(len(plan["attempts"]), 39)
            self.assertIn("recovery", plan["phases"])

    def test_wrong_queue(self):
        for text, expected in [("fixture", 0), ("qdisc netem 1: root loss 5%", 0),
                               ("qdisc netem 1: root loss 5%", 10),
                               ("qdisc netem 1: root loss 5%", 5)]:
            with self.assertRaises(ValueError):
                q.readback(text, expected)

    def test_clean_queue_requires_complete_statistics(self):
        clean = "qdisc noqueue 0: root refcnt 2"
        stats = "\n Sent 10 bytes 1 pkt (dropped 0, overlimits 0 requeues 0)"
        self.assertEqual(q.readback(clean+stats, 0), (1, 0))
        for bad in (clean, clean+" junk", clean+" junk"+stats, clean+stats+stats,
                    clean+stats[:-1], clean+stats.replace("bytes", "bits")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                q.readback(bad, 0)

    def test_active_continuity_and_reset(self):
        for defect in ("handle", "bytes", "packets", "drops"):
            samples = 0

            def command(args):
                nonlocal samples
                line = self.command(args)
                if line and line.startswith("qdisc netem"):
                    samples += 1
                    if defect == "handle" and samples > 2:
                        return line.replace("8001:", "8002:")
                    if samples == 2:
                        old, new = {"bytes": ("100 bytes", "101 bytes"),
                                    "packets": ("0 pkt", "1 pkt"),
                                    "drops": ("dropped 0", "dropped 1"),
                                    "handle": ("8001:", "8001:")}[defect]
                        return line.replace(old, new)
                return line

            stats = []
            with self.subTest(defect=defect), patch.object(q, "run", command), \
                    self.assertRaisesRegex(ValueError, "regressed"):
                with q.window(self.nodes, "fixture", "upper", 25, [], stats):
                    pass
            self.assertFalse(self.active)
            self.assertEqual(stats[-1]["stage"], "cleared")

    def test_clear_failure_propagates(self):
        def command(args):
            if "del" in args:
                raise RuntimeError("fixture reset failed")
            return self.command(args)

        with patch.object(q, "run", command), self.assertRaisesRegex(RuntimeError, "reset failed"):
            with q.window(self.nodes, "fixture", "upper", 25, [], []):
                pass
        self.assertTrue(self.active)
