#!/usr/bin/env python3
# Two-layer checker for s0038 payroll deductions.
# runtime: sees only input and output; grade: adds comparison with case['expected'].
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOL = 0.005
EMP_NUM = ['gross_pay', 'retirement_401k', 'health_premium', 'fed_taxable_wages',
           'fica_wages', 'federal_income_tax', 'social_security_tax', 'medicare_tax',
           'state_income_tax', 'union_dues', 'garnishment', 'total_deductions', 'net_pay']
EMP_KEYS = ['name', 'ss_status'] + EMP_NUM
SUM_KEYS = ['gross_pay', 'net_pay', 'federal_income_tax', 'social_security_tax',
            'medicare_tax', 'state_income_tax', 'retirement_401k', 'health_premium',
            'union_dues', 'garnishment']
TOT_KEYS = SUM_KEYS + ['employer_social_security', 'employer_medicare', 'federal_deposit_due']
STATUS = ('full', 'partial', 'none')


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _close(a: float, b: float) -> bool:
    return abs(a - b) < TOL


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, ['FIX: Output is empty.']
    if text.startswith('```'):
        return None, ['FIX: Remove the ``` fences; output only the JSON object.']
    try:
        return json.loads(text), []
    except ValueError:
        return None, ['FIX: Output is not a single valid JSON object (no extra text allowed).']


def _structure(data: Any, src: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ['FIX: Top level must be a JSON object.']
    if set(data) != {'company', 'employees', 'totals'}:
        return ['FIX: Top-level keys must be exactly company, employees, totals.']
    if not isinstance(data['company'], str):
        fixes.append('FIX: company must be a string.')
    elif data['company'] not in src:
        fixes.append('FIX: company must be copied exactly from the input.')
    emps = data['employees']
    if not isinstance(emps, list) or not emps:
        return fixes + ['FIX: employees must be a non-empty array.']
    for i, e in enumerate(emps):
        tag = 'employees[%d]' % i
        if not isinstance(e, dict) or set(e) != set(EMP_KEYS):
            fixes.append('FIX: %s must have exactly the keys %s.' % (tag, ', '.join(EMP_KEYS)))
            continue
        if not isinstance(e['name'], str):
            fixes.append('FIX: %s name must be a string.' % tag)
        elif e['name'] not in src:
            fixes.append('FIX: %s name must be copied exactly from the input.' % tag)
        if e['ss_status'] not in STATUS:
            fixes.append('FIX: %s ss_status must be full, partial or none.' % tag)
        for k in EMP_NUM:
            if not _isnum(e[k]):
                fixes.append('FIX: %s %s must be a number (no quotes).' % (tag, k))
    t = data['totals']
    if not isinstance(t, dict) or set(t) != set(TOT_KEYS):
        fixes.append('FIX: totals must have exactly the keys %s.' % ', '.join(TOT_KEYS))
    else:
        for k in TOT_KEYS:
            if not _isnum(t[k]):
                fixes.append('FIX: totals %s must be a number (no quotes).' % k)
    return fixes


def _arith(data: dict) -> list[str]:
    fixes: list[str] = []
    emps = data['employees']
    for i, e in enumerate(emps):
        tag = 'employees[%d] (%s)' % (i, e['name'])
        if not _close(e['gross_pay'] - e['retirement_401k'] - e['health_premium'], e['fed_taxable_wages']):
            fixes.append('FIX: %s fed_taxable_wages must be gross_pay - retirement_401k - health_premium.' % tag)
        if not _close(e['gross_pay'] - e['health_premium'], e['fica_wages']):
            fixes.append('FIX: %s fica_wages must be gross_pay - health_premium.' % tag)
        parts = ['retirement_401k', 'health_premium', 'federal_income_tax', 'social_security_tax',
                 'medicare_tax', 'state_income_tax', 'union_dues', 'garnishment']
        s = sum(e[k] for k in parts)
        if not _close(s, e['total_deductions']):
            fixes.append('FIX: %s total_deductions must be the sum of the 8 deductions (%.2f).' % (tag, s))
        if not _close(e['gross_pay'] - e['total_deductions'], e['net_pay']):
            fixes.append('FIX: %s net_pay must be gross_pay - total_deductions.' % tag)
        if e['ss_status'] == 'none' and e['social_security_tax'] != 0:
            fixes.append('FIX: %s ss_status none means social_security_tax is 0.' % tag)
    t = data['totals']
    for k in SUM_KEYS:
        s = sum(e[k] for e in emps)
        if not _close(s, t[k]):
            fixes.append('FIX: totals %s must be the sum over employees (%.2f).' % (k, s))
    if not _close(t['employer_social_security'], t['social_security_tax']):
        fixes.append('FIX: employer_social_security must equal totals social_security_tax.')
    if not _close(t['employer_medicare'], t['medicare_tax']):
        fixes.append('FIX: employer_medicare must equal totals medicare_tax.')
    dep = t['federal_income_tax'] + 2 * (t['social_security_tax'] + t['medicare_tax'])
    if not _close(dep, t['federal_deposit_due']):
        fixes.append('FIX: federal_deposit_due must be federal_income_tax + 2 x (social_security_tax + medicare_tax) = %.2f.' % dep)
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if fixes:
        return fixes
    src = case_input if isinstance(case_input, str) else json.dumps(case_input)
    fixes = _structure(data, src)
    if fixes:
        return fixes
    return _arith(data)


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            out.append('FAIL: %s has wrong keys or type.' % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, out)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append('FAIL: %s has wrong length or type.' % path)
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, '%s[%d]' % (path, i), out)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            out.append('FAIL: %s differs.' % path)
    elif isinstance(exp, (int, float)):
        if not _isnum(got) or abs(got - exp) >= TOL:
            out.append('FAIL: %s expected %s.' % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append('FAIL: %s expected %r.' % (path, exp))
    elif exp != got:
        out.append('FAIL: %s differs.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    data, perr = _parse(output)
    if perr:
        return errors or perr
    expected = case['expected']
    if isinstance(expected, str):
        expected = json.loads(expected)
    _cmp(expected, data, 'answer', errors)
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
