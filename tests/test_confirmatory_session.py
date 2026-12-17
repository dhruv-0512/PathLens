"""Temporary public fixtures only. Never invoke the live CLI."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from pathlens.lab.diamond import nodes

from scripts import confirmatory_session as s
from scripts import confirmatory_dry_run as dry


class SessionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base/"renamed"
        self.registry = self.base/"registry"
        self.registry.mkdir()
        self.output = self.registry/"block-a"
        self.seeds = dict(order=9284711, endpoint=2735482, policy=6351827)
        self.builds, self.ledger = dry.generate(self.root, self.seeds)
        self.plan = self.root/"plan.json"
        self.freeze = self.base/"mock.json"
        self.enterContext(patch.multiple(s, REGISTRY=self.registry, FREEZE=self.freeze))
        self.attempt = Mock()

    def reject(self):
        with patch.object(s, "reserve") as reserve, self.assertRaises(ValueError):
            s.run(self.root, self.output, 0, self.attempt)
        reserve.assert_not_called()
        self.attempt.assert_not_called()
        self.assertFalse(list(self.registry.iterdir()))

    def relabel(self):
        (self.root/"fixture-seeds.json").rename(self.root/"study-seeds.json")
        self.reject()
        data = dict(dry.metadata(self.seeds, measured=True), builds=self.builds)
        self.plan.write_text(json.dumps(data))
        return data

    def failed_attempt(self, folder, build, mutate=None):
        folder.mkdir(parents=True)
        names = nodes("0123456789")
        before = ["existing"]
        initial = {"existing": [1, 2]}
        owned = {name: [10+i, 20+i] for i, name in enumerate(names.values())}
        during = {**initial, **owned}
        ownership = dict(before=initial, during=during, owned=owned,
                         removed=[[name, owned[name]] for name in reversed(owned)],
                         pending=None, after=initial)
        creation = dict(pending=None, owned=owned)
        manifest = dict(build_id=build["id"], assignment=self.ledger[build["id"]],
                        nodes=names, cleaned=True)
        if mutate:
            mutate(ownership, creation, manifest)
        for name, value in dict(started=build,
                                evidence=dict(schema="measured-v2", build_id=build["id"]),
                                result=dict(technical_failure="stopped"), before=before, after=before,
                                report=dict(status="failed", error="stopped", cleaned=True),
                                manifest=manifest, ownership=ownership, creation=creation,
                                owned=list(owned)).items():
            dry.write(folder/f"{name}.json", value)
        return folder

    def test_relabel_and_metadata(self):
        self.reject()
        data = self.relabel()
        with self.assertRaisesRegex(ValueError, "Public fixture"):
            s.preflight(self.root)
        self.reject()
        with patch.object(s, "PUBLIC", set()):
            for field in ("primary", "total_sends", "commitments", "fault_weights",
                          "bootstrap_seed", "status", "intervention_schedule"):
                self.plan.write_text(json.dumps(dict(data, **{field: None})))
                self.reject()

    def test_independent_hashes(self):
        self.relabel()
        versions = dict(source_sha256="mock source", analysis_sha256="mock analysis")
        choices = dict(endpoint="v2_coverage_minus_uniform_equal_fault_64",
                       exclusions="verified_whole_builds", minimum_sessions=8,
                       missing_strata="inconclusive", method="session_sign_flip",
                       population="available_pairs", disagreement="inconclusive",
                       secondary="descriptive")
        frozen = dict(schema="stage-b-v2", statistics=choices, commitments=dry.commitments(self.seeds),
                      plan_sha256=s.sha256(self.plan.read_bytes()).hexdigest(),
                      ledger_sha256=s.sha256((self.root/"ledger.json").read_bytes()).hexdigest(),
                      **versions)
        with patch.object(s, "PUBLIC", set()), patch.object(s, "version_hashes", return_value=versions):
            dry.write(self.freeze, frozen)
            self.reject()
            for key in choices:
                with patch.object(s, "STATISTICS", {k: v for k, v in choices.items() if k != key}):
                    self.reject()
            for value in (True, 1, 13, 8.0, 9):
                with patch.object(s, "STATISTICS", dict(choices, minimum_sessions=value)):
                    self.reject()
            self.enterContext(patch.object(s, "STATISTICS", choices))
            self.assertEqual(s.preflight(self.root)[2], frozen)
            for key in frozen:
                self.freeze.write_text(json.dumps(dict(frozen, **{key: "changed"})))
                self.reject()
            with patch.object(s, "FREEZE", None):
                self.reject()

    def test_interruption_blocks_replacement_and_next_session(self):
        def interrupt(folder, build, assignment):
            folder.mkdir()
            dry.write(folder/"started.json", build)
            raise KeyboardInterrupt

        with patch.object(s, "preflight", return_value=(self.builds, self.ledger, {})):
            with self.assertRaises(KeyboardInterrupt):
                s.run(self.root, self.output, 0, interrupt)
            header = s.summary(self.builds, 0, {})
            states = s.reconcile(self.output, header, self.ledger)
            self.assertEqual(states["s00-00"], "interrupted")
            self.assertEqual(list(states.values()).count("unstarted"), 39)
            self.assertFalse((self.output/"complete.json").exists())
            for session in (0, 1):
                with self.assertRaises((ValueError, OSError)):
                    s.run(self.root, self.registry/"block-b", session, self.attempt)
            self.attempt.assert_not_called()
            self.assertEqual(dry.read(self.output/"s00-00/started.json"), self.builds[0])

    def test_complete_duplicate_and_cleanup(self):
        def mock_attempt(folder, build, assignment):
            folder.mkdir()
            namespace_map = nodes("0123456789")
            initial = {}
            owned_map = {name: [10+i, 20+i]
                         for i, name in enumerate(namespace_map.values())}
            during = {**initial, **owned_map}
            for name, value in dict(started=build, result={}, before=[], after=[],
                                    report=dict(status="complete", cleaned=True),
                                    manifest=dict(build_id=build["id"], cleaned=True,
                                                  assignment=assignment, nodes=namespace_map)).items():
                dry.write(folder/(name+".json"), value)
            dry.write(folder/"owned.json", list(owned_map))
            dry.write(folder/"creation.json", dict(pending=None, owned=owned_map))
            dry.write(folder/"ownership.json", dict(
                before=initial, during=during, owned=owned_map,
                removed=[[name, owned_map[name]] for name in reversed(owned_map)],
                pending=None, after=initial))

        with patch.object(s, "preflight", return_value=(self.builds, self.ledger, {})), \
                patch.object(dry, "verified_record", return_value={}):
            s.run(self.root, self.output, 0, mock_attempt)
            header = s.summary(self.builds, 0, {})
            s.verify_block(self.output, header, self.ledger)
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                s.run(self.root, self.registry/"block-b", 0, self.attempt)
            (self.output/"s00-00/after.json").write_text('["unexpected"]')
            self.assertEqual(s.reconcile(self.output, header, self.ledger)["s00-00"],
                             "cleanup-unresolved")
            with self.assertRaisesRegex(ValueError, "Recovery"):
                s.run(self.root, self.registry/"block-b", 1, self.attempt)
            self.attempt.assert_not_called()

    def test_forged_marker_and_failed_cleanup(self):
        header = s.reserve(self.registry, self.output, self.builds, 0, {}, self.ledger)
        dry.write(self.output/"complete.json", dict(session=0, completed=[], freeze={}))
        with self.assertRaises(ValueError):
            s.verify_block(self.output, header, self.ledger)
        build = self.builds[0]
        assignment = self.ledger[build["id"]]
        clean = self.failed_attempt(self.base/"failed-clean", build)
        self.assertEqual(s.classify(clean, build, assignment), "failed")

        cases = {
            "pending-creation": lambda ownership, creation, manifest:
                (creation.update(pending="pathlens-0123456789-a"), ownership.update(pending="pathlens-0123456789-a")),
            "contradictory-ownership": lambda ownership, creation, manifest:
                creation.update(owned={}),
            "missing-removal": lambda ownership, creation, manifest:
                ownership.update(removed=[]),
            "uncertain-inventory": lambda ownership, creation, manifest:
                ownership.update(during=None),
            "type-confused-inventory": lambda ownership, creation, manifest:
                ownership["during"].update(existing=[True, 2]),
        }
        for case, mutate in cases.items():
            with self.subTest(case=case):
                folder = self.failed_attempt(self.base/case, build, mutate)
                self.assertEqual(s.classify(folder, build, assignment), "cleanup-unresolved")

        not_cleaned = self.failed_attempt(self.base/"not-cleaned", build)
        report = dry.read(not_cleaned/"report.json")
        report["cleaned"] = False
        (not_cleaned/"report.json").write_text(json.dumps(report))
        self.assertEqual(s.classify(not_cleaned, build, assignment), "cleanup-unresolved")

        missing = self.failed_attempt(self.base/"missing-ownership", build)
        (missing/"ownership.json").unlink()
        self.assertEqual(s.classify(missing, build, assignment), "cleanup-unresolved")

        missing_after = self.failed_attempt(self.base/"missing-after", build)
        (missing_after/"after.json").unlink()
        self.assertEqual(s.classify(missing_after, build, assignment), "cleanup-unresolved")

        missing_manifest = self.failed_attempt(self.base/"missing-manifest", build)
        (missing_manifest/"manifest.json").unlink()
        self.assertEqual(s.classify(missing_manifest, build, assignment), "cleanup-unresolved")

        invalid = self.failed_attempt(self.base/"malformed-result", build)
        (invalid/"result.json").write_text("[")
        self.assertNotEqual(s.classify(invalid, build, assignment), "complete")

    def test_unregistered_and_external_output(self):
        orphan = self.registry/"block-old"
        orphan.mkdir()
        dry.write(orphan/"started.json", self.builds[0])
        with patch.object(s, "preflight", return_value=(self.builds, self.ledger, {})):
            for output in (self.output, self.base/"block-outside"):
                with self.assertRaises(ValueError):
                    s.run(self.root, output, 0, self.attempt)
                self.assertFalse(output.exists())
        self.attempt.assert_not_called()

    def test_version_inputs(self):
        with patch.object(s, "ROOT", self.base):
            for name in ("src/pathlens/model.py", "docs/CONFIRMATORY_PROTOCOL.md",
                         "docs/STAGE_B_DECISIONS.md", "scripts/stage_b_prepare.py",
                         "scripts/confirmatory_design.py", "scripts/confirmatory_report.py",
                         "scripts/confirmatory_dry_run.py", "scripts/confirmatory_statistics.py", "pyproject.toml"):
                path = self.base/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture")
            initial = s.version_hashes()
            (self.base/"src/pathlens/model.py").write_text("changed")
            updated = s.version_hashes()
            self.assertNotEqual(initial["source_sha256"], updated["source_sha256"])
            self.assertEqual(initial["analysis_sha256"], updated["analysis_sha256"])
            (self.base/"docs/CONFIRMATORY_PROTOCOL.md").write_text("changed")
            self.assertNotEqual(updated["analysis_sha256"], s.version_hashes()["analysis_sha256"])
            previous = s.version_hashes()
            (self.base/"scripts/confirmatory_statistics.py").write_text("changed")
            self.assertNotEqual(previous["analysis_sha256"], s.version_hashes()["analysis_sha256"])
