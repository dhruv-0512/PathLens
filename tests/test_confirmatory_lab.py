"""Offline Stage B integration. Replace all system and packet boundaries."""
import argparse
import json
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import confirmatory_lab as c
from pathlens.lab import diamond


class LabTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root/"attempt"
        builds, self.ledger = c.dry.schedule(dict(order=1, endpoint=2, policy=3))
        self.build = builds[0]
        self.queue = {}
        self.origin = 100_000_000
        def tick():
            self.origin += 1_000_000
            return self.origin
        self.enterContext(patch("pathlens.lab.timing.time.monotonic_ns", tick))
        self.clean = True
        self.bad = None

        @contextmanager
        def topology(folder, manifest, timings):
            try:
                names = diamond.nodes("0"*10)
                manifest.update(nodes=names, elapsed_seconds=100)
                owned = {name: [1, i+2] for i, name in enumerate(names.values())}
                initial = {"existing": [1, 1]}
                c.dry.write(folder/"creation.json", dict(pending=None, owned=owned))
                c.dry.write(folder/"ownership.json", dict(
                    before=initial, during={**initial, **owned}, after=initial, pending=None, owned=owned,
                    removed=[[n, owned[n]] for n in reversed(owned)]))
                c.dry.write(folder/"owned.json", list(names.values()))
                c.dry.write(folder/"routes.json", {r: [dict(dev="fixture")] for r in names})
                yield {k:k for k in "aud"}, lambda **kwargs: None
            finally:
                with c.span(timings, "cleanup"):
                    manifest["cleaned"] = self.clean
                c.dry.write(folder/"manifest.json", manifest)

        self.inventory = self.enterContext(patch.object(c, "active", return_value={"existing"}))
        self.enterContext(patch.object(c.controlled, "topology", topology))
        self.enterContext(patch.multiple(c.lab, run=self.command, measure=self.measure))

    def command(self, cmd):
        role = cmd[3]
        if "add" in cmd:
            self.assertFalse(self.queue)
            self.queue[role] = cmd[-1]
            self.counters = [0, 0, 0]
            return
        elif "del" in cmd:
            del self.queue[role]
            return
        elif role in self.queue:
            if self.bad == "queue":
                return "corrupt"
            line = f"qdisc netem 1: root loss {self.queue[role]}"
            size, sent, lost = self.counters
        else:
            line = "qdisc noqueue 0: root"
            size = sent = lost = 0
        if "-s" in cmd:
            line += f"\n Sent {size} bytes {sent} pkt (dropped {lost}, overlimits 0 requeues 0)"
        return line

    def measure(self, nodes, options, folder, phase):
        seed, count, repeats, tag, *extra = options
        self.assertEqual(seed, "b:"+self.build["endpoint"])
        sent = c.plans(seed[2:], int(count), int(repeats))
        upper = {r["sport"] for r in c.plans(seed[2:], 32, 1)[:16]}
        events = []
        opened = self.origin
        self.origin += 10_000_000
        utc = "2026-01-01T00:00:00+00:00"
        for i, row in enumerate(sent):
            if extra:
                row["sport"] = json.loads(extra[0])[i]
            start = self.origin + 5_000_000*i
            row.update(tag=tag, origin_ns=self.origin, start_ns=start, sent_ns=start+1,
                       sent_ms=(start+1-self.origin)/1e6, utc=utc)
            role = "u" if row["sport"] in upper else "d"
            if self.queue.get(role) != "100%":
                if role in self.queue or "a" in self.queue:
                    self.counters[0] += row["size"]+42
                    self.counters[1] += 1
                event = {k: row[k] for k in ("tag", "id", "src", "sport", "size")}
                events.append(dict(event, received_ns=start+2, received_utc=utc))
            else:
                self.counters[2] += 1
        (folder/f"{phase}.sender.jsonl").write_text("\n".join(map(json.dumps, sent)))
        if extra and self.bad == "interrupt":
            raise KeyboardInterrupt
        if extra and self.bad == "duplicate":
            events.append(events[0])
        self.origin = opened + (1_290_000_000 if extra else 3_640_000_000) + 2
        c.dry.write(folder/f"{phase}.receiver.json",
                    dict(tag=tag, events=events, opened_ns=opened,
                         deadline_ns=4 if self.bad == "early" else self.origin-2, closed_ns=self.origin))
        return c.join(sent, events)

    def run_one(self):
        c.attempt(self.folder, self.build, self.ledger[self.build["id"]])

    def read(self, name):
        return json.loads((self.folder/f"{name}.json").read_text())

    def test_replay(self):
        self.run_one()
        self.assertIn("predictions", c.dry.verified_record(self.folder, self.build))
        self.assertEqual(len(self.read("queue-stats")), 46*4*3)
        self.assertEqual(self.read("before"), self.read("after"))
        self.assertEqual(len(self.read("manifest")["tags"]), 46)
        self.assertFalse(self.queue)

    def test_failures(self):
        for self.bad in ("interrupt", "queue", "early", "duplicate", "cleanup"):
            with self.subTest(self.bad):
                self.folder = self.root/self.bad
                self.clean = self.bad != "cleanup"
                with self.assertRaises({"interrupt": KeyboardInterrupt, "cleanup": RuntimeError}
                                       .get(self.bad, ValueError)):
                    self.run_one()
                self.assertIn("technical_failure", self.read("result"))
                self.assertEqual(self.read("report")["cleaned"], self.clean)
                self.assertTrue(self.read("queue-config"))
                self.assertEqual(self.read("after"), ["existing"])
                self.assertFalse(self.queue)
                with self.assertRaises(FileExistsError):
                    self.run_one()

    def test_gate_and_stop(self):
        plan = self.root/"plan"
        c.dry.generate(plan, dict(order=1, endpoint=2, policy=3))
        args = [str(plan), "--session", "0", "--output", str(self.folder)]
        with patch("builtins.print") as output:
            c.main(args)
            self.assertEqual(len(json.loads(output.call_args.args[0])["builds"]), 40)
        self.inventory.assert_not_called()
        self.assertFalse(self.folder.exists())
        self.inventory.side_effect = [set(), {"unexpected"}]
        with self.assertRaisesRegex(ValueError, "Fixture"):
            c.sessions.run(plan, self.folder, 0, c.attempt)
        self.inventory.assert_not_called()
        registry = self.root/"registry"
        registry.mkdir()
        self.folder = registry/"block-a"
        builds, _, _ = c.dry.fixture_plan(plan)
        parsed = argparse.Namespace(plan=plan, output=self.folder, session=0, live=True, resume=False)
        with patch.object(argparse.ArgumentParser, "parse_args", return_value=parsed), \
                patch.object(c.os, "geteuid", return_value=0), \
                patch.object(c.sessions, "REGISTRY", registry), \
                patch.object(c.sessions, "preflight", return_value=(builds, self.ledger, {})), \
                patch.object(c.platform, "system", return_value="Linux"), \
                self.assertRaisesRegex(RuntimeError, "inventory"):
            c.main([])
        self.assertEqual(len(list(self.folder.glob("*/started.json"))), 1)

    def test_receiver_envelope_and_legacy_list(self):
        with patch.object(diamond.subprocess, "Popen") as process, \
                patch.object(diamond.selectors, "DefaultSelector") as selector, \
                patch.object(diamond, "run", return_value='{"tag":"t","id":0}'):
            proc = process.return_value
            self.enterContext(patch.object(diamond.os, "read", return_value=b"ready\n"))
            proc.returncode = 0
            selector.return_value.__enter__.return_value.select.return_value = [True]
            for seed, data in [("42", []), ("b:"+"a"*64, dict(events=[], deadline_ns=1,
                                                                closed_ns=2))]:
                proc.communicate.return_value = (json.dumps(data), None)
                rows, counts = diamond.measure(dict(a="a", b="b"), [seed, "1", "1", "t"],
                                               self.root, seed)
                self.assertTrue(rows[0]["lost"])
                self.assertFalse(any(counts.values()))

    def test_raw_clocks_and_identity(self):
        self.run_one()
        phase = "baseline"
        sender = self.folder/"baseline.sender.jsonl"
        receiver = self.folder/"baseline.receiver.json"
        raw = sender.read_text()
        sent = list(map(json.loads, raw.splitlines()))
        envelope = self.read("baseline.receiver")
        args = (self.folder, phase, sent[0]["tag"], c.plans(self.build["endpoint"], 32, 4),
                *c.join(sent, envelope["events"]))
        self.assertEqual(len(c.checked_rows(*args)), 128)
        for change in (dict(sent_ms=999), dict(origin_ns=1), dict(id=False),
                       dict(offset_ms=0.0), dict(sent_ms=float("inf")), dict(utc="fixture")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                sender.write_text(json.dumps(dict(sent[0], **change))+"\n"+raw.split("\n", 1)[1])
                c.checked_rows(*args)
        sender.write_text(raw)
        for change in ("late", "boundary", "before", "reverse", "duplicate", "id", "tag"):
            data = json.loads(json.dumps(envelope))
            events = data["events"]
            if change in ("late", "boundary"):
                events[-1]["received_ns"] = data["deadline_ns"] + int(change == "late")
            elif change == "before":
                events[0]["received_ns"] = sent[0]["start_ns"]-1
            elif change == "reverse":
                events.reverse()
            elif change == "duplicate":
                events.insert(0, events[0])
            else:
                events[0][change] = False if change == "id" else "wrong"
            receiver.write_text(json.dumps(data))
            # Regenerate the join so a stale derived row cannot explain rejection.
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.checked_rows(*args[:4], *c.join(sent, events))

    def test_measured_evidence_required(self):
        self.run_one()

        def reject(name, replacement):
            path = self.folder/name
            saved = path.read_bytes()
            with self.subTest(name=name):
                try:
                    if replacement is None:
                        path.unlink()
                    else:
                        path.write_text(replacement)
                    failure = c.dry.verified_record(self.folder, self.build)
                    self.assertIn("Invalid attempt", failure["technical_failure"])
                finally:
                    path.write_bytes(saved)

        for name in ("timing.json", "ownership.json", "review.json", "manifest.json", "queue-stats.json", "queue-config.json", "owned.json",
                     "report.json", "after.json", "baseline.sender.jsonl", "recovery.receiver.json"):
            reject(name, None)
        reject("baseline.sender.jsonl", (self.folder/"recovery.sender.jsonl").read_text())
        reject("baseline.receiver.json", (self.folder/"recovery.receiver.json").read_text())
        reject("baseline.receiver.json", "[]")
        reject("after.json", "[]")
        reject("report.json", '{"status":"complete","cleaned":1}')
        reject("started.json", json.dumps(dict(self.build, session=False)))
        manifest = self.read("manifest")
        manifest["tags"]["baseline"] = manifest["tags"]["recovery"]
        reject("manifest.json", json.dumps(manifest))
        stats = self.read("queue-stats")
        reject("queue-stats.json", json.dumps(stats[:-1]))
        reject("queue-stats.json", json.dumps([stats[1], *stats[1:]]))
        reject("queue-stats.json", json.dumps([dict(stats[0], raw=None), *stats[1:]]))
        active = next(s for s in stats if s["expected"] and s["stage"] == "end")
        active["raw"] = active["raw"].replace("Sent 0 bytes", "Sent 1 bytes")
        reject("queue-stats.json", json.dumps(stats))
        self.assertIn("predictions", c.dry.verified_record(self.folder, self.build))

    def test_assignment_is_audit_only(self):
        # The mock delivers identical diagnostics under all four queue settings.
        frozen = None
        for state in c.dry.STATES:
            self.folder = self.root/state
            assignment = dict(condition=state, percent=0 if state == "healthy" else 25)
            c.attempt(self.folder, self.build, assignment)
            record = c.dry.verified_record(self.folder, self.build)
            self.assertIn("predictions", record)
            if frozen is None:
                frozen = record["predictions"]
            self.assertEqual(record["predictions"], frozen)
            manifest = self.read("manifest")
            manifest["assignment"] = dict(condition="healthy", percent=0) if state != "healthy" else dict(
                condition="upper", percent=25)
            (self.folder/"manifest.json").write_text(json.dumps(manifest))
            self.assertIn("technical_failure", c.dry.verified_record(self.folder, self.build))

    def test_reviewable_traffic_and_lag(self):
        original = self.measure

        def unusual(nodes, options, folder, phase):
            rows, counts = original(nodes, options, folder, phase)
            if len(options) == 5:
                self.counters[0] += 70
                self.counters[1] += 1
                self.counters[2] += 1
                sender = folder/f"{phase}.sender.jsonl"
                sent = list(map(json.loads, sender.read_text().splitlines()))
                last = sent[-1]
                last["start_ns"] += 5_000_000
                last["sent_ns"] += 5_000_000
                last["sent_ms"] = (last["sent_ns"]-last["origin_ns"])/1e6
                sender.write_text("\n".join(map(json.dumps, sent)))
                receiver = folder/f"{phase}.receiver.json"
                data = json.loads(receiver.read_text())
                data["events"] = []
                receiver.write_text(json.dumps(data))
                return c.join(sent, [])
            return rows, counts

        with patch.object(c.lab, "measure", unusual):
            c.attempt(self.folder, self.build, dict(condition="shared", percent=25))
        self.assertIn("predictions", c.dry.verified_record(self.folder, self.build))
        review = self.read("review")[self.build["order"][0]+"-0"]
        self.assertEqual(review["missed_slots"], 1)
        self.assertEqual(review["missing"], 8)
        self.assertEqual(review["residual_packets"], 9)
        self.assertEqual(review["residual_drops"], -7)
        self.assertTrue(review["could_include_missing"])

    def test_regression_and_incomplete_inventory(self):
        self.run_one()
        for filename, mutate in (
            ("ownership", lambda data: data["removed"].pop()),
            ("ownership", lambda data: data["during"].pop("existing")),
            ("creation", lambda data: data.update(pending="unknown")),
            ("timing", lambda data: data[1].update(start_ns=data[0]["start_ns"])),
            ("timing", lambda data: data[-1].update(cpu_ns=False)),
            ("timing", lambda data: data.pop()),
            ("review", lambda data: data["baseline"].update(missed_slots=1)),
            ("queue-stats", lambda data: data[0].update(
                raw=data[0]["raw"].replace("0 bytes 0 pkt", "64 bytes 1 pkt"))),
            ("baseline.receiver", lambda data: data.update(opened_ns=data["opened_ns"]+1)),
        ):
            path = self.folder/(filename+".json")
            original = path.read_bytes()
            data = self.read(filename)
            mutate(data)
            path.write_text(json.dumps(data))
            with self.subTest(filename=filename):
                self.assertIn("technical_failure", c.dry.verified_record(self.folder, self.build))
            path.write_bytes(original)
        (self.folder/"unregistered").touch()
        self.assertIn("technical_failure", c.dry.verified_record(self.folder, self.build))

    def test_bounded_receiver_failures(self):
        for failure in ("partial", "sender", "receiver", "wait"):
            with self.subTest(failure=failure), patch.object(diamond.subprocess, "Popen") as popen, \
                    patch.object(diamond, "run", side_effect=TimeoutError) as send, \
                    patch.object(diamond.selectors, "DefaultSelector") as selector, \
                    patch.object(diamond.os, "read", return_value=b"rea" if failure == "partial"
                                 else b"ready\n"):
                proc = popen.return_value
                proc.poll.return_value = None
                selector.return_value.__enter__.return_value.select.side_effect = [[True], []]
                if failure == "wait":
                    proc.wait.side_effect = TimeoutError("wait")
                if failure == "receiver":
                    send.side_effect = None
                    send.return_value = "{}"
                    proc.communicate.side_effect = TimeoutError("receiver")
                with self.assertRaises(TimeoutError):
                    diamond.measure(dict(a="a", b="b"), ["42", "1", "1", "t"],
                                    self.root, failure)
                proc.kill.assert_called_once()
                proc.wait.assert_called_once_with(timeout=5)
                if failure == "partial":
                    send.assert_not_called()
                if failure == "receiver":
                    proc.communicate.assert_called_once_with(timeout=15)

    def test_independent_pilot_audit(self):
        from scripts import audit_engineering_pilot as post
        fixture = self.root/'engineering-pilot-fixture'
        c.dry.generate(fixture,dict(order=1, endpoint=2, policy=3))
        output = self.root/'engineering-pilot-run-mock'
        original = c.attempt

        def collect(folder,build,assignment):
            self.build = build
            original(folder,build,assignment)

        with patch.object(c,'attempt',collect), patch.object(c.os,'geteuid',return_value=0):
            post.prep.engineering(fixture,output,4,execute=True)
        result = post.audit(output)
        self.assertEqual(result['sent'],4352)
        self.assertEqual(result['received'],4352-4*256)
        self.assertEqual(result['residual_count'],0)
        self.assertEqual(result['windows'],184)
