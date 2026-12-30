"""Offline gap-analysis state, identification stages, and the human gap gate."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

STAGES = ['extraction', 'verification', 'reconnaissance']
GATES = ['gap']
STAGE_BINDINGS = {
    'extraction': ['candidates/registry.json'],
    'verification': ['candidates/registry.json', 'audit/verification.md'],
    'reconnaissance': ['candidates/registry.json', 'audit/verification.md', 'audit/reconnaissance.md'],
}
BINDINGS = {'gap': STAGE_BINDINGS['reconnaissance'] + ['20-gaps.md', 'memory/gap-decisions.json']}
REQUIRES = {'extraction': [], 'verification': ['extraction'], 'reconnaissance': ['verification'], 'gap': STAGES + GATES}


def now():
    return datetime.now().astimezone().isoformat()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def signature(root, gate):
    names = STAGE_BINDINGS[gate] if gate in STAGES else BINDINGS[gate]
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in names}


def valid(root, state, stage):
    if stage in STAGES:
        item = state['stages'][stage]
        if item.get('status') != 'completed':
            return False
        try:
            return (item.get('artifacts') == signature(root, stage)
                    and all(valid(root, state, name) for name in REQUIRES[stage]))
        except FileNotFoundError:
            return False
    item = state['gates']['gap']
    if item.get('status') != 'approved':
        return False
    try:
        decisions = read(root / 'memory/gap-decisions.json')
        validate_decisions(root, decisions)
        return (item.get('artifacts') == signature(root, 'gap')
                and all(valid(root, state, name) for name in STAGES))
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return False


def check(root, stage):
    state = read(root / 'state.json')
    missing = [name for name in REQUIRES[stage] if not valid(root, state, name)]
    if stage in STAGES and not valid(root, state, stage):
        missing.append(stage)
    if missing:
        raise ValueError('Missing or stale stages/gates: ' + ', '.join(missing))
    return True


def complete(root, stage):
    state = read(root / 'state.json')
    prior = [name for name in REQUIRES[stage] if name in STAGES]
    missing = [name for name in prior if not valid(root, state, name)]
    if missing:
        raise ValueError('Complete preceding stages first: ' + ', '.join(missing))
    try:
        artifacts = signature(root, stage)
    except FileNotFoundError as exc:
        raise ValueError('Missing stage artifact: ' + str(exc.filename)) from exc
    state['stages'][stage] = {'status': 'completed', 'time': now(), 'artifacts': artifacts}
    save(root / 'state.json', state)


def validate_decisions(root, decisions):
    registry = read(root / 'candidates/registry.json')
    candidates = registry.get('candidates', [])
    ids = [item['id'] for item in candidates]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError('Candidate registry must have unique, nonempty IDs.')
    if not isinstance(decisions, list) or not decisions:
        raise ValueError('Per-gap decisions must be a nonempty JSON array.')
    seen = []
    for item in decisions:
        if not isinstance(item, dict):
            raise ValueError('Each per-gap decision must be an object.')
        gap_id = item.get('gap_id')
        if gap_id not in ids or gap_id in seen:
            raise ValueError('Unknown or duplicate gap ID: ' + str(gap_id))
        seen.append(gap_id)
        if item.get('decision') not in ('agree', 'overturn', 'revise'):
            raise ValueError('Decision must be agree, overturn, or revise: ' + gap_id)
        if not isinstance(item.get('reason'), str) or not item['reason'].strip():
            raise ValueError('A real per-gap reason is required: ' + gap_id)
        if not isinstance(item.get('user_text'), str) or not item['user_text'].strip():
            raise ValueError('A real per-gap user quotation is required: ' + gap_id)
    if set(seen) != set(ids):
        raise ValueError('Missing per-gap decisions: ' + ', '.join(sorted(set(ids) - set(seen))))


def decide(root, decision, user_text, scope, decisions_file=None):
    state = read(root / 'state.json')
    if not user_text.strip() or not scope.strip():
        raise ValueError('A real user quotation and scope are required.')
    check(root, 'reconnaissance')
    if decision == 'approve':
        if decisions_file is None:
            raise ValueError('Approval requires --decisions-file with a reason and quotation for every gap.')
        decisions = read(Path(decisions_file))
        validate_decisions(root, decisions)
        for name in BINDINGS['gap']:
            if name != 'memory/gap-decisions.json' and not (root / name).is_file():
                raise ValueError('Missing binding artifact: ' + name)
        save(root / 'memory/gap-decisions.json', decisions)
        try:
            artifacts = signature(root, 'gap')
        except FileNotFoundError as exc:
            raise ValueError('Missing binding artifact: ' + exc.filename) from exc
    else:
        artifacts = {}
    item = {'status': 'approved' if decision == 'approve' else 'revision_requested', 'actor': 'user',
            'time': now(), 'user_text': user_text, 'scope': scope, 'artifacts': artifacts}
    previous = state['gates']['gap']
    if previous.get('status') != 'pending':
        state.setdefault('gate_history', []).append(previous)
    state['gates']['gap'] = item
    save(root / 'state.json', state)
    path = root / 'memory/decisions.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as handle:
        handle.write(f'\n## gap — {item["time"]}\n\n- 裁决者：用户\n- 决定：{decision}\n- 原话：{user_text}\n- 适用范围：{scope}\n- 绑定文件：' + ', '.join(artifacts) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('init')
    c = sub.add_parser('complete')
    c.add_argument('--stage', choices=STAGES, required=True)
    c = sub.add_parser('check')
    c.add_argument('--stage', choices=STAGES + GATES, required=True)
    d = sub.add_parser('decide')
    d.add_argument('--decision', choices=['approve', 'revise'], required=True)
    d.add_argument('--user-text', required=True)
    d.add_argument('--scope', required=True)
    d.add_argument('--decisions-file', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if args.command == 'init':
        if (root / 'state.json').exists():
            raise ValueError('State exists; use it to resume.')
        save(root / 'state.json', {'schema_version': 2, 'created_at': now(),
                                   'stages': {s: {'status': 'pending'} for s in STAGES},
                                   'gates': {g: {'status': 'pending'} for g in GATES}})
    elif args.command == 'complete':
        complete(root, args.stage)
    elif args.command == 'decide':
        decide(root, args.decision, args.user_text, args.scope, args.decisions_file)
    else:
        check(root, args.stage)
        print('Stage check passed:', args.stage)


if __name__ == '__main__':
    main()
