#!/usr/bin/env python3
# Deterministic two-layer checker for skill s0274.
# Layer 1 (runtime): sees only the input text and the student's output; FIX lines name the
# rule that failed and never contain computed or expected values.
# Layer 2 (grade): runtime checks plus an exact comparison with case['expected'].
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUS = ('keep', 'duplicate', 'missing', 'out_of_range')
REC_KEYS = {'record_id', 'stratum', 'status', 'adjusted_value'}
STR_KEYS = {'stratum', 'kept_n', 'weight', 'weighted_total'}
TOP_KEYS = {'records', 'strata', 'kept_total', 'weighted_grand_total'}
TOL = 0.004


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _isnum(v: Any) -> bool:
    return (not isinstance(v, bool)) and isinstance(v, (int, float)) and math.isfinite(v)


def _parse(output: Any):
    if not isinstance(output, str):
        return None, ['FIX: Output must be text containing one JSON object.']
    t = output.strip()
    if not t:
        return None, ['FIX: Output is empty.']
    if t.startswith('```') and t.endswith('```') and len(t) > 6:
        t = chr(10).join(t.splitlines()[1:-1]).strip()
    try:
        obj = json.loads(t)
    except ValueError:
        return None, ['FIX: Output is not valid JSON; reply with one JSON object only, no extra text.']
    if not isinstance(obj, dict):
        return None, ['FIX: Output must be a JSON object.']
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if set(obj.keys()) != TOP_KEYS:
        return ['FIX: Top-level keys must be exactly records, strata, kept_total, weighted_grand_total.']
    recs = obj['records']
    strata = obj['strata']
    if not isinstance(recs, list) or not recs:
        return ['FIX: records must be a non-empty list with one entry per file row.']
    if not isinstance(strata, list) or not strata:
        return ['FIX: strata must be a non-empty list with one entry per population table row.']
    if not _isint(obj['kept_total']):
        fixes.append('FIX: kept_total must be a whole number.')
    if not _isint(obj['weighted_grand_total']):
        fixes.append('FIX: weighted_grand_total must be a whole number.')
    seen = set()
    keep_by = {}
    sum_by = {}
    keep_count = 0
    for i, r in enumerate(recs):
        tag = 'records[%d]' % i
        if not isinstance(r, dict) or set(r.keys()) != REC_KEYS:
            fixes.append('FIX: %s must have exactly record_id, stratum, status, adjusted_value.' % tag)
            continue
        rid, st, status, adj = r['record_id'], r['stratum'], r['status'], r['adjusted_value']
        if not isinstance(rid, str) or not isinstance(st, str):
            fixes.append('FIX: %s record_id and stratum must be text.' % tag)
            continue
        if rid not in text:
            fixes.append('FIX: %s record_id is not in the input; copy IDs exactly.' % tag)
        if st not in text:
            fixes.append('FIX: %s stratum is not in the input; copy names exactly.' % tag)
        if status not in STATUS:
            fixes.append('FIX: %s status must be one of keep, duplicate, missing, out_of_range.' % tag)
            continue
        if not _isint(adj):
            fixes.append('FIX: %s adjusted_value must be a whole number.' % tag)
            continue
        if (rid in seen) != (status == 'duplicate'):
            fixes.append('FIX: %s status duplicate applies exactly to a record ID that appeared in an earlier row.' % tag)
        seen.add(rid)
        if status != 'keep' and int(adj) != 0:
            fixes.append('FIX: %s adjusted_value must be 0 unless status is keep.' % tag)
        if status == 'keep':
            keep_count += 1
            keep_by[st] = keep_by.get(st, 0) + 1
            sum_by[st] = sum_by.get(st, 0) + int(adj)
    if _isint(obj['kept_total']) and int(obj['kept_total']) != keep_count:
        fixes.append('FIX: kept_total must equal the number of records with status keep.')
    grand = 0
    grand_ok = True
    for i, s in enumerate(strata):
        tag = 'strata[%d]' % i
        if not isinstance(s, dict) or set(s.keys()) != STR_KEYS:
            fixes.append('FIX: %s must have exactly stratum, kept_n, weight, weighted_total.' % tag)
            grand_ok = False
            continue
        name, n, w, wt = s['stratum'], s['kept_n'], s['weight'], s['weighted_total']
        if not isinstance(name, str) or name not in text:
            fixes.append('FIX: %s stratum must be copied exactly from the population table.' % tag)
            grand_ok = False
            continue
        if not _isint(n) or not _isnum(w) or not _isint(wt):
            fixes.append('FIX: %s kept_n and weighted_total must be whole numbers and weight a number.' % tag)
            grand_ok = False
            continue
        if int(n) != keep_by.get(name, 0):
            fixes.append('FIX: %s kept_n must equal the number of keep records in that stratum.' % tag)
        if int(n) == 0:
            if w != 0 or int(wt) != 0:
                fixes.append('FIX: %s weight and weighted_total must be 0 when kept_n is 0.' % tag)
        else:
            ssum = sum_by.get(name, 0)
            if abs(int(wt) - w * ssum) > 0.005 * abs(ssum) + 1:
                fixes.append('FIX: %s weighted_total must equal weight x sum of kept adjusted values (population x sum / kept_n).' % tag)
        grand += int(wt)
    if grand_ok and _isint(obj['weighted_grand_total']) and int(obj['weighted_grand_total']) != grand:
        fixes.append('FIX: weighted_grand_total must equal the sum of the weighted_total values.')
    return fixes


def _cmp(exp: Any, act: Any, path: str, key: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict) or set(act.keys()) != set(exp.keys()):
            errs.append('FAIL: %s has the wrong keys or type.' % path)
            return
        for k in exp:
            _cmp(exp[k], act[k], path + '.' + k, k, errs)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append('FAIL: %s has the wrong length or type.' % path)
            return
        for i, e in enumerate(exp):
            _cmp(e, act[i], '%s[%d]' % (path, i), key, errs)
    elif isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errs.append('FAIL: %s does not match the answer key.' % path)
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append('FAIL: %s does not match the answer key.' % path)
    elif isinstance(exp, (int, float)):
        if key == 'weight':
            ok = _isnum(act) and abs(float(act) - float(exp)) < TOL
        else:
            ok = _isint(act) and _isint(exp) and int(act) == int(exp)
        if not ok:
            errs.append('FAIL: %s does not match the answer key.' % path)
    else:
        if act != exp:
            errs.append('FAIL: %s does not match the answer key.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case['expected']
    if isinstance(exp, dict) and 'records' not in exp and isinstance(exp.get('answer'), dict):
        exp = exp['answer']
    errs: list[str] = []
    _cmp(exp, obj, 'answer', '', errs)
    return errs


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
