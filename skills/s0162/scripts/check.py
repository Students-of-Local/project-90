#!/usr/bin/env python3
"""Two-layer checker for s0162 (import documentation: request or compile).

Layer 1 (runtime): sees only the input and the candidate output.
Layer 2 (grade): runtime plus exact comparison to case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DOC_TYPES = [
    'commercial_invoice', 'packing_list', 'certificate_of_origin', 'bill_of_lading',
    'air_waybill', 'truck_manifest', 'isf_filing', 'cargo_release', 'entry_summary',
]
ACTIONS = ['already_on_file', 'request_from_seller', 'request_from_carrier', 'compile', 'not_required']
ALLOWED = {
    'commercial_invoice': {'already_on_file', 'request_from_seller'},
    'packing_list': {'already_on_file', 'request_from_seller'},
    'certificate_of_origin': {'already_on_file', 'request_from_seller', 'not_required'},
    'bill_of_lading': {'already_on_file', 'request_from_carrier', 'not_required'},
    'air_waybill': {'already_on_file', 'request_from_carrier', 'not_required'},
    'truck_manifest': {'already_on_file', 'request_from_carrier', 'not_required'},
    'isf_filing': {'already_on_file', 'compile', 'not_required'},
    'cargo_release': {'already_on_file', 'compile'},
    'entry_summary': {'already_on_file', 'compile'},
}
TOP_KEYS = {'shipment_ref', 'importer', 'documents', 'request_count', 'compile_count'}


def _strip(output: str) -> str:
    text = output.strip()
    if text.startswith('```'):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == '```':
            text = chr(10).join(lines[1:-1]).strip()
    return text


def _parse(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, 'FIX: Output is empty.'
    text = _strip(output)
    try:
        return json.loads(text), None
    except ValueError:
        return None, 'FIX: Output is not valid JSON. Reply with one JSON object and nothing else.'


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return v.is_integer()
    return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ['FIX: The top level must be one JSON object.']
    fixes: list[str] = []
    for k in sorted(TOP_KEYS - set(data)):
        fixes.append('FIX: Missing key "%s".' % k)
    for k in sorted(set(data) - TOP_KEYS):
        fixes.append('FIX: Remove unknown key "%s".' % k)
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in ('shipment_ref', 'importer'):
        if k in data:
            v = data[k]
            if not isinstance(v, str) or not v:
                fixes.append('FIX: "%s" must be a non-empty string.' % k)
            elif v not in text:
                fixes.append('FIX: "%s" must be copied exactly as written in the input.' % k)
    docs = data.get('documents')
    computed_requests = 0
    computed_compiles = 0
    if 'documents' in data:
        if not isinstance(docs, list) or not docs:
            fixes.append('FIX: "documents" must be a non-empty list.')
        else:
            seen = set()
            for i, d in enumerate(docs):
                where = 'documents[%d]' % i
                if not isinstance(d, dict):
                    fixes.append('FIX: %s must be an object with doc_type and action.' % where)
                    continue
                if set(d) != {'doc_type', 'action'}:
                    fixes.append('FIX: %s must have exactly the keys doc_type and action.' % where)
                    continue
                t = d['doc_type']
                a = d['action']
                if t not in DOC_TYPES or not isinstance(t, str):
                    fixes.append('FIX: %s doc_type must be one of %s.' % (where, ', '.join(DOC_TYPES)))
                    continue
                if not isinstance(a, str) or a not in ACTIONS:
                    fixes.append('FIX: %s action must be one of %s.' % (where, ', '.join(ACTIONS)))
                    continue
                if t in seen:
                    fixes.append('FIX: %s repeats doc_type %s; list each checklist row once.' % (where, t))
                seen.add(t)
                if a not in ALLOWED[t]:
                    fixes.append('FIX: %s action %s is not possible for %s; re-read the action rules.' % (where, a, t))
                if a.startswith('request_from'):
                    computed_requests += 1
                elif a == 'compile':
                    computed_compiles += 1
            if not fixes:
                for key, val in (('request_count', computed_requests), ('compile_count', computed_compiles)):
                    v = data.get(key)
                    if not _is_int(v):
                        fixes.append('FIX: "%s" must be a whole number.' % key)
                    elif int(v) != val:
                        fixes.append('FIX: "%s" should be %d; recount the actions.' % (key, val))
    for key in ('request_count', 'compile_count'):
        if key in data and not _is_int(data[key]):
            msg = 'FIX: "%s" must be a whole number.' % key
            if msg not in fixes:
                fixes.append(msg)
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    data, _ = _parse(output)
    exp = case.get('expected')
    if isinstance(exp, dict) and 'documents' not in exp and isinstance(exp.get('answer'), dict):
        exp = exp['answer']
    if not isinstance(data, dict) or not isinstance(exp, dict):
        return errors or ['FAIL: Cannot compare the output with the expected answer.']
    if set(data) != set(exp):
        errors.append('FAIL: Keys differ from the expected answer.')
    for k in ('shipment_ref', 'importer'):
        if k in data and (not isinstance(data[k], str) or data[k] != exp.get(k)):
            errors.append('FAIL: "%s" differs from the expected value.' % k)
    for k in ('request_count', 'compile_count'):
        v = data.get(k)
        if not _is_int(v) or int(v) != exp.get(k):
            errors.append('FAIL: "%s" differs from the expected value.' % k)
    docs = data.get('documents')
    edocs = exp.get('documents')
    if not isinstance(docs, list) or not isinstance(edocs, list):
        errors.append('FAIL: "documents" is not a list.')
    elif len(docs) != len(edocs):
        errors.append('FAIL: "documents" has %d entries, expected %d.' % (len(docs), len(edocs)))
    else:
        for i, (d, e) in enumerate(zip(docs, edocs)):
            if not isinstance(d, dict) or set(d) != set(e):
                errors.append('FAIL: documents[%d] has the wrong shape.' % i)
                continue
            for k in ('doc_type', 'action'):
                if not isinstance(d[k], str) or d[k] != e[k]:
                    errors.append('FAIL: documents[%d].%s differs from the expected value.' % (i, k))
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
