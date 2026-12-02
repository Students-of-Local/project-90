#!/usr/bin/env python3
# Deterministic two-layer checker for skill s0129 (tax forms needed from financial records).
# Layer 1 (check_runtime): sees only the input text and the answer; returns FIX: lines.
# Layer 2 (check_grade): runtime checks plus strict comparison with case['expected'].
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CANON = ['Form 1040', 'Schedule A', 'Schedule B', 'Schedule C', 'Schedule D',
         'Schedule E', 'Form 2441', 'Form 4562', 'Form 8863']
HOME_FORMS = CANON + ['none']
METHODS = ['itemized', 'standard']
TOP = ['records', 'itemized_total', 'standard_deduction', 'deduction_method',
       'interest_dividend_total', 'forms_needed']
STD_VALUES = (14600, 21900, 29200)
B_LIMIT = 1500


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: str):
    s = output.strip()
    if len(s) > 6 and s.startswith('```') and s.endswith('```'):
        s = s[3:-3].strip()
        if s.startswith('json'):
            s = s[4:].strip()
    try:
        return json.loads(s), ''
    except ValueError as exc:
        return None, str(exc)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty. Reply with one JSON object.']
    data, err = _parse(output)
    if err:
        return ['FIX: Output is not valid JSON (' + err + '). Reply with exactly one JSON object and no extra text.']
    if not isinstance(data, dict):
        return ['FIX: Output must be a JSON object with 6 keys.']
    fixes: list[str] = []
    missing = [k for k in TOP if k not in data]
    extra = [k for k in data if k not in TOP]
    if missing:
        fixes.append('FIX: Missing keys: ' + ', '.join(missing) + '.')
    if extra:
        fixes.append('FIX: Remove unknown keys: ' + ', '.join(str(k) for k in extra) + '.')
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)

    recs = data['records']
    if not isinstance(recs, list) or not recs:
        fixes.append('FIX: records must be a non-empty list, one entry per input record.')
        recs = []
    for i, r in enumerate(recs, 1):
        if not isinstance(r, dict) or set(r.keys()) != {'source', 'home_form'}:
            fixes.append('FIX: records entry ' + str(i) + ' must have exactly the keys source and home_form.')
            continue
        if not isinstance(r['source'], str) or r['source'] not in text:
            fixes.append('FIX: records entry ' + str(i) + ' source must be copied exactly from the input.')
        if not isinstance(r['home_form'], str) or r['home_form'] not in HOME_FORMS:
            fixes.append('FIX: records entry ' + str(i) + ' home_form must be one of the Table A forms or none.')
    for k in ('itemized_total', 'standard_deduction', 'interest_dividend_total'):
        if not _is_int(data[k]) or data[k] < 0:
            fixes.append('FIX: ' + k + ' must be a plain non-negative integer (no quotes, no commas).')
    if not isinstance(data['deduction_method'], str) or data['deduction_method'] not in METHODS:
        fixes.append('FIX: deduction_method must be itemized or standard.')
    forms = data['forms_needed']
    if not isinstance(forms, list) or any((not isinstance(f, str)) or f not in CANON for f in forms):
        fixes.append('FIX: forms_needed must be a list of form names from the fixed list (never none).')
    if fixes:
        return fixes

    idx = [CANON.index(f) for f in forms]
    if idx != sorted(set(idx)):
        fixes.append('FIX: forms_needed must have no duplicates and follow the fixed order: ' + ', '.join(CANON) + '.')
    if 'Form 1040' not in forms:
        fixes.append('FIX: forms_needed must always include Form 1040.')
    sd = data['standard_deduction']
    if sd not in STD_VALUES:
        fixes.append('FIX: standard_deduction must be 14600, 21900 or 29200 (Table B).')
    low = text.lower()
    found = set()
    for cue, val in (('married filing jointly', 29200), ('head of household', 21900),
                     ('married filing separately', 14600)):
        if cue in low:
            found.add(val)
    if len(found) == 1 and sd not in found:
        fixes.append('FIX: standard_deduction does not match the filing status in the input (Table B).')
    method = data['deduction_method']
    it = data['itemized_total']
    if (it > sd) != (method == 'itemized'):
        fixes.append('FIX: deduction_method is itemized only when itemized_total is greater than standard_deduction.')
    if ('Schedule A' in forms) != (method == 'itemized'):
        fixes.append('FIX: Schedule A belongs in forms_needed only when deduction_method is itemized.')
    idt = data['interest_dividend_total']
    if ('Schedule B' in forms) != (idt > B_LIMIT):
        fixes.append('FIX: Schedule B belongs in forms_needed only when interest_dividend_total is more than 1500.')
    homes = set(r['home_form'] for r in recs)
    for f in forms:
        if f != 'Form 1040' and f not in homes:
            fixes.append('FIX: ' + f + ' is in forms_needed but no record has it as home_form.')
    for f in homes:
        if f in ('none', 'Form 1040'):
            continue
        if f in forms:
            continue
        if f == 'Schedule A' and method == 'standard':
            continue
        if f == 'Schedule B' and idt <= B_LIMIT:
            continue
        fixes.append('FIX: ' + f + ' is a home_form of a record but is missing from forms_needed.')
    a_sum = sum(1 for r in recs if r['home_form'] == 'Schedule A')
    if a_sum == 0 and it != 0:
        fixes.append('FIX: itemized_total must be 0 when no record is Schedule A.')
    b_sum = sum(1 for r in recs if r['home_form'] == 'Schedule B')
    if b_sum == 0 and idt != 0:
        fixes.append('FIX: interest_dividend_total must be 0 when no record is Schedule B.')
    return fixes


def _diff(a: Any, b: Any, path: str, out: list[str]) -> None:
    if type(a) is not type(b):
        out.append('FAIL: ' + path + ' has the wrong type.')
        return
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            out.append('FAIL: ' + path + ' has the wrong keys.')
            return
        for k in b:
            _diff(a[k], b[k], path + '.' + str(k), out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append('FAIL: ' + path + ' has the wrong length.')
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, path + '[' + str(i) + ']', out)
    elif a != b:
        out.append('FAIL: ' + path + ' has the wrong value.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case.get('input', ''), output))
    expected = case.get('expected')
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    data, err = _parse(output if isinstance(output, str) else '')
    if err or data is None:
        errors.append('FAIL: output is not parseable JSON.')
        return errors
    diffs: list[str] = []
    _diff(data, expected, 'answer', diffs)
    errors.extend(diffs)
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
