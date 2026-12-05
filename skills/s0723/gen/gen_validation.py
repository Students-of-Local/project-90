import argparse
import hashlib
import json
import sys

def h(seed, n, label):
    return int(hashlib.sha256(f'{seed}-{n}-{label}'.encode()).hexdigest(), 16)

def pick(seed, n, label, seq):
    return seq[h(seed, n, label) % len(seq)]

def fmt(x):
    return f'{x:.1f}'

def make_name(seed, n, row, j):
    prefixes = ['Vesper', 'Marlow', 'Tern', 'Alder', 'Cinder', 'Dune', 'Elm', 'Frost', 'Gale', 'Harbor', 'Iris', 'Juniper', 'Kestrel', 'Lumen', 'Moss', 'Nettle', 'Orion', 'Pine', 'Quill', 'Ridge', 'Sable', 'Thorn', 'Umber', 'Vale', 'Wren', 'Yarrow', 'Zephyr']
    places = ['Bay', 'Point', 'Island', 'Harbor', 'Ridge', 'Meadow', 'Falls', 'Creek', 'Hill', 'Park', 'Station', 'Junction', 'Bridge', 'Field', 'Grove', 'Terrace']
    suffixes = ['Morning Show', 'Evening News', 'Traffic Cam 2', 'Weather Desk', 'Sports Wrap', 'Community Feed', 'City Hall Cam', 'Transit Cam 1', 'Market Report', 'School Board Feed']
    p = pick(seed, n, f'name-p-{row}-{j}', prefixes)
    pl = pick(seed, n, f'name-l-{row}-{j}', places)
    s = pick(seed, n, f'name-s-{row}-{j}', suffixes)
    return f'{p} {pl} {s}'

def make_meta(seed, n, row, count):
    consoles = ['Console A-12', 'Panel 3', 'MCR-2', 'Console B-7', 'Panel 9']
    dates = ['2024-05-14', '2024-06-02', '2024-07-19', '2024-08-30', '2024-09-11']
    shifts = ['Day', 'Evening', 'Overnight']
    operators = ['Operator 1', 'Op. 2', 'Tech 3', 'Operator 4']
    presets = ['Preset A', 'Preset B', 'Preset C']
    notes = ['audio nominal', 'preset recalled', 'no alarms', 'check levels', 'operator note']
    tcs = ['10:14:05', '10:15:22', '10:16:40', '10:18:11', '10:20:03']
    audios = ['-12 dB', '-9 dB', '0 dB', '-6 dB']
    tc = []
    audio = []
    feed_notes = []
    for j in range(count):
        tc.append(pick(seed, n, f'tc-{row}-{j}', tcs))
        audio.append(pick(seed, n, f'audio-{row}-{j}', audios))
        feed_notes.append(pick(seed, n, f'fnote-{row}-{j}', notes))
    return {
        'console': pick(seed, n, f'console-{row}', consoles),
        'date': pick(seed, n, f'date-{row}', dates),
        'shift': pick(seed, n, f'shift-{row}', shifts),
        'operator': pick(seed, n, f'operator-{row}', operators),
        'preset': pick(seed, n, f'preset-{row}', presets),
        'note': pick(seed, n, f'note-{row}', notes),
        'tc': tc,
        'audio': audio,
        'notes': feed_notes,
        'tc0': tc[0]
    }

specs = [
    {'title': 'TRANSMISSION QC SHEET', 'pre': ['Console: {console}', 'Date: {date}'], 'headers': ['Timecode', 'Feed', 'Black (IRE)', 'White (IRE)', 'Chroma', 'Audio'], 'order': ['tc', 'feed', 'black', 'white', 'chroma', 'audio'], 'footer': 'Operator notes: {note}'},
    {'title': 'VIDEO CONSOLE CONTROL PANEL LOG', 'pre': ['Shift: {shift}', 'Panel: {console}'], 'headers': ['Chroma', 'White', 'Black', 'Feed', 'Notes'], 'order': ['chroma', 'white', 'black', 'feed', 'note'], 'footer': 'Date: {date}'},
    {'title': 'MASTER CONTROL QC WORKSHEET', 'pre': ['Console: {console}', 'Operator: {operator}'], 'headers': ['Feed', 'Chroma', 'Black', 'White', 'Preset'], 'order': ['feed', 'chroma', 'black', 'white', 'preset'], 'footer': 'Shift: {shift}'},
    {'title': 'BROADCAST FIDELITY CHECK', 'pre': ['Date: {date}', 'Console: {console}'], 'headers': ['Feed', 'White', 'Black', 'Chroma', 'Timecode'], 'order': ['feed', 'white', 'black', 'chroma', 'tc'], 'footer': 'Operator: {operator}'},
    {'title': 'CONSOLE PANEL READINGS', 'pre': ['Preset: {preset}', 'Shift: {shift}'], 'headers': ['Black', 'Feed', 'Chroma', 'White', 'Audio'], 'order': ['black', 'feed', 'chroma', 'white', 'audio'], 'footer': 'Console: {console}'},
    {'title': 'QC SHEET - MASTER CONTROL', 'pre': ['Operator: {operator}', 'Date: {date}'], 'headers': ['Feed', 'Black', 'White', 'Chroma', 'Operator'], 'order': ['feed', 'black', 'white', 'chroma', 'operator'], 'footer': 'Timecode: {tc0}'},
    {'title': 'TRANSMISSION LINEUP', 'pre': ['Console: {console}', 'Shift: {shift}'], 'headers': ['Chroma', 'Feed', 'White', 'Black', 'Note'], 'order': ['chroma', 'feed', 'white', 'black', 'note'], 'footer': 'Date: {date}'},
    {'title': 'VIDEO QC WORKSHEET', 'pre': ['Date: {date}', 'Preset: {preset}'], 'headers': ['White', 'Black', 'Feed', 'Chroma', 'Preset'], 'order': ['white', 'black', 'feed', 'chroma', 'preset'], 'footer': 'Operator: {operator}'},
    {'title': 'CONTROL PANEL QC LOG', 'pre': ['Operator: {operator}', 'Console: {console}'], 'headers': ['Feed', 'Chroma', 'White', 'Black', 'Timecode'], 'order': ['feed', 'chroma', 'white', 'black', 'tc'], 'footer': 'Shift: {shift}'},
    {'title': 'MASTER QC PASS', 'pre': ['Date: {date}', 'Shift: {shift}'], 'headers': ['Black', 'White', 'Chroma', 'Feed', 'Audio'], 'order': ['black', 'white', 'chroma', 'feed', 'audio'], 'footer': 'Console: {console}'}
]

def build_input(seed, n, row, feeds, meta):
    spec = specs[row % len(specs)]
    lines = [spec['title']]
    for p in spec['pre']:
        lines.append(p.format(**meta))
    lines.append(' | '.join(spec['headers']))
    lines.append('-' * 48)
    for j, f in enumerate(feeds):
        vals = {
            'tc': meta['tc'][j],
            'feed': f['feed_name'],
            'black': fmt(f['black_level']),
            'white': fmt(f['white_level']),
            'chroma': fmt(f['chroma_level']),
            'audio': meta['audio'][j],
            'preset': meta['preset'],
            'note': meta['notes'][j],
            'operator': meta['operator']
        }
        lines.append(' | '.join(vals[k] for k in spec['order']))
    lines.append(spec['footer'].format(**meta))
    return chr(10).join(lines)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    seed = args.seed
    N = args.per_task
    seen = set()
    for n in range(N):
        count = 1 + h(seed, n, 'count') % 4
        feeds = []
        for j in range(count):
            name = make_name(seed, n, n, j)
            black = pick(seed, n, f'black-{n}-{j}', [0.0, 2.5, 5.0, 7.4, 10.5, 12.0, 15.0, 20.0])
            white = pick(seed, n, f'white-{n}-{j}', [40.0, 55.0, 60.0, 75.0, 85.0, 94.5, 99.0, 100.0])
            chroma = pick(seed, n, f'chroma-{n}-{j}', [0.0, 40.0, 50.0, 80.0, 95.0, 100.0, 101.0, 108.0, 120.0])
            if white <= black:
                white = min(100.0, black + 20.0)
            feeds.append({'feed_name': name, 'black_level': black, 'white_level': white, 'chroma_level': chroma})
        meta = make_meta(seed, n, n, count)
        input_text = build_input(seed, n, n, feeds, meta)
        folded = ' '.join(input_text.lower().split())
        if folded in seen:
            input_text = input_text + chr(10) + 'Note: ' + 'v-' + hashlib.sha256(f'{seed}-{n}-dup'.encode()).hexdigest()[:8]
            folded = ' '.join(input_text.lower().split())
        seen.add(folded)
        rid = 'v-' + hashlib.sha256(f'{seed}-{n}-id'.encode()).hexdigest()[:12]
        row_obj = {'id': rid, 'sample_no': 723, 'input': input_text, 'facts': {'feeds': feeds}}
        sys.stdout.write(json.dumps(row_obj, separators=(',', ':')) + chr(10))

if __name__ == '__main__':
    main()
