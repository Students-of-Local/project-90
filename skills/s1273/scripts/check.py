#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ['employer', 'quarter', 'social_security_tax', 'medicare_tax', 'total_tax_liability', 'balance_due', 'due_date', 'filing_status']
NUM_KEYS = ['social_security_tax', 'medicare_tax', 'total_tax_liability', 'balance_due']


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f'FIX: Output is not valid JSON ({e}). Return only the JSON object.'


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = []
    if not isinstance(obj, dict):
        return ['FIX: Output must be a JSON object.']
    for k in KEYS:
        if k not in obj:
            fixes.append(f'FIX: Missing key {k}.')
    for k in NUM_KEYS:
        v = obj.get(k)
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))):
            fixes.append(f'FIX: {k} must be a number, not a string.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case['expected']
    for k in KEYS:
        if k not in exp:
            continue
        ev, ov = exp[k], obj.get(k)
        if k in NUM_KEYS:
            if isinstance(ov, bool) or not isinstance(ov, (int, float)) or abs(float(ov) - float(ev)) > 0.005:
                errors.append(f'FAIL: {k} expected {ev}, got {ov}.')
        else:
            if type(ov) is not type(ev) or ov != ev:
                errors.append(f'FAIL: {k} expected {ev!r}, got {ov!r}.')
    if set(obj.keys()) != set(KEYS):
        errors.append('FAIL: Output keys do not match the required set.')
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
