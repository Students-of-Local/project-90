#!/usr/bin/env python3
'''Two-layer checker for s0151 (online store revenue, sales, expenses).'''
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

CATS = ['inventory', 'shipping', 'advertising', 'software',
        'platform_fees', 'payment_processing', 'other']
STATUSES = ('shipped', 'refunded', 'cancelled')
TOP = ['orders', 'gross_sales', 'refunds', 'net_revenue',
       'expenses_by_category', 'total_expenses', 'net_profit']
TOL = 0.005


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    t = output.strip()
    if not t:
        return None, 'FIX: Output is empty.'
    if t.startswith('```'):
        lines = t.split('\n')
        if len(lines) >= 2 and lines[-1].strip() == '```':
            t = '\n'.join(lines[1:-1]).strip()
    try:
        data = json.loads(t)
    except Exception:
        return None, 'FIX: Output must be exactly one JSON object with no text before or after it.'
    if not isinstance(data, dict):
        return None, 'FIX: Output must be a JSON object.'
    return data, None


def _structure(data: dict, text: str) -> list[str]:
    fx: list[str] = []
    if sorted(data.keys()) != sorted(TOP):
        fx.append('FIX: Top-level keys must be exactly: ' + ', '.join(TOP) + '.')
        return fx
    for k in TOP[1:4] + TOP[5:]:
        if not _isnum(data[k]):
            fx.append('FIX: ' + k + ' must be a JSON number (no $ sign, no quotes).')
    orders = data['orders']
    if not isinstance(orders, list) or not orders:
        fx.append('FIX: orders must be a non-empty list, one entry per order line.')
        return fx
    pos = 0
    for i, o in enumerate(orders):
        if not isinstance(o, dict) or sorted(o.keys()) != ['line_total', 'order_id', 'status']:
            fx.append('FIX: orders[%d] must have exactly order_id, status, line_total.' % i)
            continue
        if not isinstance(o['order_id'], str):
            fx.append('FIX: orders[%d].order_id must be a string.' % i)
        else:
            j = text.find(o['order_id'], pos)
            if not o['order_id'] or j < 0:
                fx.append('FIX: orders[%d].order_id %r is not copied from the input in input order.' % (i, o['order_id']))
            else:
                pos = j + len(o['order_id'])
        if o['status'] not in STATUSES:
            fx.append('FIX: orders[%d].status must be shipped, refunded or cancelled.' % i)
        if not _isnum(o['line_total']):
            fx.append('FIX: orders[%d].line_total must be a JSON number.' % i)
    cats = data['expenses_by_category']
    if not isinstance(cats, list) or len(cats) != 7:
        fx.append('FIX: expenses_by_category must have exactly 7 entries in this order: ' + ', '.join(CATS) + '.')
        return fx
    for i, c in enumerate(cats):
        if not isinstance(c, dict) or sorted(c.keys()) != ['category', 'total']:
            fx.append('FIX: expenses_by_category[%d] must have exactly category and total.' % i)
            continue
        if c['category'] != CATS[i]:
            fx.append('FIX: expenses_by_category[%d].category must be %s.' % (i, CATS[i]))
        if not _isnum(c['total']):
            fx.append('FIX: expenses_by_category[%d].total must be a JSON number.' % i)
    return fx


def _consistency(data: dict) -> list[str]:
    fx: list[str] = []
    orders = data['orders']
    gross = sum(o['line_total'] for o in orders if o['status'] in ('shipped', 'refunded'))
    ref = sum(o['line_total'] for o in orders if o['status'] == 'refunded')
    if abs(gross - data['gross_sales']) > 0.006:
        fx.append('FIX: gross_sales must equal the sum of line_total of shipped and refunded orders (%.2f).' % gross)
    if abs(ref - data['refunds']) > 0.006:
        fx.append('FIX: refunds must equal the sum of line_total of refunded orders (%.2f).' % ref)
    if abs(data['gross_sales'] - data['refunds'] - data['net_revenue']) > 0.006:
        fx.append('FIX: net_revenue must equal gross_sales minus refunds.')
    tot = sum(c['total'] for c in data['expenses_by_category'])
    if abs(tot - data['total_expenses']) > 0.006:
        fx.append('FIX: total_expenses must equal the sum of the 7 category totals (%.2f).' % tot)
    if abs(data['net_revenue'] - data['total_expenses'] - data['net_profit']) > 0.006:
        fx.append('FIX: net_profit must equal net_revenue minus total_expenses.')
    return fx


def _fee_hint(data: dict, text: str) -> list[str]:
    rates = set()
    for line in text.split('\n'):
        low = line.lower()
        if 'process' in low or 'gateway' in low or 'card fee' in low or 'payment fee' in low:
            for m in re.finditer(r'(\d+(?:\.\d+)?)\s*(?:%|percent)', line):
                rates.add(float(m.group(1)))
    if len(rates) != 1:
        return []
    rate = rates.pop()
    want = round(data['gross_sales'] * rate / 100 + 1e-9, 2)
    got = data['expenses_by_category'][5]['total']
    if abs(got - want) > 0.011:
        return ['FIX: payment_processing should be gross_sales x %s / 100 = %.2f.' % (rate, want)]
    return []


def _runtime(case_input: Any, output: str, heuristics: bool) -> list[str]:
    data, err = _parse(output)
    if err:
        return [err]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    fx = _structure(data, text)
    if fx:
        return fx
    fx = _consistency(data)
    if not fx and heuristics:
        fx = _fee_hint(data, text)
    return fx


def check_runtime(case_input: Any, output: str) -> list[str]:
    return _runtime(case_input, output, True)


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append('FAIL: %s should be an object.' % path)
            return
        if sorted(exp.keys()) != sorted(got.keys()):
            errs.append('FAIL: %s has wrong keys.' % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: %s should be a list of length %d.' % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, '%s[%d]' % (path, i), errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append('FAIL: %s wrong.' % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: %s expected %r.' % (path, exp))
    elif isinstance(exp, (int, float)):
        if not _isnum(got) or abs(got - exp) >= TOL:
            errs.append('FAIL: %s expected %s.' % (path, exp))
    else:
        if got != exp:
            errs.append('FAIL: %s wrong.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = _runtime(case['input'], output, False)
    if errors:
        return errors
    data, err = _parse(output)
    if err:
        return [err]
    _cmp(case['expected'], data, 'answer', errors)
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
