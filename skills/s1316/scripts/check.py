#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f'FIX: Output is not valid JSON ({e}).'


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    required = ['parts_needed', 'parts_subtotal', 'labor_cost', 'tax_amount', 'total_cost', 'procedure']
    for k in required:
        if k not in obj:
            fixes.append(f'FIX: Missing key {k}.')
    if not isinstance(obj.get('parts_needed'), list):
        fixes.append('FIX: parts_needed must be an array.')
    return fixes


def _close(a, b) -> bool:
    return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(float(a) - float(b)) <= 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case['expected']
    if obj.get('parts_needed') != exp.get('parts_needed'):
        errors.append('FAIL: parts_needed differs from expected.')
    if obj.get('procedure') != exp.get('procedure'):
        errors.append('FAIL: procedure differs from expected.')
    for k in ['parts_subtotal', 'labor_cost', 'tax_amount', 'total_cost']:
        if not _close(obj.get(k), exp.get(k)):
            errors.append(f'FAIL: {k} differs from expected.')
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
