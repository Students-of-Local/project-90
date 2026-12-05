#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

# Blind rows for sample 1472. Choices come from sha256 of the seed and the row index.
SAMPLE_NO = 1472
NL = chr(10)
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'

YARDS = [
    'Cedar Yard',
    'Red Mesa Yard',
    'Iron Gate Yard',
    'Pine Bluff Yard',
    'West Fork Yard',
    'Quarry Yard',
    'North Basin Yard',
    'Summit Yard',
    'Brick Kiln Yard',
    'Copper Run Yard',
    'Ash Creek Yard',
    'Millrace Yard',
]

CUES = {
    'accident': ['accident', 'derailment', 'collision'],
    'unscheduled_stop': ['unscheduled stop', 'stopped', 'stop'],
    'delay': ['delay', 'delayed', 'late'],
}

COLORS = [
    'The west lead was full of hoppers.',
    'A light engine sat near the scale house.',
    'The switch was lined for the main.',
    'The clerk used blue ink on this page.',
    'Crew change occurred at the depot.',
    'No cars were kicked in this block.',
    'The hump tower window was open.',
    'Power for the job was a two unit set.',
    'The operator kept the carbon copy.',
    'A cut of boxcars sat on the east track.',
    'Fog sat on the river side of the yard.',
    'The night chief signed the book.',
]


def sha(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def hhmm(mins):
    return f'{mins // 60:02d}:{mins % 60:02d}'


def bounded(text, phrase):
    start = 0
    while True:
        j = text.find(phrase, start)
        if j < 0:
            return False
        before = text[j - 1] if j else ' '
        after_at = j + len(phrase)
        after = text[after_at] if after_at < len(text) else ' '
        if not (before.isalnum() or before == '_') and not (after.isalnum() or after == '_'):
            return True
        start = j + 1


def number_token(text, number):
    token = str(number)
    start = 0
    while True:
        j = text.find(token, start)
        if j < 0:
            return False
        before = text[j - 1] if j else ' '
        after_at = j + len(token)
        after = text[after_at] if after_at < len(text) else ' '
        if not before.isdigit() and not after.isdigit():
            return True
        start = j + 1


def foreign_cues(text, kind):
    low = text.lower()
    found = []
    for other, phrases in CUES.items():
        if other == kind:
            continue
        for phrase in phrases:
            if phrase in low:
                found.append(phrase)
    return found


def wording_key(text, lower=False):
    if lower:
        text = text.lower()
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append('0')
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(' ')
        else:
            out.append(text[i])
            i += 1
    return ''.join(out).strip()


def fold_key(text):
    return ' '.join(text.lower().split())


def nudge(value, used):
    cur = value % 1440
    for _ in range(1440):
        if cur not in used:
            return cur
        cur = (cur + 1) % 1440
    return None


def pick_clocks(d, train_num, year, month, day):
    sched = int.from_bytes(d[10:12], 'big') % 1440
    actual = int.from_bytes(d[12:14], 'big') % 1440
    dur0 = 12 + (d[7] % 48)
    base = int.from_bytes(d[8:10], 'big') % (1440 - 180)
    forbidden_static = {train_num, year, month, day}
    for step in range(160):
        dur = dur0 + step
        if dur >= 180 or dur in forbidden_static:
            continue
        start = base
        end = start + dur
        if end > 1439:
            continue
        sched_i = nudge(sched, {start, end})
        if sched_i is None:
            continue
        actual_i = nudge(actual, {start, end, sched_i})
        if actual_i is None:
            continue
        bits = set()
        for t in (start, end, sched_i, actual_i):
            bits.add(t // 60)
            bits.add(t % 60)
        if dur in bits:
            continue
        return dur, start, end, sched_i, actual_i
    dur = 47
    start = 8 * 60 + 5
    end = start + dur
    sched_i = 7 * 60 + 5
    actual_i = 9 * 60 + 11
    return dur, start, end, sched_i, actual_i


def valid_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def valid_hhmm(value):
    if len(value) != 5 or value[2] != ':':
        return False
    hh, mm = value[:2], value[3:]
    if not (hh.isdigit() and mm.isdigit()):
        return False
    hour, minute = int(hh), int(mm)
    return 0 <= hour <= 23 and 0 <= minute <= 59


def valid_date(value):
    if len(value) != 10 or value[4] != '-' or value[7] != '-':
        return False
    year, month, day = value[:4], value[5:7], value[8:]
    if not (year.isdigit() and month.isdigit() and day.isdigit()):
        return False
    mo, dd = int(month), int(day)
    return 1 <= mo <= 12 and 1 <= dd <= 28


def clock_minutes(value):
    return int(value[:2]) * 60 + int(value[3:])


def t_blotter(c):
    return f'''HARROW AND PINE RAILROAD
Yardmaster transfer blotter
Sheet {c['sheet']}

{c['duty']}
The yardmaster at {c['yard']} entered train {c['train_symbol']} on this blotter. The clerk copied a single movement off the train sheet. No other movement is written here. {c['color']} Blue ink was used. File the blotter with the shift book before the crew ties up. The carbon stays in the drawer.

Register line for the movement
Place {c['yard']} on the header
Symbol {c['train_symbol']} on the header
Day {c['date']} on the header
Class line reads {c['cue']} for this movement
Began {c['start_time']} on the clock
Cleared {c['end_time']} on the clock
Minutes {c['duration']} on the clock
Scheduled departure {c['scheduled']} on the card
Actual departure {c['actual']} on the card

The yardmaster signature follows this line.'''


def t_wheel(c):
    return f'''RED MESA SHORT LINE
Wheel report margin written out for the office
Sheet {c['sheet']}

{c['duty']}
This margin belongs to train {c['train_symbol']} working at {c['yard']} after the cars were counted. The head brakeman walked the north side. Air was good on the rear. {c['color']} The conductor asked the yard office to file this statement with the shift packet.

Margin entries
Wording in the margin names {c['cue']} for this movement
Calendar day {c['date']} as written in the margin
Actually departed {c['actual']} as written in the margin
Scheduled to depart {c['scheduled']} as written in the margin
Hold ended {c['end_time']} as written in the margin
Hold began {c['start_time']} as written in the margin
Elapsed minutes {c['duration']} as written in the margin
Job symbol {c['train_symbol']} as written in the margin
Work location {c['yard']} as written in the margin'''


def t_os(c):
    return f'''DIVISION DISPATCHER OFFICE
OS exception sheet
Sheet {c['sheet']}

{c['duty']}
OS for train {c['train_symbol']} was taken at {c['yard']} and read back to the operator. The operator logged the exchange in ink and sent the sheet upstairs with the morning mail. {c['color']} A restricting signal was showing when the train was ready to move.

OS columns in order
Train symbol {c['train_symbol']} from the OS
Location {c['yard']} from the OS
OS mark shows {c['cue']} for this movement
Scheduled departure {c['scheduled']} from the OS
Actual departure {c['actual']} from the OS
OS day {c['date']} from the OS
Start time {c['start_time']} from the OS
End time {c['end_time']} from the OS
Minute count {c['duration']} from the OS'''


def t_morning(c):
    return f'''TERMINAL SUPERINTENDENT MORNING PACKET
Routing slip from the on duty yardmaster
Sheet {c['sheet']}

{c['duty']}
Morning packet for train {c['train_symbol']} out of {c['yard']} is in the drawer. Cars on hand were a mix of loads and empties. The hump was idle during this block. A relief clerk checked the figures against the train sheet. {c['color']} The packet goes in the report drawer for review after the shift.

Routing cells
Day of record {c['date']} per the sheet
Sheet word is {c['cue']} for this movement
Minute total {c['duration']} per the sheet
Train {c['train_symbol']} per the sheet
Yard {c['yard']} per the sheet
Began at {c['start_time']} per the sheet
Ended at {c['end_time']} per the sheet
Actually departed {c['actual']} per the sheet
Scheduled to depart {c['scheduled']} per the sheet'''


def t_log(c):
    return f'''YARD DESK SHIFT LOG
Ink copy from the second shift
Sheet {c['sheet']}

{c['duty']}
Desk log entry covers train {c['train_symbol']} while it was at {c['yard']} on the north track. I copied this from the desk book after the crew tied up. The pin puller had gone home. A cut of gondolas sat nearby. {c['color']} Nothing else on the page concerns this train. The page corner carries the sheet letter only.

Log cells
Yard name {c['yard']} in the log
Log day {c['date']} in the log
Begin clock {c['start_time']} in the log
Finish clock {c['end_time']} in the log
Listed train {c['train_symbol']} in the log
Log names {c['cue']} for this movement
Actual departure {c['actual']} in the log
Scheduled departure {c['scheduled']} in the log
Span minutes {c['duration']} in the log'''


def t_shop(c):
    return f'''ROUNDHOUSE MECHANICAL DESK
Slip plus movement record
Sheet {c['sheet']}

{c['duty']}
Shop slip for train {c['train_symbol']} tied to {c['yard']} was initialed by the machinist. The lead unit stayed on the shop track while the crew waited with the cars. The brake test was signed on a separate card clipped behind this slip. {c['color']} The roundhouse foreman sent both papers to the yard office.

Slip cells
Slip names {c['cue']} for this movement
Train covered {c['train_symbol']} on the slip
Scheduled to depart {c['scheduled']} on the slip
Actually departed {c['actual']} on the slip
Yard of work {c['yard']} on the slip
Slip day {c['date']} on the slip
Whole minutes {c['duration']} on the slip
Opened {c['start_time']} on the slip
Closed {c['end_time']} on the slip'''


def t_ticket(c):
    return f'''QUARRY BELT
Crew time ticket
Sheet {c['sheet']}

{c['duty']}
Time ticket for train {c['train_symbol']} shows the work at {c['yard']} for this shift. The engineer and the conductor both signed. Lunch was taken on the locomotive. No personal injury block was filled. {c['color']} The ticket is the source the clerk uses when the office writes the report.

Ticket cells
Symbol {c['train_symbol']} from the ticket
Work day {c['date']} from the ticket
Ticket place {c['yard']} from the ticket
Clock from {c['start_time']} from the ticket
Clock to {c['end_time']} from the ticket
Minutes shown {c['duration']} from the ticket
Ticket names {c['cue']} for this movement
Scheduled to depart {c['scheduled']} from the ticket
Actually departed {c['actual']} from the ticket'''


def t_radio(c):
    return f'''YARD RADIO LOG
Fair copy of the channel
Sheet {c['sheet']}

{c['duty']}
Radio log for train {c['train_symbol']} working at {c['yard']} was written out fair. The utility man repeated each time on the radio and the operator wrote them in the log. Wind was light. Three tracks were open on the east side. {c['color']} This fair copy is what the conductor files with the division office.

Radio cells
Place worked {c['yard']} heard on the radio
Heard word names {c['cue']} for this movement
Actually departed {c['actual']} heard on the radio
Scheduled to depart {c['scheduled']} heard on the radio
Minutes on channel {c['duration']} heard on the radio
Log date {c['date']} heard on the radio
Train on radio {c['train_symbol']} heard on the radio
First mark {c['start_time']} heard on the radio
Last mark {c['end_time']} heard on the radio'''


def t_bulletin(c):
    return f'''DIVISION BULLETIN BOARD
Attachment for the crew board
Sheet {c['sheet']}

{c['duty']}
Bulletin item for train {c['train_symbol']} at {c['yard']} was posted for the crew. The bulletin clerk kept a carbon for the file. Power was a three unit set. The local chairman was not involved. {c['color']} File the carbon with the daily report set.

Bulletin cells
Bulletin day {c['date']} posted below
Subject train {c['train_symbol']} posted below
Opened at {c['start_time']} posted below
Bulletin names {c['cue']} for this movement
Board yard {c['yard']} posted below
Actually departed {c['actual']} posted below
Closed at {c['end_time']} posted below
Scheduled to depart {c['scheduled']} posted below
Minute total {c['duration']} posted below'''


def t_cover(c):
    return f'''DIVISION FILE COVER
Notes gathered for one report
Sheet {c['sheet']}

{c['duty']}
Cover notes for train {c['train_symbol']} at {c['yard']} sit in the division file. The crew was in the clear on the siding. The dispatcher held the lineup and the yardmaster wrote the times once the train had gone. {c['color']} Badge block is blank on purpose. This cover gathers the notes into one report for the file.

Cover cells
Minutes spanned {c['duration']} inside the cover
Cover names {c['cue']} for this movement
Through time {c['end_time']} inside the cover
From time {c['start_time']} inside the cover
Actually departed {c['actual']} inside the cover
Scheduled to depart {c['scheduled']} inside the cover
Train shown {c['train_symbol']} inside the cover
Cover day {c['date']} inside the cover
Yard named {c['yard']} inside the cover'''


TEMPLATES = [
    t_blotter,
    t_wheel,
    t_os,
    t_morning,
    t_log,
    t_shop,
    t_ticket,
    t_radio,
    t_bulletin,
    t_cover,
]


def build_row(seed, i, rot):
    d = sha(seed, i)
    order = ['accident', 'unscheduled_stop', 'delay']
    kind = order[(i + rot) % 3]
    phrases = CUES[kind]
    if i < 3:
        cue = phrases[0]
    else:
        cue = phrases[d[14] % len(phrases)]
    letter = LETTERS[d[0] % len(LETTERS)]
    train_num = 100 + int.from_bytes(d[1:3], 'big') % 900
    symbol = f'{letter}-{train_num}'
    yard = YARDS[d[3] % len(YARDS)]
    year = 2024 + (d[4] % 3)
    month = 1 + (d[5] % 12)
    day = 1 + (d[6] % 28)
    date = f'{year:04d}-{month:02d}-{day:02d}'
    dur, start, end, sched, actual = pick_clocks(d, train_num, year, month, day)
    if i % 2 == 0:
        duty = f'Purpose of this slip: document the {cue} on the shift.'
    else:
        duty = f'Purpose of this packet: prepare the report of the {cue} for the division file.'
    ctx = {
        'sheet': LETTERS[d[16] % len(LETTERS)],
        'duty': duty,
        'yard': yard,
        'train_symbol': symbol,
        'date': date,
        'cue': cue,
        'start_time': hhmm(start),
        'end_time': hhmm(end),
        'duration': dur,
        'scheduled': hhmm(sched),
        'actual': hhmm(actual),
        'color': COLORS[d[15] % len(COLORS)],
    }
    text = TEMPLATES[i % len(TEMPLATES)](ctx).strip()
    facts = {
        'incident': {
            'kind': kind,
            'yard': yard,
            'train_symbol': symbol,
            'date': date,
            'start_time': ctx['start_time'],
            'end_time': ctx['end_time'],
            'duration_minutes': dur,
            'scheduled_departure': ctx['scheduled'],
            'actual_departure': ctx['actual'],
        }
    }
    tag = sha(seed, 5000 + i)[:3].hex()
    return {
        'id': f'v-{tag}-{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def build_rows(seed, n):
    rot = sha(seed, 0)[31] % 3
    return [build_row(seed, i, rot) for i in range(n)]


def validate(rows, n):
    problems = []
    if len(rows) != n:
        problems.append('row count')
    ids = []
    folds = []
    words = []
    words_l = []
    kinds = []
    incident_keys = [
        'kind',
        'yard',
        'train_symbol',
        'date',
        'start_time',
        'end_time',
        'duration_minutes',
        'scheduled_departure',
        'actual_departure',
    ]
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            problems.append('row keys')
            continue
        if 'expected' in row:
            problems.append('expected present')
        if row['sample_no'] != SAMPLE_NO or type(row['sample_no']) is not int:
            problems.append('sample_no')
        if not valid_id(row['id']):
            problems.append('id ' + row['id'])
        ids.append(row['id'])
        text = row['input']
        if type(text) is not str or not text.strip():
            problems.append('empty input')
            continue
        folds.append(fold_key(text))
        words.append(wording_key(text))
        words_l.append(wording_key(text, True))
        facts = row['facts']
        if set(facts) != {'incident'}:
            problems.append('facts keys')
            continue
        inc = facts['incident']
        if set(inc) != set(incident_keys):
            problems.append('incident keys')
            continue
        kind = inc['kind']
        kinds.append(kind)
        if kind not in CUES:
            problems.append('kind')
        for key in ('yard', 'train_symbol', 'date', 'start_time', 'end_time', 'scheduled_departure', 'actual_departure'):
            value = inc[key]
            if type(value) is not str or not value.strip():
                problems.append('blank ' + key)
            elif not bounded(text, value):
                problems.append('unstated ' + key)
        dur = inc['duration_minutes']
        if type(dur) is not int:
            problems.append('duration type')
        elif not number_token(text, dur):
            problems.append('unstated duration')
        if not valid_date(inc['date']):
            problems.append('date format')
        clocks = [
            inc['start_time'],
            inc['end_time'],
            inc['scheduled_departure'],
            inc['actual_departure'],
        ]
        if not all(valid_hhmm(item) for item in clocks):
            problems.append('time format')
        elif len(set(clocks)) != 4:
            problems.append('clocks not distinct')
        elif clock_minutes(inc['end_time']) - clock_minutes(inc['start_time']) != dur:
            problems.append('duration mismatch')
        cue_hit = False
        for phrase in CUES.get(kind, []):
            if bounded(text, phrase):
                cue_hit = True
                break
        if not cue_hit:
            problems.append('cue missing')
        bad = foreign_cues(text, kind)
        if bad:
            problems.append('foreign cue')
    if len(set(ids)) != len(ids):
        problems.append('duplicate id')
    if len(set(folds)) != len(folds):
        problems.append('duplicate input')
    for group in (words, words_l):
        counts = {}
        for item in group:
            counts[item] = counts.get(item, 0) + 1
        for count in counts.values():
            if count * 2 > n:
                problems.append('wording variety')
                break
    if n >= 2 and len(set(kinds)) < 2:
        problems.append('enum variety')
    if n >= 3:
        blob = NL.join(row['input'] for row in rows)
        for phrase in ('document', 'prepare', 'report', 'accident', 'unscheduled stop', 'delay'):
            if phrase not in blob:
                problems.append('coverage ' + phrase)
        if len(set(kinds)) < 3:
            problems.append('kind coverage')
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args(argv)
    if args.per_task < 1:
        sys.stderr.write('per-task must be positive' + NL)
        return 1
    rows = build_rows(args.seed, args.per_task)
    problems = validate(rows, args.per_task)
    if problems:
        sys.stderr.write(NL.join(problems) + NL)
        return 1
    for row in rows:
        sys.stdout.write(json.dumps(row) + NL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
