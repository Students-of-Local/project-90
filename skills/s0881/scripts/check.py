#!/usr/bin/env python3
"""Two-layer checker for s0881 (security shift report).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SECTION = {
    'patrol': 'daily_activity',
    'visitor_sign_in': 'daily_activity',
    'equipment_check': 'daily_activity',
    'equipment_damage': 'irregularity',
    'property_damage': 'irregularity',
    'theft': 'irregularity',
    'unauthorized_person': 'irregularity',
    'unusual_occurrence': 'irregularity',
}
TOP = ['officer', 'site', 'shift_date', 'entries', 'activity_count',
       'irregularity_count', 'incident_report_required']
ENTRY = ['time', 'location', 'event_type', 'section']


def _parse(output: Any) -> Any:
    if not isinstance(output, str):
        return None
    s = output.strip()
    if s.startswith('```'):
        lines = s.split(chr(10))[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        s = chr(10).join(lines).strip()
    try:
        return json.loads(s)
    except ValueError:
        return None


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float('inf'), float('-inf')) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty. Reply with one JSON object only.']
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ['FIX: Reply must be exactly one JSON object, with no extra words and no text after it.']
    fixes: list[str] = []
    missing = [k for k in TOP if k not in obj]
    extra = [k for k in obj if k not in TOP]
    if missing:
        fixes.append('FIX: Missing keys: ' + ', '.join(missing) + '.')
    if extra:
        fixes.append('FIX: Remove keys not in the skeleton: ' + ', '.join(extra) + '.')
    if missing:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    for k in ('officer', 'site', 'shift_date'):
        v = obj[k]
        if not isinstance(v, str) or not v:
            fixes.append('FIX: ' + k + ' must be a non-empty string copied from the log header.')
        elif v not in text:
            fixes.append('FIX: ' + k + ' must be copied exactly as written in the log (same capitals, no label).')
    entries = obj['entries']
    if not isinstance(entries, list) or not entries:
        fixes.append('FIX: entries must be a non-empty list, one object per timed note in log order.')
        return fixes
    acts = 0
    irrs = 0
    for i, e in enumerate(entries):
        tag = 'entries[' + str(i) + ']'
        if not isinstance(e, dict):
            fixes.append('FIX: ' + tag + ' must be an object.')
            continue
        miss = [k for k in ENTRY if k not in e]
        ext = [k for k in e if k not in ENTRY]
        if miss:
            fixes.append('FIX: ' + tag + ' is missing: ' + ', '.join(miss) + '.')
        if ext:
            fixes.append('FIX: ' + tag + ' has extra keys: ' + ', '.join(ext) + '.')
        if miss:
            continue
        for k in ('time', 'location'):
            v = e[k]
            if not isinstance(v, str) or not v:
                fixes.append('FIX: ' + tag + '.' + k + ' must be a non-empty string.')
            elif v not in text:
                fixes.append('FIX: ' + tag + '.' + k + ' must be copied exactly as written in the log.')
        et = e['event_type']
        sec = e['section']
        if not isinstance(et, str) or et not in SECTION:
            fixes.append('FIX: ' + tag + '.event_type must be one of: ' + ', '.join(SECTION) + '.')
            continue
        if sec not in ('daily_activity', 'irregularity') or not isinstance(sec, str):
            fixes.append('FIX: ' + tag + '.section must be daily_activity or irregularity.')
            continue
        if SECTION[et] != sec:
            fixes.append('FIX: ' + tag + ' event_type ' + et + ' belongs to section ' + SECTION[et] + '.')
        if SECTION[et] == 'daily_activity':
            acts += 1
        else:
            irrs += 1
    ac = obj['activity_count']
    ic = obj['irregularity_count']
    if not _is_int(ac):
        fixes.append('FIX: activity_count must be a whole number, not text.')
    elif int(ac) != acts:
        fixes.append('FIX: activity_count must be ' + str(acts) + ' (entries in section daily_activity).')
    if not _is_int(ic):
        fixes.append('FIX: irregularity_count must be a whole number, not text.')
    elif int(ic) != irrs:
        fixes.append('FIX: irregularity_count must be ' + str(irrs) + ' (entries in section irregularity).')
    want = 'yes' if irrs > 0 else 'no'
    if obj['incident_report_required'] != want or not isinstance(obj['incident_report_required'], str):
        fixes.append('FIX: incident_report_required must be "' + want + '".')
    return fixes


def _eq(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append('FAIL: ' + path + ' differs from the expected value.')
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append('FAIL: ' + path + ' differs from the expected value.')
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append('FAIL: ' + path + ' differs from the expected value.')
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: ' + path + ' differs from the expected value.')
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            errs.append('FAIL: ' + path + ' has the wrong keys.')
            return
        for k in exp:
            _eq(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: ' + path + ' has the wrong number of items.')
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _eq(a, b, path + '[' + str(i) + ']', errs)
    elif exp != got:
        errs.append('FAIL: ' + path + ' differs from the expected value.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case['input'], output))
    expected = case.get('expected')
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    obj = _parse(output)
    if obj is None:
        errors.append('FAIL: output is not valid JSON.')
        return errors
    _eq(expected, obj, 'answer', errors)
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
