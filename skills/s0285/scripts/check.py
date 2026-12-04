#!/usr/bin/env python3
"""Two-layer checker for s0285 (documentation plan from system handoff notes).

Layer 1 (runtime): sees only the input text and the answer.
Layer 2 (grade): runtime checks plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DOCS = ['design_specification', 'installation_instructions', 'system_information']
SECTION_DOC = {
    'architecture': 'design_specification',
    'interfaces': 'design_specification',
    'data_model': 'design_specification',
    'before_you_begin': 'installation_instructions',
    'procedure': 'installation_instructions',
    'post_install_checks': 'installation_instructions',
    'contacts': 'system_information',
    'limits': 'system_information',
    'troubleshooting': 'system_information',
    'operations': 'system_information',
}
KEYS = ['system', 'release', 'items', 'design_count', 'install_count', 'info_count', 'missing_documents']
ITEM_KEYS = ['entry_id', 'document', 'section']
COUNT_KEYS = [('design_count', 'design_specification'),
              ('install_count', 'installation_instructions'),
              ('info_count', 'system_information')]


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and abs(v) != float('inf') and v.is_integer()


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(case_input)


def _parse(output: str):
    t = output.strip()
    if not t:
        return None, 'FIX: Output is empty.'
    if t.startswith('```'):
        lines = t.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == '```':
            t = '\n'.join(lines[1:-1]).strip()
    try:
        return json.loads(t), None
    except ValueError:
        return None, 'FIX: Output is not valid JSON. Reply with one JSON object only, no extra text.'


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ['FIX: Output must be one JSON object.']
    fixes: list[str] = []
    for k in KEYS:
        if k not in data:
            fixes.append(f'FIX: Missing key {k!r}.')
    for k in data:
        if k not in KEYS:
            fixes.append(f'FIX: Remove unknown key {k!r}.')
    if fixes:
        return fixes
    src = _text(case_input)
    for k in ('system', 'release'):
        v = data[k]
        if not isinstance(v, str):
            fixes.append(f'FIX: {k!r} must be a string.')
        elif v not in src:
            fixes.append(f'FIX: {k!r} value {v!r} is not written in the input; copy it exactly from the header.')
    items = data['items']
    if not isinstance(items, list) or not items:
        fixes.append('FIX: "items" must be a non-empty list with one object per note.')
        return fixes
    counts = {d: 0 for d in DOCS}
    seen = set()
    for i, it in enumerate(items, 1):
        if not isinstance(it, dict):
            fixes.append(f'FIX: items[{i}] must be an object.')
            continue
        bad_keys = [k for k in ITEM_KEYS if k not in it] + [k for k in it if k not in ITEM_KEYS]
        if bad_keys:
            fixes.append(f'FIX: items[{i}] must have exactly the keys entry_id, document, section.')
            continue
        eid, doc, sec = it['entry_id'], it['document'], it['section']
        if not all(isinstance(x, str) for x in (eid, doc, sec)):
            fixes.append(f'FIX: items[{i}] values must all be strings.')
            continue
        if eid not in src:
            fixes.append(f'FIX: items[{i}] entry_id {eid!r} is not in the input.')
        if eid in seen:
            fixes.append(f'FIX: entry_id {eid!r} is listed twice.')
        seen.add(eid)
        if doc not in DOCS:
            fixes.append(f'FIX: items[{i}] document {doc!r} is not one of {DOCS}.')
            continue
        if sec not in SECTION_DOC:
            fixes.append(f'FIX: items[{i}] section {sec!r} is not an allowed section.')
            continue
        if SECTION_DOC[sec] != doc:
            fixes.append(f'FIX: items[{i}] section {sec!r} belongs to {SECTION_DOC[sec]}, not {doc}.')
            continue
        counts[doc] += 1
    if not fixes:
        for key, doc in COUNT_KEYS:
            v = data[key]
            if not _is_int(v):
                fixes.append(f'FIX: {key!r} must be an integer.')
            elif int(v) != counts[doc]:
                fixes.append(f'FIX: {key!r} should be {counts[doc]} (count of items with document {doc}).')
        want = [d for d in DOCS if counts[d] == 0]
        if data['missing_documents'] != want:
            fixes.append(f'FIX: "missing_documents" should be {json.dumps(want)} (documents with zero items, in the fixed order).')
    return fixes


def _cmp(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if isinstance(b, bool):
        if a is not b:
            errs.append(f'FAIL: {path} should be {b!r}.')
    elif isinstance(b, int):
        if not _is_int(a) or int(a) != b:
            errs.append(f'FAIL: {path} should be {b!r}.')
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            errs.append(f'FAIL: {path} should be {b!r}.')
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            errs.append(f'FAIL: {path} should be {b!r}.')
    elif isinstance(b, dict):
        if not isinstance(a, dict):
            errs.append(f'FAIL: {path} should be an object.')
            return
        for k in b:
            if k not in a:
                errs.append(f'FAIL: {path}.{k} is missing.')
            else:
                _cmp(a[k], b[k], f'{path}.{k}', errs)
        for k in a:
            if k not in b:
                errs.append(f'FAIL: {path}.{k} is not expected.')
    elif isinstance(b, list):
        if not isinstance(a, list):
            errs.append(f'FAIL: {path} should be a list.')
            return
        if len(a) != len(b):
            errs.append(f'FAIL: {path} should have {len(b)} elements.')
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _cmp(x, y, f'{path}[{i}]', errs)
    elif a != b:
        errs.append(f'FAIL: {path} should be {b!r}.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    data, err = _parse(output)
    if err:
        return errors
    expected = case.get('expected')
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    _cmp(data, expected, 'answer', errors)
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=['runtime', 'grade'])
    ap.add_argument('--case', required=True)
    ap.add_argument('--output', required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding='utf-8'))
    output = Path(args.output).read_text(encoding='utf-8')
    if args.phase == 'runtime':
        issues = check_runtime(case['input'], output)
    else:
        issues = check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print('PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
