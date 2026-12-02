#!/usr/bin/env python3
'''Answer key for s0730: verify key numbers and time codes on a roll log.'''
from __future__ import annotations

import re

FRAMES_PER_FOOT = 16


def _key(text):
    m = re.match(r'^([A-Za-z]{2}[0-9]{2}) +([0-9]+) *[+] *([0-9]+)$', str(text).strip())
    if not m:
        return (None, 0, 0)
    return (m.group(1), int(m.group(2)), int(m.group(3)))


def _tc(text):
    parts = re.findall('[0-9]+', str(text))
    if len(parts) != 4:
        return (99, 99, 99, 99)
    return tuple(int(p) for p in parts)


def _tc_ok(t, fps):
    h, m, s, f = t
    return h < 24 and m < 60 and s < 60 and f < fps


def answer(facts):
    fps = facts['fps']
    prefix = facts['roll_prefix']
    rows = []
    errors = 0
    for c in facts['clips']:
        pi, fi, ri = _key(c['key_in'])
        po, fo, ro = _key(c['key_out'])
        key_frames = (fo - fi) * FRAMES_PER_FOOT + (ro - ri)
        ti = _tc(c['tc_in'])
        to = _tc(c['tc_out'])
        sec = (to[0] - ti[0]) * 3600 + (to[1] - ti[1]) * 60 + (to[2] - ti[2])
        tc_frames = sec * fps + (to[3] - ti[3])
        if ri > 15 or ro > 15:
            kc = 'bad_frame'
        elif pi != prefix or po != prefix:
            kc = 'wrong_prefix'
        elif key_frames <= 0:
            kc = 'out_not_after_in'
        else:
            kc = 'ok'
        if not (_tc_ok(ti, fps) and _tc_ok(to, fps)):
            tk = 'bad_field'
        elif tc_frames <= 0:
            tk = 'out_not_after_in'
        else:
            tk = 'ok'
        lc = 'match' if key_frames == tc_frames else 'mismatch'
        verdict = 'verified' if (kc, tk, lc) == ('ok', 'ok', 'match') else 'flag'
        if verdict == 'flag':
            errors += 1
        rows.append({
            'clip': c['clip'],
            'key_frames': key_frames,
            'tc_frames': tc_frames,
            'key_check': kc,
            'tc_check': tk,
            'length_check': lc,
            'clip_verdict': verdict,
        })
    return {
        'roll': facts['roll'],
        'fps': fps,
        'clips': rows,
        'error_count': errors,
        'reel_verdict': 'all_verified' if errors == 0 else 'has_flags',
    }
