#!/usr/bin/env python3
"""Two-layer checker for s0311 (warehouse documentation JSON).

Layer 1 (runtime): sees only the input text and the answer; returns FIX: lines.
Layer 2 (grade): runtime plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CATS = ['numeric', 'text', 'temporal']
KEYS = ['primary', 'foreign', 'attribute']
YESNO = ['yes', 'no']
CARD = ['one_to_one', 'one_to_many']
PART = ['mandatory', 'optional']
SYMS = ['||--o{', '|o--o{', '||--o|', '|o--o|']
SHAPES = ['terminator', 'rectangle', 'diamond']

TOP = {
    'subject_area': 'str', 'process_name': 'str', 'column_metadata': 'list',
    'er_relationships': 'list', 'process_flow': 'list', 'column_count': 'int',
    'relationship_count': 'int', 'step_count': 'int', 'decision_count': 'int',
}
COLS = {
    'table_name': 'str', 'column_name': 'str', 'data_category': CATS,
    'key_type': KEYS, 'is_required': YESNO,
}
RELS = {
    'child_table': 'str', 'parent_table': 'str', 'fk_column': 'str',
    'cardinality': CARD, 'parent_participation': PART, 'mermaid_symbol': SYMS,
}
STEPS = {
    'step_no': 'int', 'step_name': 'str', 'owner': 'str', 'shape': SHAPES,
    'next_step': 'str', 'handoff': YESNO,
}


def _parse(output: str):
    s = output.strip()
    if s.startswith('```'):
        lines = s.splitlines()
        lines = lines[1:]
        if lines and lines[-1].strip() == '```':
            lines = lines[:-1]
        s = chr(10).join(lines).strip()
    try:
        return json.loads(s), None
    except Exception as exc:
        return None, 'FIX: Output is not valid JSON (' + str(exc)[:60] + '). Reply with one JSON object only.'


def _obj_ok(o: Any, spec: dict, label: str, fixes: list) -> bool:
    if not isinstance(o, dict):
        fixes.append(f'FIX: {label} must be a JSON object.')
        return False
    ok = True
    for k in spec:
        if k not in o:
            fixes.append(f'FIX: {label} is missing key {k!r}.')
            ok = False
    for k in o:
        if k not in spec:
            fixes.append(f'FIX: {label} has an extra key {k!r}; remove it.')
            ok = False
    if not ok:
        return False
    for k, sp in spec.items():
        v = o[k]
        if sp == 'str':
            good = isinstance(v, str)
        elif sp == 'int':
            good = isinstance(v, int) and not isinstance(v, bool)
        elif sp == 'list':
            good = isinstance(v, list)
        else:
            good = isinstance(v, str) and v in sp
        if not good:
            if isinstance(sp, list):
                fixes.append(f'FIX: {label} key {k!r} must be one of {sp}.')
            else:
                fixes.append(f'FIX: {label} key {k!r} has the wrong type (needs {sp}).')
            ok = False
    return ok


def _txt(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not _obj_ok(obj, TOP, 'The answer', fixes):
        return fixes
    groups = [('column_metadata', COLS), ('er_relationships', RELS), ('process_flow', STEPS)]
    for name, spec in groups:
        rows = obj[name]
        if not rows:
            fixes.append(f'FIX: {name} must have at least one row.')
        for i, row in enumerate(rows):
            _obj_ok(row, spec, f'{name}[{i}]', fixes)
    if fixes:
        return fixes
    text = _txt(case_input)
    for k in ('subject_area', 'process_name'):
        if obj[k] not in text:
            fixes.append(f'FIX: {k} {obj[k]!r} is not written that way in the input; copy it exactly.')
    for name, spec in groups:
        for i, row in enumerate(obj[name]):
            for k, sp in spec.items():
                if sp == 'str' and row[k] not in text:
                    fixes.append(f'FIX: {name}[{i}] {k} {row[k]!r} is not in the input; copy it exactly.')
    for i, r in enumerate(obj['er_relationships']):
        left = '||' if r['parent_participation'] == 'mandatory' else '|o'
        right = 'o{' if r['cardinality'] == 'one_to_many' else 'o|'
        want = left + '--' + right
        if r['mermaid_symbol'] != want:
            fixes.append(f'FIX: er_relationships[{i}] mermaid_symbol must be {want!r} for {r["parent_participation"]} + {r["cardinality"]}.')
    prev = None
    for i, s in enumerate(obj['process_flow']):
        if s['step_no'] != i + 1:
            fixes.append(f'FIX: process_flow[{i}] step_no must be {i + 1}.')
        want = 'no' if prev is None or s['owner'] == prev else 'yes'
        if s['handoff'] != want:
            fixes.append(f'FIX: process_flow[{i}] handoff must be {want!r} (compare owner with the previous step).')
        prev = s['owner']
    counts = [
        ('column_count', len(obj['column_metadata'])),
        ('relationship_count', len(obj['er_relationships'])),
        ('step_count', len(obj['process_flow'])),
        ('decision_count', sum(1 for s in obj['process_flow'] if s['shape'] == 'diamond')),
    ]
    for k, want in counts:
        if obj[k] != want:
            fixes.append(f'FIX: {k} must be {want}.')
    return fixes


def _diff(a: Any, b: Any, path: str, out: list) -> None:
    if isinstance(b, dict):
        if not isinstance(a, dict):
            out.append(f'FAIL: {path} should be an object.')
            return
        for k in b:
            if k not in a:
                out.append(f'FAIL: {path}.{k} is missing.')
            else:
                _diff(a[k], b[k], f'{path}.{k}', out)
        for k in a:
            if k not in b:
                out.append(f'FAIL: {path}.{k} is not expected.')
        return
    if isinstance(b, list):
        if not isinstance(a, list):
            out.append(f'FAIL: {path} should be an array.')
            return
        if len(a) != len(b):
            out.append(f'FAIL: {path} has {len(a)} items, expected {len(b)}.')
            return
        for i in range(len(b)):
            _diff(a[i], b[i], f'{path}[{i}]', out)
        return
    if type(a) is not type(b):
        out.append(f'FAIL: {path} has the wrong type.')
        return
    if isinstance(b, float):
        if abs(a - b) > 1e-9:
            out.append(f'FAIL: {path} is {a}, expected {b}.')
        return
    if a != b:
        out.append(f'FAIL: {path} is {a!r}, expected {b!r}.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case['input'], output))
    obj, err = _parse(output) if isinstance(output, str) and output.strip() else (None, 'empty')
    if err:
        return errors or ['FAIL: output could not be parsed.']
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    _diff(obj, expected, 'answer', errors)
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=['runtime', 'grade'])
    ap.add_argument('--case', required=True)
    ap.add_argument('--output', required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding='utf-8'))
    output = Path(args.output).read_text(encoding='utf-8')
    issues = check_runtime(case['input'], output) if args.phase == 'runtime' else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print('PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
