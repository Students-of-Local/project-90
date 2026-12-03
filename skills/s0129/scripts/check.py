#!/usr/bin/env python3
"""Two-layer checker for s0129 (tax forms needed from financial records)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

CANON = ['Form 1040', 'Schedule 1', 'Schedule A', 'Schedule B', 'Schedule C',
         'Schedule D', 'Schedule E', 'Schedule SE', 'Form 2441', 'Form 8863', 'Form 8949']
REC_FORMS = ['Form 1040', 'Schedule 1', 'Schedule A', 'Schedule B', 'Schedule C',
             'Schedule E', 'Form 8949', 'Form 8863', 'Form 2441']
STD = [14600, 21900, 29200]
KEYS = ['taxpayer', 'record_forms', 'interest_dividend_total', 'itemized_total',
        'standard_deduction', 'deduction_method', 'net_self_employment', 'forms_needed']
NUMS = ['interest_dividend_total', 'itemized_total', 'net_self_employment']
TOL = 0.004


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _int(v: Any) -> bool:
    return _num(v) and float(v) == int(v)


def _parse(output: str):
    s = output.strip()
    if s.startswith('```'):
        lines = s.split('\n')
        lines = lines[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        s = '\n'.join(lines).strip()
    try:
        return json.loads(s), None
    except Exception as exc:  # noqa: BLE001
        return None, 'FIX: Output is not a single valid JSON object (%s).' % exc


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input)
    except Exception:  # noqa: BLE001
        return ''


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ['FIX: Output must be a JSON object.']
    if set(obj.keys()) != set(KEYS):
        missing = [k for k in KEYS if k not in obj]
        extra = [k for k in obj if k not in KEYS]
        return ['FIX: Keys must be exactly %s. Missing: %s. Extra: %s.' % (KEYS, missing, extra)]
    text = _text(case_input)

    if not isinstance(obj['taxpayer'], str):
        fixes.append('FIX: taxpayer must be a string.')
    elif text and obj['taxpayer'] not in text:
        fixes.append('FIX: taxpayer must be copied exactly from the input.')

    rf = obj['record_forms']
    rec_set: set[str] = set()
    if not isinstance(rf, list) or not rf:
        fixes.append('FIX: record_forms must be a non-empty list, one object per document line.')
        rf = []
    for i, item in enumerate(rf):
        if not isinstance(item, dict) or set(item.keys()) != {'source', 'form'}:
            fixes.append('FIX: record_forms[%d] must have exactly source and form.' % i)
            continue
        if not isinstance(item['source'], str):
            fixes.append('FIX: record_forms[%d].source must be a string.' % i)
        elif text and item['source'] not in text:
            fixes.append('FIX: record_forms[%d].source must be copied exactly from the input.' % i)
        if not isinstance(item['form'], str) or item['form'] not in REC_FORMS:
            fixes.append('FIX: record_forms[%d].form must be one of %s.' % (i, REC_FORMS))
        else:
            rec_set.add(item['form'])

    for k in NUMS:
        if not _num(obj[k]):
            fixes.append('FIX: %s must be a plain number (no $, no commas, not a string).' % k)
    if not _int(obj['standard_deduction']) or int(obj['standard_deduction']) not in STD:
        fixes.append('FIX: standard_deduction must be 14600, 21900 or 29200 (an integer).')
    if obj['deduction_method'] not in ('standard', 'itemized') or not isinstance(obj['deduction_method'], str):
        fixes.append('FIX: deduction_method must be "standard" or "itemized".')

    fn = obj['forms_needed']
    if not isinstance(fn, list) or not all(isinstance(x, str) and x in CANON for x in fn):
        fixes.append('FIX: forms_needed must be a list of allowed form names: %s.' % CANON)
        return fixes
    idx = [CANON.index(x) for x in fn]
    if idx != sorted(set(idx)):
        fixes.append('FIX: forms_needed must be in the fixed order with no repeats: %s.' % CANON)
    if 'Form 1040' not in fn:
        fixes.append('FIX: forms_needed must include Form 1040.')
    if fixes:
        return fixes

    # consistency between fields
    need = set(fn)
    ded = float(obj['standard_deduction'])
    if obj['deduction_method'] == 'itemized' and not round(float(obj['itemized_total']), 2) > ded:
        fixes.append('FIX: deduction_method is "itemized" only when itemized_total is MORE than standard_deduction.')
    if obj['deduction_method'] == 'standard' and round(float(obj['itemized_total']), 2) > ded:
        fixes.append('FIX: itemized_total is more than standard_deduction, so deduction_method must be "itemized".')
    if obj['deduction_method'] == 'standard' and 'Schedule A' in rec_set:
        fixes.append('FIX: no line may be Schedule A when deduction_method is "standard".')
    if round(float(obj['interest_dividend_total']), 2) <= 1500 and 'Schedule B' in rec_set:
        fixes.append('FIX: Schedule B needs interest_dividend_total MORE than 1500.')
    for f in ('Schedule A', 'Schedule B', 'Schedule C', 'Schedule E', 'Form 2441', 'Form 8863', 'Form 8949'):
        if (f in rec_set) != (f in need):
            fixes.append('FIX: forms_needed must contain %s exactly when some line uses it.' % f)
    if ('Form 8949' in rec_set) != ('Schedule D' in need):
        fixes.append('FIX: Schedule D is needed exactly when some line uses Form 8949.')
    want1 = bool(rec_set & {'Schedule 1', 'Schedule C', 'Schedule E'})
    if want1 != ('Schedule 1' in need):
        fixes.append('FIX: Schedule 1 is needed exactly when a line uses Schedule 1, Schedule C or Schedule E.')
    wantse = round(float(obj['net_self_employment']), 2) >= 400 and 'Schedule C' in rec_set
    if wantse != ('Schedule SE' in need):
        fixes.append('FIX: Schedule SE is needed exactly when net_self_employment is 400 or more.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    exp = case.get('expected')
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:  # noqa: BLE001
            return ['FAIL: expected answer is unreadable.']
    if isinstance(exp, dict) and 'taxpayer' not in exp and isinstance(exp.get('answer'), dict):
        exp = exp['answer']
    if not isinstance(exp, dict):
        return ['FAIL: no expected answer.']
    got, _ = _parse(output)
    out: list[str] = []
    if set(got.keys()) != set(exp.keys()):
        out.append('FAIL: keys differ from expected.')
        return out
    if got['taxpayer'] != exp['taxpayer']:
        out.append('FAIL: taxpayer differs.')
    for k in NUMS:
        if not _num(exp[k]) or abs(float(got[k]) - float(exp[k])) > TOL:
            out.append('FAIL: %s differs (expected %s).' % (k, exp[k]))
    if not _int(got['standard_deduction']) or int(got['standard_deduction']) != int(exp['standard_deduction']):
        out.append('FAIL: standard_deduction differs.')
    if got['deduction_method'] != exp['deduction_method']:
        out.append('FAIL: deduction_method differs.')
    gr, er = got['record_forms'], exp['record_forms']
    if len(gr) != len(er):
        out.append('FAIL: record_forms has %d items, expected %d.' % (len(gr), len(er)))
    else:
        for i, (g, e) in enumerate(zip(gr, er)):
            if g['source'] != e['source']:
                out.append('FAIL: record_forms[%d].source differs.' % i)
            if g['form'] != e['form']:
                out.append('FAIL: record_forms[%d].form differs (source %s).' % (i, e['source']))
    if got['forms_needed'] != exp['forms_needed']:
        out.append('FAIL: forms_needed differs.')
    return out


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
