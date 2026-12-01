#!/usr/bin/env python3
"""Two-layer checker for s0167 customs duty calculation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = ['shipment_id', 'currency', 'assessed_value', 'duty_amount', 'tariff_amount', 'total_payment']
NUMERIC = ['assessed_value', 'duty_amount', 'tariff_amount', 'total_payment']


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        data = json.loads(text)
    except Exception:
        return None, ['FIX: Output must be a single JSON object.']
    if not isinstance(data, dict):
        return None, ['FIX: Output must be a JSON object.']
    return data, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    for k in FIELDS:
        if k not in data:
            fixes.append(f'FIX: Missing key {k}.')
    for k in data:
        if k not in FIELDS:
            fixes.append(f'FIX: Remove extra key {k}.')
    if data.get('currency') != 'USD':
        fixes.append('FIX: currency must be "USD".')
    for k in NUMERIC:
        v = data.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f'FIX: {k} must be a number.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case['input'], output)
    if errs:
        return errs
    data = json.loads(output.strip())
    exp = case['expected']
    fails: list[str] = []
    for k in FIELDS:
        ev = exp[k]
        gv = data[k]
        if isinstance(ev, str):
            if not isinstance(gv, str) or gv != ev:
                fails.append(f'FAIL: {k} mismatch.')
        else:
            if isinstance(gv, bool) or not isinstance(gv, (int, float)):
                fails.append(f'FAIL: {k} wrong type.')
            elif abs(float(gv) - float(ev)) > 0.005:
                fails.append(f'FAIL: {k} value differs.')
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
