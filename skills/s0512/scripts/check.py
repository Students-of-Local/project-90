#!/usr/bin/env python3
# Deterministic two-layer checker for skill s0512.
# Layer 1 (runtime): sees only the input and the answer text, prints FIX: lines.
# Layer 2 (grade): runtime checks plus an exact comparison to case['expected'].
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FITS = ['suitable', 'retired', 'wrong_theme', 'wrong_area', 'too_old', 'too_coarse', 'no_gis_format']
ROUTES = ['open_download', 'api_service', 'request_form', 'paid_license', 'agreement_required', 'none']
OUTCOMES = ['sources_found', 'none_suitable']
TOP = ['search_outcome', 'suitable_count', 'results']
ITEM = ['title', 'access_point', 'fit', 'obtain_route']


def _parse(output: Any):
    if not isinstance(output, str):
        return None, 'FIX: Output must be text containing one JSON object.'
    text = output.strip()
    if len(text) > 6 and text.startswith('```') and text.endswith('```'):
        lines = text.split('\n')
        if len(lines) >= 3:
            text = '\n'.join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except ValueError as e:
        return None, 'FIX: Output is not valid JSON (' + str(e)[:60] + '). Print one JSON object only, nothing else.'


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty. Print the JSON object described in the skill.']
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ['FIX: The top level must be a JSON object with keys ' + ', '.join(TOP) + '.']
    fixes: list[str] = []
    for k in TOP:
        if k not in obj:
            fixes.append('FIX: Missing key ' + k + '.')
    for k in obj:
        if k not in TOP:
            fixes.append('FIX: Remove unknown key ' + k + '.')
    if fixes:
        return fixes
    if obj['search_outcome'] not in OUTCOMES:
        fixes.append('FIX: search_outcome must be sources_found or none_suitable.')
    if not _is_int(obj['suitable_count']) or obj['suitable_count'] < 0:
        fixes.append('FIX: suitable_count must be a whole number 0 or more.')
    res = obj['results']
    if not isinstance(res, list) or not res:
        fixes.append('FIX: results must be a non-empty list with one entry per listed database.')
        return fixes
    suitable = 0
    ok_items = True
    for i, it in enumerate(res):
        tag = 'results[' + str(i) + ']'
        if not isinstance(it, dict):
            fixes.append('FIX: ' + tag + ' must be an object.')
            ok_items = False
            continue
        miss = [k for k in ITEM if k not in it]
        extra = [k for k in it if k not in ITEM]
        if miss:
            fixes.append('FIX: ' + tag + ' is missing ' + ', '.join(miss) + '.')
            ok_items = False
            continue
        if extra:
            fixes.append('FIX: ' + tag + ' has unknown keys ' + ', '.join(extra) + '.')
        if not isinstance(it['title'], str) or not isinstance(it['access_point'], str):
            fixes.append('FIX: ' + tag + ' title and access_point must be text.')
            ok_items = False
            continue
        if it['fit'] not in FITS:
            fixes.append('FIX: ' + tag + ' fit must be one of ' + ', '.join(FITS) + '.')
            ok_items = False
            continue
        if it['obtain_route'] not in ROUTES:
            fixes.append('FIX: ' + tag + ' obtain_route must be one of ' + ', '.join(ROUTES) + '.')
            ok_items = False
            continue
        if it['fit'] == 'suitable':
            suitable += 1
            if it['obtain_route'] == 'none':
                fixes.append('FIX: ' + tag + ' is suitable so it needs a real obtain_route, not none.')
        elif it['obtain_route'] != 'none':
            fixes.append('FIX: ' + tag + ' is not suitable so obtain_route must be none.')
    if ok_items:
        if _is_int(obj['suitable_count']) and obj['suitable_count'] != suitable:
            fixes.append('FIX: suitable_count is ' + str(obj['suitable_count']) + ' but ' + str(suitable) + ' entries have fit suitable.')
        want = 'sources_found' if suitable > 0 else 'none_suitable'
        if obj['search_outcome'] in OUTCOMES and obj['search_outcome'] != want:
            fixes.append('FIX: search_outcome should be ' + want + '.')
        text = case_input if isinstance(case_input, str) else json.dumps(case_input)
        pos = 0
        for i, it in enumerate(res):
            idx = text.find(it['title'], pos)
            if idx < 0:
                fixes.append('FIX: results[' + str(i) + '] title is not copied exactly from the listing, or is out of listing order.')
                break
            pos = idx + len(it['title'])
            if it['access_point'] not in text:
                fixes.append('FIX: results[' + str(i) + '] access_point is not copied exactly from the listing.')
    return fixes


def _cmp(path: str, exp: Any, got: Any, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append('FAIL: ' + path + ' expected ' + json.dumps(exp) + '.')
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append('FAIL: ' + path + ' expected ' + json.dumps(exp) + '.')
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append('FAIL: ' + path + ' expected ' + json.dumps(exp) + '.')
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: ' + path + ' expected ' + json.dumps(exp) + '.')
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: ' + path + ' expected a list of ' + str(len(exp)) + ' items.')
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(path + '[' + str(i) + ']', e, g, errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append('FAIL: ' + path + ' has the wrong keys.')
            return
        for k in exp:
            _cmp(path + '.' + k, exp[k], got[k], errs)
    else:
        if got != exp:
            errs.append('FAIL: ' + path + ' differs from expected.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    obj, err = _parse(output)
    if err or obj is None:
        if not errors:
            errors.append('FAIL: Output is not valid JSON.')
        return errors
    _cmp('answer', expected, obj, errors)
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
