"""Behavioral checks for human gates and citation whitelisting (isolated fixtures)."""
import tempfile
import unittest
from pathlib import Path
import workflow as w


class WorkflowChecks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        for paths in w.BINDINGS.values():
            for name in paths:
                p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('fixture',encoding='utf-8')
        w.save(self.root/'state.json',{'gates':{g:{'status':'pending'} for g in w.GATES}})

    def tearDown(self):self.tmp.cleanup()

    def approve(self,g):w.record(self.root,g,'approve','TEST FIXTURE ONLY — approve','isolated test')

    def test_compile_preserves_source_and_previous_output(self):
        from unittest.mock import patch
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        w.save(self.root/'corpus/source_registry.json',[{'title':'Example','reference':'Test ref'}])
        self.approve('inclusion'); self.approve('outline')
        draft=self.root/'input.md'
        draft.write_text('A [[cite:Example]]', encoding='utf8')
        output=self.root/'compiled.md'
        argv=['workflow.py','--root',str(self.root),'compile','--input',str(draft),'--output']
        with patch('sys.argv',argv+[str(output)]), redirect_stdout(StringIO()):
            w.main()
        self.assertIn('A [1]',output.read_text(encoding='utf8'))
        for target in [draft, output]:
            before=target.read_bytes()
            with patch('sys.argv',argv+[str(target)]), redirect_stderr(StringIO()) as err:
                with self.assertRaises(SystemExit) as result: w.main()
            self.assertEqual(result.exception.code,2)
            self.assertIn('Output exists',err.getvalue())
            self.assertEqual(before,target.read_bytes())

    def test_pending_gates_block_draft(self):
        with self.assertRaises(ValueError):w.check(self.root,'draft')

    def test_initial_approval_does_not_accept_final(self):
        self.approve('inclusion');self.approve('outline')
        self.assertTrue(w.check(self.root,'draft'))
        with self.assertRaises(ValueError):w.check(self.root,'final')

    def test_upstream_change_blocks_previously_approved_stage(self):
        self.approve('inclusion');self.approve('outline')
        (self.root/'outline.md').write_text('changed scope',encoding='utf-8')
        with self.assertRaises(ValueError):w.check(self.root,'draft')

    def test_no_out_of_order_approval(self):
        with self.assertRaises(ValueError):self.approve('final')

    def test_final_requires_all_approvals_and_rechecks_evidence(self):
        for g in w.GATES:self.approve(g)
        self.assertTrue(w.check(self.root,'final'))
        (self.root/'evidence/claims.json').write_text('changed evidence',encoding='utf-8')
        with self.assertRaises(ValueError):w.check(self.root,'final')

    def test_revision_invalidates_downstream(self):
        for g in w.GATES:self.approve(g)
        w.record(self.root,'outline','revise','TEST FIXTURE ONLY — revise','isolated test')
        s=w.read(self.root/'state.json')
        self.assertEqual(s['gates']['final']['status'],'pending')
        self.assertEqual(s['gates']['citations']['status'],'pending')

    def test_unknown_and_malformed_titles_are_rejected(self):
        registry=[{'title':'Known title','reference':'Known reference'}]
        for text in ['[[cite:Made up title]]','[[cite:Known title]']:
            with self.assertRaises(ValueError):w.compile_text(text,registry)
        self.assertIn('[1]',w.compile_text('Sentence [[cite:Known title]]',registry))

    def test_word_without_layout_check_cannot_be_final_approved(self):
        w.save(self.root/'format-profile.json',{'output_docx':'output.docx'})
        (self.root/'output.docx').write_text('fixture',encoding='utf-8')
        for g in ['inclusion','outline','citations']:self.approve(g)
        with self.assertRaises(ValueError):self.approve('final')
        self.assertEqual(w.read(self.root/'state.json')['gates']['final']['status'],'pending')

    def test_visual_check_becomes_stale_after_profile_or_document_edit(self):
        import hashlib
        checksum=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        profile=self.root/'format-profile.json';word=self.root/'output.docx';pdf=self.root/'preview.pdf'
        w.save(profile,{'output_docx':'output.docx'})
        word.write_text('TEST FIXTURE',encoding='utf-8');pdf.write_text('TEST FIXTURE',encoding='utf-8')
        hashes={'profile_sha256':checksum(profile),'docx_sha256':checksum(word)}
        w.save(self.root/'audit/format-check.json',dict(hashes,structural_check_passed=True,checks=[{'pass':True}]))
        w.save(self.root/'audit/format-layout-check.json',dict(hashes,status='passed',page_count=1,inspected_pages=[1],pdf_path=str(pdf),pdf_sha256=checksum(pdf)))
        self.assertTrue(w.check_format(self.root))
        word.write_text('CHANGED FIXTURE',encoding='utf-8')
        with self.assertRaises(ValueError):w.check_format(self.root)


if __name__=='__main__':unittest.main(verbosity=2)
