"""Blind validation rows for tower project reports."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1345

PHASES = [
    ('survey', ('site survey', 'survey phase')),
    ('civil', ('civil works', 'foundation')),
    ('erection', ('tower erection', 'erection phase')),
    ('antenna_mount', ('antenna mount', 'antenna install')),
    ('commissioning', ('commissioning', 'on-air test')),
]

SITES = [
    'Ridgeback Site 7',
    'Harbor Supply Co Yard',
    'Maple Knob Site 2',
    'Dry Creek Site 11',
    'Lantern Hill Yard',
    'West Bend Site 4',
    'Quarry Road Pad',
    'North Switch Site 9',
    'Elm County Site 3',
    'Blue Heron Yard',
    'Cinder Flats Site 6',
    'Old Mill Site 1',
    'Prairie Line Yard',
    'Red Oak Site 8',
    'Glass Hill Pad',
    'Little Fork Site 5',
    'Sand Spur Yard',
    'Copper Run Site 10',
    'White Barn Site 12',
    'Low Water Yard',
]

SOFTWARE = [
    'Northline Tower Desk',
    'Fieldledger',
    'Spanboard CMMS',
    'Cairn Closeout',
    'HelioLog',
    'Mastwork Reporter',
    'Pylon Track',
    'Lantern Site Office',
    'Bracer Field App',
    'Kiln Cable Job Book',
]

CARRIERS = [
    'Northwind Wireless',
    'Plainfield Mobile',
    'Harborwave',
    'Red Lantern PCS',
    'Low Country Cellular',
    'Merritt Airlink',
    'Dunbar Wireless',
    'Ellison Mobile',
    'Cinder Peak Wireless',
    'West Fork Cellular',
]

COUNTIES = [
    'Hayes County',
    'Merritt County',
    'Dunbar County',
    'Ellison County',
    'Cinder County',
    'West Fork County',
    'Lantern County',
    'Quarry County',
    'Blue Heron County',
    'Prairie County',
]

VENDORS = [
    'Holt Crane',
    'Pike Steel',
    'Bramble Electric',
    'Silt and Gravel',
    'North Cut Concrete',
    'Hale Rigging',
    'Oat Field Services',
    'Kern Tower Steel',
]

MONTHS = [
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'January',
]


def dedent(text):
    lines = text.strip('\n').split('\n')
    inds = []
    for line in lines:
        if line.strip(' '):
            inds.append(len(line) - len(line.lstrip(' ')))
    cut = min(inds) if inds else 0
    out = []
    for line in lines:
        if line.strip(' '):
            out.append(line[cut:])
        else:
            out.append('')
    return '\n'.join(out).strip()


def digest(seed, n, k=0):
    if k == 0:
        return hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    return hashlib.sha256(f'{seed}-{n}-{k}'.encode()).digest()


class Bag:
    def __init__(self, seed, n):
        self.seed = str(seed)
        self.n = n
        self.buf = b''
        self.k = 0

    def _pull(self):
        self.buf += digest(self.seed, self.n, self.k)
        self.k += 1

    def uint(self):
        while len(self.buf) < 4:
            self._pull()
        val = int.from_bytes(self.buf[:4], 'big')
        self.buf = self.buf[4:]
        return val


def pick_unique(bag, pool, used):
    start = bag.uint() % len(pool)
    for step in range(len(pool)):
        item = pool[(start + step) % len(pool)]
        if item not in used:
            used.add(item)
            return item
    item = pool[start]
    used.add(item)
    return item


def make_pid(bag, used, banned):
    lefts = ['PRJ', 'TW', 'JOB', 'RF', 'MST', 'CL', 'ANT', 'PAD', 'CEL', 'LIN']
    rights = ['TW', 'CL', 'RF', 'PAD', 'ANT', 'JOB', 'MST', 'HX', 'LIN', 'CEL']
    banned_s = {str(b) for b in banned}
    for _ in range(40):
        left = lefts[bag.uint() % len(lefts)]
        right = rights[bag.uint() % len(rights)]
        if left == right:
            right = rights[(bag.uint() + 1) % len(rights)]
        num = 1000 + (bag.uint() % 9000)
        if str(num) in banned_s:
            continue
        pid = f'{left}-{num}-{right}'
        if pid not in used:
            used.add(pid)
            return pid
    n = 1000
    while True:
        pid = f'JOB-{n}-HX'
        if pid not in used and str(n) not in banned_s:
            used.add(pid)
            return pid
        n += 1


def numbers_for(n, bag):
    kind = n % 10
    if kind == 7:
        planned = 1100 + (bag.uint() % 800)
    else:
        planned = 10 + (bag.uint() % 70)
    if kind == 0:
        actual = planned + 3 + (bag.uint() % 18)
        total = 8 + (bag.uint() % 8)
        completed = 1 + (bag.uint() % (total - 1))
    elif kind == 1:
        actual = planned - (2 + (bag.uint() % 6))
        total = 6 + (bag.uint() % 8)
        completed = total - 2
    elif kind == 2:
        actual = planned
        total = 2 * (3 + (bag.uint() % 6))
        completed = total // 2
    elif kind == 3:
        actual = 1 + (bag.uint() % planned)
        total = 5 + (bag.uint() % 8)
        completed = 0
    elif kind == 4:
        actual = planned + (bag.uint() % 5) - 2
        if actual < 0:
            actual = 0
        total = 5 + (bag.uint() % 10)
        completed = total
    elif kind == 5:
        actual = 0
        total = 4 + (bag.uint() % 7)
        completed = 0
    elif kind == 6:
        actual = planned + (bag.uint() % 7) - 3
        if actual < 0:
            actual = 0
        total = 2 * (4 + (bag.uint() % 5))
        completed = total // 2
    elif kind == 7:
        actual = planned + 4 + (bag.uint() % 30)
        total = 12 + (bag.uint() % 9)
        completed = 3 + (bag.uint() % (total - 3))
    elif kind == 8:
        actual = bag.uint() % (planned + 1)
        total = 1
        completed = bag.uint() % 2
    else:
        actual = planned + 1 + (bag.uint() % 9)
        total = 5 + (bag.uint() % 8)
        completed = total - 1
    return planned, actual, total, completed


def distractor(bag, low, high, banned):
    span = high - low + 1
    val = low + (bag.uint() % span)
    for _ in range(span):
        if val not in banned:
            return val
        val = low + ((val - low + 1) % span)
    return val


def build_ctx(seed, n, used_sites, used_pids):
    bag = Bag(seed, n)
    phase, cues = PHASES[n % 5]
    cue = cues[(n // 5) % 2]
    planned, actual, total, completed = numbers_for(n, bag)
    banned = {planned, actual, total, completed}
    site = pick_unique(bag, SITES, used_sites)
    pid = make_pid(bag, used_pids, banned)
    ctx = {
        'phase': phase,
        'cue': cue,
        'planned': planned,
        'actual': actual,
        'total': total,
        'completed': completed,
        'site': site,
        'pid': pid,
        'soft': SOFTWARE[n % 10],
        'carrier': CARRIERS[bag.uint() % len(CARRIERS)],
        'county': COUNTIES[bag.uint() % len(COUNTIES)],
        'vendor': VENDORS[bag.uint() % len(VENDORS)],
        'month': MONTHS[n % len(MONTHS)],
        'crew': distractor(bag, 3, 8, banned),
        'height': distractor(bag, 140, 340, banned),
        'photos': distractor(bag, 8, 36, banned),
        'cartons': distractor(bag, 2, 16, banned),
        'ps': str(planned),
        'az': str(actual),
        'ts': str(total),
        'ds': str(completed),
    }
    return ctx


def t0(c):
    return dedent(f'''
    NORTHLINE TOWER DESK, unfinished closeout
    Screen print from the computer software. Early {c['month']}.
    Complete the report related to project status using computer software before the {c['carrier']} call.
    The carrier file sits in {c['county']}. {c['vendor']} is the crane on the board.
    A wind hold is written in the diary from the last visit. Crew on the board: {c['crew']} installers.
    Permit height: {c['height']} ft.

    Site record
    Site name: {c['site']}
    File number: {c['pid']}
    Work now underway: {c['cue']}

    Milestone register exported from the same job
    Milestone lines on the plan: {c['ts']}
    Milestone lines marked done: {c['ds']}

    Schedule block under the register
    Planned days on the baseline: {c['ps']}
    Days on the log to date: {c['az']}

    The project status narrative in {c['soft']} is still empty.
    Finish that project status report from the site record, the milestone register, and the schedule block.
    ''')


def t1(c):
    return dedent(f'''
    Delivery log held in {c['soft']}
    Using computer software, complete the report related to progress. The progress narrative is still empty.
    Early {c['month']} handover, {c['county']}. {c['vendor']} dropped steel at the yard gate for {c['carrier']}.
    The crew of {c['crew']} signed the delivery. Tower steel on the truck is {c['height']} ft of section.
    The foreman added that the access gate stuck and the generator coughed once.

    Open work in front of the crew: {c['cue']}.
    Job file {c['pid']} covers {c['site']}.

    Look-ahead stored in the software
    planned days allotted = {c['ps']}
    days already run = {c['az']}

    Milestone log stored beside the look-ahead
    items on the milestone plan = {c['ts']}
    milestones signed complete = {c['ds']}

    Complete the progress report in {c['soft']} from the delivery log, the look-ahead, and the milestone log.
    ''')


def t2(c):
    return dedent(f'''
    {c['soft']} download, work-details packet
    Complete the report related to other work details using computer software. The details section is empty.
    Saved early {c['month']} for {c['carrier']} in {c['county']}. Vendor on the ticket: {c['vendor']}.

    Notes the lead already called in:
    gate lock was changed after the lumber delivery
    spoils pile is on the south side of the compound
    temporary power is feeding from the neighbor pedestal
    Crew size on that visit: {c['crew']}. Radome cartons staged at the pad: {c['cartons']}.

    Identification block
    Job number {c['pid']}
    Tower site {c['site']}

    Where the job stands
    {c['cue']}

    Schedule row
    planned span {c['ps']} days
    actual days on the job clock {c['az']}

    Milestone register row
    total on the register {c['ts']}
    milestones checked off {c['ds']}

    Type the report of other work details into {c['soft']} from this download.
    ''')


def t3(c):
    return dedent(f'''
    From: dispatch desk
    To: lead installer
    Subject: blank report in {c['soft']}

    {c['soft']} is the computer software.
    Complete the report related to project status using computer software.
    Dispatch pulled three modules early {c['month']} because the status write-up is still blank.
    Permit county is {c['county']}. {c['vendor']} set the crane for {c['carrier']}.
    Call-out height on the drawing is {c['height']} ft. Photos on the share drive: {c['photos']}.

    Schedule module
    original planned day count: {c['ps']} days
    logged days: {c['az']}

    Milestone module
    milestone count: {c['ts']}
    finished milestones: {c['ds']}

    Job module
    location name: {c['site']}
    identifier: {c['pid']}
    active work: {c['cue']}

    Write the project status report in {c['soft']} from the three modules.
    ''')


def t4(c):
    return dedent(f'''
    HELIOLOG PLANNING GRID
    Export from {c['soft']}, the computer software for this build. Early {c['month']}.
    Complete the report related to progress using computer software.
    The progress report itself has no sentences in it yet.
    County on the header: {c['county']}. Carrier: {c['carrier']}. Crane vendor: {c['vendor']}.

    +---------------------------+------------------------------+
    | location                  | {c['site']}
    | job                       | {c['pid']}
    | activity                  | {c['cue']}
    +---------------------------+------------------------------+

    Week grid
    Calendar days planned are {c['ps']}.
    Time on site to date is {c['az']} days.

    Milestone strip under the grid
    milestone plan rows: {c['ts']}
    milestones closed in the log: {c['ds']}

    People on the crew: {c['crew']}. {c['soft']} will not send the progress report until it is completed from this grid.
    ''')


def t5(c):
    return dedent(f'''
    MASTWORK REPORTER form for work details
    Computer software form on the footer reads WR-details. Printed early {c['month']}.
    Complete the report related to other work details using computer software. Section C has not been written.
    Carrier {c['carrier']}. County {c['county']}. Vendor {c['vendor']}.

    Section A, identity
    Site name on the sign: {c['site']}
    Job key printed on the folder: {c['pid']}

    Section B, work the crew is in
    The folder says the current work is {c['cue']}.

    Section C, other work details still missing from the report
    spoils ticket from the haul-off
    photo of the compound lock
    name of the utility locator who walked the pad
    Crew signed in: {c['crew']}. Cartons still in the trailer: {c['cartons']}.

    Section D, schedule cells copied from the job book
    days budgeted on the schedule: {c['ps']} days
    days consumed: {c['az']}

    Section E, milestone cells copied from the job book
    milestones listed: {c['ts']}
    milestones marked done: {c['ds']}

    Complete the other work details report in {c['soft']} from sections A through E.
    ''')


def t6(c):
    return dedent(f'''
    Packet for an unfinished project status report
    System: {c['soft']}
    This computer software is what the carrier expects the report to be filed in.
    Complete the report related to project status using computer software.
    Export pulled early {c['month']} for {c['carrier']} in {c['county']}. Vendor beside the compound: {c['vendor']}.

    Codebook for the export
    COL-D elapsed days on the log
    COL-C baseline duration in days, the planned duration
    COL-G milestones marked done
    COL-F milestones listed on the plan
    COL-B open activity
    COL-A location name
    COL-E project folder

    Data row
    COL-D {c['az']}
    COL-C {c['ps']}
    COL-G {c['ds']}
    COL-F {c['ts']}
    COL-B {c['cue']}
    COL-A {c['site']}
    COL-E {c['pid']}

    Photo files sitting next to the export: {c['photos']}.
    Structure height on the permit card: {c['height']} ft. Crew listed: {c['crew']}.
    The status narrative in {c['soft']} is blank.
    Complete that project status report from the codebook and the data row.
    ''')


def t7(c):
    return dedent(f'''
    Progress worksheet, rural route
    Computer software: {c['soft']}
    Complete the report related to progress using computer software. File the report, not this worksheet.
    Walked early {c['month']}. Carrier watching the route: {c['carrier']}. Vendor {c['vendor']}.

    The superintendent walked {c['site']} and logged the visit under {c['pid']}.
    Current operation written on the worksheet: {c['cue']}.
    Ice on the access road is in the diary. Crew count that morning was {c['crew']}.
    The baseline on this sheet covers the whole rural route in {c['county']}, so the day figures run long.

    Schedule diary
    look-ahead length, planned days: {c['ps']} days
    days worked to date: {c['az']}

    Milestone diary
    total milestones on the plan: {c['ts']}
    milestones checked off in the log: {c['ds']}

    When the schedule diary and the milestone diary are both in the progress report, file it in {c['soft']}.
    ''')


def t8(c):
    return dedent(f'''
    Transcription from the truck laptop into {c['soft']}
    {c['soft']} is the computer software. Early {c['month']}.
    The report related to other work details is incomplete.
    Complete the report related to other work details using computer software.
    County on the header: {c['county']}. Carrier told by phone: {c['carrier']}. Vendor {c['vendor']}.

    Notes the lead dictated on the drive back
    We are on {c['cue']} at {c['site']}. Folder is {c['pid']}.
    The locator did not show, so the crew stayed inside the compound and left a cone at the gate.
    A handhole lid on the south corner is cracked.
    Tower face on the drawing is {c['height']} ft. Cartons still on the truck: {c['cartons']}.

    Office columns after the notes were cleaned up
    days planned, from the schedule column: {c['ps']} days
    actual elapsed days, from the time column: {c['az']}
    total milestones, from the plan column: {c['ts']}
    milestones marked done, from the done column: {c['ds']}

    Put the transcription into the other work details report in {c['soft']}, using the office columns for the schedule and the milestones.
    ''')


def t9(c):
    return dedent(f'''
    Closeout queue in {c['soft']}
    Queue item: project status report, not started.
    Complete the report related to project status using computer software.
    Printed early {c['month']}. The lead left the narrative blank before the fuel run.

    The software keeps this queue row from the bottom of the record upward.

    done milestones: {c['ds']}
    milestone total: {c['ts']}
    actual day tally: {c['az']} days
    planned day tally: {c['ps']} days
    work underway: {c['cue']}
    site: {c['site']}
    project: {c['pid']}

    Side note written above the row: crane from {c['vendor']}, carrier {c['carrier']}, permit in {c['county']}, crew of {c['crew']}, structure {c['height']} ft.
    The project status report in {c['soft']} still has to be completed from this queue row.
    ''')


BUILDERS = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]


def row_id(seed, n):
    hexid = hashlib.sha256(f'{seed}-{n}'.encode()).hexdigest()
    return 'v-' + hexid[:8] + f'-{n:02d}'


def row_for(seed, n, used_sites, used_pids):
    ctx = build_ctx(seed, n, used_sites, used_pids)
    text = BUILDERS[n % 10](ctx)
    facts = {
        'project': {
            'project_id': ctx['pid'],
            'site_name': ctx['site'],
            'phase': ctx['phase'],
        },
        'schedule': {
            'planned_days': ctx['planned'],
            'actual_days': ctx['actual'],
        },
        'milestones': {
            'total': ctx['total'],
            'completed': ctx['completed'],
        },
    }
    return {
        'id': row_id(seed, n),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def build_rows(seed, per_task):
    used_sites = set()
    used_pids = set()
    rows = []
    for n in range(per_task):
        rows.append(row_for(seed, n, used_sites, used_pids))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = parser.parse_args(argv)
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + '\n')


if __name__ == '__main__':
    main()
