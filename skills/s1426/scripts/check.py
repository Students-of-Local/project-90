#!/usr/bin/env python3
"""Two-layer checker for s1426: biomass parts inventory reconciliation."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

DECISIONS = {'reorder', 'no_reorder', 'reorder_covered_by_open_po'}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f'FIX: Output is not valid JSON ({exc}). Return one JSON object only, no fences.'


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_num(v: Any) -> bool:
    return type(v) in (int, float) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ['FIX: Top level must be a JSON object.']
    for k in ('plant', 'as_of', 'parts'):
        if k not in obj:
            fixes.append(f'FIX: Missing key {k}.')
    if fixes:
        return fixes
    if not isinstance(obj['parts'], list):
        return ['FIX: parts must be an array.']
    for i, p in enumerate(obj['parts']):
        if not isinstance(p, dict):
            fixes.append(f'FIX: parts[{i}] must be an object.')
            continue
        if p.get('reorder_decision') not in DECISIONS:
            fixes.append(f'FIX: parts[{i}].reorder_decision must be one of reorder, no_reorder, reorder_covered_by_open_po.')
        if not _is_int(p.get('effective_on_hand')):
            fixes.append(f'FIX: parts[{i}].effective_on_hand must be an integer.')
        if not _is_int(p.get('reorder_quantity')):
            fixes.append(f'FIX: parts[{i}].reorder_quantity must be an integer.')
        if not _is_num(p.get('inventory_value')):
            fixes.append(f'FIX: parts[{i}].inventory_value must be a number.')
    return fixes


def _same_num(a: Any, b: Any) -> bool:
    if type(a) is not type(b) and not (_is_num(a) and _is_num(b)):
        return False
    if isinstance(a, float) or isinstance(b, float):
        return abs(float(a) - float(b)) < 0.005
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case['expected']
    if type(obj) is not dict or set(obj) != set(exp):
        return ['FAIL: top-level keys differ from expected.']
    if obj['plant'] != exp['plant']:
        errors.append('FAIL: plant differs.')
    if type(obj['as_of']) is not str or obj['as_of'] != exp['as_of']:
        errors.append('FAIL: as_of differs.')
    if len(obj['parts']) != len(exp['parts']):
        errors.append('FAIL: wrong number of parts.')
        return errors
    for i, (g, e) in enumerate(zip(obj['parts'], exp['parts'])):
        if set(g) != set(e):
            errors.append(f'FAIL: parts[{i}] keys differ.')
            continue
        for k in e:
            if k == 'inventory_value':
                if not _same_num(g[k], e[k]):
                    errors.append(f'FAIL: parts[{i}].{k} differs.')
            elif type(g[k]) is not type(e[k]) or g[k] != e[k]:
                errors.append(f'FAIL: parts[{i}].{k} differs.')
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
