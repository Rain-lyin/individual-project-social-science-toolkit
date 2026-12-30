"""Apply a review format profile to a DOCX or Markdown, preserving source content."""
import argparse
import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor
from docx.opc.constants import RELATIONSHIP_TYPE

STYLES={'title':'Title','subtitle':'Review Subtitle','heading1':'Heading 1','heading2':'Heading 2',
        'body':'Normal','abstract':'Review Abstract','keywords':'Review Keywords',
        'status':'Review Status','reference':'Review References','header':'Header','footer':'Footer'}
ALIGN={'left':WD_ALIGN_PARAGRAPH.LEFT,'center':WD_ALIGN_PARAGRAPH.CENTER,
       'justify':WD_ALIGN_PARAGRAPH.JUSTIFY,'right':WD_ALIGN_PARAGRAPH.RIGHT}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def body_text(doc):
    text=''.join(n.text or '' for n in doc.element.body.iter(qn('w:t'))).replace('\u2060','')
    return re.sub('\u00a0(?=\\[\\d)','',text)
def links(doc):return sorted(r.target_ref for r in doc.part.rels.values() if r.reltype==RELATIONSHIP_TYPE.HYPERLINK)


def validate_profile(profile):
    if profile.get('schema_version')!=1:raise ValueError('Unsupported profile schema.')
    page=profile['page'];w,h=page['width_mm'],page['height_mm']
    if not (100<=w<=500 and 100<=h<=600):raise ValueError('Invalid page dimensions.')
    margins=page['margins_cm']
    if min(margins.values())<0 or (margins['left']+margins['right'])*10>=w or (margins['top']+margins['bottom'])*10>=h:
        raise ValueError('Margins leave no usable page.')
    for name in STYLES:
        s=profile['styles'][name]
        if not s['east_asia'] or not s['latin'] or not 6<=s['size_pt']<=72 or not .5<=s['line_spacing']<=4:
            raise ValueError('Invalid typography for '+name)
        if s['alignment'] not in ALIGN:raise ValueError('Invalid alignment for '+name)
        if s.get('first_line_chars',0)<0 or s.get('hanging_chars',0)<0:raise ValueError('Negative character indent.')
        if s.get('first_line_chars',0) and s.get('hanging_chars',0):raise ValueError('Conflicting indents.')


def style_document(doc,profile):
    for section in doc.sections:
        pg=profile['page'];section.page_width=Mm(pg['width_mm']);section.page_height=Mm(pg['height_mm'])
        for side,value in pg['margins_cm'].items():setattr(section,side+'_margin',Cm(value))
        section.header_distance=Cm(pg['header_cm']);section.footer_distance=Cm(pg['footer_cm'])
        # A retained CJK document grid can override the requested line spacing.
        for grid in list(section._sectPr.findall(qn('w:docGrid'))):section._sectPr.remove(grid)
    for role,name in STYLES.items():
        s=profile['styles'][role]
        style=doc.styles[name] if name in doc.styles else doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
        style.font.name=s['latin'];style.font.size=Pt(s['size_pt']);style.font.bold=s['bold'];style.font.color.rgb=RGBColor(0,0,0)
        fonts=style.element.get_or_add_rPr().get_or_add_rFonts()
        for key in list(fonts.attrib):
            if key.endswith('Theme'):del fonts.attrib[key]
        for tag,value in [('ascii',s['latin']),('hAnsi',s['latin']),('eastAsia',s['east_asia']),('cs',s['latin'])]:fonts.set(qn('w:'+tag),value)
        pf=style.paragraph_format;pf.alignment=ALIGN[s['alignment']];pf.line_spacing=s['line_spacing']
        pf.space_before=Pt(s['before_pt']);pf.space_after=Pt(s['after_pt'])
        first=s.get('first_line_chars',0);hang=s.get('hanging_chars',0)
        pf.left_indent=Pt(hang*s['size_pt']);pf.right_indent=Pt(0)
        pf.first_line_indent=Pt((first-hang)*s['size_pt'])
        ind=style.element.get_or_add_pPr().get_or_add_ind()
        for key in ['firstLineChars','hangingChars','leftChars','rightChars']:ind.attrib.pop(qn('w:'+key),None)
        # Explicit zeroes prevent Heading styles inheriting Normal's character indent.
        # A zero hangingChars disables first-line indentation in Word: omit it.
        if hang:ind.set(qn('w:hangingChars'),str(round(hang*100)))
        ind.set(qn('w:firstLineChars'),str(round(first*100)))
        ind.set(qn('w:leftChars'),str(round(hang*100)));ind.set(qn('w:rightChars'),'0')
        pf.keep_with_next=role in {'title','heading1','heading2'};pf.widow_control=True
        pf.keep_together=role=='reference';pf.page_break_before=False
        for grid in list(style.element.get_or_add_pPr().findall(qn('w:snapToGrid'))):grid.getparent().remove(grid)
    for border in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr'):border.getparent().remove(border)


def apply_role(paragraph,role,profile):
    pp=paragraph._p.get_or_add_pPr()
    for tag in ['spacing','ind','jc','contextualSpacing','keepNext','keepLines','pageBreakBefore','snapToGrid']:
        for node in list(pp.findall(qn('w:'+tag))):pp.remove(node)
    paragraph.style=STYLES[role]
    # Preserve runs, emphasis, hyperlinks, fields and text; remove only font/spacing overrides.
    for run in paragraph._p.iter(qn('w:r')):
        props=run.find(qn('w:rPr'))
        if props is None:continue
        tags=['rFonts','sz','szCs','spacing','color']
        if role in {'title','heading1','heading2'}:tags+=['b','bCs']
        for tag in tags:
            for node in list(props.findall(qn('w:'+tag))):props.remove(node)
    if paragraph.text.strip()=='参考文献':paragraph.paragraph_format.page_break_before=profile['references_new_page']


def superscript_citations(paragraph):
    for run in list(paragraph._p.iter(qn('w:r'))):
        ts=run.findall(qn('w:t'))
        if len(ts)!=1 or any(c.tag not in {qn('w:rPr'),qn('w:t')} for c in run):continue
        text=re.sub('\u00a0(?=\\[\\d)','',(ts[0].text or '').replace('\u2060',''));matches=list(re.finditer(r'\[\d+(?:[–,\-]\d+)*\]',text))
        if not matches:continue
        fragments=[];at=0
        for m in matches:
            if at<m.start():fragments.append((text[at:m.start()],False))
            fragments.append((m.group(0),True));at=m.end()
        if at<len(text):fragments.append((text[at:],False))
        parent=run.getparent();index=parent.index(run);props=run.find(qn('w:rPr'))
        for value,is_cite in fragments:
            replacement=OxmlElement('w:r')
            pr=deepcopy(props) if props is not None else OxmlElement('w:rPr')
            if is_cite:
                for node in list(pr.findall(qn('w:vertAlign'))):pr.remove(node)
                v=OxmlElement('w:vertAlign');v.set(qn('w:val'),'superscript');pr.append(v)
            replacement.append(pr);t=OxmlElement('w:t');t.set(qn('xml:space'),'preserve')
            t.text=('\u00a0' if is_cite else '')+value;replacement.append(t)
            parent.insert(index,replacement);index+=1
        parent.remove(run)


def add_markdown_text(p,text):
    at=0
    for m in re.finditer(r'\[([^\]]+)\]\((https?://[^)]+)\)',text):
        if at<m.start():p.add_run(text[at:m.start()])
        link=OxmlElement('w:hyperlink');link.set(qn('r:id'),p.part.relate_to(m.group(2),RELATIONSHIP_TYPE.HYPERLINK,is_external=True))
        run=OxmlElement('w:r');t=OxmlElement('w:t');t.text=m.group(1);run.append(t);link.append(run);p._p.append(link);at=m.end()
    if at<len(text):p.add_run(text[at:])


def from_markdown(path,profile):
    doc=Document()
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():continue
        style='Normal';text=line
        for prefix,kind in [('### ','Heading 2'),('## ','Heading 1'),('# ','Title')]:
            if line.startswith(prefix):style=kind;text=line[len(prefix):];break
        p=doc.add_paragraph(style=style);add_markdown_text(p,text)
    header=doc.sections[0].header.paragraphs[0];header.add_run(profile.get('header_text',''))
    footer=doc.sections[0].footer.paragraphs[0];footer.add_run(profile.get('footer_label',''))
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
    return doc


def assign_roles(doc,profile):
    section='';seen_title=False;groups={k:[] for k in STYLES}
    for p in doc.paragraphs:
        text=p.text.strip();name=p.style.name
        if name=='Title':role='title';seen_title=True
        elif name=='Heading 1':role='heading1';section=text
        elif name=='Heading 2':role='heading2'
        elif re.match(r'^\[\d+\]\s',text) and section=='参考文献':role='reference'
        elif text.startswith('状态：'):role='status'
        elif text.startswith('关键词：'):role='keywords'
        elif section=='摘要':role='abstract'
        elif seen_title and not section:role='subtitle'
        elif name in STYLES.values() or name in {'Body Text','Subtitle'}:role='body'
        else:continue  # Unrecognized complex structures need a separate template-aware pass.
        apply_role(p,role,profile)
        if profile.get('citation_superscript',False) and role in {'body','abstract'}:superscript_citations(p)
        groups[role].append(p)
    for section in doc.sections:
        for area,role in [(section.header,'header'),(section.footer,'footer')]:
            for p in area.paragraphs:apply_role(p,role,profile);groups[role].append(p)
    return groups


def format_document(source,output,profile_path,report_path,overwrite=False):
    source=Path(source).resolve();output=Path(output).resolve();profile_path=Path(profile_path).resolve()
    if source==output:raise ValueError('Use a new output file; never overwrite the source.')
    if output.exists() and not overwrite:raise FileExistsError('Output exists; use a new version or explicit --overwrite.')
    profile=json.loads(profile_path.read_text(encoding='utf-8-sig'));validate_profile(profile)
    if source.suffix.lower()=='.docx':doc=Document(source)
    elif source.suffix.lower()=='.md':doc=from_markdown(source,profile)
    else:raise ValueError('Supported inputs: .docx or .md; use template-aware tools for other inputs.')
    before=body_text(doc);old_links=links(doc)
    style_document(doc,profile);groups=assign_roles(doc,profile)
    output.parent.mkdir(parents=True,exist_ok=True);doc.save(output)
    actual=Document(output);checks=[]
    def check(name,ok):checks.append({'name':name,'pass':bool(ok)})
    check('source_text_preserved',body_text(actual)==before)
    check('hyperlinks_preserved',links(actual)==old_links)
    for i,s in enumerate(actual.sections,1):
        check(f'section_{i}_paper',abs(s.page_width.mm-profile['page']['width_mm'])<.1 and abs(s.page_height.mm-profile['page']['height_mm'])<.1)
        check(f'section_{i}_margins',all(abs(getattr(s,k+'_margin').cm-v)<.01 for k,v in profile['page']['margins_cm'].items()))
    for role,name in STYLES.items():
        s=actual.styles[name];cfg=profile['styles'][role];pf=s.paragraph_format
        check(role+'_font',s.element.rPr.rFonts.get(qn('w:eastAsia'))==cfg['east_asia'] and s.font.name==cfg['latin'] and s.font.size.pt==cfg['size_pt'])
        check(role+'_spacing',abs(pf.line_spacing-cfg['line_spacing'])<.01 and abs(pf.space_before.pt-cfg['before_pt'])<.01 and abs(pf.space_after.pt-cfg['after_pt'])<.01)
        check(role+'_alignment',pf.alignment==ALIGN[cfg['alignment']])
        ind=s.element.pPr.ind
        hang=cfg.get('hanging_chars',0)
        expected_first=str(round(cfg.get('first_line_chars',0)*100))
        expected_hang=str(round(hang*100)) if hang else None
        check(role+'_character_indents',ind.get(qn('w:firstLineChars'))==expected_first
          and ind.get(qn('w:hangingChars'))==expected_hang)
    body=actual.styles['Normal'];cfg=profile['styles']['body'];ind=body.element.pPr.ind
    check('body_first_line_chars',int(ind.get(qn('w:firstLineChars'),'0'))==round(cfg['first_line_chars']*100))
    check('body_equivalent_indent',abs(body.paragraph_format.first_line_indent.pt-cfg['size_pt']*cfg['first_line_chars'])<.1)
    check('body_paragraphs_use_style',bool(groups['body']) and all(p.style.name=='Normal' for p in groups['body']))
    check('page_field_present',any('PAGE' in (n.get(qn('w:instr')) or '') for sec in actual.sections for n in sec.footer._element.iter(qn('w:fldSimple'))))
    warnings=[]
    if actual.tables:warnings.append('Tables retained, but need a separate table/template formatting check.')
    report={'schema_version':1,'source_path':str(source),'source_sha256':sha(source),
       'profile_path':str(profile_path),'profile_sha256':sha(profile_path),'docx_path':str(output),'docx_sha256':sha(output),
       'structural_check_passed':all(c['pass'] for c in checks) and not warnings,'checks':checks,
       'roles':{k:len(v) for k,v in groups.items()},'warnings':warnings,
       'text_comparison':'Source wording preserved; ignore layout-only nonbreaking spacing immediately before numeric citations.',
       'visual_check':'pending; render final DOCX and inspect every page before delivery'}
    report_path=Path(report_path);report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if not report['structural_check_passed']:raise ValueError('Formatting needs attention; see '+str(report_path))
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['input','output','profile','report']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--overwrite',action='store_true');a=p.parse_args()
    r=format_document(a.input,a.output,a.profile,a.report,a.overwrite)
    print(f"Saved {r['docx_path']}; {len(r['checks'])} structural checks passed; visual review pending.")


if __name__=='__main__':main()
