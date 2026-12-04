#!/usr/bin/env python3
"""Two-layer checker for s0330 (database query script spec).

Layer 1 (runtime): sees only the input and the answer; prints FIX: lines.
Layer 2 (grade): runtime plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DRIVERS = ['none', 'sqlite3', 'psql', 'mysql', 'sqlplus', 'sqlcmd', 'psycopg2',
           'mysql-connector-python', 'oracledb', 'pyodbc', 'DBI']
BINDS = ['none', 'qmark', 'percent_s', 'colon_numbered']
LIMITS = ['none', 'limit', 'fetch_first', 'top']
AGGS = ['none', 'count', 'count_distinct', 'average', 'minimum', 'maximum', 'sum']
SORTS = ['none', 'ascending', 'descending']
JOINS = ['inner', 'left']
OPS = ['equals', 'not_equals', 'greater_than', 'at_least', 'less_than', 'at_most',
       'starts_with', 'contains']
HANDLING = ['bind_parameter', 'quoted_literal', 'bare_literal']
DRIVER_BINDS = {
    'none': ['none'], 'sqlite3': ['qmark', 'none'], 'psql': ['none'], 'mysql': ['none'],
    'sqlplus': ['none'], 'sqlcmd': ['none'], 'psycopg2': ['percent_s'],
    'mysql-connector-python': ['percent_s'], 'oracledb': ['colon_numbered'],
    'pyodbc': ['qmark'], 'DBI': ['qmark'],
}
TOP = ['driver', 'bind_style', 'limit_style', 'row_limit', 'has_group_by', 'select', 'joins', 'filters']
SEL = ['table', 'column', 'aggregate', 'in_group_by', 'sort_direction']
JOI = ['table', 'main_column', 'other_column', 'join_type']
FIL = ['table', 'column', 'operator', 'value', 'value_handling']


def _strip(output: str) -> str:
    t = output.strip()
    if t.startswith('```'):
        lines = t.splitlines()[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        t = chr(10).join(lines).strip()
    return t


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == int(v)


def _keys(fixes: list[str], path: str, obj: Any, keys: list[str]) -> bool:
    if not isinstance(obj, dict):
        fixes.append('FIX: ' + path + ' must be a JSON object.')
        return False
    ok = True
    for k in keys:
        if k not in obj:
            fixes.append('FIX: ' + path + ' is missing key ' + k + '.')
            ok = False
    for k in obj:
        if k not in keys:
            fixes.append('FIX: ' + path + ' has unknown key ' + str(k) + '.')
            ok = False
    return ok


def _enum(fixes: list[str], path: str, v: Any, allowed: list[str]) -> None:
    if not isinstance(v, str) or v not in allowed:
        fixes.append('FIX: ' + path + ' must be one of ' + ', '.join(allowed) + '.')


def _text(fixes: list[str], path: str, v: Any, text: str) -> None:
    if not isinstance(v, str) or v == '':
        fixes.append('FIX: ' + path + ' must be a non-empty string.')
    elif text and v not in text:
        fixes.append('FIX: ' + path + ' value ' + v + ' does not appear in the input; copy it exactly.')


def _parse(output: Any) -> tuple[Any, str]:
    if not isinstance(output, str) or not output.strip():
        return None, 'FIX: Output is empty. Reply with one JSON object.'
    try:
        return json.loads(_strip(output)), ''
    except ValueError:
        return None, 'FIX: Output is not valid JSON. Reply with one JSON object only.'


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not _keys(fixes, 'answer', obj, TOP):
        return fixes
    _enum(fixes, 'driver', obj['driver'], DRIVERS)
    _enum(fixes, 'bind_style', obj['bind_style'], BINDS)
    _enum(fixes, 'limit_style', obj['limit_style'], LIMITS)
    if not _is_int(obj['row_limit']) or obj['row_limit'] < 0:
        fixes.append('FIX: row_limit must be a whole number, 0 or more, without quotes.')
    if not isinstance(obj['has_group_by'], bool):
        fixes.append('FIX: has_group_by must be true or false without quotes.')
    for name, keys in (('select', SEL), ('joins', JOI), ('filters', FIL)):
        if not isinstance(obj[name], list):
            fixes.append('FIX: ' + name + ' must be a list.')
    if fixes:
        return fixes
    if not obj['select']:
        fixes.append('FIX: select must list at least one column.')
    for n, s in enumerate(obj['select']):
        p = 'select[' + str(n) + ']'
        if not _keys(fixes, p, s, SEL):
            continue
        _text(fixes, p + '.table', s['table'], text)
        _text(fixes, p + '.column', s['column'], text)
        _enum(fixes, p + '.aggregate', s['aggregate'], AGGS)
        _enum(fixes, p + '.sort_direction', s['sort_direction'], SORTS)
        if not isinstance(s['in_group_by'], bool):
            fixes.append('FIX: ' + p + '.in_group_by must be true or false.')
    for n, j in enumerate(obj['joins']):
        p = 'joins[' + str(n) + ']'
        if not _keys(fixes, p, j, JOI):
            continue
        for k in ('table', 'main_column', 'other_column'):
            _text(fixes, p + '.' + k, j[k], text)
        _enum(fixes, p + '.join_type', j['join_type'], JOINS)
    for n, f in enumerate(obj['filters']):
        p = 'filters[' + str(n) + ']'
        if not _keys(fixes, p, f, FIL):
            continue
        for k in ('table', 'column', 'value'):
            _text(fixes, p + '.' + k, f[k], text)
        _enum(fixes, p + '.operator', f['operator'], OPS)
        _enum(fixes, p + '.value_handling', f['value_handling'], HANDLING)
    if fixes:
        return fixes
    sel = obj['select']
    has_agg = any(s['aggregate'] != 'none' for s in sel)
    has_plain = any(s['aggregate'] == 'none' for s in sel)
    want_group = has_agg and has_plain
    if obj['has_group_by'] != want_group:
        fixes.append('FIX: has_group_by must be true only when the select mixes aggregate columns with aggregate none columns.')
    for n, s in enumerate(sel):
        if s['in_group_by'] != (want_group and s['aggregate'] == 'none'):
            fixes.append('FIX: select[' + str(n) + '].in_group_by must be true only for aggregate none when has_group_by is true.')
    if (obj['row_limit'] == 0) != (obj['limit_style'] == 'none'):
        fixes.append('FIX: limit_style is none exactly when row_limit is 0.')
    if obj['bind_style'] not in DRIVER_BINDS[obj['driver']]:
        fixes.append('FIX: bind_style ' + obj['bind_style'] + ' does not fit driver ' + obj['driver'] + '.')
    binds = [f['value_handling'] == 'bind_parameter' for f in obj['filters']]
    if binds:
        if obj['bind_style'] != 'none' and not all(binds):
            fixes.append('FIX: with a bind_style every filter value_handling must be bind_parameter.')
        if obj['bind_style'] == 'none' and any(binds):
            fixes.append('FIX: with bind_style none no filter may use bind_parameter.')
    return fixes


def _diff(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool) or isinstance(got, bool):
        if not (isinstance(exp, bool) and isinstance(got, bool) and exp == got):
            out.append('FAIL: ' + path + ' is wrong.')
        return
    if isinstance(exp, (int, float)):
        if isinstance(got, (int, float)) and abs(exp - got) < 1e-9:
            return
        out.append('FAIL: ' + path + ' is wrong.')
        return
    if isinstance(exp, str):
        if not (isinstance(got, str) and got == exp):
            out.append('FAIL: ' + path + ' is wrong.')
        return
    if isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append('FAIL: ' + path + ' has the wrong number of entries.')
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _diff(a, b, path + '[' + str(i) + ']', out)
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            out.append('FAIL: ' + path + ' has the wrong keys.')
            return
        for k in exp:
            _diff(exp[k], got[k], path + '.' + k, out)
        return
    if exp != got:
        out.append('FAIL: ' + path + ' is wrong.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    obj, err = _parse(output)
    if err:
        return errors or [err]
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    out: list[str] = []
    _diff(expected, obj, 'answer', out)
    return errors + out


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
