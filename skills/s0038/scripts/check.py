#!/usr/bin/env python3
"""Two-layer checker for s0038 (payroll deductions).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

EMP_NUM = ['gross_pay', 'retirement', 'health_premium', 'fit_wages', 'ss_wages', 'federal_tax',
           'social_security', 'medicare', 'state_tax', 'garnishment', 'total_deductions', 'net_pay']
EMP_KEYS = ['name'] + EMP_NUM + ['ss_limit']
TOT_KEYS = ['total_gross', 'total_deductions', 'total_net_pay', 'employer_fica', 'federal_deposit',
            'state_tax_payable', 'retirement_payable', 'garnishments_payable', 'health_premiums_payable']
TOP = ['company', 'employees', 'totals']
TOL = 0.001
SUM_TOL = 0.006


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    text = output.strip() if isinstance(output, str) else ''
    if not text:
        return None, ['FIX: Output is empty.']
    if text.startswith('```'):
        return None, ['FIX: Remove the ``` fences; reply with the JSON object only.']
    try:
        obj = json.loads(text)
    except ValueError:
        return None, ['FIX: Output is not valid JSON; reply with exactly one JSON object and no other text.']
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ['FIX: Top level must be a JSON object.']
    if set(obj.keys()) != set(TOP):
        return ['FIX: Top-level keys must be exactly company, employees, totals.']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(obj['company'], str) or obj['company'] not in text:
        fixes.append('FIX: company must be copied exactly from the register.')
    emps = obj['employees']
    if not isinstance(emps, list) or not emps:
        fixes.append('FIX: employees must be a non-empty list.')
        return fixes
    sums = {k: 0.0 for k in ['gross', 'ded', 'net', 'fica', 'fed', 'state', 'ret', 'garn', 'health']}
    all_ok = True
    for i, e in enumerate(emps):
        label = 'employee %d' % (i + 1)
        if not isinstance(e, dict) or set(e.keys()) != set(EMP_KEYS):
            fixes.append('FIX: %s must have exactly the keys %s.' % (label, ', '.join(EMP_KEYS)))
            all_ok = False
            continue
        bad = False
        for k in EMP_NUM:
            if not _isnum(e[k]):
                fixes.append('FIX: %s field %s must be a plain number.' % (label, k))
                bad = True
        if not isinstance(e['name'], str) or e['name'] not in text:
            fixes.append('FIX: %s name must be copied exactly from the register.' % label)
        if not isinstance(e['ss_limit'], str) or e['ss_limit'] not in ('capped', 'not_capped'):
            fixes.append('FIX: %s ss_limit must be capped or not_capped.' % label)
            bad = True
        if bad:
            all_ok = False
            continue
        parts = (e['retirement'] + e['health_premium'] + e['federal_tax'] + e['social_security']
                 + e['medicare'] + e['state_tax'] + e['garnishment'])
        if abs(parts - e['total_deductions']) > SUM_TOL:
            fixes.append('FIX: %s total_deductions must equal retirement + health_premium + federal_tax + social_security + medicare + state_tax + garnishment (%.2f).' % (label, parts))
        if abs(e['gross_pay'] - e['total_deductions'] - e['net_pay']) > SUM_TOL:
            fixes.append('FIX: %s net_pay must equal gross_pay - total_deductions (%.2f).' % (label, e['gross_pay'] - e['total_deductions']))
        fica = e['gross_pay'] - e['health_premium']
        if e['ss_wages'] > fica + SUM_TOL:
            fixes.append('FIX: %s ss_wages cannot be more than gross_pay - health_premium.' % label)
        is_capped = e['ss_wages'] < fica - SUM_TOL
        if is_capped != (e['ss_limit'] == 'capped'):
            fixes.append('FIX: %s ss_limit is capped only when ss_wages is below gross_pay - health_premium.' % label)
        if abs(e['fit_wages'] - max(0.0, e['gross_pay'] - e['retirement'] - e['health_premium'])) > SUM_TOL:
            fixes.append('FIX: %s fit_wages must equal gross_pay - retirement - health_premium.' % label)
        sums['gross'] += e['gross_pay']
        sums['ded'] += e['total_deductions']
        sums['net'] += e['net_pay']
        sums['fica'] += e['social_security'] + e['medicare']
        sums['fed'] += e['federal_tax']
        sums['state'] += e['state_tax']
        sums['ret'] += e['retirement']
        sums['garn'] += e['garnishment']
        sums['health'] += e['health_premium']
    t = obj['totals']
    if not isinstance(t, dict) or set(t.keys()) != set(TOT_KEYS):
        fixes.append('FIX: totals must have exactly the keys %s.' % ', '.join(TOT_KEYS))
        return fixes
    if not all(_isnum(t[k]) for k in TOT_KEYS):
        fixes.append('FIX: every totals value must be a plain number.')
        return fixes
    if all_ok:
        want = {
            'total_gross': sums['gross'],
            'total_deductions': sums['ded'],
            'total_net_pay': sums['net'],
            'employer_fica': sums['fica'],
            'federal_deposit': sums['fed'] + 2 * sums['fica'],
            'state_tax_payable': sums['state'],
            'retirement_payable': sums['ret'],
            'garnishments_payable': sums['garn'],
            'health_premiums_payable': sums['health'],
        }
        for k in TOT_KEYS:
            if abs(t[k] - want[k]) > SUM_TOL:
                fixes.append('FIX: totals.%s should be %.2f from the employee lines.' % (k, want[k]))
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append('FAIL: %s should be an object.' % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append('FAIL: %s keys differ from the expected keys.' % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: %s should be a list of %d items.' % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, '%s[%d]' % (path, i), errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append('FAIL: %s has the wrong value.' % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: %s has the wrong text.' % path)
    elif _isnum(exp):
        if not _isnum(got) or abs(got - exp) > TOL:
            errs.append('FAIL: %s has the wrong number.' % path)
    else:
        if got != exp:
            errs.append('FAIL: %s has the wrong value.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    obj, perr = _parse(output)
    if perr:
        return errors or perr
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    _cmp(expected, obj, 'answer', errors)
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
