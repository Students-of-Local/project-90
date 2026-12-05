#!/usr/bin/env python3
"""Two-layer checker for the dental recall skill (s0819)."""
from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ['patient_name', 'interval_months', 'due_date', 'days_overdue', 'status', 'action']
STATUS = ['scheduled', 'not_due', 'due_soon', 'overdue', 'inactive']
ACTIONS = ['no_action', 'send_reminder', 'phone_call', 'send_final_letter', 'move_to_inactive']
INTERVALS = [3, 4, 6, 12]
ACT_OK = {
    'scheduled': ['no_action'],
    'not_due': ['no_action'],
    'due_soon': ['send_reminder'],
    'overdue': ['send_reminder', 'phone_call', 'send_final_letter'],
    'inactive': ['move_to_inactive'],
}


def _parse(output: str):
    s = output.strip()
    if s.startswith('```'):
        lines = s.splitlines()[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        s = chr(10).join(lines).strip()
    try:
        return json.loads(s), None
    except ValueError as e:
        return None, str(e)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v) and v == int(v)
    return False


def _date_ok(s: Any) -> bool:
    if not isinstance(s, str) or not re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}', s):
        return False
    try:
        datetime.date.fromisoformat(s)
    except ValueError:
        return False
    return True


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    obj, err = _parse(output)
    if err is not None:
        return ['FIX: Output must be one valid JSON object with no extra text (' + err + ').']
    if not isinstance(obj, dict) or set(obj.keys()) != {'patients'}:
        return ['FIX: Top level must be an object with exactly one key: patients.']
    pats = obj['patients']
    if not isinstance(pats, list) or not pats:
        return ['FIX: patients must be a non-empty list, one record per patient row.']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for i, p in enumerate(pats):
        tag = 'patients[%d]' % i
        if not isinstance(p, dict):
            fixes.append('FIX: ' + tag + ' must be an object.')
            continue
        if set(p.keys()) != set(KEYS):
            fixes.append('FIX: ' + tag + ' must have exactly the keys ' + ', '.join(KEYS) + '.')
            continue
        name = p['patient_name']
        if not isinstance(name, str) or name not in text:
            fixes.append('FIX: ' + tag + ' patient_name must be copied exactly from the report.')
        iv = p['interval_months']
        if not _is_int(iv) or int(iv) not in INTERVALS:
            fixes.append('FIX: ' + tag + ' interval_months must be 3, 4, 6 or 12.')
        if not _date_ok(p['due_date']):
            fixes.append('FIX: ' + tag + ' due_date must be a real date written YYYY-MM-DD.')
        d = p['days_overdue']
        if not _is_int(d) or int(d) < 0:
            fixes.append('FIX: ' + tag + ' days_overdue must be a whole number, 0 or more.')
            continue
        st = p['status']
        ac = p['action']
        if st not in STATUS:
            fixes.append('FIX: ' + tag + ' status must be one of ' + ', '.join(STATUS) + '.')
            continue
        if ac not in ACTIONS:
            fixes.append('FIX: ' + tag + ' action must be one of ' + ', '.join(ACTIONS) + '.')
            continue
        d = int(d)
        if st in ('scheduled', 'not_due', 'due_soon') and d != 0:
            fixes.append('FIX: ' + tag + ' days_overdue must be 0 when status is ' + st + '.')
        if st == 'overdue' and not (1 <= d <= 365):
            fixes.append('FIX: ' + tag + ' status overdue needs days_overdue from 1 to 365.')
        if st == 'inactive' and d < 366:
            fixes.append('FIX: ' + tag + ' status inactive needs days_overdue of 366 or more.')
        if ac not in ACT_OK[st]:
            fixes.append('FIX: ' + tag + ' action ' + ac + ' does not fit status ' + st + '.')
    return fixes


def _eq(got: Any, exp: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if got is not exp:
            errs.append('FAIL: ' + path + ' differs from expected.')
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append('FAIL: ' + path + ' expected ' + str(exp) + '.')
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append('FAIL: ' + path + ' expected ' + str(exp) + '.')
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: ' + path + ' expected ' + exp + '.')
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append('FAIL: ' + path + ' keys differ from expected.')
            return
        for k in exp:
            _eq(got[k], exp[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: ' + path + ' list length differs from expected.')
            return
        for i, (g, e) in enumerate(zip(got, exp)):
            _eq(g, e, path + '[' + str(i) + ']', errs)
    elif got != exp:
        errs.append('FAIL: ' + path + ' differs from expected.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    expected = case['expected']
    if isinstance(expected, str):
        expected = json.loads(expected)
    obj, _ = _parse(output)
    _eq(obj, expected, 'answer', errors)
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
