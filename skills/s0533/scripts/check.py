#!/usr/bin/env python3
'''Two-layer checker for family s0533 (differential-expression table classification).

Layer 1 (runtime): sees only the input text and the student's output.
Layer 2 (grade): runtime checks plus comparison with case['expected'].
'''
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ASSAYS = ['microarray', 'proteomics', 'sequencing']
RESULTS = ['up', 'down', 'not_significant', 'excluded']
TOP = ['dataset_id', 'assay', 'features', 'up_count', 'down_count',
       'not_significant_count', 'excluded_count']
FEAT = ['feature_id', 'log2fc', 'result']
COUNT_KEYS = {'up': 'up_count', 'down': 'down_count',
              'not_significant': 'not_significant_count', 'excluded': 'excluded_count'}
TOL = 0.0005


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _is_int(x: Any) -> bool:
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    return isinstance(x, float) and math.isfinite(x) and x == int(x)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    try:
        obj = json.loads(output)
    except Exception:
        return ['FIX: Output must be one JSON object only: no code fences, no extra text.']
    if not isinstance(obj, dict):
        return ['FIX: Output must be a JSON object.']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    fixes: list[str] = []
    missing = [k for k in TOP if k not in obj]
    extra = [k for k in obj if k not in TOP]
    if missing:
        fixes.append('FIX: Missing keys: ' + ', '.join(missing) + '.')
    if extra:
        fixes.append('FIX: Remove unknown keys: ' + ', '.join(extra) + '.')
    if missing:
        return fixes
    ds = obj['dataset_id']
    if not isinstance(ds, str) or ds not in text:
        fixes.append('FIX: dataset_id must be the dataset name copied exactly from the input.')
    if obj['assay'] not in ASSAYS or not isinstance(obj['assay'], str):
        fixes.append('FIX: assay must be one of microarray, proteomics, sequencing.')
    feats = obj['features']
    tally = {k: 0 for k in RESULTS}
    if not isinstance(feats, list) or not feats:
        fixes.append('FIX: features must be a non-empty list with one entry per table row.')
        feats = []
    for i, f in enumerate(feats):
        tag = 'features[%d]' % i
        if not isinstance(f, dict) or sorted(f.keys()) != sorted(FEAT):
            fixes.append('FIX: %s must have exactly feature_id, log2fc, result.' % tag)
            continue
        if not isinstance(f['feature_id'], str) or f['feature_id'] not in text:
            fixes.append('FIX: %s feature_id must be copied exactly from the table.' % tag)
        if not _is_num(f['log2fc']):
            fixes.append('FIX: %s log2fc must be a plain number (treated minus control).' % tag)
        res = f['result']
        if not isinstance(res, str) or res not in RESULTS:
            fixes.append('FIX: %s result must be up, down, not_significant or excluded.' % tag)
            continue
        tally[res] += 1
        if _is_num(f['log2fc']):
            if res == 'up' and f['log2fc'] <= 0:
                fixes.append('FIX: %s is up but log2fc is not positive; recompute treated minus control.' % tag)
            if res == 'down' and f['log2fc'] >= 0:
                fixes.append('FIX: %s is down but log2fc is not negative; recompute treated minus control.' % tag)
    for res, key in COUNT_KEYS.items():
        if not _is_int(obj[key]):
            fixes.append('FIX: %s must be an integer.' % key)
        elif feats and int(obj[key]) != tally[res]:
            fixes.append('FIX: %s is %s but %d features have result %s.' % (key, obj[key], tally[res], res))
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append('FAIL: %s differs.' % path)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append('FAIL: %s keys differ.' % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: %s length differs.' % path)
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, '%s[%d]' % (path, i), errs)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: %s expected %r.' % (path, exp))
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append('FAIL: %s expected %r.' % (path, exp))
    elif isinstance(exp, float):
        if not _is_num(got) or abs(float(got) - exp) > TOL:
            errs.append('FAIL: %s expected %r.' % (path, exp))
    else:
        if got != exp:
            errs.append('FAIL: %s differs.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    expected = case['expected']
    if isinstance(expected, str):
        expected = json.loads(expected)
    got = json.loads(output)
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
