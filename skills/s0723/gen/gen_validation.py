'''Blind validation cases for video-console regulation.'''
import argparse
import hashlib
import json

NL = chr(10)
SAMPLE = 723

CHANNELS = [
    'Cedar Mill News Desk',
    'Ivy Court Field Unit',
    'Mossbank Weather Eye',
    'Pellam Courtroom Two',
    'Redlantern Parade Float',
    'Sable Ferry Dock Cam',
    'Umber County Fair',
    'Wren Chapel Pulpit',
    'Yellowpine Ski Lift',
    'Ashford Council Chamber',
    'Billet Yard Gate',
    'Copperline Studio Floor',
    'Driftwood Marina Cam',
    'Elm Street Parade',
    'Fallow Ridge Lookout',
    'Gannet Pier Camera',
    'Hearthside Morning Desk',
    'Juniper Ballroom Feed',
    'Keel House Remote',
    'Lowland Harvest Show',
    'Maplecrest Rink Cam',
    'Orchard Lane Studio',
    'Quarry Town Concert',
    'Ridgewell Debate Desk',
]
CUES = {
    'ntsc_525': ['525-line NTSC', 'NTSC 525', 'NTSC'],
    'pal_625': ['625-line PAL', 'PAL 625', 'PAL'],
    'hd_1080': ['1080i HD-SDI', '1080 HD-SDI', 'HD-SDI'],
}
STDS = ['ntsc_525', 'pal_625', 'hd_1080']
TOLS = [5, 10, 15, 20]
BSTEPS = [5, 10]
CSTEPS = [5, 10, 20]
CTOLS = [2, 3, 4, 5]
HSTEPS = [1, 2, 3]
SAFE = [27, 28, 29, 36, 37, 38, 39, 46, 47, 48, 49, 56, 57, 58, 59]
PAIRS = [(m, s) for m in SAFE for s in SAFE]
SOURCES = ['color bars', 'camera', 'slate', 'standby graphic', 'live shot']
VERBS = ['sat', 'rested', 'landed']
REACH = ['reached', 'hit', 'showed']
OPS = ['N. Pell', 'A. Voss', 'C. Ibekwe', 'D. Marlow', 'L. Okada', 'P. Lang', 'S. Moreau', 'J. Ekstrom']
ROOMS = [
    'control room Willow',
    'control room Poplar',
    'control room Alder',
    'control room Hazel',
    'control room Rowan',
    'control room Spruce',
    'mobile unit Aspen',
    'mobile unit Birch',
]
REMARKS = [
    'The director wants a legal picture before the cold open.',
    'Leave the downstream encoder alone.',
    'Talent is already in the chair.',
    'Shade the camera only after the console is legal.',
    'The confidence monitor was the complaint, not the transmitter.',
    'The path stays on preview until the knobs are set.',
]
REQS = [
    'Work requested: regulate fidelity, brightness, and contrast of the video transmission with the video console control panel before this path is taken.',
    'The preview bus stays down until fidelity, brightness, and contrast are regulated on the video console control panel for this transmission.',
    'Shade after the console is set. Regulate color fidelity, brightness, and contrast of the video transmission from the video console control panel.',
    'Do not punch this transmission up until the video console control panel has regulated fidelity, brightness, and contrast.',
]
TITLES = [
    'ENGINEERING DISCREPANCY TICKET',
    'SCOPE PRINTER PACKET',
    'MASTER CONTROL HANDOFF',
    'LIVE HIT WORK ORDER',
    'MAINTENANCE PANEL NOTE',
    'ROUTER PATCH AND MEASUREMENT STRIP',
]
ROUTERS = [
    'Router patch: field camera into the console input, program out on the preview bus.',
    'Patch: the field camera hits the console input and program leaves on preview.',
    'The router has the field camera on the console input and the program out on preview.',
]
ORDERS = [
    (0, 1, 2, 3),
    (3, 2, 0, 1),
    (2, 0, 3, 1),
    (1, 3, 2, 0),
    (3, 0, 1, 2),
    (2, 3, 1, 0),
]
OFFS = ((20, -30, 9), (-30, 40, -11), (40, -20, 6))


def pick(seed, n, mod):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], 'big') % mod


def letters(n):
    alpha = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
    out = []
    while n > 0:
        n, r = divmod(n - 1, len(alpha))
        out.append(alpha[r])
    return ''.join(reversed(out))


def channel_for(i):
    base = CHANNELS[i % len(CHANNELS)]
    cycle = i // len(CHANNELS)
    if cycle == 0:
        return base
    return base + ' ' + letters(cycle)


def row_id(i):
    body = 't723-' + f'{i:02d}'
    if len(body) > 40:
        body = 't' + letters(i + 1)
    return 'v-' + body


def scenario(bt, mode, tol_t, bstep_t, cstep_t, ctol, hstep, eb, ew, eh):
    kb = tol_t // bstep_t + 1 + eb
    kw = tol_t // cstep_t + 1 + ew
    kh = ctol // hstep + 1 + eh
    hundred = 1000
    if mode == 0:
        return bt - kb * bstep_t, hundred + kw * cstep_t - kb * bstep_t, 100 - kh * hstep
    if mode == 1:
        return bt, hundred, 100 + kh * hstep
    if mode == 2:
        return bt + kb * bstep_t, hundred + kb * bstep_t, 100
    if mode == 3:
        return bt, hundred - kw * cstep_t, 100
    if mode == 4:
        return bt + tol_t, hundred - tol_t, 100 + ctol
    if mode == 5:
        return bt - kb * bstep_t, hundred, 100
    if mode == 6:
        return bt, hundred + kw * cstep_t, 100 - kh * hstep
    return bt + kb * bstep_t, hundred - kw * cstep_t + kb * bstep_t, 100 + kh * hstep


def nudge(val, latest, delta, lo, hi):
    v = val
    if v == latest:
        v += delta
    if v < lo:
        v = lo
    if v > hi:
        v = hi
    if v == latest:
        v = hi if latest == lo else lo
    return v


def order_idxs(i, nread):
    idxs = list(range(nread))
    if nread == 1:
        return idxs
    kind = (i * 5 + 1) % 3
    if kind == 1:
        return list(reversed(idxs))
    if kind == 2:
        shift = 1 + (i % (nread - 1))
        return idxs[shift:] + idxs[:shift]
    return idxs


def remember(taken, value):
    if isinstance(value, bool):
        return
    if isinstance(value, int):
        taken.add(value)
    elif isinstance(value, float) and value.is_integer():
        taken.add(int(value))


def take(seed, i, tag, taken, force):
    if force == 0 and 0 not in taken:
        taken.add(0)
        return 0
    pool = [n for n in range(-9, 13) if n != 0 and n not in taken]
    if force is not None and force in pool:
        taken.add(force)
        return force
    if not pool:
        n = -40 - (i % 7)
        while n in taken:
            n -= 1
        taken.add(n)
        return n
    n = pool[pick(seed, str(i) + '-' + tag, len(pool))]
    taken.add(n)
    return n


def fmt_ire(v):
    return f'{v:.1f}'


def pct(n, wordy):
    if wordy:
        return str(int(n)) + ' percent'
    return str(int(n)) + '%'


def fmt_click(n):
    return str(int(n))


def knob_sentence(label, what, setting, step_text):
    return ('Panel setting for the ' + label + ' knob rests at click ' + fmt_click(setting)
            + '. One step changes ' + what + ' by ' + step_text + '.')


def window_text(tol, ctol, wordy, style):
    ire_line = ('Tolerance window for the path: the allowed miss on the black level and on the white peak is as much as '
                + fmt_ire(tol) + ' IRE.')
    ch_line = 'Chroma amplitude may miss nominal by as much as ' + pct(ctol, wordy) + '.'
    if style == 1:
        ire_line = ('For the black level and the white peak, the tolerance window allows a miss as much as '
                    + fmt_ire(tol) + ' IRE.')
        ch_line = 'For chroma amplitude, the tolerance window allows a miss as much as ' + pct(ctol, wordy) + '.'
    elif style == 2:
        ire_line = 'Black level and white peak stay inside a tolerance window of as much as ' + fmt_ire(tol) + ' IRE.'
        ch_line = 'Chroma amplitude stays inside a tolerance window of as much as ' + pct(ctol, wordy) + '.'
    if style == 0:
        return ire_line + ' ' + ch_line
    return ch_line + ' ' + ire_line


def reading_line(row, style, verb, reach, wordy):
    b = fmt_ire(row['black_ire'])
    w = fmt_ire(row['white_ire'])
    p = pct(row['chroma_pct'], wordy)
    t = row['time']
    src = row['src']
    if style == 0:
        return (t + '  black level ' + verb + ' at ' + b + ' IRE; white peak ' + reach + ' ' + w
                + ' IRE; chroma amplitude ran ' + p + ' (' + src + ')')
    if style == 1:
        return ('At ' + t + ', with ' + src + ' up, black level ' + verb + ' at ' + b
                + ' IRE, white peak ' + reach + ' ' + w + ' IRE, and chroma amplitude ran ' + p + '.')
    return (t + '  chroma amplitude ran ' + p + '; white peak ' + reach + ' ' + w
            + ' IRE; black level ' + verb + ' at ' + b + ' IRE. Source ' + src + '.')


def strip_text(rows, style, verb, reach, wordy):
    heads = [
        'Waveform printer strip, in the order the paper came out:',
        'Scope lines pasted in printer order:',
        'Measurement strip from the waveform monitor, as the printer stacked it:',
    ]
    lines = [heads[style]]
    for row in rows:
        lines.append(reading_line(row, style, verb, reach, wordy))
    return NL.join(lines)


def identity_text(channel, cue, style, router):
    if style == 0:
        feed = 'Feed name on the slate: ' + channel + '.'
        std = 'The sheet header names the video standard as ' + cue + '.'
        return feed + NL + std + NL + router
    if style == 1:
        feed = 'The program feed is identified as ' + channel + '.'
        std = 'Path format printed in the header is ' + cue + '.'
        return std + NL + feed + NL + router
    feed = 'Patch paperwork lists the feed as ' + channel + '.'
    std = 'Engineering listed the format on the header as ' + cue + '.'
    return router + NL + feed + NL + std


def panel_text(bset, cset, hset, bstep, cstep, hstep, wordy, style):
    b = knob_sentence('BRIGHTNESS', 'the black level', bset, fmt_ire(bstep))
    c = knob_sentence('CONTRAST', 'the white peak', cset, fmt_ire(cstep))
    h = knob_sentence('CHROMA', 'chroma amplitude', hset, pct(hstep, wordy))
    rows = [b, c, h]
    if style == 1:
        rows = [h, b, c]
    elif style == 2:
        rows = [c, h, b]
    intro = 'Video console control panel, knobs as they stand:'
    return intro + NL + NL.join(rows)


def joins():
    blank = NL + NL
    star = NL + NL + '* * *' + NL + NL
    rule = NL + NL + '====' + NL + NL
    return [blank, star, rule, blank, star, rule]


def build(seed, i):
    mode = i % 8
    standard = STDS[i % 3]
    cue = CUES[standard][(i // 3) % 3]
    style = (i // 6 + i % 3) % 3
    layout = i % 6
    wordy = (i % 2) == 1
    nread = 1 if i % 10 == 4 else 2 + (i % 3)
    tol_t = TOLS[pick(seed, str(i) + '-tol', 4)]
    bstep_t = BSTEPS[pick(seed, str(i) + '-bs', 2)]
    cstep_t = CSTEPS[pick(seed, str(i) + '-cs', 3)]
    ctol = CTOLS[pick(seed, str(i) + '-ct', 4)]
    base_h = pick(seed, str(i) + '-h', 3)
    hstep = HSTEPS[0]
    for shift in range(3):
        cand = HSTEPS[(base_h + shift) % 3]
        if cand != ctol:
            hstep = cand
            break
    eb = pick(seed, str(i) + '-eb', 3)
    ew = pick(seed, str(i) + '-ew', 3)
    eh = pick(seed, str(i) + '-eh', 3)
    bt = 75 if standard == 'ntsc_525' else 0
    black_t, white_t, chroma = scenario(bt, mode, tol_t, bstep_t, cstep_t, ctol, hstep, eb, ew, eh)
    span = len(PAIRS) - nread
    start = pick(seed, str(i) + '-t0', span)
    chosen = PAIRS[start:start + nread]
    times = ['23:' + f'{m:02d}' + ':' + f'{s:02d}' for m, s in chosen]
    latest = max(range(nread), key=lambda k: times[k])
    levels = []
    for k in range(nread):
        if k == latest:
            levels.append((black_t, white_t, chroma))
            continue
        ob, ow, oc = OFFS[k % 3]
        levels.append((
            nudge(black_t + ob, black_t, 50, -80, 200),
            nudge(white_t + ow, white_t, 50, 700, 1300),
            nudge(chroma + oc, chroma, 7, 70, 150),
        ))
    shown = []
    for idx in order_idxs(i, nread):
        b, w, c = levels[idx]
        shown.append({
            'time': times[idx],
            'black_ire': b / 10.0,
            'white_ire': w / 10.0,
            'chroma_pct': int(c),
            'src': SOURCES[pick(seed, str(i) + '-src' + str(idx), len(SOURCES))],
        })
    tol = tol_t / 10.0
    bstep = bstep_t / 10.0
    cstep = cstep_t / 10.0
    taken = set()
    remember(taken, tol)
    remember(taken, bstep)
    remember(taken, cstep)
    remember(taken, ctol)
    remember(taken, hstep)
    for row in shown:
        remember(taken, row['black_ire'])
        remember(taken, row['white_ire'])
        remember(taken, row['chroma_pct'])
    if i % 10 == 9:
        force_b, force_c, force_h = -4, -7, -2
    else:
        force_b = -1 - (i % 6) if i % 5 == 0 else None
        force_c = -2 - (i % 4) if i % 5 == 1 else None
        force_h = -3 - (i % 3) if i % 5 == 2 else None
        if i % 10 == 4 and 0 not in taken:
            force_h = 0
    bset = take(seed, i, 'bset', taken, force_b)
    cset = take(seed, i, 'cset', taken, force_c)
    hset = take(seed, i, 'hset', taken, force_h)
    verb = VERBS[(i + pick(seed, str(i) + '-vb', 3)) % 3]
    reach = REACH[(i + pick(seed, str(i) + '-rh', 3)) % 3]
    channel = channel_for(i)
    router = ROUTERS[(i + pick(seed, str(i) + '-rt', 3)) % 3]
    parts = [
        identity_text(channel, cue, style, router),
        window_text(tol, ctol, wordy, style),
        panel_text(bset, cset, hset, bstep, cstep, hstep, wordy, style),
        strip_text(shown, style, verb, reach, wordy),
    ]
    body = joins()[layout].join(parts[k] for k in ORDERS[layout])
    who = ['Operator ', 'Board op ', 'Technician '][style]
    op = OPS[(i + pick(seed, str(i) + '-op', len(OPS))) % len(OPS)]
    room = ROOMS[(i + pick(seed, str(i) + '-rmm', len(ROOMS))) % len(ROOMS)]
    remark = REMARKS[(i + pick(seed, str(i) + '-rm', len(REMARKS))) % len(REMARKS)]
    request = REQS[i % 4]
    head = TITLES[layout] + NL + room + NL + who + op + NL + NL + request
    text = head + NL + NL + body + NL + NL + remark
    facts = {
        'channel': channel,
        'standard': standard,
        'tolerance_ire': tol,
        'chroma_tolerance_pct': ctol,
        'brightness_step_ire': bstep,
        'contrast_step_ire': cstep,
        'chroma_step_pct': hstep,
        'brightness_setting': bset,
        'contrast_setting': cset,
        'chroma_setting': hset,
        'readings': [
            {
                'time': row['time'],
                'black_ire': row['black_ire'],
                'white_ire': row['white_ire'],
                'chroma_pct': row['chroma_pct'],
            }
            for row in shown
        ],
    }
    return {'id': row_id(i), 'sample_no': SAMPLE, 'input': text, 'facts': facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', required=True, type=int)
    args = ap.parse_args()
    seen = set()
    for i in range(args.per_task):
        row = build(args.seed, i)
        key = ' '.join(row['input'].lower().split())
        if key in seen:
            row['input'] = row['input'] + NL + 'File mark ' + letters(i + 1)
            key = ' '.join(row['input'].lower().split())
        seen.add(key)
        print(json.dumps(row))


if __name__ == '__main__':
    main()
