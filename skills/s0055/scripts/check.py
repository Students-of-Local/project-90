#!/usr/bin/env python3
"""Two-layer checker for s0055 (visit scheduling)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

TOP_KEYS = ['subject_id', 'visits']
VISIT_KEYS = ['name', 'visit_type', 'scheduled_date', 'window_open', 'window_close', 'end_date', 'status']
TYPES = ['clinic_visit', 'procedure', 'inpatient_stay']
STATUSES = ['on_target', 'moved_within_window', 'no_open_day']
DATE_FIELDS = ['scheduled_date', 'window_open', 'window_close', 'end_date']
DATE_RE = re.compile(r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')


def _parse_date(s: Any):
    if not isinstance(s, str) or not DATE_RE.match(s):
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input)
    except Exception:
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty. Reply with one JSON object.']
    try:
        data = json.loads(output.strip())
    except Exception:
        return ['FIX: Output is not valid JSON. Reply with only one JSON object, no ``` fences, no extra words.']
    if not isinstance(data, dict):
        return ['FIX: Output must be a JSON object with keys subject_id and visits.']
    if sorted(data.keys()) != sorted(TOP_KEYS):
        fixes.append('FIX: Top-level keys must be exactly subject_id and visits.')
    text = _text(case_input)
    sid = data.get('subject_id')
    if not isinstance(sid, str) or sid not in text:
        fixes.append('FIX: subject_id must be copied exactly from the enrollment record.')
    visits = data.get('visits')
    if not isinstance(visits, list) or not visits:
        fixes.append('FIX: visits must be a non-empty list with one object per schedule row.')
        return fixes
    for i, v in enumerate(visits):
        tag = 'visits[%d]' % i
        if not isinstance(v, dict):
            fixes.append('FIX: %s must be an object.' % tag)
            continue
        if sorted(v.keys()) != sorted(VISIT_KEYS):
            fixes.append('FIX: %s keys must be exactly: %s.' % (tag, ', '.join(VISIT_KEYS)))
            continue
        if not isinstance(v['name'], str) or v['name'] not in text:
            fixes.append('FIX: %s name must be copied character for character from the schedule.' % tag)
        if v['visit_type'] not in TYPES:
            fixes.append('FIX: %s visit_type must be one of clinic_visit, procedure, inpatient_stay.' % tag)
        if v['status'] not in STATUSES:
            fixes.append('FIX: %s status must be one of on_target, moved_within_window, no_open_day.' % tag)
        ds = {}
        for f in DATE_FIELDS:
            d = _parse_date(v[f])
            if d is None:
                fixes.append('FIX: %s %s must be a real date written YYYY-MM-DD.' % (tag, f))
            ds[f] = d
        if all(ds[f] is not None for f in DATE_FIELDS):
            if not (ds['window_open'] <= ds['scheduled_date'] <= ds['window_close']):
                fixes.append('FIX: %s scheduled_date must lie between window_open and window_close.' % tag)
            if ds['end_date'] < ds['scheduled_date']:
                fixes.append('FIX: %s end_date must not be before scheduled_date.' % tag)
            if v['visit_type'] in ('clinic_visit', 'procedure') and ds['end_date'] != ds['scheduled_date']:
                fixes.append('FIX: %s end_date must equal scheduled_date for a clinic visit or procedure.' % tag)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append('FAIL: %s should be an object.' % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append('FAIL: %s keys differ from the expected keys.' % path)
        for k in exp:
            if k in got:
                _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append('FAIL: %s should be a list.' % path)
            return
        if len(exp) != len(got):
            errs.append('FAIL: %s has %d items, expected %d.' % (path, len(got), len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, '%s[%d]' % (path, i), errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append('FAIL: %s differs from expected.' % path)
    elif isinstance(exp, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append('FAIL: %s differs from expected.' % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: %s differs from expected.' % path)
    else:
        if got != exp:
            errs.append('FAIL: %s differs from expected.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    try:
        got = json.loads(output.strip())
    except Exception:
        errors.append('FAIL: output is not valid JSON.')
        return errors
    _cmp(expected, got, 'answer', errors)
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
