#!/usr/bin/env python3
'''Two-layer checker for s0882 (license/permit issuance).

Layer 1 (runtime): sees only the input and the candidate output; prints FIX: lines.
Layer 2 (grade): runtime plus exact comparison with case['expected'].
'''
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

DOCS = ('fishing_license_annual', 'fishing_license_3day', 'hunting_license',
        'trapping_permit', 'game_transport_permit')
DECISIONS = ('issue', 'deny_revoked', 'deny_under_age',
             'deny_no_safety_certificate', 'no_license_needed')
KEYS = ('holder_name', 'date_received', 'form_number', 'document', 'decision',
        'fee_usd', 'valid_through')
STR_KEYS = ('holder_name', 'date_received', 'form_number', 'document', 'decision')
FEES = {
    'fishing_license_annual': (25, 60, 10),
    'fishing_license_3day': (10, 20),
    'hunting_license': (30, 150),
    'trapping_permit': (40, 200),
    'game_transport_permit': (10,),
}
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _parse_date(s: str):
    if not DATE_RE.match(s):
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _valid_through(doc: str, d: date) -> str:
    if doc == 'fishing_license_3day':
        return (d + timedelta(days=2)).isoformat()
    if doc == 'game_transport_permit':
        return (d + timedelta(days=30)).isoformat()
    return date(d.year, 12, 31).isoformat()


def _parse(output: str):
    s = output.strip() if isinstance(output, str) else ''
    if not s:
        return None, ['FIX: Output is empty. Reply with one JSON object.']
    if s.startswith('```'):
        return None, ['FIX: Remove the ``` fences; output only the JSON object.']
    try:
        obj = json.loads(s)
    except ValueError:
        return None, ['FIX: Output is not a single valid JSON object; remove any extra text.']
    if not isinstance(obj, dict):
        return None, ['FIX: Output must be a JSON object with keys ' + ', '.join(KEYS) + '.']
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append('FIX: Missing keys: ' + ', '.join(missing) + '.')
    if extra:
        fixes.append('FIX: Remove unknown keys: ' + ', '.join(extra) + '.')
    if fixes:
        return fixes
    for k in STR_KEYS:
        if not isinstance(obj[k], str):
            fixes.append('FIX: ' + k + ' must be a string.')
    if not _is_int(obj['fee_usd']):
        fixes.append('FIX: fee_usd must be a whole number such as 30 (no quotes, no $).')
    vt = obj['valid_through']
    if not isinstance(vt, list) or not all(isinstance(x, str) for x in vt):
        fixes.append('FIX: valid_through must be a list of date strings, like ["2025-12-31"] or [].')
    if fixes:
        return fixes
    text = _text(case_input)
    for k, label in (('holder_name', 'applicant name'), ('form_number', 'next unused form number'),
                     ('date_received', 'date received')):
        if obj[k] not in text:
            fixes.append('FIX: ' + k + ' must be the ' + label + ' copied exactly from the packet.')
    doc, dec = obj['document'], obj['decision']
    if doc not in DOCS:
        fixes.append('FIX: document must be one of: ' + ', '.join(DOCS) + '.')
    if dec not in DECISIONS:
        fixes.append('FIX: decision must be one of: ' + ', '.join(DECISIONS) + '.')
    d = _parse_date(obj['date_received'])
    if d is None:
        fixes.append('FIX: date_received must be a real date written YYYY-MM-DD.')
    if fixes:
        return fixes
    fee = int(obj['fee_usd'])
    if dec == 'issue':
        if fee not in FEES[doc]:
            fixes.append('FIX: fee_usd ' + str(fee) + ' is not a fee in the table for ' + doc + '.')
        want = [_valid_through(doc, d)]
        if vt != want:
            fixes.append('FIX: valid_through for ' + doc + ' received ' + obj['date_received']
                         + ' should be ' + json.dumps(want) + '; recount the days.')
    else:
        if fee != 0:
            fixes.append('FIX: fee_usd must be 0 when decision is not issue.')
        if vt != []:
            fixes.append('FIX: valid_through must be [] when decision is not issue.')
        if dec == 'no_license_needed' and not doc.startswith('fishing'):
            fixes.append('FIX: no_license_needed applies only to fishing licenses.')
        if dec in ('deny_under_age', 'deny_no_safety_certificate') and doc not in (
                'hunting_license', 'trapping_permit'):
            fixes.append('FIX: ' + dec + ' applies only to hunting_license or trapping_permit.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case['expected']
    if isinstance(exp, str):
        exp = json.loads(exp)
    out: list[str] = []
    if not isinstance(exp, dict):
        return ['FAIL: expected answer is not an object.']
    for k in exp:
        if k not in obj:
            out.append('FAIL: missing ' + k)
    for k in obj:
        if k not in exp:
            out.append('FAIL: unexpected key ' + k)
    if out:
        return out
    for k in STR_KEYS:
        if not isinstance(obj[k], str) or obj[k] != exp[k]:
            out.append('FAIL: ' + k + ' is ' + json.dumps(obj[k]) + ', expected ' + json.dumps(exp[k]) + '.')
    if not _is_int(obj['fee_usd']) or abs(float(obj['fee_usd']) - float(exp['fee_usd'])) > 1e-9:
        out.append('FAIL: fee_usd is ' + json.dumps(obj['fee_usd']) + ', expected ' + json.dumps(exp['fee_usd']) + '.')
    if obj['valid_through'] != exp['valid_through']:
        out.append('FAIL: valid_through is ' + json.dumps(obj['valid_through'])
                   + ', expected ' + json.dumps(exp['valid_through']) + '.')
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=['runtime', 'grade'])
    ap.add_argument('--case', required=True)
    ap.add_argument('--output', required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding='utf-8'))
    output = Path(args.output).read_text(encoding='utf-8')
    issues = (check_runtime(case['input'], output) if args.phase == 'runtime'
              else check_grade(case, output))
    if issues:
        for line in issues:
            print(line)
        return 1
    print('PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
