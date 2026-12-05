import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 730

TITLES = [
    'Night Harbor',
    'East Yard',
    'Glasshouse Interview',
    'County Fair',
    'Winter Market',
    'Bridge Repaint',
    'School Auditorium',
    'North Lot',
    'Cedar Parade',
    'Mill Tour',
    'Quiet Office',
    'Red Barn',
    'Lake Road',
    'Town Clock',
    'Green Dock',
    'Paper Mill',
    'South Platform',
    'Inner Court',
    'Old Depot',
    'Bright Stair',
]

TAILS = ['Pickup', 'Selects', 'Opener', 'Finale', 'Inserts', 'Coverage']

PREFIXES = ['KJ', 'EN', 'MR', 'PL', 'QT', 'BV', 'HD', 'WC', 'FN', 'GS', 'RA', 'LT']

RATES = [24, 25, 30, 24, 25, 30, 24, 25, 30, 24]

MUTATIONS = [
    ['none', 'none', 'none'],
    ['key_off', 'none'],
    ['none', 'key_foot', 'key_squeeze', 'none'],
    ['tc_shift_out'],
    ['none', 'tc_bad_in', 'none'],
    ['tc_bad_out', 'none'],
    ['none', 'tc_semi_in', 'tc_trunc_out', 'tc_classic_30'],
    ['none', 'both', 'none'],
    ['key16_garbage_in'],
    ['slide', 'swap_and_foot'],
]

BENCH = ['ash', 'birch', 'cedar', 'elm', 'fir', 'gum', 'holly', 'ivy', 'juniper', 'kelp']

OPENING = [
    'Transfer-bay packet for the picture department.',
    'Night-lab note copied for the cutting room.',
    'Projection-booth slip for the print check.',
    'Bench-register pages from the clipping desk.',
    'Cutter-memo with the timing grids attached.',
    'Vault-ticket for the picture can.',
    'Finishing-grid for the dailies session.',
    'Continuity-qc pages from the set book.',
    'Telecine-printout from the machine room.',
    'Conform-schedule for the online session.',
]

SHIFT = [
    'West room. Night shift.',
    'East room. Morning shift.',
    'Booth. Afternoon shift.',
    'Clipping desk. Evening shift.',
    'Trim bin. Night shift.',
    'Cold vault. Morning shift.',
    'Finishing board. Afternoon shift.',
    'Set cart. Evening shift.',
    'Machine room. Night shift.',
    'Online bay. Morning shift.',
]

PURPOSE = [
    'Workprint materials with key numbers and time codes.',
    'Tape materials with key numbers and time codes.',
    'Print materials with key numbers and time codes.',
    'Bench materials with key numbers and time codes.',
    'Cutter materials with key numbers and time codes.',
    'Can materials with key numbers and time codes.',
    'Picture materials with key numbers and time codes.',
    'Transfer materials with key numbers and time codes.',
    'Telecine materials with key numbers and time codes.',
    'Conform materials with key numbers and time codes.',
]

FILLED = [
    'Filled by the assistant editor on duty.',
    'Filled by the night assistant.',
    'Filled by the projectionist.',
    'Filled by the bench tech.',
    'Filled by the negative cutter.',
    'Filled by the vault clerk.',
    'Filled by the finishing assistant.',
    'Filled by the script supervisor.',
    'Filled by the telecine operator.',
    'Filled by the online editor.',
]

HEAD = [
    'Check sheet header {reel}',
    'The check sheet header reads {reel}',
    'Header of the check sheet: {reel}',
    'Check sheet header line {reel}',
    'Check sheet header {reel}',
    'Header on the check sheet reads {reel}',
    'Check sheet header {reel}',
    'The check sheet header is {reel}',
    'CHECK SHEET HEADER {reel}',
    'Check-sheet header line {reel}',
]

LAB_TITLE = [
    'Lab log - negative report',
    'Lab log - telecine assembly',
    'Lab log - booth copy',
    'Lab log - register rows',
    'Lab log - timing grid',
    'Lab log - edge list',
    'Lab log and materials on one grid',
    'Lab log - continuity rows',
    'Lab log - machine record',
    'Lab log - session rows',
]

MAT_TITLE = [
    'Workprint materials',
    'Tape materials',
    'Print materials',
    'Bench materials',
    'Cutter materials',
    'Can materials',
    'Picture materials',
    'Transfer materials',
    'Telecine materials',
    'Conform materials',
]

SIGNOFF = [
    'Hold the workprint until the negative report is initialed.',
    'Keep the tape in the playback bay with this note.',
    'Return the print to the booth can after the read.',
    'File the register behind the reel band.',
    'Leave the trims in the bin with both grids.',
    'Send the can back to the cold vault after the read-back.',
    'Pin the grid on the finishing board.',
    'Clip the pages into the continuity book.',
    'Leave the printout on the telecine clipboard.',
    'Post the schedule on the online bay door.',
]

SEPS = [
    ' | ',
    ' / ',
    ' / ',
    ' * ',
    ' > ',
    ' // ',
    ' | ',
    ' ~ ',
    ' ; ',
    ' -- ',
]

LAB_ORDER = [
    ('id', 'key', 'inn', 'out'),
    ('id', 'key', 'inn', 'out'),
    ('id', 'out', 'inn', 'key'),
    ('id', 'inn', 'out', 'key'),
    ('id', 'inn', 'key', 'out'),
    ('id', 'key', 'out', 'inn'),
    None,
    ('id', 'out', 'key', 'inn'),
    ('id', 'key', 'out', 'inn'),
    ('id', 'inn', 'key', 'out'),
]

MAT_ORDER = [
    ('id', 'key', 'inn', 'out'),
    ('id', 'key', 'inn', 'out'),
    ('id', 'key', 'inn', 'out'),
    ('id', 'out', 'inn', 'key'),
    ('id', 'key', 'inn', 'out'),
    ('id', 'out', 'key', 'inn'),
    None,
    ('id', 'key', 'inn', 'out'),
    ('id', 'inn', 'out', 'key'),
    ('id', 'out', 'inn', 'key'),
]

MAT_FIRST = {2, 5}
MAT_REVERSE = {2, 7, 9}
RATE_FIRST = {2, 5, 7, 9}

LABEL = {
    'id': 'take',
    'key': 'key number',
    'inn': 'time code in',
    'out': 'time code out',
}

COMBINED = [
    ('id', None),
    ('out', 'mat'),
    ('inn', 'mat'),
    ('key', 'mat'),
    ('out', 'lab'),
    ('inn', 'lab'),
    ('key', 'lab'),
]


class Seq:
    def __init__(self, seed, n):
        self.block = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.i = 0

    def byte(self):
        if self.i >= len(self.block):
            self.block = hashlib.sha256(self.block).digest()
            self.i = 0
        value = self.block[self.i]
        self.i += 1
        return value

    def uint(self, k):
        number = (self.byte() << 8) | self.byte()
        return number % k


def route_line(index):
    primary = BENCH[index % 10]
    if index < 10:
        return 'Routed to the ' + primary + ' bay.'
    secondary = BENCH[(index // 10) % 10]
    return 'Routed to the ' + primary + ' ' + secondary + ' bay.'


def make_reel(seq):
    number = 1 + seq.uint(9)
    title = TITLES[seq.uint(len(TITLES))]
    if seq.uint(2) == 0:
        tail = TAILS[seq.uint(len(TAILS))]
        return 'Reel ' + str(number) + ' ' + title + ' ' + tail
    return 'Reel ' + str(number) + ' ' + title


def make_clip_id(style, i, seq):
    scene = 11 + i * 3 + seq.uint(2)
    take = 1 + seq.uint(3)
    if style == 0:
        return 'SC' + str(scene) + '-TK' + str(take)
    if style == 1:
        return 'A' + f'{scene:02d}' + '-T' + str(take)
    if style == 2:
        return str(scene) + 'B-TK' + str(take)
    if style == 3:
        return 'INS-' + str(scene)
    if style == 4:
        return 'P' + str(take) + '-C' + str(scene)
    if style == 5:
        return 'BX' + str(scene) + '-K' + str(take)
    if style == 6:
        return 'VFX-' + f'{scene:03d}'
    if style == 7:
        return 'SL' + str(scene) + '-T' + str(take)
    if style == 8:
        return 'CU-' + str(scene) + chr(64 + take)
    return 'M' + str(take) + '-S' + str(scene)


def make_key(prefix, roll, g1, g2, off):
    return prefix + ' ' + f'{roll:02d}' + ' ' + f'{g1:04d}' + ' ' + f'{g2:04d}' + '+' + f'{off:02d}'


def fmt_tc(h, m, s, f):
    return f'{h:02d}:{m:02d}:{s:02d}:{f:02d}'


def as_frames(tc, fps):
    h, m, s, f = [int(part) for part in tc.split(':')]
    return ((h * 3600 + m * 60 + s) * fps) + f


def good_tc(tc, fps):
    parts = tc.split(':')
    if len(parts) != 4:
        return False
    if any(len(part) != 2 or not part.isdigit() for part in parts):
        return False
    h, m, s, f = [int(part) for part in parts]
    if h > 23 or m > 59 or s > 59 or f >= fps or f > 20:
        return False
    return True


def good_key(key):
    parts = key.split(' ')
    if len(parts) != 4:
        return False
    if len(parts[0]) != 2 or not parts[0].isalpha():
        return False
    if len(parts[1]) != 2 or not parts[1].isdigit():
        return False
    if len(parts[2]) != 4 or not parts[2].isdigit():
        return False
    last = parts[3]
    if len(last) != 7 or last[4] != '+':
        return False
    if not last[:4].isdigit() or not last[5:].isdigit():
        return False
    return True


def bump_offset(key):
    head, off = key.rsplit('+', 1)
    nxt = (int(off) + 1) % 16
    return head + f'+{nxt:02d}'


def bump_foot(key):
    left, last = key.rsplit(' ', 1)
    num, off = last.split('+')
    nxt = (int(num) + 1) % 10000
    return left + ' ' + f'{nxt:04d}' + '+' + off


def bump_prefix(key):
    alpha = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
    pos = alpha.find(key[0])
    if pos < 0:
        pos = 0
    nxt = alpha[(pos + 5) % len(alpha)]
    return nxt + key[1:]


def shift_frame(tc):
    h, m, s, f = tc.split(':')
    nxt = (int(f) + 3) % 24
    return h + ':' + m + ':' + s + ':' + f'{nxt:02d}'


def apply_mutation(clip, kind, fps):
    log_key = clip['log_key_number']
    if kind == 'none':
        return
    if kind == 'key_off':
        clip['material_key_number'] = bump_offset(log_key)
        return
    if kind == 'key_foot':
        clip['material_key_number'] = bump_foot(log_key)
        return
    if kind == 'key_squeeze':
        clip['material_key_number'] = log_key.replace(' ', '')
        return
    if kind == 'tc_shift_out':
        clip['material_tc_out'] = shift_frame(clip['log_tc_out'])
        return
    if kind == 'tc_bad_in':
        clip['material_tc_in'] = clip['log_tc_in'][:8] + ':25'
        return
    if kind == 'tc_bad_out':
        clip['material_tc_out'] = clip['log_tc_out'][:8] + ':' + f'{fps:02d}'
        return
    if kind == 'tc_semi_in':
        tc = clip['log_tc_in']
        clip['material_tc_in'] = tc[:8] + ';' + tc[9:]
        return
    if kind == 'tc_trunc_out':
        clip['material_tc_out'] = clip['log_tc_out'][:8]
        return
    if kind == 'tc_classic_30':
        clip['material_tc_out'] = clip['log_tc_out'][:8] + ':30'
        return
    if kind == 'both':
        clip['material_key_number'] = bump_prefix(log_key)
        clip['material_tc_out'] = shift_frame(clip['log_tc_out'])
        return
    if kind == 'key16_garbage_in':
        clip['material_key_number'] = log_key.rsplit('+', 1)[0] + '+16'
        clip['material_tc_in'] = clip['log_tc_in'][:8] + ':0A'
        return
    if kind == 'slide':
        clip['material_tc_in'] = shift_frame(clip['log_tc_in'])
        clip['material_tc_out'] = shift_frame(clip['log_tc_out'])
        return
    if kind == 'swap_and_foot':
        clip['material_key_number'] = bump_foot(log_key)
        clip['material_tc_in'] = clip['log_tc_out']
        clip['material_tc_out'] = clip['log_tc_in']
        return
    raise RuntimeError('bad mutation')


def changed(clip, kind):
    key_same = clip['log_key_number'] == clip['material_key_number']
    inn_same = clip['log_tc_in'] == clip['material_tc_in']
    out_same = clip['log_tc_out'] == clip['material_tc_out']
    if kind == 'none':
        return key_same and inn_same and out_same
    if kind in ('key_off', 'key_foot', 'key_squeeze'):
        return (not key_same) and inn_same and out_same
    if kind in ('tc_shift_out', 'tc_bad_out', 'tc_trunc_out', 'tc_classic_30'):
        return key_same and inn_same and (not out_same)
    if kind in ('tc_bad_in', 'tc_semi_in'):
        return key_same and (not inn_same) and out_same
    if kind == 'both':
        return (not key_same) and inn_same and (not out_same)
    if kind == 'key16_garbage_in':
        return (not key_same) and (not inn_same) and out_same
    if kind == 'slide':
        return key_same and (not inn_same) and (not out_same)
    if kind == 'swap_and_foot':
        return (not key_same) and (not inn_same) and (not out_same)
    return False


def build_facts(seq, index):
    style = index % 10
    fps = RATES[style]
    kinds = MUTATIONS[style]
    reel = make_reel(seq)
    prefix = PREFIXES[seq.uint(len(PREFIXES))]
    roll = 11 + seq.uint(12)
    clips = []
    for i, kind in enumerate(kinds):
        g1 = seq.uint(10000)
        g2 = i * 2000 + seq.uint(1500)
        off = seq.uint(16)
        minute = seq.uint(18)
        second_in = seq.uint(8)
        second_out = second_in + 3 + seq.uint(5)
        frame_in = seq.uint(21)
        frame_out = seq.uint(21)
        tin = fmt_tc(1 + i, minute, second_in, frame_in)
        tout = fmt_tc(1 + i, minute, second_out, frame_out)
        key = make_key(prefix, roll, g1, g2, off)
        clip = {
            'clip_id': make_clip_id(style, i, seq),
            'log_key_number': key,
            'material_key_number': key,
            'log_tc_in': tin,
            'log_tc_out': tout,
            'material_tc_in': tin,
            'material_tc_out': tout,
        }
        apply_mutation(clip, kind, fps)
        assert changed(clip, kind)
        assert good_tc(clip['log_tc_in'], fps)
        assert good_tc(clip['log_tc_out'], fps)
        assert good_key(clip['log_key_number'])
        assert as_frames(clip['log_tc_out'], fps) > as_frames(clip['log_tc_in'], fps)
        clips.append(clip)
    return {'reel': reel, 'frame_rate': fps, 'clips': clips}


def value_map(clip, side):
    if side == 'lab':
        return {
            'id': clip['clip_id'],
            'key': clip['log_key_number'],
            'inn': clip['log_tc_in'],
            'out': clip['log_tc_out'],
        }
    return {
        'id': clip['clip_id'],
        'key': clip['material_key_number'],
        'inn': clip['material_tc_in'],
        'out': clip['material_tc_out'],
    }


def header_from(order, sep):
    return sep.join(LABEL[key] for key in order)


def line_from(clip, order, sep, side):
    vals = value_map(clip, side)
    return sep.join(vals[key] for key in order)


def section_block(title, order, sep, clips, side):
    rows = [title, header_from(order, sep)]
    for clip in clips:
        rows.append(line_from(clip, order, sep, side))
    return rows


def combined_header(sep):
    parts = []
    for field, side in COMBINED:
        if side is None:
            parts.append('take')
        else:
            who = 'material' if side == 'mat' else 'lab'
            parts.append(who + ' ' + LABEL[field])
    return sep.join(parts)


def combined_line(clip, sep):
    lab = value_map(clip, 'lab')
    mat = value_map(clip, 'mat')
    parts = []
    for field, side in COMBINED:
        if side is None:
            parts.append(lab['id'])
        elif side == 'lab':
            parts.append(lab[field])
        else:
            parts.append(mat[field])
    return sep.join(parts)


def render(index, facts):
    style = index % 10
    clips = facts['clips']
    lines = [
        OPENING[style],
        PURPOSE[style],
        SHIFT[style],
        route_line(index),
        FILLED[style],
    ]
    head = HEAD[style].format(reel=facts['reel'])
    rate = 'Frame rate ' + str(facts['frame_rate'])
    if style in RATE_FIRST:
        lines.append(rate)
        lines.append(head)
    else:
        lines.append(head)
        lines.append(rate)
    sep = SEPS[style]
    if style == 6:
        lines.append(LAB_TITLE[style])
        lines.append(combined_header(sep))
        for clip in clips:
            lines.append(combined_line(clip, sep))
    else:
        mat_clips = list(reversed(clips)) if style in MAT_REVERSE else clips
        lab_rows = section_block(LAB_TITLE[style], LAB_ORDER[style], sep, clips, 'lab')
        mat_rows = section_block(MAT_TITLE[style], MAT_ORDER[style], sep, mat_clips, 'mat')
        if style in MAT_FIRST:
            lines.extend(mat_rows)
            lines.extend(lab_rows)
        else:
            lines.extend(lab_rows)
            lines.extend(mat_rows)
    lines.append(SIGNOFF[style])
    return NL.join(lines)


def appears(text, fact):
    if fact.strip() == '':
        return False
    start = 0
    while True:
        found = text.find(fact, start)
        if found < 0:
            return False
        left = text[found - 1] if found > 0 else NL
        end = found + len(fact)
        right = text[end] if end < len(text) else NL
        if left.isspace() and right.isspace():
            return True
        start = found + 1


def fold_input(text):
    return ' '.join(text.lower().split())


def fold_wording(text):
    chars = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            chars.append('0')
            while i < n and text[i].isdigit():
                i += 1
        elif text[i].isspace():
            chars.append(' ')
            while i < n and text[i].isspace():
                i += 1
        else:
            chars.append(text[i])
            i += 1
    return ''.join(chars).strip()


def check_row(row):
    assert tuple(row.keys()) == ('id', 'sample_no', 'input', 'facts')
    ident = row['id']
    assert ident.startswith('v-')
    body = ident[2:]
    assert 1 <= len(body) <= 40
    for ch in body:
        assert ch.isalnum() or ch == '-'
    assert type(row['sample_no']) is int
    assert row['sample_no'] == SAMPLE_NO
    facts = row['facts']
    assert tuple(facts.keys()) == ('reel', 'frame_rate', 'clips')
    assert type(facts['frame_rate']) is int
    assert facts['frame_rate'] in (24, 25, 30)
    text = row['input']
    assert 'fps' not in text.lower()
    assert ('Frame rate ' + str(facts['frame_rate'])) in text.split(NL)
    assert appears(text, facts['reel'])
    assert facts['reel'].strip() != ''
    assert facts['clips']
    seen = set()
    for clip in facts['clips']:
        assert tuple(clip.keys()) == (
            'clip_id',
            'log_key_number',
            'material_key_number',
            'log_tc_in',
            'log_tc_out',
            'material_tc_in',
            'material_tc_out',
        )
        for value in clip.values():
            assert type(value) is str
            assert value.strip() != ''
            assert appears(text, value)
        assert clip['clip_id'] not in seen
        seen.add(clip['clip_id'])


def check_set(rows):
    ids = set()
    inputs = set()
    wordings = {}
    for row in rows:
        check_row(row)
        assert row['id'] not in ids
        ids.add(row['id'])
        folded = fold_input(row['input'])
        assert folded not in inputs
        inputs.add(folded)
        wording = fold_wording(row['input'])
        wordings[wording] = wordings.get(wording, 0) + 1
    count = len(rows)
    if count >= 2:
        assert max(wordings.values()) * 2 <= count


def make_row(seed, index):
    facts = build_facts(Seq(seed, index), index)
    return {
        'id': 'v-t730-' + f'{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': render(index, facts),
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    rows = [make_row(args.seed, i) for i in range(args.per_task)]
    check_set(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row) + NL)
    sys.stdout.flush()


if __name__ == '__main__':
    main()
