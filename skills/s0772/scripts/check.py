#!/usr/bin/env python3
# Two-layer checker for s0772 (pharmacy patient profile).
# Layer 1 (runtime) sees only the input and the answer; it names rules, never answers.
# Layer 2 (grade) also compares with case['expected'] and names only the failing field.
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

TOP = ('patient_name', 'date_of_birth', 'profile_action', 'allergies', 'medications', 'active_count')
MED = ('drug', 'strength', 'action', 'status', 'refill_due', 'allergy_flag')
PROFILE_ACTIONS = ('establish', 'maintain')
ACTIONS = ('add', 'update', 'remove', 'skip')
STATUSES = ('active', 'lapsed', 'inactive')
FLAGS = ('none', 'review')
DATE_RE = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}')


def _parse(output: str):
    s = output.strip()
    if s.startswith('```'):
        s = re.sub(r'^```[a-zA-Z]*\s*', '', s)
        s = re.sub(r'\s*```$', '', s)
    try:
        return json.loads(s), None
    except Exception:
        return None, 'FIX: Output must be a single valid JSON object and nothing else.'


def _valid_date(s: Any) -> bool:
    if not isinstance(s, str) or not DATE_RE.fullmatch(s):
        return False
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    return True


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float('inf'), float('-inf')) and v.is_integer()


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return ''


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ['FIX: The answer must be one JSON object.']
    fixes: list[str] = []
    for k in TOP:
        if k not in obj:
            fixes.append(f'FIX: Missing key {k}.')
    for k in obj:
        if k not in TOP:
            fixes.append(f'FIX: Remove unknown key {k}.')
    if fixes:
        return fixes
    text = _text(case_input)

    name = obj['patient_name']
    if not isinstance(name, str) or not name:
        fixes.append('FIX: patient_name must be a non-empty string copied from the worksheet.')
    elif text and name not in text:
        fixes.append('FIX: patient_name must be copied character for character from the worksheet.')
    if not _valid_date(obj['date_of_birth']):
        fixes.append('FIX: date_of_birth must be a real date written YYYY-MM-DD.')
    if obj['profile_action'] not in PROFILE_ACTIONS:
        fixes.append('FIX: profile_action must be establish or maintain.')
    al = obj['allergies']
    if not isinstance(al, list):
        fixes.append('FIX: allergies must be a list of strings.')
    else:
        for i, a in enumerate(al):
            if not isinstance(a, str) or not a:
                fixes.append(f'FIX: allergies[{i}] must be a non-empty string.')
            elif text and a not in text:
                fixes.append(f'FIX: allergies[{i}] must be copied exactly from the worksheet.')
    meds = obj['medications']
    active = 0
    if not isinstance(meds, list):
        fixes.append('FIX: medications must be a list of objects.')
    else:
        for i, m in enumerate(meds):
            p = f'medications[{i}]'
            if not isinstance(m, dict):
                fixes.append(f'FIX: {p} must be an object.')
                continue
            miss = [k for k in MED if k not in m]
            extra = [k for k in m if k not in MED]
            if miss:
                fixes.append(f'FIX: {p} is missing keys: ' + ', '.join(miss) + '.')
            if extra:
                fixes.append(f'FIX: {p} has unknown keys: ' + ', '.join(extra) + '.')
            if miss or extra:
                continue
            for k in ('drug', 'strength'):
                v = m[k]
                if not isinstance(v, str) or not v:
                    fixes.append(f'FIX: {p}.{k} must be a non-empty string.')
                elif text and v not in text:
                    fixes.append(f'FIX: {p}.{k} must be copied exactly from the worksheet.')
            if m['action'] not in ACTIONS:
                fixes.append(f'FIX: {p}.action must be one of add, update, remove, skip.')
            if m['status'] not in STATUSES:
                fixes.append(f'FIX: {p}.status must be one of active, lapsed, inactive.')
            if not _valid_date(m['refill_due']):
                fixes.append(f'FIX: {p}.refill_due must be a real date written YYYY-MM-DD.')
            if m['allergy_flag'] not in FLAGS:
                fixes.append(f'FIX: {p}.allergy_flag must be none or review.')
            if m['action'] in ('remove', 'skip') and m['status'] != 'inactive':
                fixes.append(f'FIX: {p}: remove and skip records must have status inactive.')
            if m['action'] in ('add', 'update') and m['status'] == 'inactive':
                fixes.append(f'FIX: {p}: add and update records cannot have status inactive.')
            if m['status'] == 'active':
                active += 1
    ac = obj['active_count']
    if not _is_int(ac):
        fixes.append('FIX: active_count must be a whole JSON number.')
    elif isinstance(meds, list) and int(ac) != active:
        fixes.append('FIX: active_count must equal the number of medications whose status is active.')
    if obj['profile_action'] == 'establish' and isinstance(meds, list):
        for i, m in enumerate(meds):
            if isinstance(m, dict) and m.get('action') in ('update', 'remove'):
                fixes.append(f'FIX: medications[{i}]: a new profile has no earlier meds, so update and remove do not apply.')
    return fixes


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool):
        if got is not exp:
            out.append(f'FAIL: {path} does not match.')
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append(f'FAIL: {path} has the wrong type.')
            return
        for k in exp:
            if k not in got:
                out.append(f'FAIL: {path}.{k} is missing.')
            else:
                _cmp(exp[k], got[k], f'{path}.{k}', out)
        for k in got:
            if k not in exp:
                out.append(f'FAIL: {path}.{k} is not an allowed key.')
    elif isinstance(exp, list):
        if not isinstance(got, list):
            out.append(f'FAIL: {path} has the wrong type.')
            return
        if len(exp) != len(got):
            out.append(f'FAIL: {path} has the wrong number of items.')
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f'{path}[{i}]', out)
    elif isinstance(exp, str):
        if not isinstance(got, str):
            out.append(f'FAIL: {path} has the wrong type.')
        elif got != exp:
            out.append(f'FAIL: {path} does not match the worksheet rules.')
    elif isinstance(exp, int):
        if not _is_int(got):
            out.append(f'FAIL: {path} has the wrong type.')
        elif int(got) != exp:
            out.append(f'FAIL: {path} does not match the worksheet rules.')
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            out.append(f'FAIL: {path} does not match the worksheet rules.')
    elif got != exp:
        out.append(f'FAIL: {path} does not match.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    out: list[str] = []
    _cmp(case['expected'], obj, 'answer', out)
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
