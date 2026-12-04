#!/usr/bin/env python3
"""Two-layer checker for s0339 (LAN/WAN configuration parameters)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SEG_KEYS = ['name', 'vlan_id', 'prefix_length', 'usable_hosts', 'network_octet2',
            'network_octet3', 'network_octet4', 'gateway_octet4']
DEV_KEYS = ['hostname', 'profile', 'step', 'spare_ports']
PROFILES = {'passive_repeat', 'vlan_trunk', 'inter_vlan_routing', 'wan_uplink',
            'controller_adopt', 'channel_map'}
STEPS = {'apply_config', 'run_tests'}


def _parse(output: Any):
    text = output.strip() if isinstance(output, str) else ''
    if not text:
        return None, 'FIX: Output is empty. Answer with one JSON object.'
    if text.startswith('```'):
        lines = text.split('\n')[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        text = '\n'.join(lines).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, 'FIX: Output is not valid JSON. Answer with exactly one JSON object and no extra words.'


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or set(obj.keys()) != {'segments', 'devices'}:
        return ['FIX: Top level must be an object with exactly the keys segments and devices.']
    segs = obj['segments']
    devs = obj['devices']
    if not isinstance(segs, list) or not isinstance(devs, list):
        return ['FIX: segments and devices must both be lists.']
    hay = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    fixes: list[str] = []
    spans = []
    octets2 = set()
    for i, s in enumerate(segs):
        tag = 'segments[%d]' % i
        if not isinstance(s, dict) or set(s.keys()) != set(SEG_KEYS):
            fixes.append('FIX: %s must have exactly the keys %s.' % (tag, ', '.join(SEG_KEYS)))
            continue
        if not isinstance(s['name'], str):
            fixes.append('FIX: %s name must be text.' % tag)
        elif s['name'] not in hay:
            fixes.append('FIX: %s name %r is not written that way in the input; copy it exactly.' % (tag, s['name']))
        bad = [k for k in SEG_KEYS[1:] if not _isint(s[k])]
        if bad:
            fixes.append('FIX: %s fields must be whole numbers without quotes: %s.' % (tag, ', '.join(bad)))
            continue
        pl = int(s['prefix_length'])
        if pl < 8 or pl > 30:
            fixes.append('FIX: %s prefix_length %d must be between 8 and 30.' % (tag, pl))
            continue
        block = 2 ** (32 - pl)
        if int(s['usable_hosts']) != block - 2:
            fixes.append('FIX: %s usable_hosts must be %d for prefix_length %d (block size minus 2).' % (tag, block - 2, pl))
        o2, o3, o4 = int(s['network_octet2']), int(s['network_octet3']), int(s['network_octet4'])
        if not all(0 <= o <= 255 for o in (o2, o3, o4)):
            fixes.append('FIX: %s octets must be between 0 and 255.' % tag)
            continue
        octets2.add(o2)
        off = o3 * 256 + o4
        if off % block != 0:
            fixes.append('FIX: %s network address is not aligned to its block size %d; recompute octet3 and octet4 from the offset.' % (tag, block))
        if int(s['gateway_octet4']) != o4 + 1:
            fixes.append('FIX: %s gateway_octet4 must be network_octet4 + 1 = %d.' % (tag, o4 + 1))
        spans.append((off, off + block, i))
    if len(octets2) > 1:
        fixes.append('FIX: network_octet2 must be the same pool octet in every segment.')
    spans.sort()
    for a, b in zip(spans, spans[1:]):
        if b[0] < a[1]:
            fixes.append('FIX: segments[%d] and segments[%d] overlap; place blocks one after another, biggest first.' % (a[2], b[2]))
    for i, d in enumerate(devs):
        tag = 'devices[%d]' % i
        if not isinstance(d, dict) or set(d.keys()) != set(DEV_KEYS):
            fixes.append('FIX: %s must have exactly the keys %s.' % (tag, ', '.join(DEV_KEYS)))
            continue
        if not isinstance(d['hostname'], str):
            fixes.append('FIX: %s hostname must be text.' % tag)
        elif d['hostname'] not in hay:
            fixes.append('FIX: %s hostname %r is not written that way in the input; copy it exactly.' % (tag, d['hostname']))
        if d['profile'] not in PROFILES:
            fixes.append('FIX: %s profile must be one of %s.' % (tag, ', '.join(sorted(PROFILES))))
        if d['step'] not in STEPS:
            fixes.append('FIX: %s step must be apply_config or run_tests.' % tag)
        if not _isint(d['spare_ports']) or int(d['spare_ports']) < 0:
            fixes.append('FIX: %s spare_ports must be a whole number of 0 or more.' % tag)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append('FAIL: %s should be an object.' % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append('FAIL: %s has wrong keys.' % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + '.' + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: %s should be a list of %d items.' % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, '%s[%d]' % (path, i), errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append('FAIL: %s differs.' % path)
    elif isinstance(exp, int):
        if not _isint(got) or int(got) != exp:
            errs.append('FAIL: %s expected %r.' % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: %s expected %r.' % (path, exp))
    else:
        if got != exp:
            errs.append('FAIL: %s differs.' % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    _cmp(case['expected'], obj, 'answer', errors)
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
