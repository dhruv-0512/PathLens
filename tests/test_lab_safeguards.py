"""No kernel or process operations. Simulate every system boundary."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pathlens import lab
from pathlens.lab import controlled, timing
from scripts import confirmatory_session as sessions


class Safeguards(TestCase):
    def test_strict_inventory(self):
        with patch.object(lab, "run") as run:
            run.return_value = "existing (id: 3)\nother\n"
            self.assertEqual(lab.active(), {"existing", "other"})
            for text in ("one two", "one\none", "one (id: x)", "../one"):
                run.return_value = text
                with self.assertRaises(RuntimeError):
                    lab.active()

    def test_identity_change_and_delete_failure(self):
        owned = dict(first=[1, 1], second=[1, 2], third=[1, 3])
        removed = []
        with patch.object(controlled, "identity", side_effect=[[1, 4], [1, 2], [1, 1]]), \
                patch.object(controlled, "run", side_effect=[OSError("failed"), ""]) as run:
            with self.assertRaisesRegex(RuntimeError, "third.*second"):
                controlled.release(owned, removed)
            self.assertEqual([call.args[0][-1] for call in run.call_args_list], ["second", "first"])
            self.assertEqual(removed, [["first", [1, 1]]])

    def test_ambiguous_creation_preserves_pending_and_cleans_confirmed(self):
        with TemporaryDirectory() as tmp, patch.object(controlled.signal, "signal"), \
                patch.object(controlled, "inventory", return_value={}), \
                patch.object(controlled, "identity", return_value=[1, 2]), \
                patch.object(controlled, "setup", return_value=[
                    ["ip", "netns", "add", name] for name in ("first", "second")]), \
                patch.object(controlled, "run", side_effect=["", TimeoutError(), ""]) as run:
            root = Path(tmp)
            manifest = {}
            with self.assertRaisesRegex(RuntimeError, "cleanup incomplete"):
                with controlled.topology(root, manifest):
                    self.fail("Unverified setup")
            self.assertFalse(manifest["cleaned"])
            self.assertEqual(run.call_args.args[0], ["ip", "netns", "del", "first"])
            record = json.loads((root/"ownership.json").read_text())
            self.assertEqual(record["pending"], "second")
            self.assertEqual(record["removed"], [["first", [1, 2]]])

    def test_budget_and_independent_teardown(self):
        with patch.object(timing.time, "monotonic", return_value=1) as now, \
                patch.object(lab.subprocess, "run") as command:
            with self.assertRaises(TimeoutError), timing.budget(10):
                now.return_value = 10
                self.assertEqual(timing.remaining(150), 1)
                now.return_value = 11
                with self.assertRaises(TimeoutError):
                    lab.run(["fixture"])
                command.assert_not_called()
                with timing.budget(5, teardown=True):
                    self.assertEqual(timing.remaining(150), 5)
            self.assertEqual(timing.remaining(150), 150)

    def test_session_expiry_stops_before_seal(self):
        with TemporaryDirectory() as tmp, patch.object(timing.time, "monotonic", return_value=1) as now, \
                patch.object(sessions, "REGISTRY", Path(tmp)), \
                patch.object(sessions, "preflight", return_value=([], {}, {})), \
                patch.object(sessions, "reserve", return_value={"builds": []}), \
                patch.object(sessions, "verify_block") as verify:
            def expire(*args, **kwargs):
                now.return_value += timing.SESSION_SECONDS
                return {}
            verify.side_effect = expire
            with self.assertRaises(TimeoutError):
                sessions.run(None, Path(tmp), 0, None)
            self.assertFalse((Path(tmp)/"complete.json").exists())

    def test_full_mock_lifecycle(self):
        store = {"other": [1, 1]}
        commands = []

        def execute(argv):
            commands.append(argv)
            if argv[1:3] == ["netns", "add"]:
                store[argv[3]] = [1, len(store)+1]
            if argv[1:3] == ["netns", "del"]:
                del store[argv[3]]
            return '[{"dev":"fixture"}]'

        with TemporaryDirectory() as tmp, patch.object(controlled.signal, "signal"), \
                patch.object(controlled, "active", lambda: set(store)), \
                patch.object(controlled, "identity", store.__getitem__), \
                patch.object(controlled, "run", execute):
            root = Path(tmp)
            manifest = {}
            with controlled.topology(root, manifest) as (nodes, guard):
                guard()
                self.assertEqual(set(store), {"other", *nodes.values()})
            self.assertTrue(manifest["cleaned"])
            self.assertEqual(store, {"other": [1, 1]})
            self.assertEqual([cmd[3] for cmd in commands if cmd[1:3] == ["netns", "del"]],
                             list(reversed(nodes.values())))
            evidence = json.loads((root/"ownership.json").read_text())
            self.assertEqual(evidence["before"], evidence["after"])
            self.assertEqual(len(evidence["during"]), 7)

    def test_cooperative_signals_during_setup_and_capture(self):
        import signal
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            for phase in ('setup', 'capture'):
                store = {}
                previous = signal.getsignal(sig)

                def execute(argv):
                    if argv[1:3] == ['netns', 'add']:
                        store[argv[3]] = [1, len(store)+1]
                        if phase == 'setup' and len(store) == 2:
                            signal.raise_signal(sig)
                    if argv[1:3] == ['netns', 'del']:
                        del store[argv[3]]
                    return '[{"dev":"fixture"}]'

                with self.subTest(signal=sig, phase=phase), TemporaryDirectory() as tmp, \
                        patch.object(controlled,'active', lambda: set(store)), \
                        patch.object(controlled,'identity',store.__getitem__), \
                        patch.object(controlled,'run',execute):
                    root = Path(tmp)
                    manifest = {}
                    with self.assertRaises(InterruptedError):
                        with controlled.topology(root,manifest) as (_,guard):
                            self.assertEqual(phase,'capture')
                            signal.raise_signal(sig)
                            guard()
                    self.assertEqual(signal.getsignal(sig),previous)
                    self.assertFalse(store)
                    journal=json.loads((root/'ownership.json').read_text())
                    self.assertIsNone(journal['pending'])
                    self.assertEqual(len(journal['removed']),2 if phase=='setup' else 6)
                    self.assertEqual(journal['before'],journal['after'])
