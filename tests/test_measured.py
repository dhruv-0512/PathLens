"""Deterministic endpoint fixtures. No network access."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from pathlens.lab import controlled as c, udp
from pathlens.measured import Session, replay, calibrate, BUDGETS, POLICIES
from pathlens.measured_import import historical, icmp
from pathlens.measured_score import evaluate
from pathlens.measured_verify import verify_trial, main as verify_main


def mock_inventory():
    names = c.nodes("0"*10)
    return patch.multiple(c, nodes=lambda token: names,
                          identity=lambda name: [1, ord(name[-1])],
                          active=Mock(side_effect=[set(), set(names.values()), set()]))


def raw(root, phase, options, historical_run=False):
    seed, count, repeats = map(int, options[:3])
    ports = json.loads(options[4]) if len(options) > 4 else None
    sent = udp.plans(seed, count, repeats)
    start = len(list(root.glob("*.sender.jsonl")))*1000
    upper = {p["sport"] for p in udp.plans(seed, 32, 1)[::2]}
    events = []
    for p in sent:
        if ports:
            p["sport"] = ports[p["id"]]
        p.update(tag=options[3], start_ns=start+p["id"])
        up = p["sport"] in upper
        if phase.endswith("upper") and up or phase.endswith("lower") and not up:
            continue
        if (ports or phase == "impaired") and up and p["id"] % 4 == 0:
            continue
        events.append(dict(p, received_ns=p["start_ns"]+100, received_utc="fixture"))
    (root/f"{phase}.sender.jsonl").write_text("".join(json.dumps(r)+"\n" for r in sent))
    c.save(root/f"{phase}.receiver.json", events)
    rows, diagnostics = udp.join(sent, events)
    if historical_run:
        c.save(root/f"{phase}.json", rows)
    return rows, diagnostics


class MeasuredTests(unittest.TestCase):
    def test_selected_ports(self):
        ports = [23456, 27345, 23456]
        with patch.object(udp, "require_endpoint") as guard, patch.object(udp.socket, "socket") as factory, \
             patch("builtins.print"), patch.object(udp.time, "sleep"):
            udp.send(42, len(ports), 1, "01"*8, "pathlens-1234567890-a", ports)
        guard.assert_called_once_with("pathlens-1234567890-a", "a")
        sock = factory.return_value.__enter__.return_value
        self.assertEqual([c.args[0][1] for c in sock.bind.call_args_list], ports)
        self.assertEqual(sock.sendto.call_count, len(ports))

    def test_one_path(self):
        report = dict(source="live-m1", cleanup=True,
                      raw={"sample": "icmp_seq=1 ttl=63\n2 packets transmitted, 1 received"},
                      samples={"sample": dict(sent=2, received=1, lost=1, loss_rate=.5)})
        result = icmp(report)["phases"]["sample"]
        self.assertEqual(result["predictions"]["bayes"]["abstain"], "tied suspects")

    def test_ambiguity(self):
        s = Session("uniform", 1)
        s.observe([dict(branch=k, kind="probe", lost=(k == "upper"))
                   for k in ("upper", "lower")]*20)
        pred = s.snapshot()["predictions"]
        self.assertEqual(pred["bayes"]["group_choice"], "upper")
        self.assertEqual(set(pred["bayes"]["link"]["tied"]), {"lu", "ur"})
        self.assertIsNone(pred["vote"]["group_choice"])
        self.assertAlmostEqual(sum(pred["bayes"]["group_scores"].values()), 1)

    def test_no_replacement(self):
        row = dict(branch="upper", lost=False, kind="probe")
        result = replay([row]*32)
        self.assertEqual(result["uniform"]["consumed"], 1)
        self.assertEqual(result["recorded"]["consumed"], 32)
        with self.assertRaises(ValueError):
            calibrate([], [], [])

    def test_legacy_no_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            phases = ["baseline", "block_upper", "block_lower", "repeat_upper",
                      "repeat_lower", "recovery", "impaired"]
            tags = {k: str(i) for i, k in enumerate(phases)}
            c.save(root/"manifest.json", dict(source="live-udp", cleaned=True, tags=tags,
                                             seed=42, flows=32, repeats=4))
            for k in phases:
                raw(root, k, ["42", "32", "4", tags[k]], True)
            result = historical(root)
            self.assertTrue(result["stable"])
            self.assertEqual(result["loss"]["upper"]["lost"], 32)
            self.assertEqual(result["policies"]["recorded"]["consumed"], 128)

    def test_controller_replay_and_truth_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trial = root/"trial-0000"
            c.save(root/"protocol.json", dict(trials=1, batch=c.BATCH, seed=42,
                                            policies=POLICIES, budgets=BUDGETS,
                                            diagnostic_packets=192, control_packets=768))
            c.save(root/"scoring-seed.json", dict(seed=918271))

            def fake(n, options, folder, phase):
                return raw(folder, phase, options)

            with mock_inventory(), patch.object(c, "run", return_value="[]"), \
                 patch.object(c, "release", wraps=c.release) as cleanup, patch.object(c, "measure", fake), \
                 patch.object(c, "read_queue", return_value="fixture"):

                c.experiment(trial, 42, "ur")
                self.assertEqual(len(cleanup.call_args.args[0]), 6)
            report = evaluate(root)
            self.assertEqual(len(report["metrics"]), len(POLICIES)*len(BUDGETS)*3)
            with patch("sys.argv", ["verify", str(root), "--write-new"]), patch("builtins.print"):
                verify_main()
                saved = (root/"report.json").read_bytes()
                with self.assertRaises(FileExistsError):
                    verify_main()
                self.assertEqual(saved, (root/"report.json").read_bytes())
            (trial/"truth.json").write_text('{"link":"dr","configured_loss":0.25}')
            with self.assertRaisesRegex(ValueError, "ledger"):
                evaluate(root)
            (trial/"truth.json").unlink()
            (root/"scoring-seed.json").unlink()
            # Same branch, distinct port. Matching receiver changed too.
            tx = trial/"uniform-8.sender.jsonl"
            rx = trial/"uniform-8.receiver.json"
            old_tx, old_rx = tx.read_text(), rx.read_text()
            rows = [json.loads(line) for line in old_tx.splitlines()]
            first, other = rows[1]["sport"], rows[3]["sport"]
            self.assertNotEqual(first, other)
            tx.write_text(old_tx.replace(str(first), str(other)))
            rx.write_text(old_rx.replace(str(first), str(other)))
            with self.assertRaisesRegex(ValueError, "calibrated port"):
                verify_trial(trial, c.BATCH)
            tx.write_text(old_tx)
            rx.write_text(old_rx)
            frozen = verify_trial(trial, c.BATCH)
            self.assertNotIn("target", json.dumps(frozen))
            frozen["adaptive"]["8"]["features"]["upper"]["sent"] = 999
            (trial/"frozen.json").write_text(json.dumps(frozen))
            with self.assertRaisesRegex(ValueError, "Replay mismatch"):
                verify_trial(trial, c.BATCH)

    def test_queue_readback_and_cleanup(self):
        clear = "qdisc noqueue 0: root refcnt 2"
        good = "qdisc netem 8001: root refcnt 2 limit 1000 loss 25%\n Sent 128 bytes"
        for installed in (good, good.replace("25%", "12.5%")):
            with self.subTest(installed=installed), patch.object(c, "run") as run:
                ok = installed == good
                run.side_effect = [clear, "", installed] + ([installed] if ok else []) + ["", clear]
                evidence = []
                if ok:
                    with c.impairment({"a": "pathlens"}, "a", "tol", 25, evidence):
                        pass
                    self.assertEqual(evidence[0]["end"], good)
                else:
                    with self.assertRaisesRegex(RuntimeError, "Expected root"):
                        with c.impairment({"a": "pathlens"}, "a", "tol", 25, evidence):
                            self.fail("Measurement started with wrong queue")
                self.assertIn("del", run.call_args_list[-2].args[0])
                self.assertEqual(evidence[0]["cleared"], clear)

    def test_pilot_no_loss_decision(self):
        s = Session("adaptive", 41000)
        for _ in range(8):
            s.observe([dict(branch=k, kind="probe", lost=False) for k in s.plan(8)])
        snap = s.snapshot()
        self.assertEqual(snap["features"]["upper"]["sent"], 2)
        bayes = snap["predictions"]["bayes"]
        self.assertGreater(bayes["group_scores"]["upper"], .99999)
        self.assertEqual(bayes["link"]["abstain"], "no losses")
        self.assertIsNone(bayes["group_choice"])

    def test_shared_dominance(self):
        for upper in range(4):
            for lower in range(4):
                s = Session("uniform", 3)
                for branch, losses in (("upper", upper), ("lower", lower)):
                    s.observe([dict(branch=branch, kind="probe", lost=i < losses) for i in range(4)])
                scores = s.snapshot()["predictions"]
                for name in ("naive", "vote"):
                    self.assertIn("shared", scores[name]["group_ties"])
                    self.assertIn(scores[name]["group_choice"], (None, "shared"))
                self.assertEqual(scores["vote"]["group_scores"]["shared"], upper+lower)

    def test_failed_collection_teardown(self):
        with tempfile.TemporaryDirectory() as tmp, mock_inventory(), \
             patch.object(c, "run", return_value="[]"), patch.object(c, "release", wraps=c.release) as cleanup, \
             patch.object(c, "measure", side_effect=RuntimeError("fixture")):
            with self.assertRaisesRegex(RuntimeError, "fixture"):
                c.experiment(Path(tmp)/"trial", 1, "entry")
            cleanup.assert_called_once()
