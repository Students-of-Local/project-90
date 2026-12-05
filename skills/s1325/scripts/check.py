#!/usr/bin/env python3
# Two-layer checker for s1325 (database verification worksheet).
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VERDICTS = ['verified', 'serial_mismatch', 'port_mismatch', 'status_mismatch', 'multiple_mismatch', 'not_found']
OVERALL = ['all_verified', 'corrections_needed']
KEYS = ['site', 'results', 'mismatch_count', 'overall']


def _parse(output: str) -> Any:
    s = output.strip()
    if s.startswith('```') and s.endswith('```') and len(s) >= 6:
        s = s[3:-3].strip()
        if s.startswith('json'):
            s = s[4:].strip()
    return json.loads(s)


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty. Reply with one JSON object.']
    try:
        obj = _parse(output)
    except ValueError:
        return ['FIX: Output is not valid JSON. Reply with one JSON object only, no fences, no extra text.']
    if not isinstance(obj, dict):
        return ['FIX: Top level must be a JSON object.']
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append('FIX: Missing key ' + k + '.')
    for k in obj:
        if k not in KEYS:
            fixes.append('FIX: Unknown key ' + str(k) + ' is not allowed.')
    if fixes:
        return fixes
    text = _text(case_input)
    if not isinstance(obj['site'], str):
        fixes.append('FIX: site must be a string.')
    elif obj['site'] not in text:
        fixes.append('FIX: site must be copied exactly as written in the worksheet header.')
    results = obj['results']
    if not isinstance(results, list) or not results:
        fixes.append('FIX: results must be a non-empty list with one entry per database row.')
        results = []
    for i, r in enumerate(results):
        p = 'results[' + str(i) + ']'
        if not isinstance(r, dict):
            fixes.append('FIX: ' + p + ' must be an object with asset_tag and verdict.')
            continue
        if sorted(r.keys()) != ['asset_tag', 'verdict']:
            fixes.append('FIX: ' + p + ' must have exactly the keys asset_tag and verdict.')
            continue
        if not isinstance(r['asset_tag'], str) or r['asset_tag'] not in text:
            fixes.append('FIX: ' + p + '.asset_tag must be an asset tag copied exactly from the worksheet.')
        if not isinstance(r['verdict'], str) or r['verdict'] not in VERDICTS:
            fixes.append('FIX: ' + p + '.verdict must be one of: ' + ', '.join(VERDICTS) + '.')
    mc = obj['mismatch_count']
    if not _is_int(mc):
        fixes.append('FIX: mismatch_count must be a whole number, not text.')
    elif not fixes:
        n = sum(1 for r in results if r['verdict'] != 'verified')
        if int(mc) != n:
            fixes.append('FIX: mismatch_count must equal the number of results whose verdict is not verified.')
    if not isinstance(obj['overall'], str) or obj['overall'] not in OVERALL:
        fixes.append('FIX: overall must be one of: ' + ', '.join(OVERALL) + '.')
    elif _is_int(mc) and not fixes:
        want_clean = int(mc) == 0
        if want_clean != (obj['overall'] == 'all_verified'):
            fixes.append('FIX: overall must be all_verified only when mismatch_count is 0.')
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append('FAIL: ' + path + ' has the wrong type.')
            return
        if sorted(exp.keys()) != sorted(got.keys()):
            errs.append('FAIL: ' + path + ' has the wrong set of keys.')
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append('FAIL: ' + path + ' has the wrong type.')
            return
        if len(exp) != len(got):
            errs.append('FAIL: ' + path + ' has the wrong length.')
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, path + '[' + str(i) + ']', errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append('FAIL: ' + path + ' is wrong.')
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append('FAIL: ' + path + ' is wrong.')
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append('FAIL: ' + path + ' is wrong.')
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: ' + path + ' is wrong.')
    else:
        if got != exp:
            errs.append('FAIL: ' + path + ' is wrong.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    try:
        got = _parse(output)
    except (ValueError, TypeError):
        return errors + ['FAIL: output could not be parsed against the expected answer.']
    _cmp(expected, got, 'answer', errors)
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
