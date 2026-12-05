#!/usr/bin/env python3
"""Two-layer checker for s0511 (map revision job sheet).

Layer 1 (runtime): sees only the input and the answer text.
Layer 2 (grade): runtime plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

BANDS = list('CDEFGHJKLMNPQRSTUVWX')
SCALE = ['enlarge', 'reduce', 'same']
CLASSES = ['index', 'intermediate', 'between']
TOP_INT = ['route_length_new_mm', 'route_ground_m', 'profile_axis_bottom_m', 'profile_axis_top_m']
TOP_KEYS = ['map_title', 'scale_change'] + TOP_INT + ['stations']
ST_KEYS = ['name', 'utm_zone', 'latitude_band', 'contour_class', 'rise_from_previous_m']


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v) and v == int(v)
    return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty. Reply with the JSON object.']
    text = output.strip()
    if text.startswith('`'):
        return ['FIX: Remove the ``` fence. Reply with the raw JSON object only.']
    try:
        obj = json.loads(text)
    except Exception:
        return ['FIX: Output is not a single valid JSON object. No text before or after it.']
    if not isinstance(obj, dict):
        return ['FIX: Top level must be a JSON object.']
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append('FIX: Missing key ' + k + '.')
    for k in obj:
        if k not in TOP_KEYS:
            fixes.append('FIX: Remove unknown key ' + str(k) + '.')
    if fixes:
        return fixes
    if not isinstance(obj['map_title'], str):
        fixes.append('FIX: map_title must be a string.')
    if obj['scale_change'] not in SCALE:
        fixes.append('FIX: scale_change must be enlarge, reduce or same.')
    for k in TOP_INT:
        if not _is_int(obj[k]):
            fixes.append('FIX: ' + k + ' must be a whole number (no quotes).')
    sts = obj['stations']
    if not isinstance(sts, list) or not sts:
        fixes.append('FIX: stations must be a non-empty list.')
        return fixes
    for i, s in enumerate(sts):
        tag = 'stations[' + str(i) + ']'
        if not isinstance(s, dict):
            fixes.append('FIX: ' + tag + ' must be an object.')
            continue
        for k in ST_KEYS:
            if k not in s:
                fixes.append('FIX: ' + tag + ' is missing ' + k + '.')
        for k in s:
            if k not in ST_KEYS:
                fixes.append('FIX: ' + tag + ' has unknown key ' + str(k) + '.')
        if any(k not in s for k in ST_KEYS):
            continue
        if not isinstance(s['name'], str):
            fixes.append('FIX: ' + tag + '.name must be a string.')
        if not _is_int(s['utm_zone']) or not 1 <= s['utm_zone'] <= 60:
            fixes.append('FIX: ' + tag + '.utm_zone must be a whole number 1 to 60.')
        if s['latitude_band'] not in BANDS:
            fixes.append('FIX: ' + tag + '.latitude_band must be one capital letter from the band table.')
        if s['contour_class'] not in CLASSES:
            fixes.append('FIX: ' + tag + '.contour_class must be index, intermediate or between.')
        if not _is_int(s['rise_from_previous_m']):
            fixes.append('FIX: ' + tag + '.rise_from_previous_m must be a whole number.')
    if fixes:
        return fixes
    if sts[0]['rise_from_previous_m'] != 0:
        fixes.append('FIX: The first station rise_from_previous_m must be 0.')
    if obj['profile_axis_top_m'] <= obj['profile_axis_bottom_m']:
        fixes.append('FIX: profile_axis_top_m must be larger than profile_axis_bottom_m.')
    text_in = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if isinstance(text_in, str) and text_in:
        if obj['map_title'] not in text_in:
            fixes.append('FIX: map_title must be copied exactly from the job sheet.')
        for i, s in enumerate(sts):
            if s['name'] not in text_in:
                fixes.append('FIX: stations[' + str(i) + '].name must be copied exactly from the job sheet.')
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append('FAIL: ' + path + ' differs from the expected value.')
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append('FAIL: ' + path + ' differs from the expected value.')
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append('FAIL: ' + path + ' differs from the expected value.')
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: ' + path + ' differs from the expected value.')
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append('FAIL: ' + path + ' has the wrong keys.')
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: ' + path + ' has the wrong length.')
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, path + '[' + str(i) + ']', errs)
    else:
        if got != exp:
            errs.append('FAIL: ' + path + ' differs from the expected value.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    expected = case.get('expected')
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return ['FAIL: expected answer is unreadable.']
    got = json.loads(output.strip())
    errs: list[str] = []
    _cmp(expected, got, 'answer', errs)
    return errs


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
