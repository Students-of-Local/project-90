#!/usr/bin/env python3
"""Two-layer checker for s0124 (accounting method compliance review).

Layer 1 (runtime): sees only the input and the answer; self-consistency and format.
Layer 2 (grade): runtime plus a strict comparison with case['expected'].
Messages name the rule or field that failed; they never state a correct value.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

METHODS = ['cash', 'accrual']
PERMITTED = ['permitted', 'not_permitted']
ITEM_TYPES = ['sales_revenue', 'operating_expense', 'equipment_purchase', 'bad_debt']
TREATMENTS = [
    'recognized_when_earned', 'recognized_when_received', 'deducted_when_incurred',
    'deducted_when_paid', 'capitalized_and_depreciated', 'expensed_immediately',
    'direct_write_off', 'reserve_method',
]
DECISIONS = ['compliant', 'exception']
CONCLUSIONS = ['no_change', 'adjust_entries', 'change_method']
TOP_KEYS = ['taxpayer', 'method_elected', 'method_permitted', 'entries', 'exception_count', 'conclusion']
ENTRY_KEYS = ['description', 'item_type', 'treatment', 'decision']


def _parse(output):
    if not isinstance(output, str) or not output.strip():
        return None, ['FIX: Output is empty.']
    s = output.strip()
    if s.startswith('```'):
        return None, ['FIX: Remove the ``` fences; reply with the JSON object only.']
    try:
        return json.loads(s), []
    except ValueError:
        return None, ['FIX: Output is not a single valid JSON object; remove any extra text.']


def _is_int(v):
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _rule(method, item_type, treatment):
    """True/False when the decision is fixed without the amount, None when it needs the amount."""
    if item_type == 'sales_revenue':
        want = 'recognized_when_earned' if method == 'accrual' else 'recognized_when_received'
        return treatment == want
    if item_type == 'operating_expense':
        want = 'deducted_when_incurred' if method == 'accrual' else 'deducted_when_paid'
        return treatment == want
    if item_type == 'equipment_purchase':
        if treatment == 'capitalized_and_depreciated':
            return True
        if treatment == 'expensed_immediately':
            return None
        return False
    if item_type == 'bad_debt':
        return treatment == 'direct_write_off'
    return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    if not isinstance(data, dict):
        return ['FIX: The reply must be one JSON object.']
    missing = [k for k in TOP_KEYS if k not in data]
    extra = [k for k in data if k not in TOP_KEYS]
    if missing:
        fixes.append('FIX: Missing top-level keys: ' + ', '.join(missing) + '.')
    if extra:
        fixes.append('FIX: Unknown top-level keys: ' + ', '.join(extra) + '. Remove them.')
    if missing or extra:
        return fixes

    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)

    if not isinstance(data['taxpayer'], str) or data['taxpayer'] not in text:
        fixes.append('FIX: taxpayer must be copied character for character from the input.')
    if data['method_elected'] not in METHODS or not isinstance(data['method_elected'], str):
        fixes.append('FIX: method_elected must be one of the allowed values (cash, accrual).')
    if not isinstance(data['method_permitted'], str) or data['method_permitted'] not in PERMITTED:
        fixes.append('FIX: method_permitted must be one of the allowed values (permitted, not_permitted).')
    if not isinstance(data['conclusion'], str) or data['conclusion'] not in CONCLUSIONS:
        fixes.append('FIX: conclusion must be one of the allowed values (no_change, adjust_entries, change_method).')
    if not _is_int(data['exception_count']) or data['exception_count'] < 0:
        fixes.append('FIX: exception_count must be a whole number written as a JSON number.')

    entries = data['entries']
    if not isinstance(entries, list) or not entries:
        fixes.append('FIX: entries must be a non-empty list with one object per ledger entry.')
        return fixes

    method = data['method_elected'] if isinstance(data['method_elected'], str) else ''
    exceptions = 0
    for i, e in enumerate(entries, 1):
        if not isinstance(e, dict):
            fixes.append(f'FIX: entry {i} must be an object.')
            continue
        if sorted(e.keys()) != sorted(ENTRY_KEYS):
            fixes.append(f'FIX: entry {i} must have exactly the keys description, item_type, treatment, decision.')
            continue
        if not isinstance(e['description'], str) or e['description'] not in text:
            fixes.append(f'FIX: entry {i} description must be copied character for character from the input.')
        ok_enums = True
        for key, allowed in (('item_type', ITEM_TYPES), ('treatment', TREATMENTS), ('decision', DECISIONS)):
            if not isinstance(e[key], str) or e[key] not in allowed:
                fixes.append(f'FIX: entry {i} {key} is not one of the allowed values.')
                ok_enums = False
        if not ok_enums:
            continue
        if e['decision'] == 'exception':
            exceptions += 1
        if method in METHODS:
            fixed = _rule(method, e['item_type'], e['treatment'])
            if fixed is not None and (e['decision'] == 'compliant') != fixed:
                fixes.append(f'FIX: entry {i} decision breaks the Step 4 rule for its item_type and treatment under the method on file.')
            if fixed is None and e['item_type'] == 'equipment_purchase' and e['decision'] not in DECISIONS:
                fixes.append(f'FIX: entry {i} decision is invalid.')

    if _is_int(data['exception_count']) and data['exception_count'] != exceptions:
        fixes.append('FIX: exception_count does not equal the number of entries whose decision is exception.')

    if data['method_permitted'] in PERMITTED and data['conclusion'] in CONCLUSIONS:
        if data['method_permitted'] == 'not_permitted':
            want_ok = data['conclusion'] == 'change_method'
        elif exceptions == 0:
            want_ok = data['conclusion'] == 'no_change'
        else:
            want_ok = data['conclusion'] == 'adjust_entries'
        if not want_ok:
            fixes.append('FIX: conclusion does not follow from method_permitted and the exceptions (see Step 6).')
    return fixes


def _cmp(exp, got, path, errs):
    if isinstance(exp, bool):
        if got is not exp:
            errs.append(f'FAIL: field {path} does not match the reference answer.')
    elif isinstance(exp, int):
        if not _is_int(got) or got != exp:
            errs.append(f'FAIL: field {path} does not match the reference answer.')
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f'FAIL: field {path} does not match the reference answer.')
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f'FAIL: field {path} does not match the reference answer.')
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f'FAIL: field {path or "root"} has the wrong keys.')
            return
        for k in exp:
            _cmp(exp[k], got[k], f'{path}.{k}' if path else k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f'FAIL: field {path} has the wrong number of items.')
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f'{path}[{i}]', errs)
    elif exp is None:
        if got is not None:
            errs.append(f'FAIL: field {path} does not match the reference answer.')
    else:
        errs.append(f'FAIL: field {path} could not be compared.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get('input', ''), output)
    data, _ = _parse(output)
    if data is None:
        return errors or ['FAIL: output could not be parsed.']
    if 'expected' not in case:
        errors.append('FAIL: case has no expected answer.')
        return errors
    _cmp(case['expected'], data, '', errors)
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
