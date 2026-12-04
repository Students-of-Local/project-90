#!/usr/bin/env python3
'''Two-layer checker for s0297 (notices to web site users).

Layer 1 check_runtime: sees only the input text and the answer.
Layer 2 check_grade: adds exact comparison with case['expected'].
'''
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TYPES = ['problem_alert', 'resolution_notice', 'change_announcement', 'update_notice', 'no_notice']
CHANNELS = ['email_and_banner', 'status_banner', 'release_notes', 'none']
URGENCIES = ['immediate', 'same_day', 'advance', 'routine', 'none']
ALLOWED = {
    'problem_alert': ({'email_and_banner', 'status_banner'}, 'immediate'),
    'resolution_notice': ({'email_and_banner', 'status_banner'}, 'same_day'),
    'change_announcement': ({'email_and_banner', 'status_banner', 'release_notes'}, 'advance'),
    'update_notice': ({'release_notes'}, 'routine'),
    'no_notice': ({'none'}, 'none'),
}
KEYS = ['ticket', 'system', 'notice_type', 'channel', 'urgency']


def _parse(output):
    text = output.strip()
    if text.startswith('```'):
        lines = text.split('\n')[1:]
        if lines and lines[-1].strip() == '```':
            lines = lines[:-1]
        text = '\n'.join(lines).strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty. Reply with the JSON object only.']
    text_in = case_input if isinstance(case_input, str) else json.dumps(case_input)
    obj, err = _parse(output)
    if err is not None:
        return ['FIX: Output is not valid JSON (' + err + '). Reply with one JSON object and nothing else.']
    if not isinstance(obj, dict):
        return ['FIX: Top level must be a JSON object with keys site and notices.']
    fixes: list[str] = []
    if set(obj.keys()) != {'site', 'notices'}:
        fixes.append('FIX: Top-level keys must be exactly site and notices.')
    site = obj.get('site')
    if not isinstance(site, str):
        fixes.append('FIX: site must be a string.')
    elif site not in text_in:
        fixes.append('FIX: site must be copied exactly from the log header.')
    notices = obj.get('notices')
    if not isinstance(notices, list) or not notices:
        fixes.append('FIX: notices must be a non-empty list with one object per ticket.')
        return fixes
    for i, n in enumerate(notices, 1):
        tag = 'notice ' + str(i)
        if not isinstance(n, dict):
            fixes.append('FIX: ' + tag + ' must be an object.')
            continue
        if set(n.keys()) != set(KEYS):
            fixes.append('FIX: ' + tag + ' keys must be exactly ticket, system, notice_type, channel, urgency.')
            continue
        bad = False
        for k in KEYS:
            if not isinstance(n[k], str):
                fixes.append('FIX: ' + tag + ' field ' + k + ' must be a string.')
                bad = True
        if bad:
            continue
        if n['ticket'] not in text_in:
            fixes.append('FIX: ' + tag + ' ticket must be copied exactly from the log.')
        if n['system'] not in text_in:
            fixes.append('FIX: ' + tag + ' system must be copied exactly from the log.')
        if n['notice_type'] not in TYPES:
            fixes.append('FIX: ' + tag + ' notice_type must be one of ' + ', '.join(TYPES) + '.')
        if n['channel'] not in CHANNELS:
            fixes.append('FIX: ' + tag + ' channel must be one of ' + ', '.join(CHANNELS) + '.')
        if n['urgency'] not in URGENCIES:
            fixes.append('FIX: ' + tag + ' urgency must be one of ' + ', '.join(URGENCIES) + '.')
        if n['notice_type'] in ALLOWED and n['channel'] in CHANNELS and n['urgency'] in URGENCIES:
            chans, urg = ALLOWED[n['notice_type']]
            if n['channel'] not in chans or n['urgency'] != urg:
                fixes.append('FIX: ' + tag + ' channel/urgency do not fit notice_type ' + n['notice_type'] + ' (urgency must be ' + urg + ').')
    return fixes


def _cmp(exp, got, path, errs):
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append('FAIL: ' + path + ' should be an object.')
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append('FAIL: ' + path + ' has wrong keys.')
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append('FAIL: ' + path + ' should be a list.')
            return
        if len(exp) != len(got):
            errs.append('FAIL: ' + path + ' has ' + str(len(got)) + ' items, expected ' + str(len(exp)) + '.')
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, path + '[' + str(i) + ']', errs)
    else:
        if type(exp) is not type(got) or exp != got:
            errs.append('FAIL: ' + path + ' expected ' + repr(exp) + ' but got ' + repr(got) + '.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case['expected']
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:  # noqa: BLE001
            return ['FAIL: expected answer is unreadable.']
    _cmp(exp, obj, 'answer', errors)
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
