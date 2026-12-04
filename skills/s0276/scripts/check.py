#!/usr/bin/env python3
"""Two-layer checker for s0276 (test a system modification before implementation).

Layer 1 (runtime): sees only the input text and the answer; checks shape and internal consistency.
Layer 2 (grade): runtime plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

RESULTS = {'pass', 'fail'}
CAUSES = {'none', 'old_rule_applied', 'adjustment_missing', 'adjustment_wrongly_applied', 'other_mismatch'}
DECISIONS = {'approve', 'hold', 'needs_more_tests'}
TOP = ['change_id', 'system_name', 'results', 'tests_run', 'tests_failed',
       'tests_at_or_above_threshold', 'tests_below_threshold', 'decision']
ROW = ['test_id', 'expected_total', 'result', 'cause']
TOL = 0.0005


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, 'FIX: Output is empty.'
    if text.startswith('```'):
        return None, 'FIX: Do not wrap the answer in ``` fences; output only the JSON object.'
    try:
        return json.loads(text), None
    except Exception:
        return None, 'FIX: Output is not a single valid JSON object (no extra words before or after it).'


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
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
    for k in ('change_id', 'system_name'):
        if not isinstance(obj[k], str):
            fixes.append('FIX: "%s" must be a string.' % k)
        elif obj[k] not in text:
            fixes.append('FIX: "%s" must be copied exactly from the input.' % k)
    for k in ('tests_run', 'tests_failed', 'tests_at_or_above_threshold', 'tests_below_threshold'):
        if not _isint(obj[k]) or obj[k] < 0:
            fixes.append('FIX: "%s" must be a whole number, 0 or more.' % k)
    if obj['decision'] not in DECISIONS:
        fixes.append('FIX: "decision" must be one of approve, hold, needs_more_tests.')
    rows = obj['results']
    if not isinstance(rows, list):
        fixes.append('FIX: "results" must be a list.')
        return fixes
    nfail = 0
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            fixes.append('FIX: results[%d] must be an object.' % i)
            continue
        for k in ROW:
            if k not in r:
                fixes.append('FIX: results[%d] is missing "%s".' % (i, k))
        for k in r:
            if k not in ROW:
                fixes.append('FIX: results[%d] has unknown key "%s".' % (i, k))
        if any(k not in r for k in ROW):
            continue
        if not isinstance(r['test_id'], str) or r['test_id'] not in text:
            fixes.append('FIX: results[%d].test_id must be copied exactly from the test log.' % i)
        if not _isnum(r['expected_total']):
            fixes.append('FIX: results[%d].expected_total must be a number.' % i)
        if r['result'] not in RESULTS:
            fixes.append('FIX: results[%d].result must be pass or fail.' % i)
            continue
        if r['cause'] not in CAUSES:
            fixes.append('FIX: results[%d].cause is not an allowed value.' % i)
            continue
        if r['result'] == 'pass' and r['cause'] != 'none':
            fixes.append('FIX: results[%d] passed, so cause must be none.' % i)
        if r['result'] == 'fail':
            nfail += 1
            if r['cause'] == 'none':
                fixes.append('FIX: results[%d] failed, so give a cause other than none.' % i)
    if fixes:
        return fixes
    if obj['tests_run'] != len(rows):
        fixes.append('FIX: tests_run must equal the number of results rows (%d).' % len(rows))
    if obj['tests_failed'] != nfail:
        fixes.append('FIX: tests_failed must equal the number of fail rows (%d).' % nfail)
    if obj['tests_at_or_above_threshold'] + obj['tests_below_threshold'] != len(rows):
        fixes.append('FIX: tests at/above plus below the threshold must add up to tests_run.')
    if nfail > 0:
        want = 'hold'
    elif obj['tests_at_or_above_threshold'] == 0 or obj['tests_below_threshold'] == 0:
        want = 'needs_more_tests'
    else:
        want = 'approve'
    if obj['decision'] != want:
        fixes.append('FIX: decision should be "%s" for these counts (hold if any fail; needs_more_tests if one side of the threshold is untested; else approve).' % want)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append('FAIL: %s should be an object.' % path)
            return
        if set(exp) != set(got):
            errs.append('FAIL: %s has wrong keys.' % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: %s should be a list of %d items.' % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, '%s[%d]' % (path, i), errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append('FAIL: %s is wrong.' % path)
    elif isinstance(exp, int):
        if not _isint(got) or int(got) != exp:
            errs.append('FAIL: %s is wrong.' % path)
    elif isinstance(exp, float):
        if not _isnum(got) or abs(float(got) - exp) > TOL:
            errs.append('FAIL: %s is wrong.' % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: %s is wrong.' % path)
    else:
        if got != exp:
            errs.append('FAIL: %s is wrong.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    errs: list[str] = []
    _cmp(case['expected'], obj, 'answer', errs)
    return errors + errs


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
