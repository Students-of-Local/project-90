#!/usr/bin/env python3
"""Two-layer checker for s1080: loan posting record."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {'current', 'late', 'paid_off'}
KEYS = ['loan_id', 'status', 'outstanding_principal', 'interest_accrued', 'fees_outstanding', 'next_due_date']


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ['FIX: Output must be a single JSON object with no fences or prose.']
    if not isinstance(obj, dict):
        return None, ['FIX: Output must be a JSON object.']
    fixes = []
    extra = set(obj) - set(KEYS)
    missing = set(KEYS) - set(obj)
    if extra:
        fixes.append(f'FIX: Remove extra keys: {sorted(extra)}.')
    if missing:
        fixes.append(f'FIX: Add missing keys: {sorted(missing)}.')
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if obj.get('status') not in STATUSES:
        fixes.append('FIX: status must be one of current, late, paid_off.')
    for k in ('outstanding_principal', 'interest_accrued', 'fees_outstanding'):
        v = obj.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v < 0:
            fixes.append(f'FIX: {k} must be a non-negative number.')
    d = obj.get('next_due_date')
    if not isinstance(d, str) or len(d) != 10 or d[4] != '-' or d[7] != '-':
        fixes.append('FIX: next_due_date must be YYYY-MM-DD.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    exp = case['expected']
    obj = json.loads(output)
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f'FAIL: {k} has wrong JSON type.')
            continue
        if isinstance(ev, float) or isinstance(ev, int):
            if abs(float(ev) - float(ov)) > 0.005:
                errors.append(f'FAIL: {k} expected {ev}, got {ov}.')
        elif ev != ov:
            errors.append(f'FAIL: {k} expected {ev!r}, got {ov!r}.')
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
