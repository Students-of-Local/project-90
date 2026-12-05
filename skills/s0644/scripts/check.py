#!/usr/bin/env python3
# Deterministic two-layer checker for the s0644 class-record skill.
# Layer 1 (runtime): sees only the input text and the candidate output.
# Layer 2 (grade): runtime checks plus comparison with case['expected'].
# FIX/FAIL lines name the rule or field that failed, never the expected value.
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TOP_KEYS = {'course_code', 'students', 'enrolled_count', 'flagged_count'}
STU_KEYS = {'student_id', 'name', 'absences', 'attendance_pct', 'weighted_score', 'letter_grade', 'required_record'}
LETTERS = {'A', 'B', 'C', 'D', 'F', 'W', 'I'}
GRADED = {'A', 'B', 'C', 'D', 'F'}
RECORDS = {'none', 'absence_report', 'withdrawal_form', 'incomplete_form'}


def _isint(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float('inf')


def _parse(output: Any):
    if not isinstance(output, str):
        return None, ['FIX: Output must be text containing one JSON object.']
    text = output.strip()
    if not text:
        return None, ['FIX: Output is empty.']
    if text.startswith('```'):
        return None, ['FIX: Remove the ``` fence; reply with the bare JSON object only.']
    try:
        data = json.loads(text)
    except ValueError:
        return None, ['FIX: Output is not a single valid JSON object (no text before or after it).']
    if not isinstance(data, dict):
        return None, ['FIX: The top level must be a JSON object.']
    return data, []


def _r1(x: Decimal) -> Decimal:
    return x.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    text_in = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if set(data.keys()) != TOP_KEYS:
        fixes.append('FIX: Top-level keys must be exactly course_code, students, enrolled_count, flagged_count.')
        return fixes
    if not isinstance(data['course_code'], str):
        fixes.append('FIX: course_code must be a string.')
    elif data['course_code'] not in text_in:
        fixes.append('FIX: course_code must be copied exactly from the export header.')
    for k in ('enrolled_count', 'flagged_count'):
        if not _isint(data[k]) or data[k] < 0:
            fixes.append('FIX: %s must be a whole number, 0 or more.' % k)
    studs = data['students']
    if not isinstance(studs, list) or not studs:
        fixes.append('FIX: students must be a non-empty list with one object per roster row.')
        return fixes
    n_enrolled = 0
    n_flagged = 0
    ok_struct = True
    for i, s in enumerate(studs):
        tag = 'student #%d' % (i + 1)
        if not isinstance(s, dict) or set(s.keys()) != STU_KEYS:
            fixes.append('FIX: %s must have exactly the keys student_id, name, absences, attendance_pct, weighted_score, letter_grade, required_record.' % tag)
            ok_struct = False
            continue
        if not isinstance(s['student_id'], str) or not isinstance(s['name'], str):
            fixes.append('FIX: %s student_id and name must be strings.' % tag)
            ok_struct = False
            continue
        tag = 'student %s' % s['name']
        if s['name'] not in text_in:
            fixes.append('FIX: %s: name must be copied exactly from the roster.' % tag)
        if s['student_id'] not in text_in:
            fixes.append('FIX: %s: student_id must be copied exactly from the roster.' % tag)
        if not _isint(s['absences']) or s['absences'] < 0:
            fixes.append('FIX: %s: absences must be a whole number, 0 or more.' % tag)
            ok_struct = False
        for k in ('attendance_pct', 'weighted_score'):
            if not _isnum(s[k]) or s[k] < 0 or s[k] > 100:
                fixes.append('FIX: %s: %s must be a number from 0 to 100.' % (tag, k))
                ok_struct = False
        if s['letter_grade'] not in LETTERS:
            fixes.append('FIX: %s: letter_grade must be one of A, B, C, D, F, W, I.' % tag)
            ok_struct = False
        if s['required_record'] not in RECORDS:
            fixes.append('FIX: %s: required_record must be one of none, absence_report, withdrawal_form, incomplete_form.' % tag)
            ok_struct = False
        if not ok_struct:
            continue
        lg = s['letter_grade']
        rr = s['required_record']
        if lg != 'W' and rr == 'withdrawal_form' or lg == 'W' and rr != 'withdrawal_form':
            fixes.append('FIX: %s: letter W and required_record withdrawal_form must go together.' % tag)
        if lg != 'I' and rr == 'incomplete_form' or lg == 'I' and rr != 'incomplete_form':
            fixes.append('FIX: %s: letter I and required_record incomplete_form must go together.' % tag)
        if rr == 'absence_report' and lg not in GRADED:
            fixes.append('FIX: %s: absence_report applies only to enrolled students with a letter A-F.' % tag)
        if lg in ('W', 'I') and s['weighted_score'] != 0:
            fixes.append('FIX: %s: weighted_score must be 0 for withdrawn and incomplete students.' % tag)
        if lg not in ('W', 'I'):
            n_enrolled += 1
        if rr != 'none':
            n_flagged += 1
        # best-effort recount from the input row
        line = None
        for ln in text_in.splitlines():
            if s['name'] in ln:
                line = ln
                break
        if line is not None:
            toks = re.findall(r'(?<![A-Za-z0-9])[PALE]{4,}(?![A-Za-z0-9])', line)
            if len(toks) == 1:
                m = toks[0]
                ab = m.count('A')
                if s['absences'] != ab:
                    fixes.append('FIX: %s: absences must equal the number of A marks in the attendance string (L and E are not absences).' % tag)
                pct = _r1(Decimal(len(m) - ab) * 100 / Decimal(len(m)))
                if abs(float(pct) - float(s['attendance_pct'])) > 0.0001:
                    fixes.append('FIX: %s: attendance_pct must be (sessions - A marks) / sessions * 100, rounded to 1 decimal.' % tag)
    if ok_struct:
        if _isint(data['enrolled_count']) and data['enrolled_count'] != n_enrolled:
            fixes.append('FIX: enrolled_count must equal the number of students whose letter is not W and not I.')
        if _isint(data['flagged_count']) and data['flagged_count'] != n_flagged:
            fixes.append('FIX: flagged_count must equal the number of students whose required_record is not none.')
    return fixes


def _compare(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if act is not exp:
            errs.append('FAIL: field %s does not match the record.' % path)
    elif isinstance(exp, (int, float)):
        if not _isnum(act):
            errs.append('FAIL: field %s has the wrong type.' % path)
            return
        tol = 1e-9 if isinstance(exp, int) else 1e-6
        if abs(act - exp) > tol:
            errs.append('FAIL: field %s does not match the record.' % path)
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append('FAIL: field %s does not match the record.' % path)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append('FAIL: list %s has the wrong length or type.' % path)
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _compare(e, a, '%s[%d]' % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(act, dict) or set(act.keys()) != set(exp.keys()):
            errs.append('FAIL: object %s has missing or extra keys.' % path)
            return
        for k in exp:
            _compare(exp[k], act[k], path + '.' + k if path else k, errs)
    elif exp != act:
        errs.append('FAIL: field %s does not match the record.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case['input'], output))
    data, perr = _parse(output)
    if data is None:
        return errors or perr
    expected = case.get('expected')
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    _compare(expected, data, '', errors)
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
