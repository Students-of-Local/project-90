#!/usr/bin/env python3
"""Two-layer checker for s0369 (security control assessment)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

RATINGS = ('effective', 'needs_improvement', 'ineffective')
OVERALL = ('sound', 'needs_work', 'at_risk')
KEYS = ('assessments', 'effective_count', 'needs_improvement_count',
        'ineffective_count', 'overall')


def _load(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ['FIX: Output is empty.']
    got = _load(output)
    if not isinstance(got, dict):
        return ['FIX: Output must be one JSON object only, with no ``` fences or extra words.']
    if set(got.keys()) != set(KEYS):
        fixes.append('FIX: Keys must be exactly: ' + ', '.join(KEYS) + '.')
        return fixes
    items = got['assessments']
    if not isinstance(items, list) or not items:
        fixes.append('FIX: assessments must be a non-empty list, one entry per control.')
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    counts = {r: 0 for r in RATINGS}
    for i, it in enumerate(items):
        if not isinstance(it, dict) or set(it.keys()) != {'control_name', 'rating'}:
            fixes.append('FIX: assessments[%d] must have only control_name and rating.' % i)
            continue
        if not isinstance(it['control_name'], str) or it['control_name'] not in text:
            fixes.append('FIX: assessments[%d].control_name must be copied exactly from the input.' % i)
        if it['rating'] not in RATINGS:
            fixes.append('FIX: assessments[%d].rating must be effective, needs_improvement or ineffective.' % i)
        else:
            counts[it['rating']] += 1
    for r in RATINGS:
        v = got[r + '_count']
        if not _is_int(v):
            fixes.append('FIX: %s_count must be an integer.' % r)
        elif v != counts[r]:
            fixes.append('FIX: %s_count must equal the number of controls rated %s (%d).' % (r, r, counts[r]))
    if got['overall'] not in OVERALL:
        fixes.append('FIX: overall must be sound, needs_work or at_risk.')
    else:
        if counts['ineffective'] > 0:
            want = 'at_risk'
        elif counts['needs_improvement'] > 0:
            want = 'needs_work'
        else:
            want = 'sound'
        if got['overall'] != want:
            fixes.append('FIX: overall should be %s for these counts.' % want)
    return fixes


def _same(e: Any, g: Any) -> bool:
    if isinstance(e, bool) or isinstance(g, bool):
        return type(e) is type(g) and e == g
    if isinstance(e, dict):
        return (isinstance(g, dict) and set(e.keys()) == set(g.keys())
                and all(_same(e[k], g[k]) for k in e))
    if isinstance(e, list):
        return (isinstance(g, list) and len(e) == len(g)
                and all(_same(a, b) for a, b in zip(e, g)))
    if isinstance(e, str):
        return isinstance(g, str) and e == g
    if isinstance(e, int):
        if not isinstance(g, (int, float)):
            return False
        if isinstance(g, float) and not g.is_integer():
            return False
        return float(g) == float(e)
    if isinstance(e, float):
        return isinstance(g, (int, float)) and abs(float(g) - e) < 1e-9
    return e == g


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    got = _load(output)
    if got is None or not _same(expected, got):
        errors.append('FAIL: answer differs from the expected assessment.')
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=['runtime', 'grade'])
    ap.add_argument('--case', required=True)
    ap.add_argument('--output', required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding='utf-8'))
    output = Path(args.output).read_text(encoding='utf-8')
    issues = (check_runtime(case['input'], output) if args.phase == 'runtime'
              else check_grade(case, output))
    if issues:
        for line in issues:
            print(line)
        return 1
    print('PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
