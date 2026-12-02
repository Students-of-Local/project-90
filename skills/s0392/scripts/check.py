#!/usr/bin/env python3
"""Two-layer checker for s0392 (concrete element takeoff from a blueprint note).

Layer 1 (runtime): sees only the input and the answer; prints FIX: lines.
Layer 2 (grade): runtime + exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ['mark', 'element', 'length_ft', 'width_ft', 'thickness_in', 'count',
        'concrete_psi', 'rebar', 'volume_cuft', 'volume_cuyd']
ELEMENTS = ['footing', 'slab', 'wall']
PSI = ['3000', '4000', '5000']
REBAR = ['#4', '#5', '#6']
DIM_KEYS = ['length_ft', 'width_ft', 'thickness_in']
VOL_KEYS = ['volume_cuft', 'volume_cuyd']
DIM_TOL = 1e-9
VOL_TOL = 0.0051


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: Any):
    text = output.strip() if isinstance(output, str) else ''
    if not text:
        return None, ['FIX: Output is empty. Reply with one JSON object.']
    if text.startswith('```'):
        return None, ['FIX: Remove the ``` fences; reply with the bare JSON object only.']
    try:
        obj = json.loads(text)
    except ValueError:
        return None, ['FIX: Output is not a single valid JSON object. Remove any extra text.']
    if not isinstance(obj, dict):
        return None, ['FIX: Output must be a JSON object with the 10 required keys.']
    return obj, []


def _shape(obj: dict) -> list[str]:
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append('FIX: Missing key "%s".' % k)
    for k in obj:
        if k not in KEYS:
            fixes.append('FIX: Remove unknown key "%s".' % k)
    if fixes:
        return fixes
    if not isinstance(obj['mark'], str) or not obj['mark']:
        fixes.append('FIX: "mark" must be a non-empty string copied from the input.')
    if obj['element'] not in ELEMENTS or not isinstance(obj['element'], str):
        fixes.append('FIX: "element" must be one of footing, slab, wall.')
    for k in DIM_KEYS:
        v = obj[k]
        if not _is_num(v):
            fixes.append('FIX: "%s" must be a plain number (no quotes, no units).' % k)
        elif v <= 0:
            fixes.append('FIX: "%s" must be greater than 0.' % k)
    if not _is_int(obj['count']):
        fixes.append('FIX: "count" must be a whole number (no quotes).')
    elif obj['count'] < 1:
        fixes.append('FIX: "count" must be at least 1.')
    if not isinstance(obj['concrete_psi'], str) or obj['concrete_psi'] not in PSI:
        fixes.append('FIX: "concrete_psi" must be a string: "3000", "4000" or "5000".')
    if not isinstance(obj['rebar'], str) or obj['rebar'] not in REBAR:
        fixes.append('FIX: "rebar" must be a string: "#4", "#5" or "#6".')
    for k in VOL_KEYS:
        v = obj[k]
        if not _is_num(v):
            fixes.append('FIX: "%s" must be a plain number (no quotes, no units).' % k)
        elif v < 0:
            fixes.append('FIX: "%s" must not be negative.' % k)
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    fixes = _shape(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, sort_keys=True)
    if obj['mark'] not in text:
        fixes.append('FIX: "mark" must be copied exactly from the input.')
    nums = [float(t) for t in re.findall(r'\d+(?:\.\d+)?', text.replace(',', ''))]
    for k in DIM_KEYS + ['count']:
        v = float(obj[k])
        if not any(abs(n - v) < 1e-9 for n in nums):
            fixes.append('FIX: "%s" = %s does not appear in the input; copy the number as written.' % (k, obj[k]))
    if fixes:
        return fixes
    cuft = obj['length_ft'] * obj['width_ft'] * (obj['thickness_in'] / 12.0) * obj['count']
    if abs(obj['volume_cuft'] - cuft) > VOL_TOL:
        fixes.append('FIX: volume_cuft should be length_ft x width_ft x (thickness_in / 12) x count = %.2f.' % cuft)
    if abs(obj['volume_cuyd'] - cuft / 27.0) > VOL_TOL:
        fixes.append('FIX: volume_cuyd should be volume_cuft / 27 = %.2f.' % (cuft / 27.0))
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case.get('input'), output))
    obj, bad = _parse(output)
    if obj is None or any(k not in obj for k in KEYS) or set(obj) != set(KEYS):
        if not errors:
            errors.append('FAIL: output does not have exactly the required keys.')
        return errors
    exp = case.get('expected')
    if not isinstance(exp, dict):
        errors.append('FAIL: case has no expected answer.')
        return errors
    for k in KEYS:
        if k not in exp:
            errors.append('FAIL: expected lacks "%s".' % k)
            continue
        e, o = exp[k], obj[k]
        if isinstance(e, str):
            if not isinstance(o, str) or o != e:
                errors.append('FAIL: "%s" should be %r.' % (k, e))
        elif _is_int(e) and k == 'count':
            if not _is_int(o) or o != e:
                errors.append('FAIL: "%s" should be %r.' % (k, e))
        elif _is_num(e):
            tol = VOL_TOL if k in VOL_KEYS else DIM_TOL
            if not _is_num(o) or abs(o - e) > tol:
                errors.append('FAIL: "%s" should be %r.' % (k, e))
        else:
            if o != e:
                errors.append('FAIL: "%s" differs from expected.' % k)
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
