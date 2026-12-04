#!/usr/bin/env python3
"""Two-layer checker for s1171: balance and commission computation."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOL = 0.005


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ['FIX: Output must be a single JSON object.']
    for k in ('account_name', 'closing_balance', 'commission'):
        if k not in obj:
            fixes.append(f'FIX: Missing key {k}.')
    if 'account_name' in obj and not isinstance(obj['account_name'], str):
        fixes.append('FIX: account_name must be a string.')
    for k in ('closing_balance', 'commission'):
        if k in obj and not _is_num(obj[k]):
            fixes.append(f'FIX: {k} must be a number, not a string.')
    extra = set(obj) - {'account_name', 'closing_balance', 'commission'}
    if extra:
        fixes.append(f'FIX: Remove extra keys: {sorted(extra)}.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case['expected']
    if obj['account_name'] != exp['account_name']:
        errors.append('FAIL: account_name differs.')
    if not _is_num(obj['closing_balance']) or abs(obj['closing_balance'] - exp['closing_balance']) > TOL:
        errors.append('FAIL: closing_balance differs.')
    if not _is_num(obj['commission']) or abs(obj['commission'] - exp['commission']) > TOL:
        errors.append('FAIL: commission differs.')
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
