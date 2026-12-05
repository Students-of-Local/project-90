#!/usr/bin/env python3
"""Two-layer checker for s0702 (kindergarten unit outline check).

Layer 1 (runtime): sees only the input and the candidate output; prints FIX: lines.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DOMAINS = ['literacy', 'math', 'communication', 'social_emotional', 'motor', 'none']
CODE_STATUS = ['found', 'not_found']
OBJ = ['measurable', 'needs_rewrite']
ACTIONS = ['ready', 'fix_code', 'fix_objective', 'fix_both']
MATERIALS = ['picture_cards', 'manipulatives', 'visual_schedule', 'no_materials']
TOP = ['activities', 'total_minutes', 'aligned_minutes', 'minutes_status', 'minutes_short_by', 'materials']
ACT_KEYS = ['name', 'code_status', 'domain', 'week', 'objective_status', 'action']
EXPECTED_ACTION = {
    ('found', 'measurable'): 'ready',
    ('not_found', 'measurable'): 'fix_code',
    ('found', 'needs_rewrite'): 'fix_objective',
    ('not_found', 'needs_rewrite'): 'fix_both',
}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip() if isinstance(output, str) else ''
    if not text:
        return None, ['FIX: Output is empty. Reply with one JSON object.']
    if text.startswith('```'):
        return None, ['FIX: Remove the ``` fences. Reply with the JSON object only.']
    try:
        return json.loads(text), []
    except ValueError:
        return None, ['FIX: Output is not valid JSON. Reply with one JSON object only.']


def _validate(obj: Any, case_input: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ['FIX: The answer must be a JSON object.']
    for k in TOP:
        if k not in obj:
            fixes.append('FIX: Missing key "%s".' % k)
    for k in obj:
        if k not in TOP:
            fixes.append('FIX: Remove unknown key "%s".' % k)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    acts = obj['activities']
    if not isinstance(acts, list) or not acts:
        return ['FIX: "activities" must be a non-empty list, one entry per draft activity.']
    for i, a in enumerate(acts):
        tag = 'activities[%d]' % i
        if not isinstance(a, dict):
            fixes.append('FIX: %s must be an object.' % tag)
            continue
        for k in ACT_KEYS:
            if k not in a:
                fixes.append('FIX: %s is missing key "%s".' % (tag, k))
        for k in a:
            if k not in ACT_KEYS:
                fixes.append('FIX: %s has unknown key "%s".' % (tag, k))
        if any(k not in a for k in ACT_KEYS):
            continue
        if not isinstance(a['name'], str) or not a['name']:
            fixes.append('FIX: %s name must be text copied from the draft.' % tag)
        elif a['name'] not in text:
            fixes.append('FIX: %s name "%s" is not in the input; copy it exactly.' % (tag, a['name']))
        if a['code_status'] not in CODE_STATUS or not isinstance(a['code_status'], str):
            fixes.append('FIX: %s code_status must be found or not_found.' % tag)
        if not isinstance(a['domain'], str) or a['domain'] not in DOMAINS:
            fixes.append('FIX: %s domain must be one of %s.' % (tag, ', '.join(DOMAINS)))
        if not _is_int(a['week']) or a['week'] < 0:
            fixes.append('FIX: %s week must be a whole number, 0 or more.' % tag)
        if not isinstance(a['objective_status'], str) or a['objective_status'] not in OBJ:
            fixes.append('FIX: %s objective_status must be measurable or needs_rewrite.' % tag)
        if not isinstance(a['action'], str) or a['action'] not in ACTIONS:
            fixes.append('FIX: %s action must be ready, fix_code, fix_objective or fix_both.' % tag)
        if fixes:
            continue
        if a['code_status'] == 'not_found':
            if a['domain'] != 'none' or a['week'] != 0:
                fixes.append('FIX: %s is not_found, so domain must be none and week must be 0.' % tag)
        elif a['domain'] == 'none':
            fixes.append('FIX: %s is found, so domain must be the table domain, not none.' % tag)
        want = EXPECTED_ACTION[(a['code_status'], a['objective_status'])]
        if a['action'] != want:
            fixes.append('FIX: %s action must be %s for %s and %s.' % (tag, want, a['code_status'], a['objective_status']))
    for k in ('total_minutes', 'aligned_minutes', 'minutes_short_by'):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append('FIX: "%s" must be a whole number, 0 or more.' % k)
    if obj['minutes_status'] not in ('meets', 'short') or not isinstance(obj['minutes_status'], str):
        fixes.append('FIX: minutes_status must be meets or short.')
    mats = obj['materials']
    if not isinstance(mats, list) or len(mats) != 4:
        fixes.append('FIX: "materials" must list exactly 4 entries in the fixed order.')
    else:
        total = 0
        for i, m in enumerate(mats):
            if not isinstance(m, dict) or set(m.keys()) != {'material', 'count'}:
                fixes.append('FIX: materials[%d] must have exactly material and count.' % i)
                continue
            if m['material'] != MATERIALS[i]:
                fixes.append('FIX: materials[%d] must be %s.' % (i, MATERIALS[i]))
            if not _is_int(m['count']) or m['count'] < 0:
                fixes.append('FIX: materials[%d] count must be a whole number, 0 or more.' % i)
            else:
                total += int(m['count'])
        if not fixes and total != len(acts):
            fixes.append('FIX: material counts add up to %d but there are %d activities.' % (total, len(acts)))
    if fixes:
        return fixes
    if obj['aligned_minutes'] > obj['total_minutes']:
        fixes.append('FIX: aligned_minutes cannot be more than total_minutes.')
    if (obj['minutes_status'] == 'meets') != (obj['minutes_short_by'] == 0):
        fixes.append('FIX: minutes_status meets needs minutes_short_by 0; short needs a positive minutes_short_by.')
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    return _validate(obj, case_input)


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            errs.append('FAIL: %s expected %r.' % (path, exp))
    elif isinstance(exp, int):
        if not (_is_int(got) and int(got) == exp):
            errs.append('FAIL: %s expected %r, got %r.' % (path, exp, got))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append('FAIL: %s expected %r, got %r.' % (path, exp, got))
    elif isinstance(exp, str):
        if not (isinstance(got, str) and got == exp):
            errs.append('FAIL: %s expected %r, got %r.' % (path, exp, got))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: %s expected a list of length %d.' % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, '%s[%d]' % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append('FAIL: %s has the wrong keys.' % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], '%s.%s' % (path, k), errs)
    else:
        if got != exp:
            errs.append('FAIL: %s expected %r.' % (path, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case['expected']
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except ValueError:
            pass
    _cmp(exp, obj, 'answer', errors)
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
