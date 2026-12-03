#!/usr/bin/env python3
"""Two-layer checker for s0330 (query-script specification).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP = ['ticket_id', 'table', 'language', 'placeholder', 'query_kind', 'select_columns',
       'conditions', 'join_word', 'sort_column', 'sort_direction', 'row_limit',
       'row_offset', 'output_format']
ENUMS = {
    'language': ['python', 'sql_script'],
    'placeholder': ['inline_literal', 'question_mark', 'percent_s'],
    'query_kind': ['plain_list', 'distinct_list', 'count_per_group'],
    'join_word': ['and', 'or'],
    'sort_direction': ['asc', 'desc'],
    'output_format': ['csv', 'tsv', 'json_lines'],
}
OPS = ['equals', 'not_equals', 'greater_than', 'at_least', 'less_than', 'at_most', 'contains']
KINDS = ['text', 'number']
COND_KEYS = ['column', 'operator', 'value', 'value_kind']


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: str) -> Any:
    s = output.strip()
    if s.startswith('```'):
        lines = s.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == '```':
            s = chr(10).join(lines[1:-1]).strip()
    return json.loads(s)


def _shape(obj: Any) -> list[str]:
    fx: list[str] = []
    if not isinstance(obj, dict):
        return ['FIX: Output must be one JSON object.']
    for k in TOP:
        if k not in obj:
            fx.append('FIX: Missing key ' + k + '.')
    for k in obj:
        if k not in TOP:
            fx.append('FIX: Remove unknown key ' + str(k) + '.')
    for k in ('ticket_id', 'table', 'sort_column'):
        if k in obj and not isinstance(obj[k], str):
            fx.append('FIX: ' + k + ' must be a JSON string.')
    for k, vals in ENUMS.items():
        if k in obj:
            if not isinstance(obj[k], str) or obj[k] not in vals:
                fx.append('FIX: ' + k + ' must be one of ' + ', '.join(vals) + '.')
    if 'row_limit' in obj and (not _is_int(obj['row_limit']) or obj['row_limit'] < 1):
        fx.append('FIX: row_limit must be an integer of at least 1 (page_size x page_count).')
    if 'row_offset' in obj and (not _is_int(obj['row_offset']) or obj['row_offset'] < 0):
        fx.append('FIX: row_offset must be an integer of at least 0 (page_size x (start_page - 1)).')
    sc = obj.get('select_columns')
    if 'select_columns' in obj:
        if not isinstance(sc, list) or not sc:
            fx.append('FIX: select_columns must be a non-empty array.')
        else:
            for item in sc:
                if not isinstance(item, dict) or list(item.keys()) != ['name'] or not isinstance(item.get('name'), str):
                    fx.append('FIX: each select_columns item must be an object with only a string name.')
                    break
    cs = obj.get('conditions')
    if 'conditions' in obj:
        if not isinstance(cs, list) or not cs:
            fx.append('FIX: conditions must be a non-empty array.')
        else:
            for item in cs:
                if not isinstance(item, dict) or sorted(item.keys()) != sorted(COND_KEYS):
                    fx.append('FIX: each condition needs exactly column, operator, value, value_kind.')
                    break
                if not isinstance(item['column'], str) or not isinstance(item['value'], str):
                    fx.append('FIX: condition column and value must be JSON strings.')
                    break
                if not isinstance(item['operator'], str) or item['operator'] not in OPS:
                    fx.append('FIX: condition operator must be one of ' + ', '.join(OPS) + '.')
                    break
                if not isinstance(item['value_kind'], str) or item['value_kind'] not in KINDS:
                    fx.append('FIX: value_kind must be text or number.')
                    break
    return fx


def _consistency(text: str, obj: dict) -> list[str]:
    fx: list[str] = []
    if (obj['language'] == 'sql_script') != (obj['placeholder'] == 'inline_literal'):
        fx.append('FIX: placeholder is inline_literal exactly when language is sql_script.')
    for k in ('ticket_id', 'table', 'sort_column'):
        if obj[k] not in text:
            fx.append('FIX: ' + k + ' value is not written in the ticket; copy it exactly.')
    for item in obj['select_columns']:
        if item['name'] not in text:
            fx.append('FIX: column ' + item['name'] + ' is not in the ticket; copy names exactly.')
    for item in obj['conditions']:
        if item['column'] not in text:
            fx.append('FIX: condition column ' + item['column'] + ' is not in the ticket.')
        if item['value'] not in text:
            fx.append('FIX: condition value ' + item['value'] + ' is not in the ticket; copy it exactly.')
        if item['operator'] == 'contains' and item['value_kind'] != 'text':
            fx.append('FIX: contains conditions always use value_kind text.')
    return fx


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    try:
        obj = _parse(output)
    except ValueError:
        return ['FIX: Output must be exactly one JSON object with no extra text.']
    fx = _shape(obj)
    if fx:
        return fx
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    return _consistency(text, obj)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        if len(a) != len(b):
            return False
        return all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _diff(path: str, exp: Any, got: Any, out: list[str]) -> None:
    if _eq(exp, got):
        return
    if isinstance(exp, dict) and isinstance(got, dict) and set(exp) == set(got):
        for k in exp:
            _diff(path + '.' + k, exp[k], got[k], out)
        return
    if isinstance(exp, list) and isinstance(got, list) and len(exp) == len(got):
        for i, (x, y) in enumerate(zip(exp, got)):
            _diff(path + '[' + str(i) + ']', x, y, out)
        return
    out.append('FAIL: ' + path + ' does not match the expected value.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case['expected']
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except ValueError:
            pass
    diffs: list[str] = []
    _diff('answer', exp, obj, diffs)
    if not diffs and not _eq(exp, obj):
        diffs.append('FAIL: answer does not match the expected value.')
    return diffs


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
