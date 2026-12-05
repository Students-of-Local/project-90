#!/usr/bin/env python3
"""Two-layer checker for s1273 payroll tax return preparation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

MONEY = [
    'total_wages', 'taxable_ss_wages', 'taxable_medicare_wages', 'taxable_fui_wages',
    'employee_fica_tax', 'employer_fica_tax', 'fui_tax', 'federal_withholding_total',
    'total_liability', 'total_deposits', 'balance_due', 'overpayment',
]
KEYS = ['employer', 'period_end', 'filing_due'] + MONEY + ['filing_status']


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ['FIX: Output must be one JSON object.']
    for k in KEYS:
        if k not in obj:
            fixes.append(f'FIX: Missing key {k}.')
    for k in MONEY:
        if k in obj and not isinstance(obj[k], (int, float)) or isinstance(obj.get(k), bool):
            fixes.append(f'FIX: {k} must be a number.')
    if obj.get('filing_status') not in ('balance_due', 'overpaid', 'settled'):
        fixes.append('FIX: filing_status must be balance_due, overpaid or settled.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    exp = case['expected']
    obj = _parse(output)
    for k in KEYS:
        if k not in exp:
            continue
        if k in MONEY:
            if type(obj[k]) not in (int, float) or type(exp[k]) not in (int, float):
                errors.append(f'FAIL: {k} type mismatch.')
            elif abs(float(obj[k]) - float(exp[k])) > 0.004:
                errors.append(f'FAIL: {k} expected {exp[k]} got {obj[k]}.')
        else:
            if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
                errors.append(f'FAIL: {k} expected {exp[k]!r} got {obj[k]!r}.')
    extra = set(obj) - set(KEYS)
    if extra:
        errors.append(f'FAIL: unexpected keys {sorted(extra)}.')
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
