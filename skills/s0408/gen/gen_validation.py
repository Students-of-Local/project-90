import argparse
import hashlib
import json
import sys


SAMPLE_NO = 408

CREW = [
    'Dana Whitlock',
    'Priya Raman',
    'Marcus Ode',
    'Harbor Lindqvist',
    'Sam Okafor',
    'Elena Cho',
    'Chris Brandt',
    'Noel Ibarra',
    'Avery Nunez',
    'Jordan Okonkwo',
    'Riley Voss',
    'Quinn Hale',
    'Morgan Petrov',
    'Casey Duarte',
    'Reese Lang',
    'Parker Okada',
]

PREFIXES = [
    'CNC', 'PRS', 'LTH', 'WLD', 'MIL', 'GRD',
    'SAW', 'PNT', 'ASM', 'BND', 'EDM', 'HBM',
]

SUFFIXES = [51, 52, 53, 54, 55, 56, 57, 58, 59]

CAPS = [36, 48, 64, 72, 80, 96, 120, 144, 160, 180, 200, 240]

JOB_PREFIXES = ['J', 'WO', 'MO', 'RB', 'PK', 'SO']

REASONS = [
    'a jaw change',
    'waiting on bar stock',
    'a preventive maintenance window',
    'a changeover from the prior part',
    'a crane hold at the aisle',
    'a probe calibration',
    'a coolant flush',
    'a fixture repair',
]

CELLS = [
    'North Cell', 'Press Cell', 'Weld Cell',
    'Finish Cell', 'Gear Cell', 'Bracket Cell',
]

SHIFTS = ['first', 'second', 'third']

DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']

PARTS = [
    'hinge bracket', 'shaft collar', 'cover plate', 'mounting foot', 'gear blank',
    'guide sleeve', 'clamp yoke', 'bearing housing', 'link arm', 'valve body',
]

NOTES = [
    'Bar stock for the run is at the machine, already counted.',
    'The crib is holding the fixture, and the operator has to sign it out before the first piece.',
    'Coolant was topped off last shift and the chip bins were emptied.',
    'A gauge is on the bench for the first-article check.',
    'The previous lot setup sheet is clipped to the back of this packet.',
    'Forklift traffic is limited until the aisle is clear.',
    'Inspection wants a five-piece sample after the first good piece, logged on the traveler.',
    'Tooling for the next part is staged but should not be swapped early.',
    'Scrap from yesterday is tagged and is not part of this schedule.',
    'The customer date is the due hour on each release, not the end of the week.',
]

# nw, nm, nj, band, delay mode, quantity mode, force, due hours
CASES = [
    (3, 2, 3, 'mixed', 'some_zero', 'fit', '', (6, 4, 5)),
    (2, 2, 2, 'high', 'short', 'under', 'one_worker', (8, 5)),
    (3, 2, 3, 'low_one', 'medium', 'slow_over', '', (3, 7, 6)),
    (2, 2, 2, 'decimal', 'mixed', 'fit', '', (8, 4)),
    (4, 3, 3, 'exact', 'zero', 'fit', '', (7, 6, 5)),
    (2, 2, 2, 'mixed', 'long', 'tight_delay', '', (2, 8)),
    (2, 2, 3, 'stagger', 'some_zero', 'fit', 'same_pair', (5, 8, 4)),
    (3, 2, 3, 'high', 'medium', 'share_over', 'share_machine', (5, 6, 7)),
    (3, 3, 2, 'exact', 'short', 'under', '', (8, 3)),
    (4, 3, 4, 'stagger', 'mixed', 'mixed_load', 'cross', (4, 6, 8, 3)),
]

TEMPLATES = [
    {
        'order': ('crew', 'machines', 'jobs'),
        'crew_h': 'Crew performance card',
        'mach_h': 'Machine board',
        'job_h': 'Released production schedule',
        'intro': 'From Production Control at {cell}. To the industrial engineering technician on the {shift} shift. Subject: {day} work assignments for the {part}. This packet is the source for planning those work assignments. It holds operator performance, machine capacity, the production schedule, and the anticipated delays maintenance already called.',
        'voice': 'Sent from the production-control desk, not from the time clock.',
        'close': '{marker} Bench code {batch}. File it with the shift lead. {note}',
    },
    {
        'order': ('jobs', 'crew', 'machines'),
        'crew_h': 'Form crew card',
        'mach_h': 'Form machine card',
        'job_h': 'Form release list',
        'intro': '{cell} release folder for the {part}, {day} {shift} shift. The folder is how the technician aids planning of work assignments. Crew performance is on the crew card, capacity and anticipated delays are on the machine card, and the production schedule is the release list.',
        'voice': 'Staple the three forms together before they leave the office.',
        'close': '{marker} Bench code {batch}. Return it to planning after the shift. {note}',
    },
    {
        'order': ('machines', 'jobs', 'crew'),
        'crew_h': 'Attendance and performance',
        'mach_h': 'Equipment capacity and delays',
        'job_h': 'Schedule the huddle adopted',
        'intro': 'Minutes of the {cell} huddle, {day}, {shift} shift, {part} run. The huddle planned work assignments from worker performance, machine capacity, the production schedule, and anticipated delays. The figures below are the ones the huddle used.',
        'voice': 'Recorded by the cell technician after the huddle broke.',
        'close': '{marker} Bench code {batch}. Leave it on the cell desk. {note}',
    },
    {
        'order': ('machines', 'crew', 'jobs'),
        'crew_h': 'Crew rates',
        'mach_h': 'Machine rates and delays',
        'job_h': 'Schedule on the board',
        'intro': 'Dispatch board for {cell} on {day}, {shift} shift, {part}. Lock work assignments only after reading performance, capacity, the production schedule, and each anticipated delay.',
        'voice': 'Copied from the grease-pencil board before the board was wiped.',
        'close': '{marker} Bench code {batch}. Post it on the cell board. {note}',
    },
    {
        'order': ('jobs', 'machines', 'crew'),
        'crew_h': 'Performance left on the card',
        'mach_h': 'Capacity and delays left on the sheet',
        'job_h': 'Production schedule left open',
        'intro': 'Handoff at {cell}, {shift} shift, {day}. The {part} work assignments still have to be planned. Performance, machine capacity, the production schedule, and the anticipated delays are written out below.',
        'voice': 'Written at the bench, then typed for the oncoming crew.',
        'close': '{marker} Bench code {batch}. Hand it to the oncoming technician. {note}',
    },
    {
        'order': ('crew', 'jobs', 'machines'),
        'crew_h': 'Attached crew performance',
        'mach_h': 'Delay and capacity slip',
        'job_h': 'Production schedule tied to the slip',
        'intro': 'Maintenance slip for {cell}, attached to the {day} {shift} shift production schedule for the {part}. Anticipated delays are listed with capacity. Crew performance is attached so work assignments can be planned from the whole set.',
        'voice': 'Called in by maintenance before this folder was issued.',
        'close': '{marker} Bench code {batch}. Keep it with the maintenance slip. {note}',
    },
    {
        'order': ('jobs', 'machines', 'crew'),
        'crew_h': 'Roster stamp',
        'mach_h': 'Machine card',
        'job_h': 'Travelers in the packet',
        'intro': 'Traveler packet for the {part} at {cell}, {day} {shift} shift. Planning the work assignments means reading each traveler beside roster performance, machine capacity, and the anticipated delay on that machine, against the production schedule.',
        'voice': 'Printed with the lot paperwork and clipped in due-hour order.',
        'close': '{marker} Bench code {batch}. Send it with the lot when the lot moves. {note}',
    },
    {
        'order': ('jobs', 'crew', 'machines'),
        'crew_h': 'Performance column',
        'mach_h': 'Capacity and delay columns',
        'job_h': 'Schedule lines',
        'intro': 'Assignment worksheet for {cell}, {shift} shift, {day}, {part}. Each line of the production schedule is filled out so performance, capacity, and the anticipated delay sit together while the work assignments are planned.',
        'voice': 'Filled by hand from the roster, the machine sheet, and the schedule.',
        'close': '{marker} Bench code {batch}. Staple it into the worksheet folder. {note}',
    },
    {
        'order': ('crew', 'jobs', 'machines'),
        'crew_h': 'Check performance',
        'mach_h': 'Check capacity and anticipated delays',
        'job_h': 'Check the production schedule',
        'intro': 'Supervisor note for {cell}, {part}, {day} {shift} shift. Do not publish work assignments until crew performance, machine capacity, the production schedule, and the anticipated delays have all been checked on this note.',
        'voice': 'Left on the podium for the incoming supervisor.',
        'close': '{marker} Bench code {batch}. Leave it on the podium. {note}',
    },
    {
        'order': ('machines', 'jobs', 'crew'),
        'crew_h': 'Posted performance',
        'mach_h': 'Posted capacity and delays',
        'job_h': 'Posted production schedule',
        'intro': 'Bulletin for {cell}, posted {day} for the {shift} shift. The {part} work assignments on this sheet follow the posted performance, the posted capacity, the production schedule, and the anticipated delays.',
        'voice': 'Pinned to the cell bulletin before the shift bell.',
        'close': '{marker} Bench code {batch}. Take it down at the end of the shift. {note}',
    },
]


class Draws:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def randint(self, lo, hi):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        span = hi - lo + 1
        return lo + (int.from_bytes(digest[:8], 'big') % span)

    def choice(self, options):
        return options[self.randint(0, len(options) - 1)]


def pick_many(draws, pool, count):
    items = list(pool)
    chosen = []
    for _ in range(count):
        idx = draws.randint(0, len(items) - 1)
        chosen.append(items.pop(idx))
    return chosen


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_num(value):
    if isinstance(value, bool):
        return False
    return is_int(value) or isinstance(value, float)


def num_perf(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def pct_text(value, word):
    if is_int(value) or (isinstance(value, float) and value.is_integer()):
        num = str(int(value))
    else:
        num = f'{value:.1f}'
    if word:
        return num + ' percent'
    return num + '%'


def has_phrase(text, phrase):
    start = 0
    n = len(phrase)
    if n == 0:
        return False
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i > 0 else ' '
        after = text[i + n] if i + n < len(text) else ' '
        if (not before.isalnum()) and (not after.isalnum()):
            return True
        start = i + 1


def has_number(text, canon):
    start = 0
    n = len(canon)
    while True:
        i = text.find(canon, start)
        if i < 0:
            return False
        before = text[i - 1] if i > 0 else ' '
        after = text[i + n] if i + n < len(text) else ' '
        if before not in '0123456789.' and after not in '0123456789.':
            return True
        start = i + 1


def fold_ws(text):
    parts = []
    buf = []
    for ch in text.lower():
        if ch.isspace():
            if buf:
                parts.append(''.join(buf))
                buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append(''.join(buf))
    return ' '.join(parts)


def digit_skeleton(text):
    out = []
    in_digits = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                out.append('0')
                in_digits = True
        else:
            in_digits = False
            if ch.isspace():
                if out and out[-1] != ' ':
                    out.append(' ')
            else:
                out.append(ch)
    while out and out[-1] == ' ':
        out.pop()
    while out and out[0] == ' ':
        out.pop(0)
    return ''.join(out)


def marker_sentence(index):
    colors = ['red', 'blue', 'green', 'yellow', 'gray']
    clips = ['clip', 'band', 'tab', 'flag', 'pin']
    corners = ['outer', 'inner', 'upper', 'lower', 'center']
    color = colors[index % 5]
    clip = clips[(index // 5) % 5]
    corner = corners[(index // 25) % 5]
    return f'Mark the packet with a {color} {clip} on the {corner} corner.'


def batch_word(index):
    words = [
        'cedar', 'maple', 'birch', 'alder', 'spruce',
        'holly', 'poplar', 'willow', 'hazel', 'yew',
    ]
    return words[(index // 10) % len(words)]


def take_perfs(draws, count, band):
    if band == 'exact':
        return [100] * count
    if band == 'low_one':
        slow = draws.choice([72, 76, 78])
        rest = pick_many(draws, [92, 98, 105, 112, 118], count - 1)
        return [slow] + rest
    if band == 'decimal':
        return pick_many(draws, [87.5, 92.5, 97.5, 102.5, 107.5, 112.5], count)
    if band == 'high':
        return pick_many(draws, [104, 110, 118, 125, 108, 115], count)
    if band == 'stagger':
        return pick_many(draws, [80, 90, 100, 110, 120, 95], count)
    return pick_many(draws, [82, 88, 94, 100, 106, 114], count)


def machine_ids(draws, count):
    prefixes = pick_many(draws, PREFIXES, count)
    suffixes = pick_many(draws, SUFFIXES, count)
    return [f'{prefixes[i]}-{suffixes[i]}' for i in range(count)]


def job_ids(draws, count):
    prefixes = pick_many(draws, JOB_PREFIXES, count)
    base = 83000 + draws.randint(0, 4000)
    return [f'{prefixes[i]}-{base + i * 13 + 7}' for i in range(count)]


def delay_block(draws, count, mode):
    delays = []
    reasons = []
    if mode == 'zero':
        for _ in range(count):
            delays.append(0)
            reasons.append('nothing scheduled')
        return delays, reasons
    if mode == 'long':
        delays.append(120)
        reasons.append(draws.choice(REASONS))
        for _ in range(count - 1):
            delays.append(draws.choice([15, 30, 45]))
            reasons.append(draws.choice(REASONS))
        return delays, reasons
    if mode == 'some_zero':
        delays.append(0)
        reasons.append('nothing scheduled')
        for _ in range(count - 1):
            delays.append(draws.choice([30, 45, 60, 75]))
            reasons.append(draws.choice(REASONS))
        return delays, reasons
    if mode == 'short':
        pool = [10, 15, 20, 25]
    elif mode == 'medium':
        pool = [30, 45, 60]
    elif mode == 'mixed':
        delays.append(0)
        reasons.append('nothing scheduled')
        delays.append(draws.choice([40, 75, 90]))
        reasons.append(draws.choice(REASONS))
        while len(delays) < count:
            pick = draws.choice([0, 20, 40, 75, 90])
            reason = draws.choice(REASONS)
            delays.append(pick)
            if pick == 0:
                reasons.append('nothing scheduled')
            else:
                reasons.append(reason)
        return delays, reasons
    else:
        pool = [15, 30, 45]
    for _ in range(count):
        delays.append(draws.choice(pool))
        reasons.append(draws.choice(REASONS))
    return delays, reasons


def assignments(nw, nm, nj, force):
    pairs = []
    if force == 'one_worker':
        for k in range(nj):
            pairs.append((0, k % nm))
    elif force == 'same_pair':
        pairs.append((0, 0))
        pairs.append((0, 0))
        for k in range(2, nj):
            pairs.append((min(k - 1, nw - 1), min(1, nm - 1)))
    elif force == 'share_machine':
        pairs.append((0, 0))
        pairs.append((min(1, nw - 1), 0))
        for k in range(2, nj):
            pairs.append((min(k, nw - 1), min(1, nm - 1)))
    elif force == 'cross':
        pattern = ((0, 0), (0, 1), (1, 2), (2, 0))
        for k in range(nj):
            wi, mi = pattern[k]
            pairs.append((min(wi, nw - 1), min(mi, nm - 1)))
    else:
        for k in range(nj):
            pairs.append((k % nw, k % nm))
    return pairs


def make_qty(draws, cap, perf, due, delay, mode, job_index):
    rate = float(cap) * float(perf) / 100.0
    if mode == 'under':
        hours = due - 1
        if hours < 1:
            hours = 1
        factor = 0.8
    elif mode == 'slow_over' and job_index == 0:
        hours = due + 3
        factor = 1.25
    elif mode == 'tight_delay':
        hours = due + 2
        factor = 1.0
    elif mode == 'share_over':
        hours = due
        factor = 1.0
    elif mode == 'mixed_load' and job_index % 2 == 0:
        hours = due + 2
        factor = 1.1
    elif mode == 'mixed_load':
        hours = due
        factor = 0.85
    else:
        hours = due
        factor = 0.9
    nudge = draws.randint(1, 9)
    qty = int(round(rate * float(hours) * factor)) + nudge
    if qty < 90:
        qty = 90 + nudge
    banned = {int(cap), int(due), int(delay), int(float(perf))}
    while qty in banned:
        qty += 3
    return qty


def build_case(draws, index):
    spec = CASES[index % len(CASES)]
    nw, nm, nj, band, delay_mode, qty_mode, force, dues = spec
    if len(dues) != nj:
        return None
    names = pick_many(draws, CREW, nw)
    perfs = take_perfs(draws, nw, band)
    workers = []
    for k in range(nw):
        workers.append({
            'worker_name': names[k],
            'performance_pct': num_perf(perfs[k]),
        })
    mids = machine_ids(draws, nm)
    caps = pick_many(draws, CAPS, nm)
    delays, reasons = delay_block(draws, nm, delay_mode)
    machines = []
    for k in range(nm):
        machines.append({
            'machine_id': mids[k],
            'capacity_per_hour': caps[k],
            'delay_minutes': delays[k],
        })
    jids = job_ids(draws, nj)
    pairs = assignments(nw, nm, nj, force)
    jobs = []
    for k in range(nj):
        wi, mi = pairs[k]
        cap = machines[mi]['capacity_per_hour']
        perf = workers[wi]['performance_pct']
        due = dues[k]
        delay = machines[mi]['delay_minutes']
        qty = make_qty(draws, cap, perf, due, delay, qty_mode, k)
        jobs.append({
            'job_id': jids[k],
            'machine_id': machines[mi]['machine_id'],
            'worker_name': workers[wi]['worker_name'],
            'quantity': qty,
            'due_hours': due,
        })
    facts = {'workers': workers, 'machines': machines, 'jobs': jobs}
    flavor = {
        'cell': CELLS[index % len(CELLS)],
        'shift': SHIFTS[index % len(SHIFTS)],
        'day': DAYS[index % len(DAYS)],
        'part': PARTS[index % len(PARTS)],
        'note': NOTES[index % len(NOTES)],
        'marker': marker_sentence(index),
        'batch': batch_word(index),
        'word': (index % 2 == 1),
    }
    return facts, reasons, flavor


def crew_lines(workers, style, word):
    lines = []
    for w in workers:
        name = w['worker_name']
        pct = pct_text(w['performance_pct'], word)
        if style == 0:
            lines.append(f'{name}    {pct}')
        elif style == 1:
            lines.append(f'{pct}    {name}')
        elif style == 2:
            lines.append(f'{name} | {pct} of standard')
        elif style == 3:
            lines.append(f'{name} / {pct}')
        else:
            lines.append(f'{name} is carrying {pct} of the standard rate')
    return lines


def machine_lines(machines, reasons, style):
    lines = []
    for m, reason in zip(machines, reasons):
        mid = m['machine_id']
        cap = str(m['capacity_per_hour'])
        delay = str(m['delay_minutes'])
        if style == 0:
            lines.append(f'{mid}    {cap} units per hour    anticipated delay {delay} minutes ({reason})')
        elif style == 1:
            lines.append(f'anticipated delay {delay} minutes ({reason})    {mid}    {cap} units per hour')
        elif style == 2:
            lines.append(f'{cap} units per hour | {mid} | anticipated delay {delay} minutes for {reason}')
        elif style == 3:
            lines.append(f'{mid} | anticipated delay {delay} minutes | capacity {cap} units per hour | {reason}')
        else:
            lines.append(f'{mid} has capacity {cap} units per hour and an anticipated delay of {delay} minutes for {reason}')
    return lines


def job_lines(jobs, style):
    lines = []
    for j in jobs:
        jid = j['job_id']
        mid = j['machine_id']
        name = j['worker_name']
        qty = str(j['quantity'])
        due = str(j['due_hours'])
        if style == 0:
            lines.append(f'{jid}    {mid}    {name}    {qty} units to make    due {due} hours after shift start')
        elif style == 1:
            lines.append(f'due {due} hours after shift start    {qty} units to make    {name}    {mid}    {jid}')
        elif style == 2:
            lines.append(f'{name} | {jid} | {qty} units to make | due {due} hours after shift start | {mid}')
        elif style == 3:
            lines.append(f'{jid}: {qty} units to make on {mid} with {name}, due {due} hours after shift start')
        else:
            lines.append(f'{jid} stays with {name} on {mid} for {qty} units to make and is due {due} hours after shift start')
    return lines


def section(title, rows):
    block = [title]
    for row in rows:
        block.append('  ' + row)
    return block


def render(index, facts, reasons, flavor):
    tpl = TEMPLATES[index % len(TEMPLATES)]
    style = index % 5
    blocks = {
        'crew': section(tpl['crew_h'], crew_lines(facts['workers'], style, flavor['word'])),
        'machines': section(tpl['mach_h'], machine_lines(facts['machines'], reasons, style)),
        'jobs': section(tpl['job_h'], job_lines(facts['jobs'], style)),
    }
    lines = [tpl['intro'].format(**flavor), tpl['voice'], '']
    for key in tpl['order']:
        lines.extend(blocks[key])
        lines.append('')
    lines.append(tpl['close'].format(**flavor))
    return '\n'.join(lines).strip()


def valid_id(ident):
    if not ident.startswith('v-'):
        return False
    rest = ident[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def has_thousands_comma(text):
    for i in range(len(text) - 2):
        if text[i].isdigit() and text[i + 1] == ',' and text[i + 2].isdigit():
            return True
    return False


def check_row(row, word):
    if 'expected' in row:
        return 'expected'
    if row.get('sample_no') != SAMPLE_NO:
        return 'sample'
    if not valid_id(row.get('id', '')):
        return 'id'
    text = row.get('input')
    facts = row.get('facts')
    if not isinstance(text, str) or len(text) < 400:
        return 'input'
    if not all(ord(ch) < 128 for ch in text):
        return 'ascii'
    if has_thousands_comma(text):
        return 'comma'
    lowered = text.lower()
    for needle in (
        'work assignments',
        'performance',
        'capacity',
        'production schedule',
        'anticipated delay',
    ):
        if needle not in lowered:
            return 'coverage'
    if not isinstance(facts, dict) or list(facts.keys()) != ['workers', 'machines', 'jobs']:
        return 'facts'
    workers = facts['workers']
    machines = facts['machines']
    jobs = facts['jobs']
    if not workers or not machines or not jobs:
        return 'empty'
    seen_names = []
    for w in workers:
        if list(w.keys()) != ['worker_name', 'performance_pct']:
            return 'worker keys'
        name = w['worker_name']
        if not isinstance(name, str) or name.strip() == '' or name != name.strip():
            return 'worker name'
        if not has_phrase(text, name):
            return 'worker missing'
        perf = w['performance_pct']
        if not is_num(perf):
            return 'perf type'
        if not has_phrase(text, pct_text(perf, word)):
            return 'perf missing'
        seen_names.append(name)
    if len(set(seen_names)) != len(seen_names):
        return 'dup worker'
    seen_machines = []
    for m in machines:
        if list(m.keys()) != ['machine_id', 'capacity_per_hour', 'delay_minutes']:
            return 'machine keys'
        mid = m['machine_id']
        if not isinstance(mid, str) or mid.strip() == '' or mid != mid.strip():
            return 'machine id'
        if not has_phrase(text, mid):
            return 'machine missing'
        cap = m['capacity_per_hour']
        delay = m['delay_minutes']
        if not is_int(cap) or cap <= 0:
            return 'cap'
        if not is_int(delay) or delay < 0:
            return 'delay'
        if not has_number(text, str(cap)):
            return 'cap missing'
        if not has_number(text, str(delay)):
            return 'delay missing'
        seen_machines.append(mid)
    if len(set(seen_machines)) != len(seen_machines):
        return 'dup machine'
    seen_jobs = []
    known_w = set(seen_names)
    known_m = set(seen_machines)
    for j in jobs:
        if list(j.keys()) != ['job_id', 'machine_id', 'worker_name', 'quantity', 'due_hours']:
            return 'job keys'
        jid = j['job_id']
        mid = j['machine_id']
        name = j['worker_name']
        qty = j['quantity']
        due = j['due_hours']
        if not isinstance(jid, str) or jid.strip() == '' or jid != jid.strip():
            return 'job id'
        if not isinstance(mid, str) or not isinstance(name, str):
            return 'job link type'
        if mid not in known_m or name not in known_w:
            return 'job link'
        if not has_phrase(text, jid) or not has_phrase(text, mid) or not has_phrase(text, name):
            return 'job text'
        if not is_int(qty) or qty <= 0 or not is_int(due) or due <= 0:
            return 'job number'
        if not has_number(text, str(qty)) or not has_number(text, str(due)):
            return 'job number missing'
        seen_jobs.append(jid)
    if len(set(seen_jobs)) != len(seen_jobs):
        return 'dup job'
    return ''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args()
    if args.per_task < 0:
        sys.stderr.write('per-task must be >= 0\n')
        sys.exit(1)
    draws = Draws(str(args.seed))
    rows = []
    folded = []
    skeletons = []
    seen_ids = set()
    for i in range(args.per_task):
        built = build_case(draws, i)
        if built is None:
            sys.stderr.write('bad case\n')
            sys.exit(1)
        facts, reasons, flavor = built
        text = render(i, facts, reasons, flavor)
        ident = f'v-t408-{i:02d}'
        row = {
            'id': ident,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        }
        problem = check_row(row, flavor['word'])
        if problem:
            sys.stderr.write(problem + '\n')
            sys.exit(1)
        if ident in seen_ids:
            sys.stderr.write('duplicate id\n')
            sys.exit(1)
        seen_ids.add(ident)
        rows.append(row)
        folded.append(fold_ws(text))
        skeletons.append(digit_skeleton(text))
        skeletons.append(digit_skeleton(text.lower()))
    if len(set(folded)) != len(folded):
        sys.stderr.write('duplicate input\n')
        sys.exit(1)
    if args.per_task >= 2:
        # skeletons holds two entries per row; score each view separately
        half = len(rows)
        for offset in (0, 1):
            counts = {}
            for sk in skeletons[offset::2]:
                counts[sk] = counts.get(sk, 0) + 1
            most = max(counts.values()) if counts else 0
            if most * 2 > half:
                sys.stderr.write('wording not varied\n')
                sys.exit(1)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
