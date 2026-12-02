#!/usr/bin/env python3
"""Two-layer checker for s0086."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

METHODS = {'card', 'cash', 'check', 'bank_transfer'}
CATS = {'housekeeping', 'maintenance', 'utilities', 'supplies'}
KEYS = ['property_name', 'period', 'collected_by_method', 'expended_by_category', 'total_collected', 'total_expended', 'net_balance']


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _close(a, b):
    return _num(a) and _num(b) and abs(a - b) < 0.005


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    try:
        obj = json.loads(output)
    except Exception:
        return ['FIX: Output must be a single JSON object.']
    if not isinstance(obj, dict):
        return ['FIX: Output must be a JSON object.']
    if list(obj.keys()) != KEYS:
        fixes.append('FIX: Keys must be exactly ' + ', '.join(KEYS) + ' in that order.')
    for m in obj.get('collected_by_method', []) if isinstance(obj.get('collected_by_method'), list) else []:
        if not isinstance(m, dict) or m.get('method') not in METHODS:
            fixes.append('FIX: Each method must be one of card, cash, check, bank_transfer.')
    for c in obj.get('expended_by_category', []) if isinstance(obj.get('expended_by_category'), list) else []:
        if not isinstance(c, dict) or c.get('category') not in CATS:
            fixes.append('FIX: Each category must be one of housekeeping, maintenance, utilities, supplies.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case['expected']
    for k in KEYS:
        if k not in exp:
            continue
        got, want = obj.get(k), exp[k]
        if isinstance(want, str):
            if type(got) is not str or got != want:
                errors.append(f'FAIL: {k} mismatch.')
        elif isinstance(want, list):
            if type(got) is not list or len(got) != len(want):
                errors.append(f'FAIL: {k} length mismatch.')
            else:
                for g, w in zip(got, want):
                    if not isinstance(g, dict) or set(g) != set(w):
                        errors.append(f'FAIL: {k} item shape mismatch.')
                        break
                    for kk in w:
                        if isinstance(w[kk], str):
                            if type(g[kk]) is not str or g[kk] != w[kk]:
                                errors.append(f'FAIL: {k}.{kk} mismatch.')
                        elif not _close(g[kk], w[kk]):
                            errors.append(f'FAIL: {k}.{kk} mismatch.')
        else:
            if not _close(got, want):
                errors.append(f'FAIL: {k} mismatch.')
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
