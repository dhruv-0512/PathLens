"""No live backend. Only generated schedules and synthetic endpoints."""
import json
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import confirmatory_dry_run as dry


class BalancedFixture(unittest.TestCase):
    def setUp(self):
        self.seeds = dict(order=912311, endpoint=912312, policy=912313)
        self.builds, self.ledger = dry.schedule(self.seeds)

    def test_balance_and_streams(self):
        dry.validate(self.builds, self.ledger, self.seeds)
        changed, _ = dry.schedule(dict(self.seeds, order=88))
        self.assertNotEqual(changed, self.builds)
        for a, b in zip(changed, self.builds):
            self.assertEqual((a["endpoint"], a["policy"]), (b["endpoint"], b["policy"]))
        for session in range(12):
            for state in dry.STATES:
                rows = [b["order"] for b in self.builds if b["session"] == session
                        and self.ledger[b["id"]]["condition"] == state]
                self.assertEqual(len(rows), 10)
                for column in zip(*rows):
                    self.assertEqual(Counter(column), Counter(dry.POLICIES*2))
                adjacent = Counter(pair for r in rows for pair in zip(r, r[1:]))
                self.assertEqual(len(adjacent), 20)
                self.assertEqual(set(adjacent.values()), {2})
        with self.assertRaises(ValueError):
            dry.schedule(dict(self.seeds, policy=self.seeds["endpoint"]))
        with self.assertRaises(ValueError):
            dry.validate(self.builds[:-1], self.ledger, self.seeds)
        self.builds[0] = self.builds[1]
        with self.assertRaises(ValueError):
            dry.validate(self.builds, self.ledger, self.seeds)

    def test_blind_replay(self):
        build = self.builds[0]
        trace = {}
        result = dry.controller(build, *dry.fixture(build["endpoint"], "upper"), trace)
        stream = iter(batch for p in build["order"] for batch in trace[p])

        def capture(ports):
            batch = next(stream)
            self.assertEqual(ports, batch["ports"])
            return batch["lost"]

        replay = dry.controller(build, trace["pre"], capture, lambda: trace["post"], {})
        self.assertEqual(result, replay)
        for policy, snapshots in result["predictions"].items():
            self.assertEqual(len(trace[policy]), 8)
            self.assertEqual(list(snapshots), ["8", "16", "32", "64"])
            self.assertEqual(len(snapshots["64"]), 6)

    def test_retention_and_pairing(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / "fixture"
            dry.generate(root, self.seeds)
            for state in dry.STATES:
                b = next(b for b in self.builds if self.ledger[b["id"]]["condition"] == state)
                dry.attempt(root, b, dry.fixture(b["endpoint"], state))
            failed = next(b for b in self.builds if not (root/b["id"]).exists())
            pre, _, post = dry.fixture(failed["endpoint"], "healthy")
            source = pre, lambda ports: [False], post
            dry.attempt(root, failed, source)
            with self.assertRaises(FileExistsError):
                dry.attempt(root, failed, source)
            report = dry.evaluate(root)
            self.assertEqual(len(report["healthy"]), 1)
            self.assertEqual(len(report["failures"]), 476)
            self.assertIn("Incomplete capture", [f["reason"] for f in report["failures"]])
            self.assertEqual(len(report["pairs"]), 3)
            for pair in report["pairs"]:
                self.assertEqual(pair["difference"],
                                 pair["hits"]["coverage_v1"]-pair["hits"]["uniform"])
                self.assertEqual(len(pair["secondary"]), 6)
            self.assertEqual(report["primary"], sum(p["difference"] for p in report["pairs"])/3)
            counts = report["paired"]
            self.assertEqual(counts["wins"] + counts["losses"] + counts["ties"], 3)
            self.assertEqual(counts["ties"], counts["both_hit"] + counts["both_miss"])
            for check in report["healthy_checks"].values():
                self.assertEqual(sum(check.values()), 1)
            self.assertEqual(len(report["session_effects"]), 12)

    def test_saved_replay_and_failure_retention(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            b = self.builds[0]
            folder = root / b["id"]
            dry.attempt(root, b, dry.fixture(b["endpoint"], "healthy"))
            frozen = (folder / "result.json").read_bytes()
            self.assertEqual(dry.verified_record(folder, b, schema="synthetic-v2"), json.loads(frozen))
            path = folder / "trace.json"
            trace = json.loads(path.read_text())
            trace["uniform"][0]["ports"][0] = 0
            path.write_text(json.dumps(trace))
            self.assertIn("Port schedule mismatch",
                          dry.verified_record(folder, b, schema="synthetic-v2")["technical_failure"])
            path.unlink()
            self.assertIn("FileNotFoundError", dry.verified_record(folder, b, schema="synthetic-v2")["technical_failure"])
            self.assertEqual((folder / "result.json").read_bytes(), frozen)

    def test_linked_plan_and_evidence(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / "fixture"
            dry.generate(root, self.seeds)
            for name in ("plan.json", "fixture-seeds.json"):
                with self.subTest(name=name):
                    path = root/name
                    target = path.rename(root.parent/name)
                    path.symlink_to(target)
                    with self.assertRaisesRegex(ValueError, "regular evidence"):
                        dry.fixture_plan(root)
                    path.unlink()
                    target.rename(path)
            dry.fixture_plan(root)
            build = self.builds[0]
            dry.attempt(root, build, dry.fixture(build["endpoint"], "healthy"))
            folder = root/build["id"]
            result = folder/"result.json"
            result.symlink_to(result.rename(root.parent/"saved.json"))
            record = dry.verified_record(folder, build, schema="synthetic-v2")
            self.assertIn("regular evidence", record["technical_failure"])

    def test_plan_replay(self):
        with TemporaryDirectory() as directory:
            a, b = (Path(directory) / name for name in ("a", "b"))
            for root in (a, b):
                dry.generate(root, self.seeds)
            for path in a.iterdir():
                self.assertEqual(path.read_bytes(), (b / path.name).read_bytes())
            plan = json.loads((a / "plan.json").read_text())
            self.assertEqual(plan["power_assumptions"]["n_faults"], 360)
            self.assertEqual(plan["total_sends"], 522240)
            self.assertTrue(all("condition" not in row for row in plan["builds"]))
            (a / "fixture-seeds.json").write_text(json.dumps(dict(self.seeds, endpoint=3)))
            with self.assertRaises(ValueError):
                dry.evaluate(a)

    def test_malformed_result_and_version_boundary(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            build = self.builds[0]
            dry.attempt(root, build, dry.fixture(build["endpoint"], "healthy"))
            folder = root/build["id"]
            result = folder/"result.json"
            original = result.read_bytes()

            def replay():
                return dry.verified_record(folder, build, schema="synthetic-v2")

            for raw in ('["technical_failure"]', '"technical_failure"', 'null', '{}', '{',
                        '{"technical_failure":false}', '{"technical_failure":" "}',
                        '{"technical_failure":"x","predictions":{}}',
                        '{"technical_failure":"x","technical_failure":"y"}',
                        '{"technical_failure":1e999}', '{"predictions":NaN}'):
                with self.subTest(raw=raw):
                    result.write_text(raw)
                    self.assertIn("Invalid attempt", replay()["technical_failure"])
            for field in ("batch_template", "predictions"):
                data = json.loads(original)
                if field == "batch_template":
                    data[field][0][0] = False
                else:
                    del data[field]["uniform"]["64"]
                result.write_text(json.dumps(data))
                self.assertIn("Invalid attempt", replay()["technical_failure"])
            result.write_bytes(original)
            self.assertIn("predictions", replay())
            self.assertIn("technical_failure", dry.verified_record(folder, build))
            trace = folder/"trace.json"
            saved = trace.read_bytes()
            for bad in (0, 1, None, "false"):
                data = json.loads(saved)
                data["uniform"][0]["lost"][0] = bad
                trace.write_text(json.dumps(data))
                self.assertIn("Invalid attempt", replay()["technical_failure"])
            trace.write_bytes(saved)
            (folder/"evidence.json").unlink()
            self.assertIn("Invalid attempt", replay()["technical_failure"])
            self.assertEqual(dry.verified_record(folder, build, schema="legacy-v1"),
                             json.loads(original))
