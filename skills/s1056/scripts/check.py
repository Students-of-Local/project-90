#!/usr/bin/env python3
"""Two-layer checker for s1056 (coding bookkeeping documents).

Layer 1 (runtime): sees only the input and the answer.
Layer 2 (grade): runtime plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ACCOUNTS = ['6100', '6200', '6300', '6400', '6500', '6600', '6700', '6800', '6900', '1500']
JOURNALS = ['PJ', 'CM', 'EX']
CENTERS = ['200', '300', '400', '500']
DOC_KEYS = {'doc_number', 'vendor', 'journal', 'cost_center', 'lines'}
LINE_KEYS = {'line_no', 'account', 'side', 'amount', 'review'}


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, 'Output is empty. Reply with the JSON object.'
    text = output.strip()
    if text.startswith('```'):
        rows = text.splitlines()[1:]
        while rows and not rows[-1].strip():
            rows.pop()
        if rows and rows[-1].strip().startswith('```'):
            rows.pop()
        text = chr(10).join(rows).strip()
    try:
        return json.loads(text), None
    except ValueError:
        return None, 'Output is not valid JSON. Reply with one JSON object only, no extra text.'


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(case_input)


def _amount_in(a: float, texts: list[str]) -> bool:
    cands = {'%.2f' % a, ('%.6f' % a).rstrip('0').rstrip('.')}
    for c in cands:
        pat = '(?<![0-9.])' + re.escape(c) + '(?![0-9])'
        for t in texts:
            if re.search(pat, t):
                return True
    return False


def _structure(obj: Any, fixes: list[str]) -> None:
    if not isinstance(obj, dict) or set(obj.keys()) != {'documents'}:
        fixes.append('FIX: Top level must be an object with exactly one key, documents.')
        return
    docs = obj['documents']
    if not isinstance(docs, list) or not docs:
        fixes.append('FIX: documents must be a non-empty list.')
        return
    for i, d in enumerate(docs, 1):
        p = 'documents[%d]' % i
        if not isinstance(d, dict) or set(d.keys()) != DOC_KEYS:
            fixes.append('FIX: %s must have exactly the keys doc_number, vendor, journal, cost_center, lines.' % p)
            continue
        for k in ('doc_number', 'vendor'):
            if not isinstance(d[k], str) or not d[k].strip():
                fixes.append('FIX: %s.%s must be a non-empty string copied from the input.' % (p, k))
        if not isinstance(d['journal'], str) or d['journal'] not in JOURNALS:
            fixes.append('FIX: %s.journal must be one of PJ, CM, EX (strings).' % p)
        if not isinstance(d['cost_center'], str) or d['cost_center'] not in CENTERS:
            fixes.append('FIX: %s.cost_center must be one of "200", "300", "400", "500" (strings).' % p)
        lines = d['lines']
        if not isinstance(lines, list) or not lines:
            fixes.append('FIX: %s.lines must be a non-empty list.' % p)
            continue
        for j, ln in enumerate(lines, 1):
            q = '%s.lines[%d]' % (p, j)
            if not isinstance(ln, dict) or set(ln.keys()) != LINE_KEYS:
                fixes.append('FIX: %s must have exactly the keys line_no, account, side, amount, review.' % q)
                continue
            no = ln['line_no']
            if not _isnum(no) or no != j or float(no) != int(no):
                fixes.append('FIX: %s.line_no must be the number %d (no quotes).' % (q, j))
            if not isinstance(ln['account'], str) or ln['account'] not in ACCOUNTS:
                fixes.append('FIX: %s.account must be a code string from Table C.' % q)
            if not isinstance(ln['side'], str) or ln['side'] not in ('DR', 'CR'):
                fixes.append('FIX: %s.side must be "DR" or "CR".' % q)
            elif d['journal'] in JOURNALS:
                want = 'CR' if d['journal'] == 'CM' else 'DR'
                if ln['side'] != want:
                    fixes.append('FIX: %s.side must be "%s" for journal %s.' % (q, want, d['journal']))
            amt = ln['amount']
            if not _isnum(amt) or amt <= 0:
                fixes.append('FIX: %s.amount must be a positive number without quotes, commas or minus sign.' % q)
                continue
            if not isinstance(ln['review'], str) or ln['review'] not in ('yes', 'no'):
                fixes.append('FIX: %s.review must be "yes" or "no".' % q)
            elif isinstance(ln['account'], str):
                want = 'yes' if (amt >= 1000 or ln['account'] == '1500') else 'no'
                if ln['review'] != want:
                    fixes.append('FIX: %s.review must be "%s" (yes when amount >= 1000 or account is 1500).' % (q, want))


def _against_input(case_input: Any, obj: dict, fixes: list[str]) -> None:
    text = _input_text(case_input)
    norm = re.sub('(?<=[0-9]),(?=[0-9][0-9][0-9])', '', text)
    texts = [norm, text]
    for i, d in enumerate(obj['documents'], 1):
        if d['doc_number'] not in text:
            fixes.append('FIX: documents[%d].doc_number "%s" is not in the input. Copy it exactly.' % (i, d['doc_number']))
        if d['vendor'] not in text:
            fixes.append('FIX: documents[%d].vendor "%s" is not in the input. Copy it exactly.' % (i, d['vendor']))
        for j, ln in enumerate(d['lines'], 1):
            if not _amount_in(float(ln['amount']), texts):
                fixes.append('FIX: documents[%d].lines[%d].amount %s is not on any line of the input. Use the right-most amount of the item line.' % (i, j, ln['amount']))


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return ['FIX: ' + err]
    fixes: list[str] = []
    _structure(obj, fixes)
    if not fixes:
        _against_input(case_input, obj, fixes)
    return fixes[:12]


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            out.append('FAIL: %s should be %r.' % (path, exp))
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append('FAIL: %s should be an object.' % path)
            return
        if set(got.keys()) != set(exp.keys()):
            out.append('FAIL: %s has wrong keys.' % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, out)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append('FAIL: %s should be a list of %d items.' % (path, len(exp)))
            return
        for n, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, '%s[%d]' % (path, n), out)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append('FAIL: %s should be %r.' % (path, exp))
    elif _isnum(exp):
        if not _isnum(got):
            out.append('FAIL: %s should be a number.' % path)
        elif path.endswith('line_no'):
            if float(got) != int(got) or int(got) != int(exp):
                out.append('FAIL: %s should be %s.' % (path, exp))
        elif abs(float(got) - float(exp)) > 1e-6:
            out.append('FAIL: %s should be %s.' % (path, exp))
    elif exp is None:
        if got is not None:
            out.append('FAIL: %s should be null.' % path)
    else:
        out.append('FAIL: %s has an unsupported expected type.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    obj, err = _parse(output)
    if err:
        return errors or ['FAIL: ' + err]
    exp = case.get('expected')
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except ValueError:
            pass
    if isinstance(exp, dict) and 'documents' not in exp and isinstance(exp.get('answer'), dict):
        exp = exp['answer']
    cmp_errors: list[str] = []
    _cmp(exp, obj, 'answer', cmp_errors)
    return errors + cmp_errors[:12]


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
