#!/usr/bin/env python3
'''Two-layer checker for s0730 (verify key numbers and time codes).

Layer 1 (runtime): sees only the input text and the student's answer.
Layer 2 (grade): runtime plus exact comparison with case['expected'].
The answer is one JSON object; a leading/trailing code fence is tolerated.
'''
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEY_CHECK = ('ok', 'bad_frame', 'wrong_prefix', 'out_not_after_in')
TC_CHECK = ('ok', 'bad_field', 'out_not_after_in')
LEN_CHECK = ('match', 'mismatch')
VERDICT = ('verified', 'flag')
REEL = ('all_verified', 'has_flags')
TOP = {'roll', 'fps', 'clips', 'error_count', 'reel_verdict'}
CLIP_KEYS = {'clip', 'key_frames', 'tc_frames', 'key_check', 'tc_check', 'length_check', 'clip_verdict'}


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: str) -> Any:
    s = output.strip()
    if s.startswith('```'):
        lines = s.splitlines()[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        s = chr(10).join(lines)
    return json.loads(s)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ['FIX: Output is empty. Reply with one JSON object.']
    try:
        obj = _parse(output)
    except Exception:
        return ['FIX: Output is not valid JSON. Reply with only one JSON object, no extra text.']
    if not isinstance(obj, dict):
        return ['FIX: Output must be a JSON object.']
    if set(obj.keys()) != TOP:
        fixes.append('FIX: Top-level keys must be exactly roll, fps, clips, error_count, reel_verdict.')
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    if not isinstance(obj['roll'], str):
        fixes.append('FIX: roll must be a string.')
    elif obj['roll'] not in text:
        fixes.append('FIX: roll must be copied exactly from the log header.')
    if not _is_int(obj['fps']):
        fixes.append('FIX: fps must be an integer.')
    if not _is_int(obj['error_count']):
        fixes.append('FIX: error_count must be an integer.')
    if obj['reel_verdict'] not in REEL:
        fixes.append('FIX: reel_verdict must be all_verified or has_flags.')
    if not isinstance(obj['clips'], list):
        fixes.append('FIX: clips must be an array.')
        return fixes
    flags = 0
    for i, c in enumerate(obj['clips']):
        tag = 'clips[%d]' % i
        if not isinstance(c, dict) or set(c.keys()) != CLIP_KEYS:
            fixes.append('FIX: %s must have exactly the keys clip, key_frames, tc_frames, key_check, tc_check, length_check, clip_verdict.' % tag)
            continue
        if not isinstance(c['clip'], str) or c['clip'] not in text:
            fixes.append('FIX: %s.clip must be copied exactly from the log.' % tag)
        for k in ('key_frames', 'tc_frames'):
            if not _is_int(c[k]):
                fixes.append('FIX: %s.%s must be an integer.' % (tag, k))
        for k, allowed in (('key_check', KEY_CHECK), ('tc_check', TC_CHECK), ('length_check', LEN_CHECK), ('clip_verdict', VERDICT)):
            if c[k] not in allowed:
                fixes.append('FIX: %s.%s must be one of %s.' % (tag, k, ', '.join(allowed)))
        if c['clip_verdict'] in VERDICT:
            good = (c['key_check'], c['tc_check'], c['length_check']) == ('ok', 'ok', 'match')
            want = 'verified' if good else 'flag'
            if c['clip_verdict'] != want:
                fixes.append('FIX: %s.clip_verdict must be %s (verified only when key_check ok, tc_check ok, length_check match).' % (tag, want))
            if c['clip_verdict'] == 'flag':
                flags += 1
        if (_is_int(c['key_frames']) and _is_int(c['tc_frames']) and c['length_check'] in LEN_CHECK):
            want_l = 'match' if c['key_frames'] == c['tc_frames'] else 'mismatch'
            if c['length_check'] != want_l:
                fixes.append('FIX: %s.length_check must be %s because key_frames and tc_frames are %s.' % (tag, want_l, 'equal' if want_l == 'match' else 'different'))
    if _is_int(obj['error_count']) and obj['error_count'] != flags:
        fixes.append('FIX: error_count must equal the number of clips with clip_verdict flag (%d).' % flags)
    if obj['reel_verdict'] in REEL:
        want_r = 'all_verified' if flags == 0 else 'has_flags'
        if obj['reel_verdict'] != want_r:
            fixes.append('FIX: reel_verdict must be %s.' % want_r)
    return fixes


def _diff(a: Any, b: Any, path: str) -> list[str]:
    if type(a) is not type(b):
        return ['FAIL: %s has the wrong type.' % path]
    if isinstance(a, dict):
        out: list[str] = []
        if set(a.keys()) != set(b.keys()):
            return ['FAIL: %s has wrong keys.' % path]
        for k in b:
            out.extend(_diff(a[k], b[k], path + '.' + k))
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return ['FAIL: %s has %d items, expected %d.' % (path, len(a), len(b))]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out.extend(_diff(x, y, '%s[%d]' % (path, i)))
        return out
    if a != b:
        return ['FAIL: %s is wrong (got %r, expected %r).' % (path, a, b)]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    expected = case.get('expected')
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    try:
        obj = _parse(output)
    except Exception:
        return errors or ['FAIL: output is not valid JSON.']
    errors.extend(_diff(obj, expected, 'answer'))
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
