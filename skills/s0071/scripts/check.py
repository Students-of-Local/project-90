#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f'FIX: Output is not valid JSON ({e}). Return only one JSON object.'


def _num_ok(a: Any, b: Any) -> bool:
    if type(a) not in (int, float) or type(b) not in (int, float):
        return False
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    tol = 0.005
    return math.isfinite(a) and abs(float(a) - float(b)) < tol


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ['FIX: Output is empty.']
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ['FIX: Top-level value must be a JSON object.']
    for k in ('site', 'line_items', 'contingency', 'total'):
        if k not in obj:
            fixes.append(f'FIX: Missing key "{k}".')
    extra = set(obj) - {'site', 'line_items', 'contingency', 'total'}
    if extra:
        fixes.append(f'FIX: Remove extra keys: {sorted(extra)}.')
    if isinstance(obj.get('line_items'), list):
        for i, it in enumerate(obj['line_items']):
            if not isinstance(it, dict):
                fixes.append(f'FIX: line_items[{i}] must be an object.')
                continue
            if it.get('category') not in ('repair', 'preventive_maintenance'):
                fixes.append(f'FIX: line_items[{i}].category must be "repair" or "preventive_maintenance".')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    exp = case['expected']
    obj = json.loads(output)
    if type(obj.get('site')) is not str or obj['site'] != exp['site']:
        errors.append('FAIL: site mismatch.')
    items = obj.get('line_items')
    if type(items) is not list or len(items) != len(exp['line_items']):
        errors.append('FAIL: line_items length mismatch.')
    else:
        for i, (g, e) in enumerate(zip(items, exp['line_items'])):
            if type(g.get('category')) is not str or g['category'] != e['category']:
                errors.append(f'FAIL: line_items[{i}].category mismatch.')
            if type(g.get('quantity')) is not int or g['quantity'] != e['quantity']:
                errors.append(f'FAIL: line_items[{i}].quantity mismatch.')
            if not _num_ok(g.get('unit_cost'), e['unit_cost']):
                errors.append(f'FAIL: line_items[{i}].unit_cost mismatch.')
            if not _num_ok(g.get('subtotal'), e['subtotal']):
                errors.append(f'FAIL: line_items[{i}].subtotal mismatch.')
    if not _num_ok(obj.get('contingency'), exp['contingency']):
        errors.append('FAIL: contingency mismatch.')
    if not _num_ok(obj.get('total'), exp['total']):
        errors.append('FAIL: total mismatch.')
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
