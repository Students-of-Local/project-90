#!/usr/bin/env python3
"""Two-layer checker for s1134 (monitor review -> modification decisions)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ACTIONS = ['keep', 'modify_to_spec', 'modify_per_feedback']
CHANGES = ['none', 'replace_image', 'adjust_margin', 'change_font_size', 'extend_bleed']
STATUSES = ['ready_for_output', 'needs_revision']
TOP = ['job_title', 'items', 'modification_count', 'job_status']
ITEM_KEYS = ['item_id', 'action', 'change']


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float) and math.isfinite(v):
        return v == int(v)
    return False


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception:
        return None, 'FIX: Output is not valid JSON. Reply with one JSON object only, no ``` fences, no extra words.'


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ['FIX: Output is empty.']
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ['FIX: The answer must be a JSON object.']
    for k in TOP:
        if k not in data:
            fixes.append('FIX: Missing key ' + k + '.')
    for k in data:
        if k not in TOP:
            fixes.append('FIX: Remove unknown key ' + str(k) + '.')
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    title = data.get('job_title')
    if 'job_title' in data:
        if not isinstance(title, str):
            fixes.append('FIX: job_title must be text.')
        elif title not in text:
            fixes.append('FIX: job_title must be copied exactly from the log header.')
    items = data.get('items')
    non_keep = 0
    if 'items' in data:
        if not isinstance(items, list) or not items:
            fixes.append('FIX: items must be a non-empty list with one entry per log line.')
        else:
            for i, it in enumerate(items):
                tag = 'items[' + str(i) + ']'
                if not isinstance(it, dict):
                    fixes.append('FIX: ' + tag + ' must be an object.')
                    continue
                for k in ITEM_KEYS:
                    if k not in it:
                        fixes.append('FIX: ' + tag + ' is missing ' + k + '.')
                for k in it:
                    if k not in ITEM_KEYS:
                        fixes.append('FIX: ' + tag + ' has unknown key ' + str(k) + '.')
                iid = it.get('item_id')
                if 'item_id' in it:
                    if not isinstance(iid, str) or iid not in text:
                        fixes.append('FIX: ' + tag + ' item_id must be copied exactly from the log.')
                act = it.get('action')
                chg = it.get('change')
                if 'action' in it and act not in ACTIONS:
                    fixes.append('FIX: ' + tag + ' action must be one of ' + ', '.join(ACTIONS) + '.')
                if 'change' in it and chg not in CHANGES:
                    fixes.append('FIX: ' + tag + ' change must be one of ' + ', '.join(CHANGES) + '.')
                if act in ACTIONS and chg in CHANGES:
                    if act == 'keep' and chg != 'none':
                        fixes.append('FIX: ' + tag + ' is keep, so change must be none.')
                    if act != 'keep' and chg == 'none':
                        fixes.append('FIX: ' + tag + ' is a modification, so change must name what to change.')
                if act in ACTIONS and act != 'keep':
                    non_keep += 1
    if 'modification_count' in data:
        mc = data['modification_count']
        if not _is_int(mc):
            fixes.append('FIX: modification_count must be a whole number.')
        elif isinstance(items, list) and int(mc) != non_keep:
            fixes.append('FIX: modification_count must equal the number of items whose action is not keep (' + str(non_keep) + ').')
    if 'job_status' in data:
        st = data['job_status']
        if st not in STATUSES:
            fixes.append('FIX: job_status must be ready_for_output or needs_revision.')
        elif isinstance(items, list):
            want = 'needs_revision' if non_keep > 0 else 'ready_for_output'
            if st != want:
                fixes.append('FIX: job_status must be ' + want + ' for ' + str(non_keep) + ' modifications.')
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    if errors:
        return errors
    data, _ = _parse(output)
    exp = case['expected']
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ['FAIL: expected answer is unreadable.']
    errs: list[str] = []
    if not isinstance(data, dict) or set(data.keys()) != set(exp.keys()):
        return ['FAIL: keys differ from expected.']
    if not isinstance(data['job_title'], str) or data['job_title'] != exp['job_title']:
        errs.append('FAIL: job_title differs.')
    if not _is_int(data['modification_count']) or int(data['modification_count']) != int(exp['modification_count']):
        errs.append('FAIL: modification_count differs.')
    if not isinstance(data['job_status'], str) or data['job_status'] != exp['job_status']:
        errs.append('FAIL: job_status differs.')
    gi = data['items']
    ei = exp['items']
    if not isinstance(gi, list) or len(gi) != len(ei):
        errs.append('FAIL: items count differs from the log.')
    else:
        for i, (g, e) in enumerate(zip(gi, ei)):
            if not isinstance(g, dict) or set(g.keys()) != set(e.keys()):
                errs.append('FAIL: items[' + str(i) + '] keys differ.')
                continue
            for k in e:
                if not isinstance(g[k], str) or g[k] != e[k]:
                    errs.append('FAIL: items[' + str(i) + '].' + k + ' differs.')
    return errs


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
