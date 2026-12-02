#!/usr/bin/env python3
"""Two-layer checker for s0151 (online store revenue and expenses).

Output must be one JSON object with 7 money numbers and an integer units_sold.
Money values are compared with tolerance 0.005 (less than one cent).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

MONEY = ['gross_sales', 'refunds', 'net_revenue', 'marketplace_fees',
         'other_expenses', 'total_expenses', 'net_profit']
INTS = ['units_sold']
KEYS = MONEY + INTS
TOL = 0.005
CONSIST_TOL = 0.011


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _parse(output: Any):
    if not isinstance(output, str):
        return None, ['FIX: Output must be text containing one JSON object.']
    text = output.strip()
    if not text:
        return None, ['FIX: Output is empty.']
    if text.startswith('```') or text.endswith('```'):
        return None, ['FIX: Remove the ``` fences; output only the JSON object.']
    try:
        obj = json.loads(text)
    except (ValueError, RecursionError):
        return None, ['FIX: Output is not valid JSON. Output only one JSON object, no extra text.']
    if not isinstance(obj, dict):
        return None, ['FIX: Output must be a JSON object with the 8 required keys.']
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append('FIX: Missing key ' + k + '.')
    for k in obj:
        if k not in KEYS:
            fixes.append('FIX: Remove unknown key ' + str(k) + '.')
    if fixes:
        return fixes
    for k in MONEY:
        v = obj[k]
        if not _isnum(v):
            fixes.append('FIX: ' + k + ' must be a JSON number, not text or true/false.')
        elif not math.isfinite(v):
            fixes.append('FIX: ' + k + ' must be a finite number.')
    v = obj['units_sold']
    if isinstance(v, bool) or not isinstance(v, int):
        fixes.append('FIX: units_sold must be a whole number (integer).')
    elif v < 0:
        fixes.append('FIX: units_sold cannot be negative.')
    if fixes:
        return fixes
    if abs(obj['gross_sales'] - obj['refunds'] - obj['net_revenue']) > CONSIST_TOL:
        fixes.append('FIX: net_revenue must equal gross_sales minus refunds.')
    if abs(obj['marketplace_fees'] + obj['other_expenses'] - obj['total_expenses']) > CONSIST_TOL:
        fixes.append('FIX: total_expenses must equal marketplace_fees plus other_expenses.')
    if abs(obj['net_revenue'] - obj['total_expenses'] - obj['net_profit']) > CONSIST_TOL:
        fixes.append('FIX: net_profit must equal net_revenue minus total_expenses.')
    for k in ['gross_sales', 'refunds', 'marketplace_fees', 'other_expenses', 'total_expenses']:
        if obj[k] < 0:
            fixes.append('FIX: ' + k + ' cannot be negative.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case['input'], output))
    obj, parse_fixes = _parse(output)
    if obj is None:
        return errors or parse_fixes
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            errors.append('FAIL: expected answer is unreadable.')
            return errors
    if not isinstance(expected, dict):
        errors.append('FAIL: expected answer is not an object.')
        return errors
    if set(obj.keys()) != set(expected.keys()):
        errors.append('FAIL: keys differ from the expected keys.')
    for k, ev in expected.items():
        if k not in obj:
            errors.append('FAIL: missing ' + k + '.')
            continue
        v = obj[k]
        if k in INTS or (isinstance(ev, int) and not isinstance(ev, bool) and k not in MONEY):
            if isinstance(v, bool) or not isinstance(v, int) or v != ev:
                errors.append('FAIL: ' + k + ' is wrong.')
        elif _isnum(ev):
            if not _isnum(v) or not math.isfinite(v) or abs(v - ev) >= TOL:
                errors.append('FAIL: ' + k + ' is wrong.')
        else:
            if type(v) is not type(ev) or v != ev:
                errors.append('FAIL: ' + k + ' is wrong.')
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
