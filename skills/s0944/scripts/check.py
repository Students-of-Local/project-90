#!/usr/bin/env python3
"""Two-layer checker for s0944 (assign rooms to students).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

STATUSES = ('assigned', 'waitlisted')
KEYS = ('name', 'status', 'room_number')


def _parse(output: Any):
    if isinstance(output, (dict, list)):
        return output, None
    text = output.strip() if isinstance(output, str) else ''
    if not text:
        return None, 'FIX: Output is empty. Reply with the JSON object only.'
    if text.startswith('```') and text.endswith('```') and len(text) > 6:
        lines = text.split('\n')[1:]
        if lines and lines[-1].strip() == '```':
            lines = lines[:-1]
        text = '\n'.join(lines).strip()
    try:
        return json.loads(text), None
    except ValueError as exc:
        return None, 'FIX: Output is not valid JSON (' + str(exc) + '). Reply with one JSON object, no extra text, no code fences.'


def _structure(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ['FIX: The answer must be a JSON object with one key: assignments.']
    if set(obj.keys()) != {'assignments'}:
        return ['FIX: The only top-level key must be assignments.']
    items = obj['assignments']
    if not isinstance(items, list) or not items:
        return ['FIX: assignments must be a non-empty list, one entry per applicant.']
    for n, it in enumerate(items, 1):
        if not isinstance(it, dict) or set(it.keys()) != set(KEYS):
            fixes.append('FIX: Entry %d must have exactly the keys name, status, room_number.' % n)
            continue
        if not isinstance(it['name'], str) or not it['name']:
            fixes.append('FIX: Entry %d name must be the applicant name as a string.' % n)
        st = it['status']
        rn = it['room_number']
        if not isinstance(st, str) or st not in STATUSES:
            fixes.append('FIX: Entry %d status must be assigned or waitlisted.' % n)
        if isinstance(rn, bool) or not isinstance(rn, int) or rn < 0:
            fixes.append('FIX: Entry %d room_number must be a whole number (0 if waitlisted), not text.' % n)
            continue
        if st == 'waitlisted' and rn != 0:
            fixes.append('FIX: Entry %d is waitlisted so room_number must be 0.' % n)
        if st == 'assigned' and rn == 0:
            fixes.append('FIX: Entry %d is assigned so room_number must be the room number.' % n)
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _structure(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    seen_rooms = set()
    for n, it in enumerate(obj['assignments'], 1):
        if it['name'] not in text:
            fixes.append('FIX: Entry %d name "%s" is not in the roster. Copy names exactly.' % (n, it['name']))
        rn = it['room_number']
        if rn > 0:
            if not re.search(r'(?<!\d)%d(?!\d)' % rn, text):
                fixes.append('FIX: Entry %d room %d is not in the room inventory.' % (n, rn))
            seen_rooms.add(rn)
    return fixes


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a.keys()) == set(b.keys()) and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case['expected']
    if isinstance(expected, str):
        expected = json.loads(expected)
    got = obj['assignments']
    exp = expected['assignments']
    if len(got) != len(exp):
        errors.append('FAIL: expected %d entries, got %d.' % (len(exp), len(got)))
        return errors
    for n, (g, e) in enumerate(zip(got, exp), 1):
        for k in KEYS:
            if not _eq(g.get(k), e[k]):
                errors.append('FAIL: entry %d field %s is %r, expected %r.' % (n, k, g.get(k), e[k]))
    if not errors and not _eq(obj, expected):
        errors.append('FAIL: answer differs from expected.')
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
