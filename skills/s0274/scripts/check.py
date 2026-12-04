#!/usr/bin/env python3
"""Two-layer checker for s0274.

Layer 1 (runtime): sees only the input and the candidate output; prints FIX: lines.
Layer 2 (grade): runtime checks plus comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUSES = ('ok', 'duplicate', 'missing', 'out_of_range')
KEYS = ('record_id', 'sort_position', 'status', 'adjusted_value', 'weight')
TOL = 0.004


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _is_num(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    return isinstance(v, (int, float)) and math.isfinite(v)


def _parse(output: str):
    text = output.strip()
    if text.startswith('```'):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        text = '\n'.join(lines)
    try:
        return json.loads(text), None
    except ValueError:
        return None, 'FIX: Output must be one valid JSON object and nothing else.'


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or set(obj.keys()) != {'records'}:
        return ['FIX: Output must be an object with exactly one key, records.']
    recs = obj['records']
    if not isinstance(recs, list) or not recs:
        return ['FIX: records must be a non-empty list, one entry per raw row.']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    seen: set = set()
    positions = []
    for i, r in enumerate(recs, 1):
        tag = 'record %d' % i
        if not isinstance(r, dict) or set(r.keys()) != set(KEYS):
            fixes.append('FIX: %s must have exactly the keys %s.' % (tag, ', '.join(KEYS)))
            continue
        rid = r['record_id']
        if not isinstance(rid, str):
            fixes.append('FIX: %s record_id must be a string.' % tag)
            rid = None
        elif text and rid not in text:
            fixes.append('FIX: %s record_id %r is not in the input; copy ids exactly.' % (tag, rid))
        if not _is_int(r['sort_position']) or r['sort_position'] < 1:
            fixes.append('FIX: %s sort_position must be an integer >= 1.' % tag)
        else:
            positions.append(int(r['sort_position']))
        st = r['status']
        if not isinstance(st, str) or st not in STATUSES:
            fixes.append('FIX: %s status must be one of ok, duplicate, missing, out_of_range.' % tag)
        if not _is_int(r['adjusted_value']):
            fixes.append('FIX: %s adjusted_value must be an integer.' % tag)
        if not _is_num(r['weight']) or r['weight'] < 0:
            fixes.append('FIX: %s weight must be a number >= 0.' % tag)
        is_dup = rid is not None and rid in seen
        if rid is not None:
            seen.add(rid)
        if isinstance(st, str):
            if st == 'duplicate' and not is_dup:
                fixes.append('FIX: %s is marked duplicate but its id was not on an earlier row.' % tag)
            if st != 'duplicate' and is_dup:
                fixes.append('FIX: %s repeats an earlier id, so its status must be duplicate.' % tag)
            if st == 'duplicate':
                if _is_num(r['weight']) and r['weight'] != 0:
                    fixes.append('FIX: %s duplicate rows must have weight 0.' % tag)
                if _is_int(r['adjusted_value']) and r['adjusted_value'] != 0:
                    fixes.append('FIX: %s duplicate rows must have adjusted_value 0.' % tag)
    if len(positions) == len(recs) and sorted(positions) != list(range(1, len(recs) + 1)):
        fixes.append('FIX: sort_position must use each number 1..%d exactly once.' % len(recs))
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    expected = case['expected']
    if not isinstance(obj, dict) or set(obj.keys()) != set(expected.keys()):
        return ['FAIL: top-level keys differ from expected.']
    got = obj['records']
    exp = expected['records']
    if len(got) != len(exp):
        return ['FAIL: expected %d records, got %d.' % (len(exp), len(got))]
    fails: list[str] = []
    for i, (g, e) in enumerate(zip(got, exp), 1):
        if not isinstance(g, dict) or set(g.keys()) != set(e.keys()):
            fails.append('FAIL: record %d keys differ.' % i)
            continue
        if not isinstance(g['record_id'], str) or g['record_id'] != e['record_id']:
            fails.append('FAIL: record %d record_id differs.' % i)
        if not _is_int(g['sort_position']) or int(g['sort_position']) != e['sort_position']:
            fails.append('FAIL: record %d sort_position differs.' % i)
        if not isinstance(g['status'], str) or g['status'] != e['status']:
            fails.append('FAIL: record %d status differs.' % i)
        if not _is_int(g['adjusted_value']) or int(g['adjusted_value']) != e['adjusted_value']:
            fails.append('FAIL: record %d adjusted_value differs.' % i)
        if not _is_num(g['weight']) or abs(float(g['weight']) - float(e['weight'])) > TOL:
            fails.append('FAIL: record %d weight differs.' % i)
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
