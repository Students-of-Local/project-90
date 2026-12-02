#!/usr/bin/env python3
"""Two-layer checker for s0151 (online store revenue, expenses, net profit).

Layer 1 check_runtime: output shape, types, 2-decimal amounts, internal arithmetic.
Layer 2 check_grade: runtime checks + every field equals case['expected'].
A bare JSON object is expected; one surrounding code fence is tolerated.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

FIELDS = [
    'gross_sales', 'refunds', 'net_revenue', 'cost_of_goods', 'shipping_cost',
    'advertising_cost', 'platform_fees', 'total_expenses', 'net_profit',
]
TOL = 0.004
SUM_TOL = 0.006


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: Any):
    text = output.strip() if isinstance(output, str) else ''
    if not text:
        return None, ['FIX: Output is empty.']
    if text.startswith('```'):
        lines = text.split(chr(10))
        if len(lines) >= 3 and lines[-1].strip() == '```':
            text = chr(10).join(lines[1:-1]).strip()
    try:
        obj = json.loads(text)
    except (ValueError, RecursionError):
        return None, ['FIX: Output must be exactly one JSON object and nothing else.']
    if not isinstance(obj, dict):
        return None, ['FIX: Top level must be a JSON object.']
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in FIELDS:
        if k not in obj:
            fixes.append('FIX: Missing key "%s".' % k)
    for k in obj:
        if k not in FIELDS:
            fixes.append('FIX: Remove unknown key "%s".' % k)
    for k in FIELDS:
        if k in obj and not _is_num(obj[k]):
            fixes.append('FIX: "%s" must be a JSON number (no quotes, no $ sign).' % k)
    if fixes:
        return fixes
    for k in FIELDS:
        v = obj[k]
        if abs(v * 100 - round(v * 100)) > 1e-6:
            fixes.append('FIX: "%s" must have at most 2 decimals.' % k)
        if k != 'net_profit' and v < 0:
            fixes.append('FIX: "%s" cannot be negative.' % k)
    net = obj['gross_sales'] - obj['refunds']
    if abs(net - obj['net_revenue']) > SUM_TOL:
        fixes.append('FIX: net_revenue must be gross_sales - refunds = %.2f.' % net)
    total = obj['cost_of_goods'] + obj['shipping_cost'] + obj['advertising_cost'] + obj['platform_fees']
    if abs(total - obj['total_expenses']) > SUM_TOL:
        fixes.append('FIX: total_expenses must be cost_of_goods + shipping_cost + advertising_cost + platform_fees = %.2f.' % total)
    profit = obj['net_revenue'] - obj['total_expenses']
    if abs(profit - obj['net_profit']) > SUM_TOL:
        fixes.append('FIX: net_profit must be net_revenue - total_expenses = %.2f.' % profit)
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get('input'), output)
    obj, perr = _parse(output)
    if obj is None:
        return errors
    expected = case.get('expected')
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            return errors + ['FAIL: expected answer is unreadable.']
    if not isinstance(expected, dict):
        return errors + ['FAIL: expected answer missing.']
    if set(obj.keys()) != set(expected.keys()):
        errors.append('FAIL: keys differ from expected.')
    for k, ev in expected.items():
        if k not in obj:
            continue
        v = obj[k]
        if not _is_num(v):
            errors.append('FAIL: "%s" has the wrong type.' % k)
        elif abs(float(v) - float(ev)) > TOL:
            errors.append('FAIL: "%s" is %s, expected %s.' % (k, v, ev))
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
