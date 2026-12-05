#!/usr/bin/env python3
# Blind validation cases for security-guard daily activity logs.
import argparse
import datetime
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 881

COUNTS = (3, 4, 6, 5, 8, 3, 14, 7, 10, 9)
NIGHT_INDEXES = (0, 3, 6, 8)

ROUTINE = ('patrol_round', 'visitor_log', 'system_check')
IRREG = (
    'equipment_damage',
    'property_damage',
    'theft',
    'unauthorized_person',
    'unusual_occurrence',
)
ALL_CATS = ROUTINE + IRREG

CUES = {
    'patrol_round': ('PATROL', 'rounds completed', 'perimeter walk'),
    'visitor_log': ('VISITOR', 'sign-in', 'delivery received'),
    'system_check': ('CHECK', 'alarm test', 'doors locked and secured'),
    'equipment_damage': ('EQUIP DMG', 'equipment damaged', 'device broken'),
    'property_damage': ('PROP DMG', 'property damaged', 'vandalism'),
    'theft': ('THEFT', 'stolen', 'items missing'),
    'unauthorized_person': ('TRESPASS', 'unauthorized person', 'no badge'),
    'unusual_occurrence': ('UNUSUAL', 'unexplained', 'strange noise'),
}

ACTION_CUES = {
    'none': ('no action', 'none', 'n/a'),
    'supervisor_notified': ('supervisor notified', 'called supervisor'),
    'police_called': ('police called', 'PD called'),
    'facilities_called': ('facilities called', 'maintenance called'),
}

ACTION_BY_CAT = {
    'equipment_damage': ('facilities_called', 'supervisor_notified', 'facilities_called', 'none'),
    'property_damage': ('facilities_called', 'police_called', 'supervisor_notified', 'facilities_called'),
    'theft': ('police_called', 'supervisor_notified', 'police_called', 'supervisor_notified'),
    'unauthorized_person': ('police_called', 'supervisor_notified', 'police_called', 'none'),
    'unusual_occurrence': ('supervisor_notified', 'none', 'facilities_called', 'supervisor_notified'),
}

LOSS = {
    'equipment_damage': (240.5, 875, 1490.5, 860, 3200, 510.5),
    'property_damage': (450, 12800.5, 90.5, 2100, 640, 3300.5),
    'theft': (1800, 4500, 275.5, 9600, 725, 1500.5),
    'unauthorized_person': (0, 0, 425, 0, 980, 0),
    'unusual_occurrence': (0, 200.5, 0, 310, 0, 640.5),
}

SITES = (
    'Harbor Supply Co',
    'Quillon Depot',
    'Westline Cold Storage',
    'Bramble Municipal Yard',
    'North Pier Warehousing',
    'Cedar Annex Clinic',
    'Ironwood Freight Terminal',
    'Larkspur Event Hall',
    'Millrace Water Plant',
    'Sable Ridge Archives',
    'Copper Lantern Hotel',
    'Fairmeadow Annex',
    'Redoak Distribution',
    'Glasshouse Nursery',
    'Pinion County Garage',
    'Brightwater Pump Station',
    'Lowveld Data Loft',
    'Marrow Street Armory',
    'Tanager Labs Receiving',
    'Ostler Grain Elevator',
)

OFFICERS = (
    'Dana Whitfield',
    'Marcus Odell',
    'Helen Cho',
    'Patrick Reeve',
    'Sandra Molina',
    'Chris Adelman',
    'Ruth Keller',
    'Owen Briggs',
    'Naomi Feldman',
    'Luis Ortega',
    'Bethany Crowe',
    'Howard Lin',
    'Grace Petrov',
    'Simon Adler',
    'Carla Nguyen',
    'Felix Hart',
    'Irene Sokolov',
    'Jamal Preston',
    'Wendy Blake',
    'Paul Eisenberg',
)

LOCATIONS = (
    'Main Gate',
    'Dock 4',
    'Lobby',
    'Server Closet',
    'Gate 1',
    'Front Desk',
    'Loading Bay',
    'North Fence',
    'Roof Stair',
    'Cage Yard',
    'Parking Row C',
    'Mechanical Room',
    'East Vestibule',
    'Fuel Island',
    'Records Cage',
    'Camera Loft',
    'Sally Port',
    'Break Room',
    'Generator Pad',
    'West Apron',
    'Tool Crib',
    'Mail Slot',
)

NOTES = {
    'patrol_round': (
        'Lot and fence line quiet, gates closed',
        'Interior corridors clear on this pass',
        'Roof access and stairwells clear',
        'Parking rows quiet, lamps working',
        'Loading apron clear, trailers sealed',
        'South lot empty, cones stacked by the wall',
        'Warehouse aisles empty on this pass',
        'Office wing quiet, blinds down',
    ),
    'visitor_log': (
        'Vendor pass issued for a one-hour window',
        'Courier signed the book and left a parcel',
        'Contractor escorted to the boiler room',
        'Guest waited in the foyer until pickup',
        'Parts driver logged at the window',
        'Inspector admitted for the boiler review',
        'Cleaner crew waved through after hours',
        'Food tray drop left at the counter for staff',
    ),
    'system_check': (
        'Panel lamps green after the weekly trial',
        'Camera feeds cycling, no blank screens',
        'Mag locks held on the office suite',
        'Rover answered the radio on the first call',
        'Sprinkler valves aligned with the chart',
        'Generator started and shut down on schedule',
        'Inner doors held shut on the magnet',
        'Fence sensors quiet across every zone',
    ),
    'equipment_damage': (
        'Card reader housing split at the seam',
        'Cart mirror hanging by the wire',
        'Handheld radio soaked after the leak',
        'Gate motor housing dented inward',
        'Scanner cradle cracked across the top',
        'Pump keypad dark and unresponsive',
        'Eyewash station cap snapped off',
        'Lift control pendant cord pulled loose',
    ),
    'property_damage': (
        'South window pane shattered by a rock',
        'Fence fabric cut near the corner post',
        'Drywall hole beside the stair door',
        'Paint thrown on the roll-up door',
        'Bollard knocked loose at the drive',
        'Ceiling tile smashed over the corridor',
        'Gutter bent above the staff entrance',
        'Brick chipped along the west wall',
    ),
    'theft': (
        'Two pallet jacks gone from the cage',
        'Laptop gone from the charging cart',
        'Copper spools removed from the locked bin',
        'Cash box empty and the lid pried up',
        'Uniform shirts gone from the locker row',
        'Cordless drills gone from the tool wall',
        'A case of lamps removed from storage',
        'Fuel can gone from the caged rack',
    ),
    'unauthorized_person': (
        'Man in the stairwell had no site credential',
        'Person found sleeping in a parked cab',
        'Individual followed a forklift through the bay',
        'Woman in the records aisle refused to stop',
        'Unknown male left when asked for a pass',
        'Teen on a bicycle inside the yard fence',
        'Someone hiding behind the recycle bins',
        'A jogger cutting through the truck court',
    ),
    'unusual_occurrence': (
        'Humming from the empty bay for a long stretch',
        'Lights flickered in a pattern along the hall',
        'Dog running the interior aisle, owner unknown',
        'Water on the floor with no pipe nearby',
        'Burning odor near the unused office',
        'A single horn sounded from the vacant dock',
        'Cold air pouring from a closed vent',
        'Shadows moving in the unlit mezzanine',
    ),
}

COLORS = (
    'The lot lights were on and the wind was light.',
    'Rain left the apron damp before the watch began.',
    'Fog sat low before the keys changed hands.',
    'The building was quiet when the keys were taken.',
    'A freight train passed on the far track early on.',
    'The boiler room was warm and the halls were cool.',
    'Snow was piled along the outer curb.',
    'Overhead lamps buzzed but stayed lit.',
    'A locked trailer sat outside the yard.',
    'The river side of the property was calm.',
)

FOLDERS = (
    'Northbook',
    'Redfolder',
    'Grayclip',
    'Oaksheet',
    'Bellpage',
    'Pondbook',
    'Hillfolder',
    'Lanecard',
    'Stonepage',
    'Wellbook',
)

NIGHT_STARTS = ('18:00', '19:15', '22:30', '23:45', '00:30', '03:15')
DAY_STARTS = ('05:00', '06:30', '07:00', '08:15', '13:00', '14:45', '16:20')
SEPS = ('', '...', '***', '----', '____', '>>>', '===', '###', '~~~', '+++')
ENDS = (
    'End of blotter.',
    'End of notes.',
    'End of transcript.',
    'End of continuation.',
    'End of journal.',
    'End of packet.',
    'End of handover.',
    'End of ledger.',
    'End of slips.',
    'End of stack.',
)


class Draw(object):
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def draw(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], 'big')


def shuffled(draw, seq):
    items = list(seq)
    i = len(items) - 1
    while i > 0:
        j = draw.draw() % (i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def as_number(amount):
    value = float(amount)
    if value.is_integer():
        return int(value)
    return value


def money(amount, style):
    whole = float(amount).is_integer()
    if whole:
        iv = int(amount)
        forms = (
            f'${iv:,}.00',
            f'{iv}.00',
            f'USD {iv}.00',
            str(iv),
            f'${iv}',
            f'{iv:,}',
            f'{iv}.00',
            f'${iv:,}',
            f'USD {iv:,}',
            f'{iv}.00',
        )
        return forms[style]
    forms = (
        f'${amount:,.2f}',
        f'{amount:.2f}',
        f'USD {amount:,.2f}',
        f'{amount:.1f}',
        f'${amount:.2f}',
        f'{amount:,.2f}',
        f'{amount:.2f}',
        f'${amount:,.2f}',
        f'USD {amount:,.2f}',
        f'{amount:.2f}',
    )
    return forms[style]


def categories_for(index, count):
    cats = [
        ROUTINE[index % 3],
        IRREG[index % 5],
        ROUTINE[(index + 1) % 3],
    ]
    for cat in ALL_CATS:
        if len(cats) >= count:
            break
        if cat not in cats:
            cats.append(cat)
    while len(cats) < count:
        options = [cat for cat in ALL_CATS if cats.count(cat) < 3]
        cats.append(options[(index + len(cats)) % len(options)])
    return cats


def build_plan(index, count, salt):
    cats = categories_for(index, count)
    plan = []
    nth_irreg = 0
    for cat in cats:
        if cat in ROUTINE:
            action = 'none'
            loss = 0
        else:
            action = ACTION_BY_CAT[cat][(index + nth_irreg) % 4]
            loss = LOSS[cat][(index + nth_irreg) % len(LOSS[cat])]
            nth_irreg += 1
        cue = CUES[cat][(index + len(plan) + salt) % len(CUES[cat])]
        act_cue = ACTION_CUES[action][(index + len(plan) + salt) % len(ACTION_CUES[action])]
        plan.append({
            'category': cat,
            'action': action,
            'loss': loss,
            'cue': cue,
            'act': act_cue,
        })
    return plan


def make_shift_date(draw, index):
    year = 2024 + (draw.draw() % 3)
    month = 1 + (draw.draw() % 12)
    day = 1 + (draw.draw() % 28)
    if index % 10 == 2:
        return datetime.date(2024, 2, 29).isoformat()
    if index % 10 == 5:
        return datetime.date(year, 1, 1).isoformat()
    if index % 10 == 7:
        return datetime.date(year, 12, 31).isoformat()
    return datetime.date(year, month, day).isoformat()


def parse_hhmm(text):
    hour, minute = text.split(':')
    return int(hour) * 60 + int(minute)


def to_hhmm(start_min, offset):
    total = (start_min + offset) % (24 * 60)
    hour = total // 60
    minute = total % 60
    return f'{hour:02d}:{minute:02d}'


def pick_offsets(draw, count, night):
    late = 505 if night else 175
    pool = [minute for minute in range(15, 721, 5) if minute not in (25, 175, 505)]
    deck = shuffled(draw, pool)
    chosen = [25, late]
    cursor = 0
    while len(chosen) < count:
        chosen.append(deck[cursor])
        cursor += 1
    chosen.sort()
    return chosen


def header_0(site, officer, shift_date, shift_start, color, folder, watch_line):
    return NL.join((
        site,
        f'Blotter kept for the typed daily report. File {folder}.',
        color,
        watch_line,
        'Prepared by',
        officer,
        f'Watch date {shift_date}. Began {shift_start}.',
    ))


def header_1(site, officer, shift_date, shift_start, color, folder, watch_line):
    return NL.join((
        'RAW WATCH NOTES',
        site,
        'Message from',
        officer,
        color,
        f'I came on {shift_start} dated {shift_date}.',
        'Please type the daily report from these scratch lines.',
        watch_line,
        f'Folder {folder}.',
    ))


def header_2(site, officer, shift_date, shift_start, color, folder, watch_line):
    return NL.join((
        'DESK CHANNEL TRANSCRIPT',
        officer,
        'Desk copy by the person named above.',
        site,
        color,
        f'Channel opened {shift_date} at {shift_start}.',
        'This transcript feeds the written daily report.',
        watch_line,
        f'Folder {folder}.',
    ))


def header_3(site, officer, shift_date, shift_start, color, folder, watch_line):
    return NL.join((
        'CONTINUATION PAGE',
        f'Calendar day {shift_date}.',
        site,
        'Continuation signed by',
        officer,
        f'Duty start {shift_start}.',
        'Carry this page to the person who types the daily report.',
        color,
        watch_line,
        f'Folder {folder}.',
    ))


def header_4(site, officer, shift_date, shift_start, color, folder, watch_line):
    return NL.join((
        'SCRATCH JOURNAL',
        watch_line,
        f'Watch began {shift_start} on {shift_date}.',
        'Name on the book',
        officer,
        color,
        site,
        f'Folder {folder}.',
        'The typist builds the daily report from this journal.',
    ))


def header_5(site, officer, shift_date, shift_start, color, folder, watch_line):
    return NL.join((
        site,
        'SCENE PACKET',
        f'The watch bears date {shift_date} and opened {shift_start}.',
        'Author',
        officer,
        color,
        watch_line,
        'Hold this packet beside the daily report file.',
        f'Folder {folder}.',
    ))


def header_6(site, officer, shift_date, shift_start, color, folder, watch_line):
    return NL.join((
        'HANDOVER BOOK',
        officer,
        f'Leaving the book for {shift_date} which began {shift_start}.',
        site,
        color,
        watch_line,
        'The incoming guard types the daily report from this book.',
        f'Folder {folder}.',
    ))


def header_7(site, officer, shift_date, shift_start, color, folder, watch_line):
    return NL.join((
        'LOSS LEDGER COPY',
        f'Page date {shift_date}.',
        f'First hour {shift_start}.',
        site,
        'Ledger lines copied by',
        officer,
        color,
        watch_line,
        'Copy these ledger lines into the daily report.',
        f'Folder {folder}.',
    ))


def header_8(site, officer, shift_date, shift_start, color, folder, watch_line):
    return NL.join((
        officer,
        site,
        'CALL SLIP STACK',
        f'Slips are for {shift_date}, shift open {shift_start}.',
        color,
        watch_line,
        'These slips are the source for the daily report.',
        f'Folder {folder}.',
    ))


def header_9(site, officer, shift_date, shift_start, color, folder, watch_line):
    return NL.join((
        'END OF WATCH STACK',
        site,
        officer,
        f'Stack date {shift_date}.',
        f'Start hour {shift_start}.',
        color,
        watch_line,
        'Stack these notes under the daily report draft.',
        f'Folder {folder}.',
    ))


def block_0(entry):
    time = entry['time']
    location = entry['location']
    cue = entry['cue']
    note = entry['note']
    loss = entry['loss']
    act = entry['act']
    return NL.join((
        f'{time} | {location} | {cue}',
        note,
        f'Estimate {loss} | step {act}',
    ))


def block_1(entry):
    time = entry['time']
    location = entry['location']
    cue = entry['cue']
    note = entry['note']
    loss = entry['loss']
    act = entry['act']
    return NL.join((
        f'Regarding {location}, clock {time}, marked {cue}.',
        note,
        f'Figure on the line {loss}. We recorded {act}.',
    ))


def block_2(entry):
    time = entry['time']
    location = entry['location']
    cue = entry['cue']
    note = entry['note']
    loss = entry['loss']
    act = entry['act']
    return NL.join((
        f'{time} {location} relayed marker {cue}.',
        note,
        f'Quoted estimate {loss}, disposition {act}.',
    ))


def block_3(entry):
    time = entry['time']
    location = entry['location']
    cue = entry['cue']
    note = entry['note']
    loss = entry['loss']
    act = entry['act']
    return NL.join((
        f'Post {location} recorded {act} after marker {cue}. Loss reads {loss}. Time stamp {time}.',
        note,
    ))


def block_4(entry):
    time = entry['time']
    location = entry['location']
    cue = entry['cue']
    note = entry['note']
    loss = entry['loss']
    act = entry['act']
    return NL.join((
        f'Seen at {time} near {location}.',
        note,
        f'Tagged {cue} with figure {loss} and follow up listed as {act}.',
    ))


def block_5(entry):
    time = entry['time']
    location = entry['location']
    cue = entry['cue']
    note = entry['note']
    loss = entry['loss']
    act = entry['act']
    return NL.join((
        f'Loss {loss} was the scene estimate when {act} at {location}.',
        note,
        f'Marker used: {cue}. Clock on the line: {time}.',
    ))


def block_6(entry):
    time = entry['time']
    location = entry['location']
    cue = entry['cue']
    note = entry['note']
    loss = entry['loss']
    act = entry['act']
    return NL.join((
        f'{location} / {time} / {act}',
        note,
        f'Code word {cue}. Money field {loss}.',
    ))


def block_7(entry):
    time = entry['time']
    location = entry['location']
    cue = entry['cue']
    note = entry['note']
    loss = entry['loss']
    act = entry['act']
    return NL.join((
        f'{cue} - {loss} - {time}',
        location,
        note,
        f'Action taken reads {act}.',
    ))


def block_8(entry):
    time = entry['time']
    location = entry['location']
    cue = entry['cue']
    note = entry['note']
    loss = entry['loss']
    act = entry['act']
    return NL.join((
        f'Slip time {time}. Place {location}. Response {act}. Amount {loss}.',
        note,
        f'Stamp {cue}.',
    ))


def block_9(entry):
    time = entry['time']
    location = entry['location']
    cue = entry['cue']
    note = entry['note']
    loss = entry['loss']
    act = entry['act']
    return NL.join((
        'What happened follows.',
        note,
        f'Place and time: {location}, {time}. Stamp {cue}. Amount {loss}. Response {act}.',
    ))


HEADERS = (
    header_0, header_1, header_2, header_3, header_4,
    header_5, header_6, header_7, header_8, header_9,
)
BLOCKS = (
    block_0, block_1, block_2, block_3, block_4,
    block_5, block_6, block_7, block_8, block_9,
)


def render(kind, site, officer, shift_date, shift_start, color, folder, watch_line, shown):
    header = HEADERS[kind](site, officer, shift_date, shift_start, color, folder, watch_line)
    parts = []
    for entry in shown:
        parts.append(BLOCKS[kind](entry))
    body = (NL + SEPS[kind] + NL).join(parts)
    return header + NL + NL + body + NL + ENDS[kind] + NL


def case_id(seed, sample_no, index):
    token = hashlib.sha256(f'{seed}-id-{sample_no}-{index}'.encode()).hexdigest()[:8]
    return f'v-{sample_no}-{token}-{index:02d}'


def build_case(draw, index, site, officer):
    count = COUNTS[index % 10]
    shift_date = make_shift_date(draw, index)
    night_row = index % 10 in NIGHT_INDEXES
    starts = NIGHT_STARTS if night_row else DAY_STARTS
    shift_start = starts[draw.draw() % len(starts)]
    salt = draw.draw() % 5
    loc_deck = shuffled(draw, LOCATIONS)
    note_decks = {}
    for cat in ALL_CATS:
        note_decks[cat] = shuffled(draw, NOTES[cat])
    plan = shuffled(draw, build_plan(index, count, salt))
    hour = int(shift_start[:2])
    night = hour >= 18 or hour < 5
    offsets = pick_offsets(draw, count, night)
    start_min = parse_hhmm(shift_start)
    note_pos = {}
    for cat in ALL_CATS:
        note_pos[cat] = 0
    entries = []
    shown = []
    for idx, item in enumerate(plan):
        cat = item['category']
        note = note_decks[cat][note_pos[cat]]
        note_pos[cat] += 1
        location = loc_deck[idx]
        time_text = to_hhmm(start_min, offsets[idx])
        loss_value = as_number(item['loss'])
        entries.append({
            'time': time_text,
            'location': location,
            'note': note,
            'category': cat,
            'loss_usd': loss_value,
            'action': item['action'],
        })
        shown.append({
            'time': time_text,
            'location': location,
            'note': note,
            'cue': item['cue'],
            'loss': money(loss_value, index % 10),
            'act': item['act'],
        })
    if night:
        watch_line = 'Hours after midnight stay on this same watch.'
    else:
        watch_line = 'Every line below belongs to this same watch.'
    text = render(
        index % 10,
        site,
        officer,
        shift_date,
        shift_start,
        COLORS[index % 10],
        FOLDERS[index % 10],
        watch_line,
        shown,
    )
    facts = {
        'site': site,
        'officer': officer,
        'shift_date': shift_date,
        'shift_start': shift_start,
        'entries': entries,
    }
    return text, facts


def generate(seed, per_task):
    draw = Draw(str(seed))
    sites = shuffled(draw, SITES)
    officers = shuffled(draw, OFFICERS)
    rows = []
    index = 0
    while index < per_task:
        text, facts = build_case(
            draw,
            index,
            sites[index % len(sites)],
            officers[index % len(officers)],
        )
        rows.append({
            'id': case_id(seed, SAMPLE_NO, index),
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
        index += 1
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args(argv)
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main()
