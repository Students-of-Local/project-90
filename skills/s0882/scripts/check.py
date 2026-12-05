#!/usr/bin/env python3
"""Two-layer checker for s0882 (issue licenses and permits)."""
from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ['holder_name', 'document_number', 'document_type', 'decision', 'fee_due', 'change_due', 'expiration_date']
TEXT_KEYS = ['holder_name', 'document_number']
NUM_KEYS = ['fee_due', 'change_due']
DOC_TYPES = ['resident_fishing', 'nonresident_fishing', 'resident_small_game',
             'nonresident_small_game', 'resident_deer_permit', 'nonresident_deer_permit']
DECISIONS = ['issue', 'deny_revoked', 'deny_age', 'deny_hunter_ed', 'hold_short_payment', 'not_required']
DATE_RE = re.compile(r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')
TOL = 0.001


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse_date(s: str):
    if not isinstance(s, str) or not DATE_RE.match(s):
        return None
    try:
        return datetime.date.fromisoformat(s)
    except ValueError:
        return None


def _load(output: str):
    if not isinstance(output, str) or not output.strip():
        return None, ['FIX: Output is empty. Reply with one JSON object.']
    text = output.strip()
    if text.startswith('`'):
        return None, ['FIX: Remove the ``` fence. Reply with the bare JSON object only.']
    try:
        obj = json.loads(text)
    except ValueError:
        return None, ['FIX: Output is not valid JSON. Reply with exactly one JSON object and no other words.']
    if not isinstance(obj, dict):
        return None, ['FIX: Output must be a JSON object with the 7 keys.']
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _load(output)
    if obj is None:
        return fixes
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append('FIX: Missing keys: ' + ', '.join(missing) + '.')
    if extra:
        fixes.append('FIX: Remove unknown keys: ' + ', '.join(extra) + '.')
    if missing:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in TEXT_KEYS:
        v = obj[k]
        if not isinstance(v, str):
            fixes.append('FIX: %s must be a string.' % k)
        elif v not in text:
            fixes.append('FIX: %s must be copied exactly from the packet (capitals and dashes included).' % k)
    if obj['document_type'] not in DOC_TYPES or not isinstance(obj['document_type'], str):
        fixes.append('FIX: document_type must be one of ' + ', '.join(DOC_TYPES) + '.')
    if obj['decision'] not in DECISIONS or not isinstance(obj['decision'], str):
        fixes.append('FIX: decision must be one of ' + ', '.join(DECISIONS) + '.')
    for k in NUM_KEYS:
        v = obj[k]
        if not _is_num(v):
            fixes.append('FIX: %s must be a plain number, not text.' % k)
        elif v < 0:
            fixes.append('FIX: %s cannot be negative.' % k)
    exp = _parse_date(obj['expiration_date'])
    if exp is None:
        fixes.append('FIX: expiration_date must be a real date written YYYY-MM-DD.')
    else:
        allowed = set()
        for m in re.findall(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', text):
            d = _parse_date(m)
            if d is not None:
                allowed.add(d)
                allowed.add(datetime.date(d.year, 12, 31))
                allowed.add(d + datetime.timedelta(days=2))
        if allowed and exp not in allowed:
            fixes.append('FIX: expiration_date must be December 31 of the application year (annual) or the application date plus 2 days (3-day).')
    if not fixes and _is_num(obj['fee_due']):
        paid_decisions = ('issue', 'hold_short_payment')
        if obj['decision'] in paid_decisions and obj['fee_due'] <= 0:
            fixes.append('FIX: fee_due must be the total fee when the decision is issue or hold_short_payment.')
        if obj['decision'] not in paid_decisions and obj['fee_due'] != 0:
            fixes.append('FIX: fee_due must be 0.00 when the decision is not issue or hold_short_payment.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, _ = _load(output)
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            return ['FAIL: expected answer is unreadable.']
    out: list[str] = []
    for k in KEYS:
        if k not in expected:
            out.append('FAIL: expected is missing ' + k)
            continue
        want = expected[k]
        got = obj[k]
        if k in NUM_KEYS:
            if not _is_num(got):
                out.append('FAIL: %s has the wrong type.' % k)
            elif abs(float(got) - float(want)) > TOL:
                out.append('FAIL: %s is %s, expected %s.' % (k, got, want))
        else:
            if not isinstance(got, str):
                out.append('FAIL: %s has the wrong type.' % k)
            elif got != want:
                out.append('FAIL: %s is %r, expected %r.' % (k, got, want))
    for k in obj:
        if k not in expected:
            out.append('FAIL: unexpected key ' + k)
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
