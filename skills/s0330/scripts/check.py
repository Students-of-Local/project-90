#!/usr/bin/env python3
"""Two-layer checker for s0330 (database query plan).

Layer 1 (runtime): sees only the input and the answer; returns FIX: lines.
Layer 2 (grade): runtime plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT = ('sql', 'python', 'r')
FUNCS = ('NONE', 'COUNT', 'AVG', 'MAX', 'MIN', 'SUM')
OPS = ('=', '<>', '>', '<', '>=', '<=', 'LIKE')
DIRS = ('ASC', 'DESC')
LOGIC = ('AND', 'OR')
VTYPES = ('number', 'text')
NUM = re.compile(r'^-?\d+(\.\d+)?$')
TOP_KEYS = ['script_language', 'distinct', 'select', 'from_table', 'joins',
            'filter_logic', 'filters', 'order_by', 'row_limit']


def _parse(output: str):
    t = output.strip()
    if t.startswith('```'):
        t = re.sub(r'^```[a-zA-Z]*\s*', '', t)
        t = re.sub(r'\s*```$', '', t)
    try:
        return json.loads(t), None
    except Exception:
        return None, 'FIX: Output is not valid JSON. Output exactly one JSON object and nothing else.'


def _enum(v: Any, allowed, name: str, f: list) -> bool:
    if not isinstance(v, str) or v not in allowed:
        f.append('FIX: %s must be one of %s.' % (name, ', '.join(allowed)))
        return False
    return True


def _txt(v: Any, name: str, f: list, text: str) -> bool:
    if not isinstance(v, str) or not v:
        f.append('FIX: %s must be a non-empty string.' % name)
        return False
    if v not in text:
        f.append('FIX: %s value %r does not appear in the input; copy it exactly.' % (name, v))
        return False
    return True


def _rows(v: Any, name: str, keys: list, f: list):
    if not isinstance(v, list):
        f.append('FIX: %s must be a JSON array.' % name)
        return None
    ok = True
    for i, r in enumerate(v):
        if not isinstance(r, dict) or set(r.keys()) != set(keys):
            f.append('FIX: %s[%d] must be an object with exactly the keys: %s.' % (name, i, ', '.join(keys)))
            ok = False
    return v if ok else None


def _validate(d: Any, text: str) -> list:
    f: list = []
    if not isinstance(d, dict):
        return ['FIX: Top level must be a JSON object.']
    miss = [k for k in TOP_KEYS if k not in d]
    extra = [k for k in d if k not in TOP_KEYS]
    if miss:
        f.append('FIX: Missing keys: %s.' % ', '.join(miss))
    if extra:
        f.append('FIX: Unknown keys: %s. Remove them.' % ', '.join(extra))
    if miss:
        return f
    _enum(d['script_language'], SCRIPT, 'script_language', f)
    if not isinstance(d['distinct'], bool):
        f.append('FIX: distinct must be true or false.')
    _txt(d['from_table'], 'from_table', f, text)
    _enum(d['filter_logic'], LOGIC, 'filter_logic', f)

    sel = _rows(d['select'], 'select', ['table', 'column', 'function', 'group_by'], f)
    if sel is not None:
        if not sel:
            f.append('FIX: select must have at least one item.')
        funcs_ok = True
        for i, r in enumerate(sel):
            _txt(r['table'], 'select[%d].table' % i, f, text)
            _txt(r['column'], 'select[%d].column' % i, f, text)
            if not _enum(r['function'], FUNCS, 'select[%d].function' % i, f):
                funcs_ok = False
            if not isinstance(r['group_by'], bool):
                f.append('FIX: select[%d].group_by must be true or false.' % i)
                funcs_ok = False
        if funcs_ok and sel:
            has_agg = any(r['function'] != 'NONE' for r in sel)
            for i, r in enumerate(sel):
                want = has_agg and r['function'] == 'NONE'
                if r['group_by'] is not want:
                    f.append('FIX: select[%d].group_by must be %s (true only for a plain column when another column is aggregated).' % (i, 'true' if want else 'false'))

    joins = _rows(d['joins'], 'joins', ['left_table', 'left_column', 'right_table', 'right_column'], f)
    if joins is not None:
        for i, r in enumerate(joins):
            for k in ('left_table', 'left_column', 'right_table', 'right_column'):
                _txt(r[k], 'joins[%d].%s' % (i, k), f, text)

    flt = _rows(d['filters'], 'filters', ['table', 'column', 'operator', 'value', 'value_type'], f)
    if flt is not None:
        for i, r in enumerate(flt):
            _txt(r['table'], 'filters[%d].table' % i, f, text)
            _txt(r['column'], 'filters[%d].column' % i, f, text)
            op_ok = _enum(r['operator'], OPS, 'filters[%d].operator' % i, f)
            val_ok = _txt(r['value'], 'filters[%d].value' % i, f, text)
            vt_ok = _enum(r['value_type'], VTYPES, 'filters[%d].value_type' % i, f)
            if op_ok and val_ok and vt_ok:
                want = 'number' if (r['operator'] != 'LIKE' and NUM.match(r['value'].strip())) else 'text'
                if r['value_type'] != want:
                    f.append('FIX: filters[%d].value_type must be %s.' % (i, want))

    ob = _rows(d['order_by'], 'order_by', ['table', 'column', 'direction'], f)
    if ob is not None:
        for i, r in enumerate(ob):
            _txt(r['table'], 'order_by[%d].table' % i, f, text)
            _txt(r['column'], 'order_by[%d].column' % i, f, text)
            _enum(r['direction'], DIRS, 'order_by[%d].direction' % i, f)

    rl = d['row_limit']
    if not isinstance(rl, list) or len(rl) > 1:
        f.append('FIX: row_limit must be an array with 0 or 1 whole numbers.')
    else:
        for n in rl:
            if isinstance(n, bool) or not isinstance(n, (int, float)) or n != int(n) or n < 1:
                f.append('FIX: row_limit items must be whole numbers of 1 or more.')
    return f


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    data, err = _parse(output)
    if err:
        return [err]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    return _validate(data, text)


def _eq(e: Any, g: Any, path: str, out: list) -> None:
    if isinstance(e, bool):
        if not isinstance(g, bool) or g != e:
            out.append('FAIL: %s should be %r.' % (path, e))
    elif isinstance(e, int):
        if isinstance(g, bool) or not isinstance(g, (int, float)) or g != e:
            out.append('FAIL: %s should be %r.' % (path, e))
    elif isinstance(e, float):
        if isinstance(g, bool) or not isinstance(g, (int, float)) or abs(g - e) > 1e-9:
            out.append('FAIL: %s should be %r.' % (path, e))
    elif isinstance(e, str):
        if not isinstance(g, str) or g != e:
            out.append('FAIL: %s should be %r.' % (path, e))
    elif isinstance(e, list):
        if not isinstance(g, list) or len(g) != len(e):
            out.append('FAIL: %s should be an array of length %d.' % (path, len(e)))
        else:
            for i, (a, b) in enumerate(zip(e, g)):
                _eq(a, b, '%s[%d]' % (path, i), out)
    elif isinstance(e, dict):
        if not isinstance(g, dict) or set(g.keys()) != set(e.keys()):
            out.append('FAIL: %s has wrong keys.' % path)
        else:
            for k in e:
                _eq(e[k], g[k], '%s.%s' % (path, k), out)
    elif e != g:
        out.append('FAIL: %s should be %r.' % (path, e))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    data, err = _parse(output) if isinstance(output, str) and output.strip() else (None, 'empty')
    if err:
        errors.append('FAIL: Output is not a parseable JSON object.')
        return errors
    _eq(expected, data, 'answer', errors)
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
