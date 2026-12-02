#!/usr/bin/env python3
'''Two-layer checker for s0719 (notify supervisor of major equipment repairs).

Layer 1 (runtime): sees only the input and the answer; structural and consistency checks.
Layer 2 (grade): runtime plus strict, type-aware comparison with case["expected"].
Text fields are compared exactly (no normalization); numbers must match with the same JSON type.
'''
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ACTIONS = ('notify_supervisor', 'log_only')
TOP_KEYS = {'notifications', 'notify_count'}
ITEM_KEYS = {'asset_id', 'action'}


def _parse(output: Any):
    if not isinstance(output, str):
        return None, 'FIX: Output must be text containing one JSON object.'
    text = output.strip()
    if not text:
        return None, 'FIX: Output is empty.'
    if text.startswith('```'):
        m = re.fullmatch(r'```(?:json)?\s*(.*?)\s*```', text, re.S)
        if m:
            text = m.group(1)
    try:
        return json.loads(text), None
    except Exception:
        return None, 'FIX: Output is not valid JSON. Reply with one JSON object only, no extra text.'


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ['FIX: Top level must be a JSON object with notifications and notify_count.']
    missing = TOP_KEYS - set(data)
    extra = set(data) - TOP_KEYS
    if missing:
        fixes.append('FIX: Missing key(s): ' + ', '.join(sorted(missing)) + '.')
    if extra:
        fixes.append('FIX: Remove unknown key(s): ' + ', '.join(sorted(extra)) + '.')
    notes = data.get('notifications')
    text = _input_text(case_input)
    n_notify = 0
    if 'notifications' in data:
        if not isinstance(notes, list) or not notes:
            fixes.append('FIX: notifications must be a non-empty list, one entry per asset row.')
        else:
            seen = set()
            for i, item in enumerate(notes):
                if not isinstance(item, dict):
                    fixes.append('FIX: notifications[%d] must be an object.' % i)
                    continue
                if set(item) != ITEM_KEYS:
                    fixes.append('FIX: notifications[%d] must have exactly asset_id and action.' % i)
                    continue
                aid = item['asset_id']
                act = item['action']
                if not isinstance(aid, str):
                    fixes.append('FIX: notifications[%d].asset_id must be a string.' % i)
                else:
                    if aid not in text:
                        fixes.append('FIX: asset_id %r is not in the log; copy tags exactly.' % aid)
                    if aid in seen:
                        fixes.append('FIX: asset_id %r is listed twice.' % aid)
                    seen.add(aid)
                if not isinstance(act, str) or act not in ACTIONS:
                    fixes.append('FIX: notifications[%d].action must be notify_supervisor or log_only.' % i)
                elif act == 'notify_supervisor':
                    n_notify += 1
    if 'notify_count' in data:
        nc = data['notify_count']
        if isinstance(nc, bool) or not isinstance(nc, int):
            fixes.append('FIX: notify_count must be a JSON integer, not text.')
        elif isinstance(notes, list) and nc != n_notify:
            fixes.append('FIX: notify_count is %d but %d entries are notify_supervisor.' % (nc, n_notify))
    return fixes


def _diff(got: Any, exp: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool) or isinstance(got, bool):
        if type(got) is not type(exp) or got != exp:
            out.append('FAIL: %s differs from expected.' % path)
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            out.append('FAIL: %s has wrong keys or type.' % path)
            return
        for k in exp:
            _diff(got[k], exp[k], path + '.' + str(k), out)
        return
    if isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append('FAIL: %s has wrong length or type.' % path)
            return
        for i, (g, e) in enumerate(zip(got, exp)):
            _diff(g, e, '%s[%d]' % (path, i), out)
        return
    if isinstance(exp, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            out.append('FAIL: %s must be a number.' % path)
            return
        if isinstance(exp, int) and not isinstance(got, int):
            out.append('FAIL: %s must be an integer.' % path)
            return
        if abs(got - exp) > 1e-9:
            out.append('FAIL: %s differs from expected.' % path)
        return
    if isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append('FAIL: %s differs from expected.' % path)
        return
    if got != exp:
        out.append('FAIL: %s differs from expected.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get('input'), output)
    if errors:
        return errors
    expected = case.get('expected')
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    if expected is None:
        return ['FAIL: case has no expected answer.']
    data, err = _parse(output)
    if err:
        return [err]
    out: list[str] = []
    _diff(data, expected, '$', out)
    return out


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
