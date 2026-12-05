#!/usr/bin/env python3
"""Two-layer checker for s0012 (budget, payroll and expense review).

Layer 1 (runtime): sees only the input and the answer; FIX lines name the rule, never the answer.
Layer 2 (grade): runtime plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP = ['restaurant', 'transactions', 'categories', 'payroll', 'payroll_total', 'payroll_status']
CATS = ['food', 'beverage', 'supplies', 'utilities', 'repairs', 'marketing']
DECISIONS = ['ok', 'not_authorized', 'no_budget_line', 'over_budget']
STATUS = ['within_budget', 'over_budget']
PAYDEC = ['ok', 'unsigned_timesheet']
ROWS = {
    'transactions': {'ref': 'text', 'decision': DECISIONS},
    'categories': {'category': CATS, 'spent': 'num', 'status': STATUS},
    'payroll': {'employee': 'text', 'decision': PAYDEC},
}
TOL = 0.001


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _bad_const(x: str):
    raise ValueError(x)


def _parse(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, ['FIX: Output is empty. Reply with one JSON object.']
    s = output.strip()
    if s.startswith('```'):
        return None, ['FIX: Remove the ``` fence; reply with the JSON object only.']
    try:
        obj = json.loads(s, parse_constant=_bad_const)
    except ValueError:
        return None, ['FIX: Output is not valid JSON; reply with exactly one JSON object and no other text.']
    if not isinstance(obj, dict):
        return None, ['FIX: The reply must be a JSON object with the six keys from the Output Format.']
    return obj, []


def _shape(obj: dict, text: str) -> list[str]:
    fixes: list[str] = []
    if set(obj) != set(TOP):
        return ['FIX: Top-level keys must be exactly the six keys of the Output Format; add missing keys and remove extra keys.']
    r = obj['restaurant']
    if not isinstance(r, str):
        fixes.append('FIX: restaurant must be a string.')
    elif r not in text:
        fixes.append('FIX: restaurant must be copied character for character from the packet heading.')
    for name, spec in ROWS.items():
        v = obj[name]
        if not isinstance(v, list) or not v:
            fixes.append('FIX: ' + name + ' must be a non-empty list.')
            continue
        for i, row in enumerate(v):
            p = name + '[' + str(i) + ']'
            if not isinstance(row, dict) or set(row) != set(spec):
                fixes.append('FIX: ' + p + ' must be an object with exactly the keys shown in the Output Format.')
                continue
            for k, kind in spec.items():
                val = row[k]
                if kind == 'text':
                    if not isinstance(val, str):
                        fixes.append('FIX: ' + p + '.' + k + ' must be a string.')
                    elif val not in text:
                        fixes.append('FIX: ' + p + '.' + k + ' does not appear in the input; copy it character for character.')
                elif kind == 'num':
                    if not _isnum(val):
                        fixes.append('FIX: ' + p + '.' + k + ' must be a plain JSON number with no quotes, commas or dollar sign.')
                else:
                    if not isinstance(val, str) or val not in kind:
                        fixes.append('FIX: ' + p + '.' + k + ' must be one of the allowed words listed in the skill.')
    if not _isnum(obj['payroll_total']):
        fixes.append('FIX: payroll_total must be a plain JSON number with no quotes, commas or dollar sign.')
    if not isinstance(obj['payroll_status'], str) or obj['payroll_status'] not in STATUS:
        fixes.append('FIX: payroll_status must be one of the allowed words listed in the skill.')
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    return _shape(obj, text)


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= 8:
        return
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got is not exp:
            errs.append('FAIL: ' + path + ' does not match the source documents.')
    elif isinstance(exp, (int, float)):
        if not _isnum(got):
            errs.append('FAIL: ' + path + ' has the wrong JSON type.')
        elif abs(float(exp) - float(got)) > TOL:
            errs.append('FAIL: ' + path + ' does not match the source documents.')
    elif isinstance(exp, str):
        if not isinstance(got, str):
            errs.append('FAIL: ' + path + ' has the wrong JSON type.')
        elif got != exp:
            errs.append('FAIL: ' + path + ' does not match the source documents.')
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append('FAIL: ' + path + ' has the wrong JSON type.')
        elif len(got) != len(exp):
            errs.append('FAIL: ' + path + ' has the wrong number of entries.')
        else:
            for i, (e, g) in enumerate(zip(exp, got)):
                _cmp(e, g, path + '[' + str(i) + ']', errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append('FAIL: ' + path + ' has the wrong JSON type.')
        elif set(got) != set(exp):
            errs.append('FAIL: ' + path + ' has missing or extra keys.')
        else:
            for k in exp:
                _cmp(exp[k], got[k], path + '.' + k, errs)
    else:
        if got != exp:
            errs.append('FAIL: ' + path + ' does not match the source documents.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case['expected']
    if isinstance(exp, str):
        exp = json.loads(exp)
    errs: list[str] = []
    _cmp(exp, obj, 'answer', errs)
    return errors + errs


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
