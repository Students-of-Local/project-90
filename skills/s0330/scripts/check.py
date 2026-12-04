#!/usr/bin/env python3
"""Two-layer checker for s0330 (database query plan JSON)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ['database', 'table', 'language', 'aggregate', 'comparison', 'filter_value', 'sort_order', 'columns']
ENUMS = {
    'language': ['SQL', 'Python'],
    'aggregate': ['none', 'COUNT', 'AVG', 'MAX', 'MIN'],
    'comparison': ['=', '>', '>=', '<', '<='],
    'sort_order': ['ASC', 'DESC', 'NONE'],
}
CKEYS = ['name', 'clause', 'literal']
CLAUSES = ['select', 'where', 'order_by', 'skip']
LITS = ['quoted', 'bare', 'not_applicable']


def check_runtime(case_input: Any, output: str) -> list[str]:
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    try:
        obj = json.loads(output)
    except ValueError:
        return ['FIX: Output must be exactly one JSON object, no ``` fences and no extra text.']
    if not isinstance(obj, dict):
        return ['FIX: Output must be a JSON object.']
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append('FIX: Missing key "%s".' % k)
    for k in obj:
        if k not in KEYS:
            fixes.append('FIX: Remove unknown key "%s".' % k)
    if fixes:
        return fixes
    for k in ('database', 'table', 'filter_value'):
        v = obj[k]
        if not isinstance(v, str) or not v:
            fixes.append('FIX: "%s" must be a non-empty string copied from the ticket.' % k)
        elif v not in text:
            fixes.append('FIX: "%s" value "%s" is not written in the ticket; copy it exactly.' % (k, v))
    for k, allowed in ENUMS.items():
        if obj[k] not in allowed or not isinstance(obj[k], str):
            fixes.append('FIX: "%s" must be one of %s.' % (k, allowed))
    cols = obj['columns']
    if not isinstance(cols, list) or not cols:
        fixes.append('FIX: "columns" must be a non-empty list with every schema column.')
        return fixes
    for i, c in enumerate(cols):
        if not isinstance(c, dict) or sorted(c.keys()) != sorted(CKEYS):
            fixes.append('FIX: columns[%d] must have exactly the keys name, clause, literal.' % i)
            continue
        if not isinstance(c['name'], str) or not c['name'] or c['name'] not in text:
            fixes.append('FIX: columns[%d] name must be a column name copied from the schema.' % i)
        if c['clause'] not in CLAUSES:
            fixes.append('FIX: columns[%d] clause must be one of %s.' % (i, CLAUSES))
        if c['literal'] not in LITS:
            fixes.append('FIX: columns[%d] literal must be one of %s.' % (i, LITS))
        elif c['clause'] in CLAUSES:
            if c['clause'] == 'where' and c['literal'] == 'not_applicable':
                fixes.append('FIX: columns[%d] is a where column, literal must be quoted (TEXT) or bare (INTEGER/REAL).' % i)
            if c['clause'] != 'where' and c['literal'] != 'not_applicable':
                fixes.append('FIX: columns[%d] is not a where column, literal must be not_applicable.' % i)
    return fixes


def _cmp(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if type(a) is not type(b):
        errs.append('FAIL: %s has the wrong type.' % path)
        return
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            errs.append('FAIL: %s has the wrong keys.' % path)
            return
        for k in b:
            _cmp(a[k], b[k], path + '.' + k, errs)
    elif isinstance(a, list):
        if len(a) != len(b):
            errs.append('FAIL: %s has %d items, expected %d.' % (path, len(a), len(b)))
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _cmp(x, y, '%s[%d]' % (path, i), errs)
    elif isinstance(a, float):
        if abs(a - b) > 1e-9:
            errs.append('FAIL: %s differs from expected.' % path)
    elif a != b:
        errs.append('FAIL: %s differs from expected.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    exp = case['expected']
    if isinstance(exp, str):
        exp = json.loads(exp)
    _cmp(json.loads(output), exp, '$', errors)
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
