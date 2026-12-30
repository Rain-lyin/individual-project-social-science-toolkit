"""Regression checks for missing evidence and the human decision ledger.

Fixtures are synthetic test data in a temporary directory, never real approvals.
"""
import json
import tempfile
import unittest
from pathlib import Path

import workflow


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        workflow.save(self.root / 'state.json', {
            'schema_version': 2,
            'stages': {s: {'status': 'pending'} for s in workflow.STAGES},
            'gates': {'gap': {'status': 'pending'}},
        })
        self.decisions = self.root / 'fixture-decisions.json'
        workflow.save(self.decisions, [{
            'gap_id': 'TEST-1', 'decision': 'agree',
            'reason': 'SYNTHETIC TEST FIXTURE', 'user_text': 'SYNTHETIC TEST FIXTURE',
        }])

    def evidence(self):
        workflow.save(self.root / 'candidates/registry.json', {'candidates': [{'id': 'TEST-1'}]})
        for name in ['audit/verification.md', 'audit/reconnaissance.md', '20-gaps.md']:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('SYNTHETIC TEST FIXTURE\n', encoding='utf-8')

    def finish(self):
        self.evidence()
        for stage in workflow.STAGES:
            workflow.complete(self.root, stage)

    def approve(self):
        workflow.decide(self.root, 'approve', 'SYNTHETIC TEST FIXTURE',
                        'temporary fixture only', self.decisions)

    def test_no_artifact_cannot_complete(self):
        with self.assertRaisesRegex(ValueError, 'Missing stage artifact'):
            workflow.complete(self.root, 'extraction')
        self.assertEqual(workflow.read(self.root / 'state.json')['stages']['extraction']['status'], 'pending')

    def test_unfinished_reconnaissance_cannot_approve(self):
        self.evidence()
        for stage in ['extraction', 'verification']:
            workflow.complete(self.root, stage)
        with self.assertRaisesRegex(ValueError, 'reconnaissance'):
            self.approve()

    def test_missing_or_empty_per_gap_reason_cannot_approve(self):
        self.finish()
        with self.assertRaisesRegex(ValueError, 'decisions-file'):
            workflow.decide(self.root, 'approve', 'continue', 'fixture')
        workflow.save(self.decisions, [{'gap_id': 'TEST-1', 'decision': 'agree',
                                       'reason': '', 'user_text': 'fixture'}])
        with self.assertRaisesRegex(ValueError, 'reason'):
            self.approve()
        self.assertEqual(workflow.read(self.root / 'state.json')['gates']['gap']['status'], 'pending')

    def test_changed_evidence_invalidates_approval_and_downstream(self):
        self.finish()
        self.approve()
        self.assertTrue(workflow.check(self.root, 'gap'))
        (self.root / 'audit/verification.md').write_text('CHANGED TEST FIXTURE', encoding='utf-8')
        with self.assertRaises(ValueError):
            workflow.check(self.root, 'gap')
        with self.assertRaises(ValueError):
            workflow.check(self.root, 'reconnaissance')

    def test_missing_id_cannot_approve(self):
        self.finish()
        workflow.save(self.decisions, [])
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            self.approve()


if __name__ == '__main__':
    unittest.main()
