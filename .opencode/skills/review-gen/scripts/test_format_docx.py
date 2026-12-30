"""Round-trip format tests on isolated Word fixtures, not the user's manuscript."""
import json
import tempfile
import unittest
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
import format_docx as f


class FormatChecks(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.profile=json.loads((Path(__file__).resolve().parents[1]/'assets/chinese-course-paper.json').read_text(encoding='utf-8'))
        self.config=self.root/'profile.json';self.save_profile()
        self.source=self.root/'source.md'
        self.source.write_text('# 测试标题\n\n## 一、正文\n\n中文内容与 Latin 123。[1]\n\n## 参考文献\n\n[1] [source](https://example.org/record)\n',encoding='utf-8')

    def tearDown(self):self.temp.cleanup()
    def save_profile(self):self.config.write_text(json.dumps(self.profile,ensure_ascii=False),encoding='utf-8')
    def export(self,name='result'):
        return f.format_document(self.source,self.root/(name+'.docx'),self.config,self.root/(name+'.json'))

    def test_course_format_and_citations_survive_round_trip(self):
        report=self.export();d=Document(report['docx_path'])
        self.assertAlmostEqual(d.sections[0].page_width.mm,210,delta=.1)
        self.assertAlmostEqual(d.sections[0].page_height.mm,297,delta=.1)
        s=d.styles['Normal'];self.assertEqual(s.font.size.pt,12);self.assertEqual(s.paragraph_format.line_spacing,1.5)
        self.assertEqual(s.element.rPr.rFonts.get(qn('w:eastAsia')),'宋体')
        self.assertEqual(s.element.pPr.ind.get(qn('w:firstLineChars')),'200')
        self.assertIsNone(s.element.pPr.ind.get(qn('w:hangingChars')))
        self.assertEqual(d.styles['Heading 1'].element.pPr.ind.get(qn('w:firstLineChars')),'0')
        self.assertIn('中文内容与 Latin 123。[1]',f.body_text(d))
        self.assertEqual(f.links(d),['https://example.org/record'])
        citations=[r for r in d.element.body.iter(qn('w:r')) if any((t.text or '').replace('\u2060','').replace('\u00a0','')=='[1]' for t in r.findall(qn('w:t')))]
        self.assertTrue(any(r.find(qn('w:rPr')).find(qn('w:vertAlign')).get(qn('w:val'))=='superscript' for r in citations))
        # Restyling an existing DOCX preserves its body and relationships.
        self.source=Path(report['docx_path']);second=self.export('restyled')
        self.assertEqual(f.body_text(Document(second['docx_path'])),f.body_text(d))
        self.assertEqual(f.links(Document(second['docx_path'])),f.links(d))

    def test_layout_comes_from_profile_and_does_not_overwrite(self):
        self.profile['page']['width_mm']=215.9;self.profile['page']['height_mm']=279.4
        self.profile['styles']['body']['first_line_chars']=0;self.profile['styles']['body']['line_spacing']=2
        self.save_profile();report=self.export();d=Document(report['docx_path'])
        self.assertAlmostEqual(d.sections[0].page_width.mm,215.9,delta=.1)
        self.assertEqual(d.styles['Normal'].paragraph_format.line_spacing,2)
        self.assertEqual(d.styles['Normal'].paragraph_format.first_line_indent.pt,0)
        with self.assertRaises(FileExistsError):self.export()
        with self.assertRaises(ValueError):f.format_document(self.source,self.source,self.config,self.root/'error.json')


if __name__=='__main__':unittest.main(verbosity=2)
