#!/usr/bin/env python3
"""Two-layer checker for the class records skill (s0644).

Layer 1 (runtime): sees only the input and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

FLAGS = ('ok', 'warning', 'at_risk')
LETTERS = ('A', 'B', 'C', 'D', 'F')
STATUSES = ('complete', 'missing_score', 'missing_form', 'missing_both')
STUDENT_KEYS = ('student_id', 'attended', 'absent', 'excused', 'attendance_flag',
                'points_earned', 'letter', 'record_status')
TOP_KEYS = ('students', 'incomplete_records')
TOL = 1e-6


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _load(output: Any):
    if not isinstance(output, str):
        return output, None
    text = output.strip()
    if text.startswith('```'):
        lines = text.split('\n')[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        text = '\n'.join(lines).strip()
    if not text:
        return None, 'Output is empty.'
    try:
        return json.loads(text), None
    except ValueError as exc:
        return None, 'Output is not valid JSON (%s). Reply with one JSON object only.' % exc


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _load(output)
    if err:
        return ['FIX: ' + err]
    if not isinstance(obj, dict):
        return ['FIX: The answer must be a JSON object with keys students and incomplete_records.']
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append('FIX: Missing top-level key %s.' % k)
    for k in obj:
        if k not in TOP_KEYS:
            fixes.append('FIX: Remove unknown top-level key %s.' % k)
    if fixes:
        return fixes
    students = obj['students']
    if not isinstance(students, list) or not students:
        return ['FIX: students must be a non-empty list with one object per student.']
    if not _isint(obj['incomplete_records']) or obj['incomplete_records'] < 0:
        fixes.append('FIX: incomplete_records must be a whole number, 0 or more.')
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    totals = set()
    not_complete = 0
    for i, st in enumerate(students):
        tag = 'students[%d]' % i
        if not isinstance(st, dict):
            fixes.append('FIX: %s must be an object.' % tag)
            continue
        for k in STUDENT_KEYS:
            if k not in st:
                fixes.append('FIX: %s is missing key %s.' % (tag, k))
        for k in st:
            if k not in STUDENT_KEYS:
                fixes.append('FIX: %s has unknown key %s; remove it.' % (tag, k))
        if any(k not in st for k in STUDENT_KEYS):
            continue
        sid = st['student_id']
        if not isinstance(sid, str) or sid not in text:
            fixes.append('FIX: %s student_id must be copied exactly from the input.' % tag)
        counts_ok = True
        for k in ('attended', 'absent', 'excused'):
            if not _isint(st[k]) or st[k] < 0:
                fixes.append('FIX: %s %s must be a whole number, 0 or more.' % (tag, k))
                counts_ok = False
        if counts_ok:
            totals.add(int(st['attended']) + int(st['absent']) + int(st['excused']))
        if not _isnum(st['points_earned']) or st['points_earned'] < 0:
            fixes.append('FIX: %s points_earned must be a number, 0 or more (no quotes).' % tag)
        if st['attendance_flag'] not in FLAGS:
            fixes.append('FIX: %s attendance_flag must be one of ok, warning, at_risk.' % tag)
        if st['letter'] not in LETTERS:
            fixes.append('FIX: %s letter must be one of A, B, C, D, F.' % tag)
        if st['record_status'] not in STATUSES:
            fixes.append('FIX: %s record_status must be one of complete, missing_score, missing_form, missing_both.' % tag)
        elif st['record_status'] != 'complete':
            not_complete += 1
    if len(totals) > 1:
        fixes.append('FIX: attended + absent + excused must equal the meetings held for every student. Recount the codes P, L, A, E.')
    if not fixes and obj['incomplete_records'] != not_complete:
        fixes.append('FIX: incomplete_records must equal the number of students whose record_status is not complete (%d).' % not_complete)
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append('FAIL: %s should be an object.' % path)
            return
        for k in exp:
            if k not in act:
                errs.append('FAIL: %s.%s missing.' % (path, k))
            else:
                _cmp(exp[k], act[k], '%s.%s' % (path, k), errs)
        for k in act:
            if k not in exp:
                errs.append('FAIL: %s.%s unexpected key.' % (path, k))
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append('FAIL: %s should be a list of %d items.' % (path, len(exp)))
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, '%s[%d]' % (path, i), errs)
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append('FAIL: %s differs from the expected text.' % path)
    elif isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errs.append('FAIL: %s differs from the expected boolean.' % path)
    elif isinstance(exp, int):
        if not _isint(act) or int(act) != exp:
            errs.append('FAIL: %s differs from the expected integer.' % path)
    elif isinstance(exp, float):
        if not _isnum(act) or abs(float(act) - exp) > TOL:
            errs.append('FAIL: %s differs from the expected number.' % path)
    else:
        if act != exp:
            errs.append('FAIL: %s differs from the expected value.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, err = _load(output)
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    errs: list[str] = []
    _cmp(expected, obj, 'answer', errs)
    return errs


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
