#!/usr/bin/env python3
"""Two-layer checker for s0794 (radiology procedure documentation record).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = [
    'accession', 'procedure', 'operator', 'guidance', 'contrast_total_ml',
    'fluoro_total_seconds', 'specimens_collected', 'lesion_size_category',
    'interpretation', 'technical_result', 'complication', 'disposition',
    'notify_referrer',
]
TEXT_FACTS = ['accession', 'procedure', 'operator']
INTS = ['contrast_total_ml', 'fluoro_total_seconds', 'specimens_collected']
ENUMS = {
    'guidance': ['ultrasound', 'ct', 'fluoroscopy', 'mri'],
    'lesion_size_category': ['under_10mm', '10_to_30mm', 'over_30mm'],
    'interpretation': ['benign', 'indeterminate', 'suspicious', 'malignant', 'nondiagnostic'],
    'technical_result': ['successful', 'limited', 'unsuccessful'],
    'complication': ['none', 'minor', 'major'],
    'disposition': ['discharged_home', 'observation', 'admitted'],
    'notify_referrer': ['yes', 'no'],
}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _parse(output: str):
    text = output.strip()
    if text.startswith('```'):
        lines = text.split('\n')[1:]
        if lines and lines[-1].strip() == '```':
            lines = lines[:-1]
        text = '\n'.join(lines).strip()
    try:
        return json.loads(text), None
    except ValueError:
        return None, 'FIX: Output must be exactly one JSON object and nothing else.'


def _structure(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ['FIX: Output must be a JSON object with the 13 required keys.']
    for k in KEYS:
        if k not in obj:
            fixes.append('FIX: Missing key "%s".' % k)
    for k in obj:
        if k not in KEYS:
            fixes.append('FIX: Remove extra key "%s".' % k)
    for k in TEXT_FACTS:
        if k in obj and (not isinstance(obj[k], str) or not obj[k].strip()):
            fixes.append('FIX: "%s" must be a non-empty string copied from the input.' % k)
    for k in INTS:
        if k in obj:
            if not _is_int(obj[k]):
                fixes.append('FIX: "%s" must be a whole number (no quotes, no units).' % k)
            elif obj[k] < 0:
                fixes.append('FIX: "%s" cannot be negative.' % k)
    for k, allowed in ENUMS.items():
        if k in obj:
            if not isinstance(obj[k], str) or obj[k] not in allowed:
                fixes.append('FIX: "%s" must be one of %s.' % (k, ', '.join(allowed)))
    if not fixes:
        should = 'yes' if (obj['interpretation'] in ('suspicious', 'malignant') or obj['complication'] == 'major') else 'no'
        if obj['notify_referrer'] != should:
            fixes.append('FIX: notify_referrer must be "%s" (yes only if interpretation is suspicious or malignant, or complication is major).' % should)
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _structure(obj)
    if isinstance(obj, dict):
        text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
        norm = ' '.join(text.split())
        for k in TEXT_FACTS:
            v = obj.get(k)
            if isinstance(v, str) and v.strip() and ' '.join(v.split()) not in norm:
                fixes.append('FIX: "%s" must be copied exactly from the input (same characters and capitalization).' % k)
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case.get('input', ''), output))
    obj, err = _parse(output) if isinstance(output, str) and output.strip() else (None, 'x')
    if err or not isinstance(obj, dict):
        errors.append('FAIL: output is not a JSON object.')
        return errors
    expected = case['expected']
    if isinstance(expected, str):
        expected = json.loads(expected)
    for k in KEYS:
        if k not in obj or k not in expected:
            if k not in obj:
                errors.append('FAIL: missing %s.' % k)
            continue
        v = obj[k]
        ev = expected[k]
        if k in INTS:
            if not _is_int(v) or int(v) != int(ev):
                errors.append('FAIL: %s is %r, expected %r.' % (k, v, ev))
        else:
            if not isinstance(v, str) or v != ev:
                errors.append('FAIL: %s is %r, expected %r.' % (k, v, ev))
    for k in obj:
        if k not in KEYS:
            errors.append('FAIL: unexpected key %s.' % k)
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
