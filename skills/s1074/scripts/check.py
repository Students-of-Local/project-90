#!/usr/bin/env python3
"""Two-layer checker for s1074 (inventory transfer form).

Layer 1 (runtime): sees only the input text and the candidate output. FIX lines name the
rule that failed, never the expected value.
Layer 2 (grade): runtime checks plus comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ['form_no', 'form_date', 'from_location', 'to_location', 'debit_account',
            'credit_account', 'lines', 'lines_posted', 'total_units', 'total_value',
            'supervisor_signoff']
TEXT_KEYS = ['form_no', 'form_date', 'from_location', 'to_location', 'debit_account',
             'credit_account']
LINE_KEYS = ['item_code', 'status', 'qty_to_post', 'line_value']
STATUSES = ['ok', 'reorder_needed', 'short_stock', 'not_a_transfer']
SIGNOFF = ['required', 'not_required']
TOL = 0.001


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _is_num(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v)


def _parse(output: str):
    s = output.strip()
    if s.startswith('```'):
        rows = s.split('\n')[1:]
        if rows and rows[-1].strip().startswith('```'):
            rows = rows[:-1]
        s = '\n'.join(rows).strip()
    try:
        return json.loads(s), None
    except ValueError:
        return None, 'FIX: Output is not valid JSON. Reply with one JSON object only, no extra text.'


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty. Reply with one JSON object.']
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ['FIX: The top level must be a JSON object.']
    fixes: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append('FIX: Missing key "%s".' % k)
    for k in obj:
        if k not in TOP_KEYS:
            fixes.append('FIX: Key "%s" is not allowed. Remove it.' % k)
    for k in TEXT_KEYS:
        if k in obj:
            v = obj[k]
            if not isinstance(v, str):
                fixes.append('FIX: "%s" must be a string.' % k)
            elif v not in text:
                fixes.append('FIX: "%s" must be copied exactly from the input; this text is not found there.' % k)
    for k in ('lines_posted', 'total_units'):
        if k in obj and not _is_int(obj[k]):
            fixes.append('FIX: "%s" must be a whole number, not text.' % k)
    if 'total_value' in obj and not _is_num(obj['total_value']):
        fixes.append('FIX: "total_value" must be a number, not text.')
    if 'supervisor_signoff' in obj and obj['supervisor_signoff'] not in SIGNOFF:
        fixes.append('FIX: "supervisor_signoff" must be exactly "required" or "not_required".')
    lines = obj.get('lines')
    if 'lines' in obj and not isinstance(lines, list):
        fixes.append('FIX: "lines" must be a list.')
        return fixes
    if lines is None:
        return fixes
    sum_units = 0
    sum_value = 0.0
    count_posted = 0
    lines_ok = True
    for i, ln in enumerate(lines):
        p = 'lines[%d]' % i
        if not isinstance(ln, dict):
            fixes.append('FIX: %s must be an object.' % p)
            lines_ok = False
            continue
        for k in LINE_KEYS:
            if k not in ln:
                fixes.append('FIX: %s is missing key "%s".' % (p, k))
                lines_ok = False
        for k in ln:
            if k not in LINE_KEYS:
                fixes.append('FIX: %s has key "%s" which is not allowed.' % (p, k))
        code = ln.get('item_code')
        if 'item_code' in ln:
            if not isinstance(code, str):
                fixes.append('FIX: %s.item_code must be a string.' % p)
            elif code not in text:
                fixes.append('FIX: %s.item_code must be copied exactly from the log; this text is not found there.' % p)
        st = ln.get('status')
        if 'status' in ln and st not in STATUSES:
            fixes.append('FIX: %s.status must be one of ok, reorder_needed, short_stock, not_a_transfer.' % p)
        q = ln.get('qty_to_post')
        v = ln.get('line_value')
        q_ok = 'qty_to_post' in ln and _is_int(q) and q >= 0
        v_ok = 'line_value' in ln and _is_num(v) and v >= 0
        if 'qty_to_post' in ln and not q_ok:
            fixes.append('FIX: %s.qty_to_post must be a whole number of 0 or more.' % p)
        if 'line_value' in ln and not v_ok:
            fixes.append('FIX: %s.line_value must be a number of 0 or more.' % p)
        if q_ok and v_ok:
            sum_units += int(q)
            sum_value += float(v)
            if q > 0:
                count_posted += 1
            if st == 'not_a_transfer' and (q != 0 or v != 0):
                fixes.append('FIX: %s is not_a_transfer, so qty_to_post and line_value must both be 0.' % p)
            if q == 0 and v != 0:
                fixes.append('FIX: %s has qty_to_post 0, so line_value must be 0.' % p)
        else:
            lines_ok = False
    if lines_ok:
        if _is_int(obj.get('lines_posted')) and int(obj['lines_posted']) != count_posted:
            fixes.append('FIX: "lines_posted" must equal the number of rows whose qty_to_post is above 0.')
        if _is_int(obj.get('total_units')) and int(obj['total_units']) != sum_units:
            fixes.append('FIX: "total_units" must equal the sum of qty_to_post over all rows.')
        if _is_num(obj.get('total_value')) and abs(float(obj['total_value']) - sum_value) > 0.005:
            fixes.append('FIX: "total_value" must equal the sum of line_value over all rows.')
    return fixes


def _expected(case: dict[str, Any]):
    exp = case.get('expected')
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except ValueError:
            return None
    if isinstance(exp, dict) and 'answer' in exp and 'lines' not in exp:
        exp = exp['answer']
    return exp if isinstance(exp, dict) else None


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    exp = _expected(case)
    if exp is None:
        return ['FAIL: case has no usable expected answer.']
    obj, _ = _parse(output)
    fails: list[str] = []
    for k in TEXT_KEYS:
        if obj.get(k) != exp.get(k):
            fails.append('FAIL: "%s" does not match the reference.' % k)
    for k in ('lines_posted', 'total_units'):
        if not _is_int(obj.get(k)) or int(obj[k]) != int(exp[k]):
            fails.append('FAIL: "%s" does not match the reference.' % k)
    if not _is_num(obj.get('total_value')) or abs(float(obj['total_value']) - float(exp['total_value'])) > TOL:
        fails.append('FAIL: "total_value" does not match the reference.')
    if obj.get('supervisor_signoff') != exp.get('supervisor_signoff'):
        fails.append('FAIL: "supervisor_signoff" does not match the reference.')
    got_lines = obj.get('lines', [])
    exp_lines = exp.get('lines', [])
    if len(got_lines) != len(exp_lines):
        fails.append('FAIL: "lines" has the wrong number of entries.')
    else:
        for i, (g, e) in enumerate(zip(got_lines, exp_lines)):
            p = 'lines[%d]' % i
            if g.get('item_code') != e.get('item_code'):
                fails.append('FAIL: %s.item_code does not match the reference.' % p)
            if g.get('status') != e.get('status'):
                fails.append('FAIL: %s.status does not match the reference.' % p)
            if int(g['qty_to_post']) != int(e['qty_to_post']):
                fails.append('FAIL: %s.qty_to_post does not match the reference.' % p)
            if abs(float(g['line_value']) - float(e['line_value'])) > TOL:
                fails.append('FAIL: %s.line_value does not match the reference.' % p)
    return fails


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
