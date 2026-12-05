#!/usr/bin/env python3
"""Two-layer checker for s0772 (patient profile / medication list update)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PROFILE_ACTIONS = ['create_profile', 'update_profile', 'no_change']
LIST_ACTIONS = ['add_to_list', 'no_change', 'change_strength', 'remove_from_list', 'review_with_pharmacist']
OUTCOMES = ['keep', 'update_strength', 'remove']
TOP_KEYS = ['patient_name', 'profile_action', 'transaction_actions', 'existing_review', 'final_list_count']


def _n(s: str) -> str:
    return ' '.join(s.lower().split())


def _parse(output: str):
    t = output.strip()
    if t.startswith('```'):
        lines = t.split('\n')[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        t = '\n'.join(lines).strip()
    return json.loads(t)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float('inf'), float('-inf')) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty. Reply with one JSON object.']
    try:
        data = _parse(output)
    except Exception:
        return ['FIX: Output is not valid JSON. Reply with exactly one JSON object, no extra words.']
    if not isinstance(data, dict):
        return ['FIX: Output must be a JSON object.']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    missing = [k for k in TOP_KEYS if k not in data]
    extra = [k for k in data if k not in TOP_KEYS]
    if missing:
        fixes.append('FIX: Missing keys: ' + ', '.join(missing))
    if extra:
        fixes.append('FIX: Remove unknown keys: ' + ', '.join(extra))
    if missing:
        return fixes
    if not isinstance(data['patient_name'], str):
        fixes.append('FIX: patient_name must be a string.')
    elif data['patient_name'] not in text:
        fixes.append('FIX: patient_name must be copied exactly from the worksheet.')
    if data['profile_action'] not in PROFILE_ACTIONS or not isinstance(data['profile_action'], str):
        fixes.append('FIX: profile_action must be one of ' + ', '.join(PROFILE_ACTIONS))
    if not _is_int(data['final_list_count']) or data['final_list_count'] < 0:
        fixes.append('FIX: final_list_count must be a whole number 0 or more (not text).')
    ta = data['transaction_actions']
    er = data['existing_review']
    if not isinstance(ta, list):
        fixes.append('FIX: transaction_actions must be an array.')
        ta = None
    if not isinstance(er, list):
        fixes.append('FIX: existing_review must be an array.')
        er = None
    ok_ta = ta is not None
    ok_er = er is not None
    if ok_ta:
        for i, e in enumerate(ta):
            if (not isinstance(e, dict) or sorted(e.keys()) != ['drug', 'list_action', 'strength']
                    or not all(isinstance(e[k], str) for k in e)):
                fixes.append('FIX: transaction_actions[%d] must have string keys drug, strength, list_action only.' % i)
                ok_ta = False
                continue
            if e['list_action'] not in LIST_ACTIONS:
                fixes.append('FIX: transaction_actions[%d].list_action must be one of %s' % (i, ', '.join(LIST_ACTIONS)))
                ok_ta = False
            if e['drug'] not in text:
                fixes.append('FIX: transaction_actions[%d].drug "%s" is not written that way in the worksheet.' % (i, e['drug']))
            if e['strength'] not in text:
                fixes.append('FIX: transaction_actions[%d].strength "%s" is not written that way in the worksheet.' % (i, e['strength']))
    if ok_er:
        for i, e in enumerate(er):
            if (not isinstance(e, dict) or sorted(e.keys()) != ['drug', 'outcome']
                    or not all(isinstance(e[k], str) for k in e)):
                fixes.append('FIX: existing_review[%d] must have string keys drug and outcome only.' % i)
                ok_er = False
                continue
            if e['outcome'] not in OUTCOMES:
                fixes.append('FIX: existing_review[%d].outcome must be one of %s' % (i, ', '.join(OUTCOMES)))
                ok_er = False
            if e['drug'] not in text:
                fixes.append('FIX: existing_review[%d].drug "%s" is not written that way in the worksheet.' % (i, e['drug']))
    if fixes or not (ok_ta and ok_er):
        return fixes
    # internal consistency
    for i, e in enumerate(er):
        mine = [t['list_action'] for t in ta if _n(t['drug']) == _n(e['drug'])]
        if 'remove_from_list' in mine:
            want = 'remove'
        elif 'change_strength' in mine:
            want = 'update_strength'
        else:
            want = 'keep'
        if e['outcome'] != want:
            fixes.append('FIX: existing_review[%d] (%s) outcome should be %s given the incoming lines for that drug.' % (i, e['drug'], want))
    kept = sum(1 for e in er if e['outcome'] != 'remove')
    adds = {_n(t['drug']) for t in ta if t['list_action'] == 'add_to_list'}
    if data['final_list_count'] != kept + len(adds):
        fixes.append('FIX: final_list_count should be %d (kept meds %d + different added drugs %d).' % (kept + len(adds), kept, len(adds)))
    pa = data['profile_action']
    if pa != 'create_profile':
        any_change = any(t['list_action'] != 'no_change' for t in ta)
        if any_change and pa != 'update_profile':
            fixes.append('FIX: profile_action should be update_profile because some incoming line is not no_change.')
        if not any_change and pa != 'no_change':
            fixes.append('FIX: profile_action should be no_change because every incoming line is no_change.')
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append('FAIL: %s expected %r' % (path, exp))
    elif isinstance(exp, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            errs.append('FAIL: %s must be a number' % path)
        elif isinstance(exp, int) or float(exp).is_integer():
            if not _is_int(got) or int(got) != int(exp):
                errs.append('FAIL: %s expected %r' % (path, exp))
        elif abs(float(got) - float(exp)) > 1e-9:
            errs.append('FAIL: %s expected %r' % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: %s expected %r' % (path, exp))
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append('FAIL: %s keys differ from expected' % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: %s must be an array of length %d' % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, '%s[%d]' % (path, i), errs)
    elif exp != got:
        errs.append('FAIL: %s expected %r' % (path, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    exp = case['expected']
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            pass
    try:
        got = _parse(output)
    except Exception:
        return ['FAIL: output is not valid JSON']
    _cmp(exp, got, 'answer', errors)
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
