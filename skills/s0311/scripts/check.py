#!/usr/bin/env python3
'''Two-layer checker for s0311 (documentation pack JSON).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case['expected'].
'''
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

LT = ['whole_number', 'decimal_number', 'text', 'date_time', 'flag']
KR = ['primary_key', 'foreign_key', 'plain']
CARD = ['one_to_many', 'one_to_one']
NOTE = ['||--o{', '|o--o{', '||--o|', '|o--o|']
CAD = ['daily', 'weekly', 'monthly', 'ad_hoc']
SYM = ['terminator', 'rectangle', 'diamond', 'cylinder']

TOP = ['table_count', 'metadata', 'er_relationships', 'business_processes',
       'process_flow', 'arrow_total']

SECTIONS = {
    'metadata': [('table', 's'), ('column', 's'), ('logical_type', LT),
                 ('key_role', KR), ('allows_null', 'b')],
    'er_relationships': [('parent_table', 's'), ('child_table', 's'),
                         ('child_column', 's'), ('cardinality', CARD),
                         ('notation', NOTE)],
    'business_processes': [('process_name', 's'), ('owner_team', 's'),
                           ('cadence', CAD)],
    'process_flow': [('step_name', 's'), ('lane', 's'), ('symbol', SYM),
                     ('arrows_out', 'i')],
}


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _parse(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, 'FIX: Output is empty. Reply with one JSON object.'
    t = output.strip()
    if t.startswith('```'):
        lines = t.split(chr(10))
        if len(lines) >= 3 and lines[-1].strip() == '```':
            t = chr(10).join(lines[1:-1]).strip()
    try:
        return json.loads(t), None
    except ValueError as e:
        return None, ('FIX: Output is not valid JSON (' + str(e)
                      + '). Reply with exactly one JSON object and nothing else.')


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ['FIX: Top level must be a JSON object.']
    fixes: list[str] = []
    if set(obj.keys()) != set(TOP):
        fixes.append('FIX: Top-level keys must be exactly: ' + ', '.join(TOP) + '.')
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    if not _isint(obj['table_count']):
        fixes.append('FIX: table_count must be a whole number (not a string).')
    if not _isint(obj['arrow_total']):
        fixes.append('FIX: arrow_total must be a whole number (not a string).')
    for sec, fields in SECTIONS.items():
        items = obj[sec]
        if not isinstance(items, list) or not items:
            fixes.append('FIX: ' + sec + ' must be a non-empty list with one item per input row.')
            continue
        names = [f for f, _ in fields]
        for idx, it in enumerate(items, 1):
            where = sec + '[' + str(idx) + ']'
            if not isinstance(it, dict):
                fixes.append('FIX: ' + where + ' must be an object.')
                continue
            if set(it.keys()) != set(names):
                fixes.append('FIX: ' + where + ' must have exactly the keys ' + ', '.join(names) + '.')
                continue
            for f, kind in fields:
                v = it[f]
                if kind == 's':
                    if not isinstance(v, str):
                        fixes.append('FIX: ' + where + '.' + f + ' must be a string.')
                    elif v not in text:
                        fixes.append('FIX: ' + where + '.' + f + ' value ' + repr(v)
                                     + ' is not written in the input; copy names exactly.')
                elif kind == 'b':
                    if not isinstance(v, bool):
                        fixes.append('FIX: ' + where + '.' + f + ' must be true or false (no quotes).')
                elif kind == 'i':
                    if not _isint(v) or not 0 <= v <= 2:
                        fixes.append('FIX: ' + where + '.' + f + ' must be 0, 1 or 2.')
                else:
                    if not isinstance(v, str) or v not in kind:
                        fixes.append('FIX: ' + where + '.' + f + ' must be one of ' + ', '.join(kind) + '.')
    if fixes:
        return fixes[:12]
    tables = []
    for it in obj['metadata']:
        if it['table'] not in tables:
            tables.append(it['table'])
    if obj['table_count'] != len(tables):
        fixes.append('FIX: table_count must be the number of different table names in metadata (' + str(len(tables)) + ').')
    total = sum(int(it['arrows_out']) for it in obj['process_flow'])
    if obj['arrow_total'] != total:
        fixes.append('FIX: arrow_total must equal the sum of arrows_out (' + str(total) + ').')
    for idx, it in enumerate(obj['process_flow'], 1):
        sym = it['symbol']
        a = it['arrows_out']
        ok = (sym == 'diamond' and a == 2) or (sym in ('rectangle', 'cylinder') and a == 1) \
            or (sym == 'terminator' and a in (0, 1))
        if not ok:
            fixes.append('FIX: process_flow[' + str(idx) + '] arrows_out does not fit symbol ' + sym + '.')
    for idx, it in enumerate(obj['er_relationships'], 1):
        child_end = it['notation'].split('--')[-1]
        want = 'o{' if it['cardinality'] == 'one_to_many' else 'o|'
        if child_end != want:
            fixes.append('FIX: er_relationships[' + str(idx) + '] notation child end must be ' + want + ' for ' + it['cardinality'] + '.')
    return fixes[:12]


def _eq(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= 8:
        return
    if isinstance(b, bool):
        if not isinstance(a, bool) or a != b:
            errs.append('FAIL: ' + path + ' has the wrong value or type.')
    elif isinstance(b, (int, float)):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            errs.append('FAIL: ' + path + ' has the wrong number.')
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            errs.append('FAIL: ' + path + ' has the wrong text.')
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            errs.append('FAIL: ' + path + ' has the wrong list length or type.')
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _eq(x, y, path + '[' + str(i) + ']', errs)
    elif isinstance(b, dict):
        if not isinstance(a, dict) or set(a.keys()) != set(b.keys()):
            errs.append('FAIL: ' + path + ' has the wrong keys.')
            return
        for k in b:
            _eq(a[k], b[k], path + '.' + k, errs)
    elif a != b:
        errs.append('FAIL: ' + path + ' differs.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case['input'], output))
    exp = case.get('expected')
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except ValueError:
            pass
    obj, err = _parse(output)
    if err or obj is None:
        return errors or ['FAIL: output could not be parsed.']
    errs: list[str] = []
    _eq(obj, exp, '$', errs)
    return errors + errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=['runtime', 'grade'])
    ap.add_argument('--case', required=True)
    ap.add_argument('--output', required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding='utf-8'))
    output = Path(args.output).read_text(encoding='utf-8')
    if args.phase == 'runtime':
        issues = check_runtime(case['input'], output)
    else:
        issues = check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print('PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
