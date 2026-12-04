#!/usr/bin/env python3
"""Two-layer checker for payroll deductions (s0038)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ['employee', 'gross_pay', 'retirement_deduction', 'health_deduction',
        'fed_taxable_wages', 'fica_wages', 'federal_tax', 'ss_status',
        'social_security', 'medicare', 'post_tax_deductions',
        'total_deductions', 'net_pay', 'tax_deposit_due']
TEXT = ['employee', 'ss_status']
NUMS = [k for k in KEYS if k not in TEXT]
STATUS = ['full', 'partial', 'capped']


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _parse(output: str):
    try:
        obj = json.loads(output.strip())
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ['FIX: Output is empty.']
    obj = _parse(output)
    if obj is None:
        return ['FIX: Reply with one JSON object only, no fences or extra words.']
    for k in KEYS:
        if k not in obj:
            fixes.append('FIX: missing key ' + k + '.')
    for k in obj:
        if k not in KEYS:
            fixes.append('FIX: remove unknown key ' + str(k) + '.')
    if fixes:
        return fixes
    for k in NUMS:
        if not _isnum(obj[k]):
            fixes.append('FIX: ' + k + ' must be a plain number.')
    for k in TEXT:
        if not isinstance(obj[k], str):
            fixes.append('FIX: ' + k + ' must be a string.')
    if fixes:
        return fixes
    if obj['ss_status'] not in STATUS:
        fixes.append('FIX: ss_status must be full, partial or capped.')
    if isinstance(case_input, str) and obj['employee'] not in case_input:
        fixes.append('FIX: employee must be copied exactly from the register.')
    for k in ['gross_pay', 'retirement_deduction', 'health_deduction', 'federal_tax',
              'social_security', 'medicare', 'post_tax_deductions']:
        if obj[k] < 0:
            fixes.append('FIX: ' + k + ' cannot be negative.')
    o = obj
    tol = 0.006
    parts = (o['retirement_deduction'] + o['health_deduction'] + o['federal_tax']
             + o['social_security'] + o['medicare'] + o['post_tax_deductions'])
    if abs(parts - o['total_deductions']) > tol:
        fixes.append('FIX: total_deductions must equal the sum of the six deduction lines.')
    if abs(o['gross_pay'] - o['total_deductions'] - o['net_pay']) > tol:
        fixes.append('FIX: net_pay must equal gross_pay minus total_deductions.')
    if abs(o['gross_pay'] - o['health_deduction'] - o['fica_wages']) > tol:
        fixes.append('FIX: fica_wages = gross_pay - health_deduction.')
    if abs(o['gross_pay'] - o['retirement_deduction'] - o['health_deduction'] - o['fed_taxable_wages']) > tol:
        fixes.append('FIX: fed_taxable_wages = gross_pay - retirement - health.')
    dep = o['federal_tax'] + 2 * (o['social_security'] + o['medicare'])
    if abs(dep - o['tax_deposit_due']) > tol:
        fixes.append('FIX: tax_deposit_due = federal_tax + 2 x (social_security + medicare).')
    if o['ss_status'] == 'capped' and o['social_security'] != 0:
        fixes.append('FIX: capped means social_security is 0.00.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case['expected']
    if not isinstance(exp, dict):
        return ['FAIL: bad expected value.']
    for k in exp:
        if k not in obj:
            errors.append('FAIL: missing ' + k)
    for k in obj:
        if k not in exp:
            errors.append('FAIL: unexpected key ' + k)
    if errors:
        return errors
    for k, ev in exp.items():
        v = obj[k]
        if isinstance(ev, str):
            if not isinstance(v, str) or v != ev:
                errors.append('FAIL: ' + k + ' is wrong.')
        elif _isnum(ev):
            if not _isnum(v) or abs(float(v) - float(ev)) > 0.004:
                errors.append('FAIL: ' + k + ' is wrong.')
        elif v != ev:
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
