#!/usr/bin/env python3
"""Two-layer checker for s0715 (compile a basketball scorebook).

Layer 1 (runtime): sees only the input text and the answer; checks shape and internal consistency.
Layer 2 (grade): runtime checks plus exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ['game_number', 'home_points', 'away_points', 'margin', 'winner',
        'home_fouls', 'away_fouls', 'periods', 'players']
PKEYS = ['name', 'team', 'points', 'threes', 'fouls', 'fouled_out', 'top_scorer']
RKEYS = ['period', 'home_points', 'away_points']


def _isint(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, 'FIX: Output is empty.'
    try:
        return json.loads(text), None
    except Exception:
        pass
    m = re.match(r'^```(?:json)?\s*(.*?)\s*```$', text, re.S)
    if m:
        try:
            return json.loads(m.group(1)), None
        except Exception:
            pass
    return None, 'FIX: Output is not valid JSON. Reply with exactly one JSON object and nothing else.'


def _shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ['FIX: Output must be a JSON object.']
    if list(obj.keys()) != KEYS and set(obj.keys()) != set(KEYS):
        fixes.append('FIX: Top-level keys must be exactly: ' + ', '.join(KEYS) + '.')
        return fixes
    if not isinstance(obj['game_number'], str):
        fixes.append('FIX: game_number must be a string.')
    for k in ['home_points', 'away_points', 'margin', 'home_fouls', 'away_fouls']:
        if not _isint(obj[k]) or obj[k] < 0:
            fixes.append('FIX: ' + k + ' must be a whole number 0 or more, without quotes.')
    if obj['winner'] not in ('home', 'away', 'tie') or not isinstance(obj['winner'], str):
        fixes.append('FIX: winner must be one of home, away, tie.')
    per = obj['periods']
    if not isinstance(per, list) or len(per) != 4:
        fixes.append('FIX: periods must be a list of exactly 4 entries (periods 1 to 4).')
    else:
        for i, r in enumerate(per):
            if not isinstance(r, dict) or set(r.keys()) != set(RKEYS):
                fixes.append('FIX: periods entry ' + str(i + 1) + ' must have keys period, home_points, away_points.')
            elif not all(_isint(r[k]) for k in RKEYS) or r['period'] != i + 1 or r['home_points'] < 0 or r['away_points'] < 0:
                fixes.append('FIX: periods entry ' + str(i + 1) + ' must have period ' + str(i + 1) + ' and whole-number points 0 or more.')
    pl = obj['players']
    if not isinstance(pl, list):
        fixes.append('FIX: players must be a list.')
    else:
        for i, p in enumerate(pl):
            if not isinstance(p, dict) or set(p.keys()) != set(PKEYS):
                fixes.append('FIX: players entry ' + str(i + 1) + ' must have keys ' + ', '.join(PKEYS) + '.')
                continue
            if not isinstance(p['name'], str):
                fixes.append('FIX: players entry ' + str(i + 1) + ' name must be a string.')
            if p['team'] not in ('home', 'away') or not isinstance(p['team'], str):
                fixes.append('FIX: players entry ' + str(i + 1) + ' team must be home or away.')
            for k in ['points', 'threes', 'fouls']:
                if not _isint(p[k]) or p[k] < 0:
                    fixes.append('FIX: players entry ' + str(i + 1) + ' ' + k + ' must be a whole number 0 or more.')
            for k in ['fouled_out', 'top_scorer']:
                if not isinstance(p[k], bool):
                    fixes.append('FIX: players entry ' + str(i + 1) + ' ' + k + ' must be true or false without quotes.')
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _shape(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if obj['game_number'] not in text:
        fixes.append('FIX: game_number must be copied exactly from the scorebook header.')
    hp, ap = obj['home_points'], obj['away_points']
    if obj['margin'] != abs(hp - ap):
        fixes.append('FIX: margin must be the bigger final score minus the smaller one.')
    want = 'home' if hp > ap else ('away' if ap > hp else 'tie')
    if obj['winner'] != want:
        fixes.append('FIX: winner must be ' + want + ' for the totals given.')
    if sum(r['home_points'] for r in obj['periods']) != hp:
        fixes.append('FIX: the four home period scores must add up to home_points.')
    if sum(r['away_points'] for r in obj['periods']) != ap:
        fixes.append('FIX: the four away period scores must add up to away_points.')
    best = max([p['points'] for p in obj['players']] or [0])
    tot = {'home': [0, 0], 'away': [0, 0]}
    for p in obj['players']:
        if p['name'] not in text:
            fixes.append('FIX: player name "' + p['name'] + '" is not in the scorebook; copy names exactly.')
        if p['fouled_out'] != (p['fouls'] >= 5):
            fixes.append('FIX: fouled_out for ' + p['name'] + ' must be true only when fouls are 5 or more.')
        if p['top_scorer'] != (best > 0 and p['points'] == best):
            fixes.append('FIX: top_scorer for ' + p['name'] + ' must be true only when points equal the highest (above 0).')
        if p['threes'] * 3 > p['points']:
            fixes.append('FIX: threes for ' + p['name'] + ' cannot give more than their points.')
        if p['team'] in tot:
            tot[p['team']][0] += p['points']
            tot[p['team']][1] += p['fouls']
    if tot['home'][0] != hp:
        fixes.append('FIX: Home players points must add up to home_points.')
    if tot['away'][0] != ap:
        fixes.append('FIX: Away players points must add up to away_points.')
    if tot['home'][1] != obj['home_fouls']:
        fixes.append('FIX: Home players fouls must add up to home_fouls.')
    if tot['away'][1] != obj['away_fouls']:
        fixes.append('FIX: Away players fouls must add up to away_fouls.')
    return fixes


def _diff(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= 12:
        return
    if isinstance(b, dict):
        if not isinstance(a, dict):
            errs.append('FAIL: ' + path + ' must be an object.')
            return
        if set(a.keys()) != set(b.keys()):
            errs.append('FAIL: ' + path + ' keys differ from the expected keys.')
            return
        for k in b:
            _diff(a[k], b[k], path + '.' + k, errs)
    elif isinstance(b, list):
        if not isinstance(a, list):
            errs.append('FAIL: ' + path + ' must be a list.')
            return
        if len(a) != len(b):
            errs.append('FAIL: ' + path + ' has ' + str(len(a)) + ' items, expected ' + str(len(b)) + '.')
            return
        for i in range(len(b)):
            _diff(a[i], b[i], path + '[' + str(i) + ']', errs)
    elif isinstance(b, bool):
        if not isinstance(a, bool) or a != b:
            errs.append('FAIL: ' + path + ' has the wrong value.')
    elif isinstance(b, int):
        if not _isint(a) or a != b:
            errs.append('FAIL: ' + path + ' has the wrong value.')
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            errs.append('FAIL: ' + path + ' has the wrong value.')
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            errs.append('FAIL: ' + path + ' has the wrong value.')
    else:
        if a != b:
            errs.append('FAIL: ' + path + ' has the wrong value.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    expected = case['expected']
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    obj, err = _parse(output)
    if err:
        return errors or [err]
    diffs: list[str] = []
    _diff(obj, expected, 'answer', diffs)
    return errors + diffs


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
