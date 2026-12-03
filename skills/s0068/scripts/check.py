#!/usr/bin/env python3
"""Two-layer checker for s0068 (loss prevention exception and cash review).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

EXC = ('adherent', 'missing_approval', 'self_approved')
CASH = ('within_tolerance', 'shortage_document', 'shortage_escalate', 'overage_document')
OVERALL = ('all_clear', 'follow_up', 'escalate')
KEYS = {'store_name', 'exception_reviews', 'cash_reviews', 'net_variance',
        'exception_violation_count', 'cash_flag_count', 'overall'}


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _parse(output: str):
    text = output.strip() if isinstance(output, str) else ''
    if not text:
        return None, ['FIX: Output is empty. Reply with one JSON object.']
    if text.startswith('```') or text.endswith('```'):
        return None, ['FIX: Remove the ``` fences. Reply with the JSON object only.']
    try:
        data = json.loads(text)
    except ValueError:
        return None, ['FIX: Output is not valid JSON. Reply with exactly one JSON object and no other words.']
    if not isinstance(data, dict):
        return None, ['FIX: Output must be a JSON object, not a list or a single value.']
    return data, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    src = case_input if isinstance(case_input, str) else json.dumps(case_input)

    keys = set(data.keys())
    for k in sorted(KEYS - keys):
        fixes.append('FIX: Missing field "%s".' % k)
    for k in sorted(keys - KEYS):
        fixes.append('FIX: Remove unknown field "%s".' % k)
    if fixes:
        return fixes

    if not isinstance(data['store_name'], str) or data['store_name'] not in src:
        fixes.append('FIX: store_name must be a string copied exactly from the report.')
    if not _num(data['net_variance']):
        fixes.append('FIX: net_variance must be a plain number.')
    if not _int(data['exception_violation_count']) or data['exception_violation_count'] < 0:
        fixes.append('FIX: exception_violation_count must be a whole number, 0 or more.')
    if not _int(data['cash_flag_count']) or data['cash_flag_count'] < 0:
        fixes.append('FIX: cash_flag_count must be a whole number, 0 or more.')
    if data['overall'] not in OVERALL:
        fixes.append('FIX: overall must be one of all_clear, follow_up, escalate.')
    ex = data['exception_reviews']
    ca = data['cash_reviews']
    if not isinstance(ex, list):
        fixes.append('FIX: exception_reviews must be a list.')
    if not isinstance(ca, list):
        fixes.append('FIX: cash_reviews must be a list.')
    if fixes:
        return fixes

    bad_ex = 0
    for i, r in enumerate(ex):
        if not isinstance(r, dict) or set(r.keys()) != {'txn_id', 'decision'}:
            fixes.append('FIX: exception_reviews[%d] must have exactly txn_id and decision.' % i)
            continue
        if not isinstance(r['txn_id'], str) or r['txn_id'] not in src:
            fixes.append('FIX: exception_reviews[%d].txn_id must be copied exactly from the report.' % i)
        if r['decision'] not in EXC:
            fixes.append('FIX: exception_reviews[%d].decision must be adherent, missing_approval or self_approved.' % i)
        elif r['decision'] != 'adherent':
            bad_ex += 1
    flags = 0
    total = 0.0
    esc = False
    for i, r in enumerate(ca):
        if not isinstance(r, dict) or set(r.keys()) != {'drawer_id', 'variance', 'decision'}:
            fixes.append('FIX: cash_reviews[%d] must have exactly drawer_id, variance and decision.' % i)
            continue
        if not isinstance(r['drawer_id'], str) or r['drawer_id'] not in src:
            fixes.append('FIX: cash_reviews[%d].drawer_id must be copied exactly from the report.' % i)
        if not _num(r['variance']):
            fixes.append('FIX: cash_reviews[%d].variance must be a plain number (counted minus expected).' % i)
            continue
        total += r['variance']
        d = r['decision']
        if d not in CASH:
            fixes.append('FIX: cash_reviews[%d].decision must be within_tolerance, shortage_document, shortage_escalate or overage_document.' % i)
            continue
        if d != 'within_tolerance':
            flags += 1
        if d == 'shortage_escalate':
            esc = True
        if d == 'overage_document' and r['variance'] <= 0:
            fixes.append('FIX: cash_reviews[%d] is overage_document but variance is not positive.' % i)
        if d in ('shortage_document', 'shortage_escalate') and r['variance'] >= 0:
            fixes.append('FIX: cash_reviews[%d] is a shortage but variance is not negative (variance = counted - expected).' % i)
    if fixes:
        return fixes

    if data['exception_violation_count'] != bad_ex:
        fixes.append('FIX: exception_violation_count must equal the number of exception rows that are not adherent (%d).' % bad_ex)
    if data['cash_flag_count'] != flags:
        fixes.append('FIX: cash_flag_count must equal the number of drawers that are not within_tolerance (%d).' % flags)
    if abs(data['net_variance'] - total) > 0.006:
        fixes.append('FIX: net_variance must equal the sum of the drawer variances (%.2f).' % total)
    derived = 'escalate' if esc else ('follow_up' if (bad_ex > 0 or flags > 0) else 'all_clear')
    if data['overall'] != derived:
        fixes.append('FIX: overall should be %s given the decisions above.' % derived)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append('FAIL: %s differs from the expected value.' % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: %s differs from the expected value.' % path)
    elif isinstance(exp, int):
        if not _int(got) or got != exp:
            errs.append('FAIL: %s differs from the expected value.' % path)
    elif isinstance(exp, float):
        if not _num(got) or abs(got - exp) > 0.004:
            errs.append('FAIL: %s differs from the expected value.' % path)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append('FAIL: %s has wrong keys.' % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: %s has wrong length.' % path)
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, '%s[%d]' % (path, i), errs)
    else:
        if got != exp:
            errs.append('FAIL: %s differs from the expected value.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    data, _ = _parse(output)
    if data is None:
        return ['FAIL: output could not be parsed.']
    expected = case.get('expected')
    if expected is None:
        return ['FAIL: case has no expected answer.']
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
    issues = check_runtime(case['input'], output) if args.phase == 'runtime' else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print('PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
