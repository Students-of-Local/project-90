#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 730

def digest_int(seed, n, label):
    d = hashlib.sha256(f'{seed}-{n}-{label}'.encode()).digest()
    return int.from_bytes(d[:8], 'big')

def choice(seed, n, label, seq):
    return seq[digest_int(seed, n, label) % len(seq)]

def rand_range(seed, n, label, lo, hi):
    return lo + digest_int(seed, n, label) % (hi - lo + 1)

def fmt_tc(total, fps):
    ff = total % fps
    secs = total // fps
    ss = secs % 60
    mm = (secs // 60) % 60
    hh = (secs // 3600) % 24
    return f'{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}'

def make_facts(seed, n):
    fps = choice(seed, n, 'fps', [24, 25])
    roll_letter = choice(seed, n, 'rollletter', list('ABCDEFGHIJKLMNOPQRSTUVWXYZ'))
    roll_num = rand_range(seed, n, 'rollnum', 1, 999)
    roll_code = f'{roll_letter}{roll_num:03d}'
    roll = f'Roll {roll_code}'
    d = hashlib.sha256(f'{seed}-{n}-prefix'.encode()).digest()
    prefix = chr(65 + d[0] % 26) + chr(65 + d[1] % 26) + str(d[2] % 10) + str(d[3] % 10)
    nclips = rand_range(seed, n, 'nclips', 1, 3)
    bad_pattern = ['none', 'key', 'tc', 'both', 'none', 'key', 'tc', 'both', 'key', 'tc']
    bad_type = bad_pattern[(n + digest_int(seed, 0, 'badoff') % 10) % 10]
    clips = []
    for i in range(nclips):
        clip = f'{roll_code}_C{i + 1:03d}'
        foot = rand_range(seed, n, f'foot{i}', 0, 9999)
        frame_in = rand_range(seed, n, f'frame{i}', 0, 15)
        duration = rand_range(seed, n, f'dur{i}', 1, 240)
        if bad_type in ('key', 'both') and i == 0:
            frame_in = rand_range(seed, n, f'badframe{i}', 16, 35)
        total_key = frame_in + duration
        foot_out = (foot + total_key // 16) % 10000
        frame_out = total_key % 16
        key_in = f'{prefix} {foot:04d}+{frame_in:02d}'
        key_out = f'{prefix} {foot_out:04d}+{frame_out:02d}'
        tc_total = rand_range(seed, n, f'tctotal{i}', 0, fps * 3600 * 4)
        tc_out_total = tc_total + duration
        if bad_type in ('tc', 'both') and i == 0:
            bad_ff = fps + 5
            secs = tc_total // fps
            ss = secs % 60
            mm = (secs // 60) % 60
            hh = (secs // 3600) % 24
            tc_in = f'{hh:02d}:{mm:02d}:{ss:02d}:{bad_ff:02d}'
            tc_out = fmt_tc(tc_out_total, fps)
        else:
            tc_in = fmt_tc(tc_total, fps)
            tc_out = fmt_tc(tc_out_total, fps)
        clips.append({'clip': clip, 'key_in': key_in, 'key_out': key_out, 'tc_in': tc_in, 'tc_out': tc_out})
    return {'roll': roll, 'roll_prefix': prefix, 'fps': fps, 'clips': clips}

def render_table(facts, order, labels, extra):
    lines = [' | '.join([labels[k] for k in order] + ['Notes'])]
    for i, c in enumerate(facts['clips']):
        row = [str(c[k]) for k in order]
        row.append(extra(i, c))
        lines.append(' | '.join(row))
    return '\n'.join(lines)

templates = [
    {'title': 'CAMERA LOG', 'header': lambda f: 'Production: Night Orchard\nCamera: A\nRoll: {roll}\nEdge prefix: {prefix}\nRate: {fps} fps\n'.format(roll=f['roll'], prefix=f['roll_prefix'], fps=f['fps']), 'order': ['clip', 'tc_in', 'tc_out', 'key_in', 'key_out'], 'labels': {'clip': 'Clip', 'tc_in': 'TC In', 'tc_out': 'TC Out', 'key_in': 'Key In', 'key_out': 'Key Out'}, 'extra': lambda i, c: f'Scene {i + 1} Take {i + 1}'},
    {'title': 'LAB TRANSFER REPORT', 'header': lambda f: 'Job: 88-114\nReel: {roll}\nLab edge code: {prefix}\nTimecode rate: {fps} fps\n'.format(roll=f['roll'], prefix=f['roll_prefix'], fps=f['fps']), 'order': ['key_in', 'key_out', 'clip', 'tc_in', 'tc_out'], 'labels': {'key_in': 'Key In', 'key_out': 'Key Out', 'clip': 'Clip', 'tc_in': 'TC In', 'tc_out': 'TC Out'}, 'extra': lambda i, c: f'Lab {i + 1}'},
    {'title': 'TELECINE LOG', 'header': lambda f: 'Session 4B\nMaterial: {roll}\nPrefix: {prefix}\nFrame rate: {fps} fps\n'.format(roll=f['roll'], prefix=f['roll_prefix'], fps=f['fps']), 'order': ['clip', 'key_in', 'tc_in', 'key_out', 'tc_out'], 'labels': {'clip': 'Clip', 'key_in': 'Key In', 'tc_in': 'TC In', 'key_out': 'Key Out', 'tc_out': 'TC Out'}, 'extra': lambda i, c: f'Scan {i + 1}'},
    {'title': 'NEGATIVE LOG', 'header': lambda f: 'Negative: {roll}\nEdge: {prefix}\nRate: {fps} fps\n'.format(roll=f['roll'], prefix=f['roll_prefix'], fps=f['fps']), 'order': ['tc_in', 'clip', 'key_in', 'tc_out', 'key_out'], 'labels': {'tc_in': 'TC In', 'clip': 'Clip', 'key_in': 'Key In', 'tc_out': 'TC Out', 'key_out': 'Key Out'}, 'extra': lambda i, c: f'Neg {i + 1}'},
    {'title': 'DAILIES RECEIPT', 'header': lambda f: 'Dailies receipt\nRoll: {roll}\nEdge prefix: {prefix}\n{fps} fps\n'.format(roll=f['roll'], prefix=f['roll_prefix'], fps=f['fps']), 'order': ['clip', 'key_out', 'tc_out', 'key_in', 'tc_in'], 'labels': {'clip': 'Clip', 'key_out': 'Key Out', 'tc_out': 'TC Out', 'key_in': 'Key In', 'tc_in': 'TC In'}, 'extra': lambda i, c: f'Receipt {i + 1}'},
    {'title': 'EDITORIAL MATERIAL LOG', 'header': lambda f: 'Project: River Glass\nSource: {roll}\nPrefix: {prefix}\nRate: {fps} fps\n'.format(roll=f['roll'], prefix=f['roll_prefix'], fps=f['fps']), 'order': ['key_in', 'clip', 'tc_out', 'key_out', 'tc_in'], 'labels': {'key_in': 'Key In', 'clip': 'Clip', 'tc_out': 'TC Out', 'key_out': 'Key Out', 'tc_in': 'TC In'}, 'extra': lambda i, c: f'Edit {i + 1}'},
    {'title': 'QC SHEET', 'header': lambda f: 'QC sheet\nReel: {roll}\nEdge code: {prefix}\nRate: {fps} fps\n'.format(roll=f['roll'], prefix=f['roll_prefix'], fps=f['fps']), 'order': ['tc_out', 'key_in', 'clip', 'tc_in', 'key_out'], 'labels': {'tc_out': 'TC Out', 'key_in': 'Key In', 'clip': 'Clip', 'tc_in': 'TC In', 'key_out': 'Key Out'}, 'extra': lambda i, c: f'Check {i + 1}'},
    {'title': 'DELIVERY LOG', 'header': lambda f: 'Delivery log\nMaterial: {roll}\nLab prefix: {prefix}\nTimecode: {fps} fps\n'.format(roll=f['roll'], prefix=f['roll_prefix'], fps=f['fps']), 'order': ['clip', 'tc_in', 'key_in', 'tc_out', 'key_out'], 'labels': {'clip': 'Clip', 'tc_in': 'TC In', 'key_in': 'Key In', 'tc_out': 'TC Out', 'key_out': 'Key Out'}, 'extra': lambda i, c: f'Deliver {i + 1}'},
    {'title': 'CAMERA REPORT', 'header': lambda f: 'Camera report\nRoll: {roll}\nEdge prefix: {prefix}\nFPS: {fps} fps\n'.format(roll=f['roll'], prefix=f['roll_prefix'], fps=f['fps']), 'order': ['key_out', 'tc_in', 'clip', 'key_in', 'tc_out'], 'labels': {'key_out': 'Key Out', 'tc_in': 'TC In', 'clip': 'Clip', 'key_in': 'Key In', 'tc_out': 'TC Out'}, 'extra': lambda i, c: f'Cam {i + 1}'},
    {'title': 'FILM SCAN LOG', 'header': lambda f: 'Scan log\nReel: {roll}\nPrefix: {prefix}\nRate: {fps} fps\n'.format(roll=f['roll'], prefix=f['roll_prefix'], fps=f['fps']), 'order': ['tc_in', 'key_out', 'clip', 'tc_out', 'key_in'], 'labels': {'tc_in': 'TC In', 'key_out': 'Key Out', 'clip': 'Clip', 'tc_out': 'TC Out', 'key_in': 'Key In'}, 'extra': lambda i, c: f'Frame {i + 1}'}
]

def make_input(t, facts):
    return t['title'] + '\n' + t['header'](facts) + render_table(facts, t['order'], t['labels'], t['extra'])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    n_rows = args.per_task
    offset = digest_int(args.seed, 0, 'offset') % len(templates)
    for n in range(n_rows):
        facts = make_facts(args.seed, n)
        t = templates[(n + offset) % len(templates)]
        row = {
            'id': f'v-{SAMPLE_NO}-{n:02d}',
            'sample_no': SAMPLE_NO,
            'input': make_input(t, facts),
            'facts': facts
        }
        sys.stdout.write(json.dumps(row, separators=(',', ':')) + '\n')

if __name__ == '__main__':
    main()
