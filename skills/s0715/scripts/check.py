#!/usr/bin/env python3
'''Two-layer checker for s0715 (game scoresheet compilation).

Layer 1 (runtime): sees only the input and the answer; prints FIX: lines.
Layer 2 (grade): runtime plus strict comparison with case['expected'].
'''
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ['home_total', 'away_total', 'margin', 'result', 'home_record',
            'away_record', 'home_players', 'away_players']
PLAYER_KEYS = ['name', 'points', 'fouled_out', 'top_scorer']
YESNO = ('yes', 'no')
RESULTS = ('home_win', 'away_win', 'tie')


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v) and v == int(v)
    return False


def _keys(obj: Any, want: list, label: str, fixes: list) -> bool:
    if not isinstance(obj, dict):
        fixes.append('FIX: ' + label + ' must be a JSON object.')
        return False
    missing = [k for k in want if k not in obj]
    extra = [k for k in obj if k not in want]
    if missing:
        fixes.append('FIX: ' + label + ' is missing keys: ' + ', '.join(missing) + '.')
    if extra:
        fixes.append('FIX: ' + label + ' has unknown keys: ' + ', '.join(extra) + '.')
    return not missing and not extra


def _players(lst: Any, label: str, fixes: list) -> bool:
    if not isinstance(lst, list):
        fixes.append('FIX: ' + label + ' must be a list.')
        return False
    ok = True
    for i, p in enumerate(lst):
        tag = label + '[' + str(i) + ']'
        if not _keys(p, PLAYER_KEYS, tag, fixes):
            ok = False
            continue
        if not isinstance(p['name'], str):
            fixes.append('FIX: ' + tag + '.name must be text.')
            ok = False
        if not _is_int(p['points']) or p['points'] < 0:
            fixes.append('FIX: ' + tag + '.points must be a whole number >= 0.')
            ok = False
        for k in ('fouled_out', 'top_scorer'):
            if not isinstance(p[k], str) or p[k] not in YESNO:
                fixes.append('FIX: ' + tag + '.' + k + ' must be "yes" or "no".')
                ok = False
    return ok


def _record(rec: Any, label: str, fixes: list) -> bool:
    if not _keys(rec, ['wins', 'losses'], label, fixes):
        return False
    ok = True
    for k in ('wins', 'losses'):
        if not _is_int(rec[k]) or rec[k] < 0:
            fixes.append('FIX: ' + label + '.' + k + ' must be a whole number >= 0.')
            ok = False
    return ok


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, ['FIX: Output is empty.']
    if text.startswith('```'):
        return None, ['FIX: Remove the ``` fences; reply with the JSON object only.']
    try:
        return json.loads(text), []
    except ValueError:
        return None, ['FIX: Output is not valid JSON. Reply with exactly one JSON object and no other text.']


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not _keys(obj, TOP_KEYS, 'Output', fixes):
        return fixes
    ok = True
    for k in ('home_total', 'away_total', 'margin'):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append('FIX: ' + k + ' must be a whole number >= 0.')
            ok = False
    if not isinstance(obj['result'], str) or obj['result'] not in RESULTS:
        fixes.append('FIX: result must be home_win, away_win or tie.')
        ok = False
    ok = _record(obj['home_record'], 'home_record', fixes) and ok
    ok = _record(obj['away_record'], 'away_record', fixes) and ok
    ok = _players(obj['home_players'], 'home_players', fixes) and ok
    ok = _players(obj['away_players'], 'away_players', fixes) and ok
    if not ok:
        return fixes
    hp = [p['points'] for p in obj['home_players']]
    ap = [p['points'] for p in obj['away_players']]
    if sum(hp) != obj['home_total']:
        fixes.append('FIX: home_total must equal the sum of home player points (' + str(sum(hp)) + ').')
    if sum(ap) != obj['away_total']:
        fixes.append('FIX: away_total must equal the sum of away player points (' + str(sum(ap)) + ').')
    ht, at = obj['home_total'], obj['away_total']
    if obj['margin'] != abs(ht - at):
        fixes.append('FIX: margin must be the bigger total minus the smaller total (' + str(abs(ht - at)) + ').')
    want = 'home_win' if ht > at else ('away_win' if at > ht else 'tie')
    if obj['result'] != want:
        fixes.append('FIX: result must be ' + want + ' for totals ' + str(ht) + ' and ' + str(at) + '.')
    allp = hp + ap
    top = max(allp) if allp else 0
    for label in ('home_players', 'away_players'):
        for p in obj[label]:
            flag = 'yes' if (top > 0 and p['points'] == top) else 'no'
            if p['top_scorer'] != flag:
                fixes.append('FIX: top_scorer for ' + p['name'] + ' must be ' + flag + ' (highest points is ' + str(top) + ').')
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append('FAIL: ' + path + ' expected ' + json.dumps(exp) + '.')
    elif isinstance(exp, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or not math.isfinite(got):
            errs.append('FAIL: ' + path + ' must be a number.')
        elif isinstance(exp, int) and not _is_int(got):
            errs.append('FAIL: ' + path + ' must be a whole number.')
        elif abs(got - exp) > 1e-9:
            errs.append('FAIL: ' + path + ' is wrong (expected ' + str(exp) + ').')
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: ' + path + ' expected ' + json.dumps(exp) + '.')
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append('FAIL: ' + path + ' must be an object.')
            return
        for k in exp:
            if k not in got:
                errs.append('FAIL: ' + path + '.' + k + ' is missing.')
            else:
                _cmp(exp[k], got[k], path + '.' + k, errs)
        for k in got:
            if k not in exp:
                errs.append('FAIL: ' + path + '.' + k + ' is not allowed.')
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append('FAIL: ' + path + ' must be a list.')
            return
        if len(got) != len(exp):
            errs.append('FAIL: ' + path + ' must have ' + str(len(exp)) + ' items.')
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, path + '[' + str(i) + ']', errs)
    else:
        if got != exp:
            errs.append('FAIL: ' + path + ' is wrong.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    obj, perr = _parse(output)
    if perr:
        return errors or perr
    cmp_errs: list = []
    _cmp(case['expected'], obj, 'answer', cmp_errs)
    return errors + cmp_errs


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
