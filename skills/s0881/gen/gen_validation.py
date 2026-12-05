import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 881

ROUTINE = (
    'patrol_completed',
    'visitor_logged',
    'delivery_received',
    'gate_check',
)

CUES = {
    'patrol_completed': ('patrol completed', 'rounds done', 'walked the perimeter'),
    'visitor_logged': ('visitor signed in', 'visitor badge issued'),
    'delivery_received': ('delivery received', 'truck checked in'),
    'gate_check': ('gate locked', 'door secured', 'lock check done'),
    'equipment_damage': ('equipment damaged', 'camera broken', 'forklift damaged'),
    'property_damage': ('window broken', 'fence damaged', 'graffiti found'),
    'theft': ('theft', 'stolen', 'items missing'),
    'unauthorized_person': ('unauthorized person', 'trespasser', 'no badge, not on list'),
    'unusual_occurrence': ('unusual', 'alarm triggered, no cause found', 'strange noise reported'),
}

POLICE = {
    'yes': ('police called', 'police notified'),
    'no': ('police not called', 'no police contact'),
}

ROW_EVENTS = (
    ('patrol_completed', 'visitor_logged', 'gate_check', 'equipment_damage'),
    ('delivery_received', 'gate_check', 'patrol_completed', 'visitor_logged'),
    ('patrol_completed', 'visitor_logged', 'theft'),
    ('delivery_received', 'gate_check', 'unauthorized_person'),
    ('patrol_completed', 'delivery_received', 'visitor_logged', 'unusual_occurrence'),
    ('gate_check', 'equipment_damage', 'theft', 'patrol_completed'),
    ('visitor_logged', 'property_damage', 'unauthorized_person', 'delivery_received'),
    ('patrol_completed', 'unusual_occurrence', 'equipment_damage', 'gate_check'),
    (
        'patrol_completed',
        'visitor_logged',
        'delivery_received',
        'gate_check',
        'patrol_completed',
        'visitor_logged',
        'delivery_received',
        'gate_check',
        'patrol_completed',
        'visitor_logged',
        'delivery_received',
        'property_damage',
    ),
    (
        'gate_check',
        'property_damage',
        'equipment_damage',
        'theft',
        'unauthorized_person',
        'unusual_occurrence',
    ),
)

SITES = (
    'Northline Cold Storage',
    'Pellam Civic Garage',
    'Orchard Medical Plaza',
    'Westbrook Lumber Yard',
    'Cedar Ridge Apartments',
    'Lantern Glass Works',
    'Millpond Transit Barn',
    'Sable Court Offices',
    'Redoak Farmers Market',
    'Vesper Print Hall',
    'Kestrel Pump Station',
    'Brighton Mail Annex',
    'Holloway Grain Elevator',
    'Marlow Tennis Club',
    'Ivy Street Archive',
    'Quarry Road Depot',
)

OFFICERS = (
    'Helen Cho',
    'Marcus Adeyemi',
    'Priya Nandakumar',
    'Owen Blake',
    'Rosa Delgado',
    'Calvin Holt',
    'Naomi Berger',
    'Felix Okonkwo',
    'Irene Pavel',
    'Jonah Ellis',
    'Clara Voss',
    'Andre Solomon',
    'Mina Farouk',
    'Brett Callahan',
    'Sophie March',
    'Luis Ortega',
)

LOCATIONS = (
    'Loading Dock B',
    'Main Gate',
    'Warehouse 2',
    'Parking Lot C',
    'Office Annex',
    'Perimeter Fence',
    'Reception',
    'Boiler Room',
    'Roof Access',
    'South Stair',
    'Tool Cage',
    'Lobby Desk',
    'Fuel Island',
    'Server Closet',
    'East Yard',
    'North Stair',
    'Bike Cage',
    'Mail Room',
    'Generator Pad',
    'West Corridor',
    'Pump Gallery',
    'Visitor Lot',
    'Guard Shack',
    'Freight Platform',
)

LINE_TEMPLATES = (
    '{time} While at {loc} during the pass I noted {cue}. {police}.',
    '{time} {cue} over by {loc} and then {police}.',
    '{time} Radio from {loc} reported {cue}. Desk added {police}.',
    '{time} Passed {loc} where {cue}. Book entry says {police}.',
    '{time} Post note for {loc} states {cue}. Follow up reads {police}.',
    '{time} {police} after leaving {loc} where {cue}.',
    '{time} On the {loc} round the note is {cue}. Dispatch copy {police}.',
    '{time} Stood at {loc} when {cue}. The card shows {police}.',
    '{time} Checked {loc} and wrote {cue}. Margin mark {police}.',
    '{time} {cue} while at {loc} and closing words {police}.',
)

COLOR = (
    'Rain stayed off the pavement and the lights were on.',
    'Static was light and every call was readable.',
    'I am sending this before I leave the shack.',
    'The oncoming watch has the keys in hand.',
    'The page was pulled from the blotter pad.',
    'The form under these notes is still empty.',
    'The drawer is the one by the kettle.',
    'The clip is on the top left of the packet.',
    'The chain on the book is the short one.',
    'The recording sat in the outbox.',
)

TAILS = (
    'Nothing in these lines was copied onto the finished report yet.',
    'Spelling left as spoken.',
    'Times taken from the shack radio.',
    'Next watch has not initialed this.',
    'Ink smudged but every line is still readable.',
    'These notes stay with the post copies.',
    'A formal report still has to be written from this.',
    'No supervisor markup on the page.',
    'The carbon under-sheet was blank.',
    'Held for the morning clerk.',
)

CLOSERS = (
    'Filed under the day tab.',
    'Left beside the key board.',
    'Pinned above the desk.',
    'Set under the clipboard.',
)


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def u32(seed, n):
    return int.from_bytes(digest(seed, n)[:4], 'big')


def shuffled(seed, tag, pool):
    items = list(pool)
    j = len(items) - 1
    while j > 0:
        swap = u32(seed, tag + '-' + str(j)) % (j + 1)
        items[j], items[swap] = items[swap], items[j]
        j -= 1
    return items


def events_for(i):
    if i < len(ROW_EVENTS):
        return ROW_EVENTS[i]
    routine = ('patrol_completed', 'visitor_logged', 'delivery_received', 'gate_check')
    irreg = (
        'equipment_damage',
        'property_damage',
        'theft',
        'unauthorized_person',
        'unusual_occurrence',
    )
    return (routine[i % 4], irreg[i % 5], routine[(i + 2) % 4])


def police_value(event, i, j):
    if event in ROUTINE:
        return 'no'
    if (i + j) % 2 == 0:
        return 'yes'
    return 'no'


def times_for(seed, i, count):
    h = digest(seed, 'times-' + str(i))
    if i % 10 == 2:
        hh = 23
        mm = 10 + (h[0] % 40)
    elif i % 10 == 9:
        hh = 0
        mm = h[1] % 40
    else:
        hh = h[0] % 16
        mm = h[1] % 60
    out = []
    j = 0
    while j < count:
        out.append(f'{hh:02d}:{mm:02d}')
        step = 20 + (h[(j + 2) % len(h)] % 40)
        mm += step
        hh = (hh + (mm // 60)) % 24
        mm = mm % 60
        j += 1
    return out


def header_for(style, site, officer, date):
    if style == 0:
        return 'Handwritten night pages kept at ' + site + '. ' + officer + ' filled them during the shift of ' + date + '.'
    if style == 1:
        return 'Radio log copied down for ' + date + '. ' + officer + ' was the voice on post at ' + site + '.'
    if style == 2:
        return 'To the supervisor,' + NL + NL + 'Raw notes from ' + officer + ' before the daily report is typed. The post was ' + site + ' and the shift date is ' + date + '.'
    if style == 3:
        return 'Pass-down for the oncoming watch. Left by ' + officer + ' at ' + site + ' covering ' + date + '.'
    if style == 4:
        return 'Activity blotter written by ' + officer + '. The day at the top of the page is ' + date + '. Worked at ' + site + '.'
    if style == 5:
        return 'Continuation sheet of field notes, the report form still blank. Notes from the shift of ' + date + ' by ' + officer + ' at ' + site + '.'
    if style == 6:
        return 'Watch journal. ' + officer + ' jotted the watch in order after a full watch at ' + site + ' on ' + date + '.'
    if style == 7:
        return 'Scratch notes clipped to a blank report form for ' + site + '. ' + officer + ' set them aside on ' + date + '.'
    if style == 8:
        return 'Building log longhand from the pedestal book at ' + site + '. The hand is ' + officer + ' on the page for ' + date + '.'
    return 'Voice memo transcript spoken by ' + officer + ' about ' + site + ' for the shift of ' + date + '.'


def footer_for(style):
    footers = (
        'Notebook closed and left on the podium.',
        'Base closed the log after the last call.',
        'Please drop this into the report folder.',
        'Keys hung on the board after the last line.',
        'Blotter slid back into the slot.',
        'No further lines on this sheet.',
        'Journal returned to the drawer.',
        'Packet stayed in the inbox for the formal writeup.',
        'Book chained back to the pedestal.',
        'End of the recording.',
    )
    return footers[style]


def appears(text, phrase):
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        end = found + len(phrase)
        left = found == 0 or not (text[found - 1].isalnum() or text[found - 1] == '_')
        right = end == len(text) or not (text[end].isalnum() or text[end] == '_')
        if left and right:
            return True
        start = found + 1


def time_at_line_start(text, stamp):
    needle = NL + stamp + ' '
    if needle in text:
        return True
    return text.startswith(stamp + ' ')


def build_input(style, site, officer, date, lines, tail, closer):
    sep = NL + NL if style in (0, 4, 7) else NL
    if style in (0, 8) and len(lines) >= 2:
        cut = len(lines) // 2
        if style == 0:
            title_a = 'Open of watch'
            title_b = 'Rest of watch'
        else:
            title_a = 'Page one'
            title_b = 'Page two'
        body = title_a + NL + sep.join(lines[:cut]) + NL + NL + title_b + NL + sep.join(lines[cut:])
    else:
        body = sep.join(lines)
    parts = (
        header_for(style, site, officer, date),
        COLOR[style],
        '',
        body,
        footer_for(style),
        'Left in the book by ' + officer + '.',
        tail + ' ' + closer,
    )
    return NL.join(parts)


def build_row(seed, i):
    events = events_for(i)
    style = i % 10
    site = SITES[(u32(seed, 'site-shift') + i) % len(SITES)]
    officer = OFFICERS[(u32(seed, 'officer-shift') + i * 3) % len(OFFICERS)]
    hd = digest(seed, 'date-' + str(i))
    year = 2024 + (hd[0] % 3)
    month = 1 + (hd[1] % 12)
    day = 1 + (hd[2] % 28)
    date = f'{year:04d}-{month:02d}-{day:02d}'
    locs = shuffled(seed, 'loc-' + str(i), LOCATIONS)[:len(events)]
    times = times_for(seed, i, len(events))
    template = LINE_TEMPLATES[style]
    entries = []
    lines = []
    j = 0
    while j < len(events):
        event = events[j]
        cue = CUES[event][u32(seed, 'cue-' + str(i) + '-' + str(j)) % len(CUES[event])]
        pol = police_value(event, i, j)
        pcue = POLICE[pol][u32(seed, 'pol-' + str(i) + '-' + str(j)) % len(POLICE[pol])]
        entries.append({
            'time': times[j],
            'location': locs[j],
            'event': event,
            'police_notified': pol,
        })
        lines.append(template.format(time=times[j], loc=locs[j], cue=cue, police=pcue))
        j += 1
    tail = TAILS[i % len(TAILS)]
    closer = CLOSERS[u32(seed, 'close-' + str(i)) % len(CLOSERS)]
    text = build_input(style, site, officer, date, lines, tail, closer)
    return {
        'id': f'v-t881-{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {
            'site': site,
            'officer': officer,
            'shift_date': date,
            'entries': entries,
        },
    }


def fold_digits(text):
    chars = []
    in_digits = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                chars.append('0')
                in_digits = True
        else:
            in_digits = False
            chars.append(ch)
    return ' '.join(''.join(chars).split())


def ws_case(text):
    return ' '.join(text.lower().split())


def id_ok(value):
    if len(value) < 3 or not value.startswith('v-'):
        return False
    rest = value[2:]
    if len(rest) < 1 or len(rest) > 40:
        return False
    i = 0
    while i < len(rest):
        ch = rest[i]
        if not (ch.isalnum() or ch == '-'):
            return False
        i += 1
    return True


def assert_row(row, text_seen, shape_counts):
    if 'expected' in row:
        raise SystemExit(1)
    facts = row['facts']
    text = row['input']
    if row['sample_no'] != SAMPLE_NO:
        raise SystemExit(1)
    if not appears(text, facts['site']) or facts['site'].strip() == '':
        raise SystemExit(1)
    if not appears(text, facts['officer']) or facts['officer'].strip() == '':
        raise SystemExit(1)
    if not appears(text, facts['shift_date']):
        raise SystemExit(1)
    if not facts['entries']:
        raise SystemExit(1)
    for entry in facts['entries']:
        if entry['location'].strip() == '' or entry['time'].strip() == '':
            raise SystemExit(1)
        if not appears(text, entry['time']) or not time_at_line_start(text, entry['time']):
            raise SystemExit(1)
        if not appears(text, entry['location']):
            raise SystemExit(1)
        cue_ok = False
        for cue in CUES[entry['event']]:
            if appears(text, cue):
                cue_ok = True
        if not cue_ok:
            raise SystemExit(1)
        pol_ok = False
        for cue in POLICE[entry['police_notified']]:
            if appears(text, cue):
                pol_ok = True
        if not pol_ok:
            raise SystemExit(1)
    key = ws_case(text)
    if key in text_seen:
        raise SystemExit(1)
    text_seen.add(key)
    shape = fold_digits(text)
    shape_counts[shape] = shape_counts.get(shape, 0) + 1


def generate(seed, n):
    rows = []
    text_seen = set()
    shape_counts = {}
    ids = set()
    i = 0
    while i < n:
        row = build_row(seed, i)
        if row['id'] in ids or not id_ok(row['id']):
            raise SystemExit(1)
        ids.add(row['id'])
        assert_row(row, text_seen, shape_counts)
        rows.append(row)
        i += 1
    for count in shape_counts.values():
        if n >= 2 and count * 2 > n:
            raise SystemExit(1)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    rows = generate(args.seed, args.per_task)
    i = 0
    while i < len(rows):
        sys.stdout.write(json.dumps(rows[i], ensure_ascii=True) + NL)
        i += 1


if __name__ == '__main__':
    main()
