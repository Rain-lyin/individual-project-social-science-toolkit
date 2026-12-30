"""Offline review state, human gates, and strict title-anchor compilation."""
import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

GATES=['inclusion','outline','citations','final']
BINDINGS={'inclusion':['corpus/source_registry.json'],'outline':['outline.md'],
          'citations':['manuscript.md','evidence/claims.json'],
          'final':['manuscript.md','audit/reviewer.md']}
REQUIRES={'outline':['inclusion'],'draft':['inclusion','outline'],'final':GATES}


def now():return datetime.now().astimezone().isoformat()
def read(path):return json.loads(path.read_text(encoding='utf-8'))
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def signature(root,gate):
    names=list(BINDINGS[gate])
    if gate=='final' and (root/'format-profile.json').exists():
        profile=read(root/'format-profile.json')
        names+=['format-profile.json','audit/format-check.json','audit/format-layout-check.json',profile['output_docx']]
    return {name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in names}


def check_format(root):
    profile_path=root/'format-profile.json'
    if not profile_path.exists():return True  # Legacy text-only projects.
    try:
        profile=read(profile_path);report=read(root/'audit/format-check.json');layout=read(root/'audit/format-layout-check.json')
        docx=root/profile['output_docx']
        checksum=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        expected_profile=checksum(profile_path);expected_docx=checksum(docx)
        passed=(report['structural_check_passed'] and report['checks'] and all(c['pass'] for c in report['checks'])
          and report['profile_sha256']==expected_profile and report['docx_sha256']==expected_docx
          and layout['status']=='passed' and layout['profile_sha256']==expected_profile and layout['docx_sha256']==expected_docx
          and layout['page_count']>0 and sorted(layout['inspected_pages'])==list(range(1,layout['page_count']+1))
          and layout['pdf_sha256']==checksum(Path(layout['pdf_path'])))
    except (OSError,KeyError,ValueError,TypeError):passed=False
    if not passed:raise ValueError('Missing or stale Word formatting/visual checks; reformat and inspect the current document.')
    return True


def valid(root,state,gate):
    item=state['gates'][gate]
    if item.get('status')!='approved':return False
    try:return item.get('artifacts')==signature(root,gate)
    except FileNotFoundError:return False


def check(root,stage):
    state=read(root/'state.json')
    missing=[gate for gate in REQUIRES[stage] if not valid(root,state,gate)]
    if missing:raise ValueError('Missing or stale human gates: '+', '.join(missing))
    if stage=='final':check_format(root)
    return True


def record(root,gate,decision,user_text,context):
    state=read(root/'state.json')
    if not user_text.strip():raise ValueError('A real user decision quotation is required.')
    prior=GATES[:GATES.index(gate)]
    if decision=='approve' and any(not valid(root,state,g) for g in prior):
        raise ValueError('Approve the preceding gates first.')
    if decision=='approve' and gate=='final':check_format(root)
    item={'status':'approved' if decision=='approve' else 'revision_requested','actor':'user',
          'time':now(),'user_text':user_text,'scope':context,'artifacts':signature(root,gate)}
    state['gates'][gate]=item
    # A changed decision invalidates dependent human judgments.
    for later in GATES[GATES.index(gate)+1:]:state['gates'][later]={'status':'pending'}
    save(root/'state.json',state)
    path=root/'memory/decisions.md';path.parent.mkdir(exist_ok=True)
    with path.open('a',encoding='utf-8') as f:
        f.write(f'\n## {gate} — {item["time"]}\n\n- 裁决者：用户\n- 决定：{decision}\n- 原话：{user_text}\n- 适用范围：{context}\n- 绑定文件：'+', '.join(item['artifacts'])+'\n')


def compile_text(text,registry):
    titles={s['title']:i for i,s in enumerate(registry,1)}
    def convert(match):
        title=match.group(1)
        if title not in titles:raise ValueError('Unknown citation title: '+title)
        return f'[{titles[title]}]'
    result=re.sub(r'\[\[cite:(.*?)\]\]',convert,text)
    if '[[cite:' in result:raise ValueError('Malformed citation anchor.')
    result+='\n\n## 参考文献\n\n'+'\n\n'.join(f'[{i}] {s["reference"]}' for i,s in enumerate(registry,1))+'\n'
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True)
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('init')
    c=sub.add_parser('check');c.add_argument('--stage',choices=REQUIRES,required=True)
    d=sub.add_parser('decide');d.add_argument('--gate',choices=GATES,required=True);d.add_argument('--decision',choices=['approve','revise'],required=True);d.add_argument('--user-text',required=True);d.add_argument('--scope',required=True)
    c=sub.add_parser('compile');c.add_argument('--input',type=Path,required=True);c.add_argument('--output',type=Path,required=True)
    args=p.parse_args();root=args.root.resolve();root.mkdir(parents=True,exist_ok=True)
    if args.command=='init':
        if (root/'state.json').exists():raise ValueError('State exists; use it to resume.')
        save(root/'state.json',{'schema_version':1,'created_at':now(),'gates':{g:{'status':'pending'} for g in GATES}})
    elif args.command=='decide':record(root,args.gate,args.decision,args.user_text,args.scope)
    elif args.command=='check':check(root,args.stage);print('Stage gate check passed:',args.stage)
    else:
        check(root,'draft')
        result=compile_text(args.input.read_text(encoding='utf-8'),read(root/'corpus/source_registry.json'))
        try:
            with args.output.open('x', encoding='utf-8') as output:
                output.write(result)
        except FileExistsError:
            p.error(f'Output exists. Choose a new filename: {args.output}')
        print('Compiled a draft, not a human-approved final.')


if __name__=='__main__':main()
