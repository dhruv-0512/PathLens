import tempfile
import unittest
from pathlib import Path
from scripts import stage_b_prepare as prep
from scripts import confirmatory_dry_run as dry
from scripts import confirmatory_session as sessions

class PreparationTests(unittest.TestCase):
    def test_candidate_is_balanced_private_and_does_not_enable_collection(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'candidate'
            prep.prepare(root)
            seeds=dry.read(root/'study-seeds.json')
            builds=dry.checked_plan((root/'plan.json').read_bytes(),seeds,measured=True)
            self.assertEqual(len(builds),480)
            self.assertEqual(root.stat().st_mode & 0o777,0o700)
            self.assertEqual(dry.read(root/'candidate.json')['status'],'awaiting-independent-approval')
            self.assertIsNone(sessions.FREEZE)
            with self.assertRaises(ValueError): sessions.preflight(root)
            with self.assertRaises(FileExistsError): prep.prepare(root)
    def test_resume_remains_gated(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'candidate'; prep.prepare(root)
            with self.assertRaises(ValueError):
                sessions.resume(root,root/'registry'/'block-0',0,lambda *a: self.fail('collection invoked'))

class ResumeSafetyTests(unittest.TestCase):
    def test_partial_attempt_never_invokes_collector(self):
        import platform
        from unittest.mock import patch, Mock
        with tempfile.TemporaryDirectory() as d:
            registry=Path(d); block=registry/'block-0'; block.mkdir()
            build={'id':'s00-00','session':0}; frozen={'fixture':True}
            header={'session':0,'builds':[build],'freeze':frozen,'live':True}
            dry.write(block/'session.json',dict(header,kernel=platform.release()))
            dry.write(registry/'claim-0.json',dict(session=0,output=block.name,freeze=frozen))
            attempt=Mock()
            with patch.object(sessions,'REGISTRY',registry), \
                 patch.object(sessions,'preflight',return_value=([build],{},frozen)), \
                 patch.object(sessions,'summary',return_value=header), \
                 patch.object(sessions,'reconcile',return_value={'s00-00':'cleanup-unresolved'}):
                with self.assertRaisesRegex(ValueError,'Adjudication'):
                    sessions.resume(registry,block,0,attempt)
            attempt.assert_not_called()

    def test_resume_calls_only_unstarted_and_seals(self):
        import platform
        from unittest.mock import patch, Mock
        with tempfile.TemporaryDirectory() as d:
            registry=Path(d); block=registry/'block-0'; block.mkdir()
            builds=[{'id':f's00-0{i}','session':0} for i in range(2)]
            frozen={'fixture':True}; ledger={b['id']:{} for b in builds}
            header=dict(session=0,builds=builds,freeze=frozen,live=True)
            dry.write(block/'session.json',dict(header,kernel=platform.release()))
            dry.write(registry/'claim-0.json',dict(session=0,output=block.name,freeze=frozen))
            attempt=Mock()
            with patch.object(sessions,'REGISTRY',registry), \
                 patch.object(sessions,'preflight',return_value=(builds,ledger,frozen)), \
                 patch.object(sessions,'summary',return_value=header), \
                 patch.object(sessions,'reconcile',return_value={'s00-00':'complete','s00-01':'unstarted'}), \
                 patch.object(sessions,'classify',return_value='complete'), \
                 patch.object(sessions,'verify_block',return_value={'sealed':True}):
                sessions.resume(registry,block,0,attempt)
            attempt.assert_called_once_with(block/'s00-01',builds[1],{})
            self.assertEqual(dry.read(block/'complete.json'),{'sealed':True})

    def test_pilot_preview_is_separate_and_four_conditions(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'candidate'; prep.prepare(root)
            fixture=root/'engineering-pilot-fixture'
            preview=prep.engineering(fixture,None,4)
            ledger=dry.read(fixture/'ledger.json')
            self.assertTrue(preview['excluded_from_confirmation'])
            self.assertEqual({ledger[b['id']]['condition'] for b in preview['builds']},
                             {'healthy','upper','lower','shared'})

    def test_freeze_round_trip_and_reject_drift(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)/'candidate'
            prep.prepare(root)
            options = dict(endpoint='v2_coverage_minus_uniform_equal_fault_64',
                           exclusions='require_all', population='complete_sessions',
                           minimum_sessions=12, missing_strata='inconclusive',
                           method='session_sign_flip', disagreement='inconclusive',
                           secondary='descriptive')
            choices, freeze = Path(d)/'options', Path(d)/'freeze'
            dry.write(choices, options)
            prep.freeze_candidate(root, choices, freeze)
            with patch.multiple(sessions, FREEZE=freeze, REGISTRY=root/'registry', STATISTICS=options):
                self.assertEqual(len(sessions.preflight(root)[0]), 480)
            with (root/'ledger.json').open('a') as stream:
                stream.write(' ')
            with self.assertRaisesRegex(ValueError, 'Candidate changed'):
                prep.freeze_candidate(root, choices, Path(d)/'another')
