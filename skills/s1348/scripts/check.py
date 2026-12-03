#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ['shop', 'supplier', 'order_date', 'order_total', 'lines']
LINE_KEYS = ['part_name', 'quantity', 'status', 'line_total']
STATUSES = {'order', 'backorder', 'discontinued'}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f'FIX: Output is not valid JSON ({e}).'


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict) or list(obj.keys()) != KEYS:
        fixes.append('FIX: Top-level keys must be exactly shop, supplier, order_date, order_total, lines in that order.')
        return fixes
    if not isinstance(obj['lines'], list):
        fixes.append('FIX: lines must be an array.')
        return fixes
    for i, ln in enumerate(obj['lines']):
        if not isinstance(ln, dict) or list(ln.keys()) != LINE_KEYS:
            fixes.append(f'FIX: line {i} must have keys part_name, quantity, status, line_total.')
            continue
        if ln['status'] not in STATUSES:
            fixes.append(f'FIX: line {i} status must be order, backorder, or discontinued.')
    return fixes


def _num_eq(a, b) -> bool:
    if type(a) is bool or type(b) is bool:
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case['expected']
    for k in ['shop', 'supplier', 'order_date']:
        if type(obj[k]) is not str or obj[k] != exp[k]:
            errors.append(f'FAIL: {k} mismatch.')
    if not _num_eq(obj['order_total'], exp['order_total']):
        errors.append('FAIL: order_total mismatch.')
    if len(obj['lines']) != len(exp['lines']):
        errors.append('FAIL: line count mismatch.')
        return errors
    for i, (g, e) in enumerate(zip(obj['lines'], exp['lines'])):
        if type(g['part_name']) is not str or g['part_name'] != e['part_name']:
            errors.append(f'FAIL: line {i} part_name mismatch.')
        if type(g['quantity']) is not int or g['quantity'] != e['quantity']:
            errors.append(f'FAIL: line {i} quantity mismatch.')
        if type(g['status']) is not str or g['status'] != e['status']:
            errors.append(f'FAIL: line {i} status mismatch.')
        if not _num_eq(g['line_total'], e['line_total']):
            errors.append(f'FAIL: line {i} line_total mismatch.')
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
