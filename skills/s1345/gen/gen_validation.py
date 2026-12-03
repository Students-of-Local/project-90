import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 1345

PHASES = (
    'planning',
    'site_survey',
    'installation',
    'testing',
    'closeout',
)
PHASE_CUES = {
    'planning': ('planning', 'design phase'),
    'site_survey': ('site survey', 'survey complete'),
    'installation': ('installation', 'install in progress'),
    'testing': ('testing', 'commissioning'),
    'closeout': ('closeout', 'handover'),
}
FORMATS = ('summary', 'detailed')
FORMAT_CUES = {
    'summary': ('summary report', 'brief'),
    'detailed': ('detailed report', 'full report'),
}
PROJECTS = (
    'North Fork Microwave Hop',
    'Cedar Switch Sector Add',
    'Harbor Light DAS Build',
    'Mesa Verde Tower Rehab',
    'Blackwater Small Cell',
    'Iron Range Backhaul',
    'Quarry Road Monopole',
    'Lake County Rooftop',
    'Pine Barrens Repeater',
    'Westline Fiber Ring',
)
SITES = (
    'NF-2201',
    'CS-1184',
    'HL-3044',
    'MV-0771',
    'BW-5502',
    'IR-0196',
    'QR-44-10',
    'LC-2688-A',
    'PB-1337',
    'WF-8024',
)
PEOPLE = (
    'Sam Hollis',
    'Riley Kemp',
    'Jordan Hale',
    'Casey Brooks',
    'Avery Quinn',
    'Morgan Ellis',
    'Drew Palmer',
    'Quinn Adler',
    'Logan Pierce',
    'Reese Dalton',
)
SOFTWARE = (
    'TowerLedger',
    'CrewSheet',
    'MastLog',
    'SpanDesk',
    'PadFolio',
    'ClimbLedger',
    'FieldBinder',
    'HoistNote',
    'RackForm',
    'Airsheet',
)
PLACES = (
    'gravel pit gate',
    'water-tank yard',
    'north fence line',
    'old silo pad',
    'county spur',
    'quarry overlook',
    'river dike',
    'grain-elevator lot',
    'switchyard lane',
    'beacon hill pad',
)
HAUL = (
    'hybrid cable and the ice bridge hardware',
    'a panel antenna and a ground bar',
    'fiber jumpers and a spare hoisting grip',
    'a radio head and a short jumper',
    'coax hangers and a weather wrap',
    'a small dish and a mounting frame',
    'a fiber pigtail and a ground kit',
    'an ice bridge and a safety climb',
    'a sector panel and a surge block',
    'a microwave dish and a radome cover',
)
WEATHER = ('cold', 'windy', 'dry', 'wet', 'calm')
SUMMARY_NOTES = (
    'Keep the writeup to a short page.',
    'Hold the writeup to one short page.',
    'The carrier asked for a short page only.',
    'Stop after a short page.',
    'A short page is enough for the desk.',
    'Leave it as one short page.',
    'Do not run past a short page.',
    'One short page meets the ask.',
    'The desk wants only a short page.',
    'Short page, then send it.',
)
DETAIL_NOTES = (
    'Carry the work notes into the writeup.',
    'Bring the work notes along in the writeup.',
    'The work notes belong in the writeup.',
    'Include the work notes in the writeup.',
    'The writeup should carry the work notes.',
    'Fold the work notes into the writeup.',
    'Work notes go in the writeup.',
    'Keep the work notes inside the writeup.',
    'The writeup has room for the work notes.',
    'Add the work notes in the writeup.',
)
KIND = (
    'reports related to project status',
    'reports related to progress',
    'reports related to other work details',
    'reports related to project status',
    'reports related to progress',
    'reports related to other work details',
    'reports related to project status',
    'reports related to progress',
    'reports related to other work details',
    'reports related to project status',
)
FACT_KEYS = (
    'project_name',
    'site_id',
    'phase',
    'percent_complete',
    'open_items',
    'next_milestone_date',
    'report_format',
)


def fail(msg):
    sys.stderr.write(msg + NL)
    sys.exit(1)


def edge(ch):
    return not (ch.isalnum() or ch == '_')


def has_term(text, term):
    start = 0
    tlen = len(term)
    while True:
        found = text.find(term, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ' '
        after_at = found + tlen
        after = text[after_at] if after_at < len(text) else ' '
        if edge(before) and edge(after):
            return True
        start = found + 1


def pack(lines):
    return NL.join(line.rstrip() for line in lines)


def fold_input(text):
    return ' '.join(text.lower().split())


def mask_wording(text):
    parts = []
    idx = 0
    length = len(text)
    while idx < length:
        ch = text[idx]
        if ch.isdigit():
            while idx < length and text[idx].isdigit():
                idx += 1
            parts.append('0')
        elif ch.isspace():
            if not parts or parts[-1] != ' ':
                parts.append(' ')
            idx += 1
        else:
            parts.append(ch)
            idx += 1
    return ''.join(parts).strip()


def zed(count, zero_line, more_line):
    if count == 0:
        return zero_line
    return more_line


def valid_id(ident):
    if not ident.startswith('v-'):
        return False
    rest = ident[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def lines_work_order(c):
    opened = c['open_s']
    return [
        'WORK ORDER PACKET',
        'Carrier desk copy for the climb crew',
        'Ticket WO-44018',
        'Crew lead: ' + c['person'],
        'Compound: ' + c['place'],
        'Weather on the sheet: ' + c['weather'],
        'Complete ' + c['kind'] + ', using computer software (' + c['software'] + '), from the notes below.',
        '',
        'Log header',
        c['project'],
        'Structure number ' + c['site'] + ' is the climb on this sheet.',
        'The climb path is the pegs on the north leg.',
        '',
        'Access',
        'The landlord left the lockbox on the north post. Park on the gravel and keep the gate chained after entry.',
        'Haul for the day: ' + c['haul'] + '.',
        'Vendor slip: mast hardware, billed on the house account, amount not on this copy.',
        '',
        'Scope note from the carrier rep',
        'Radios stay in the crate until the structural call. The stage written on the scope line is ' + c['phase_cue'] + '.',
        'A spare hoisting grip sits in the job box. The water jug was topped up at the yard.',
        '',
        'Schedule grid',
        'Next milestone | ' + c['date'] + ' | overall completion ' + c['pct'],
        '',
        'Punch register trailer',
        zed(
            c['open_items'],
            'Lines marked open or pending: ' + opened + '. The trailer sheet under the tally is blank.',
            'Lines marked open or pending: ' + opened + '. Those lines stay on the paper copy in the truck.',
        ),
        '',
        'Distribution',
        'Send the ' + c['format_cue'] + ' through ' + c['software'] + ' once the grid is typed.',
        c['length_note'],
        'No night crane is booked on this ticket.',
    ]


def lines_email(c):
    opened = c['open_s']
    return [
        'FIELD EMAIL',
        'From: ' + c['person'],
        'To: Program desk',
        'Subject: Day notes before the truck rolls',
        '',
        'Complete ' + c['kind'] + ', using computer software (' + c['software'] + '), before the truck leaves the ' + c['place'] + '.',
        '',
        'We reached the compound while the weather was ' + c['weather'] + '. The landlord had already dropped the chain.',
        'Mud on the spur is still passable in the truck. The crane operator left before we did.',
        'The scheduler left the next milestone on the dispatch card as ' + c['date'] + '.',
        'Their tracker on the laptop showed overall completion at ' + c['pct'] + ' when we walked off the pad.',
        zed(
            c['open_items'],
            'I looked at the punch clipboard and the open or pending count is ' + opened + ', with no lines under it.',
            'I looked at the punch clipboard and the open or pending count is ' + opened + ', and the line detail stays on that clipboard.',
        ),
        'What the carrier allowed today is limited by the stage on the white board, which says ' + c['phase_cue'] + '.',
        'The stencil on the structure reads ' + c['site'] + '.',
        'The log header on the gate placard is ' + c['project'] + '.',
        'Haul still on the lift: ' + c['haul'] + '.',
        '',
        'Please file it as a ' + c['format_cue'] + ' in ' + c['software'] + '.',
        c['length_note'],
        'I will be off the radio after I fuel the truck.',
    ]


def lines_export(c):
    pairs = (
        ('gate_day', c['date']),
        ('haul', c['haul']),
        ('file_as', c['format_cue']),
        ('overall_completion', c['pct']),
        ('name_on_placard', c['project']),
        ('weather', c['weather']),
        ('open_or_pending', c['open_s']),
        ('structure_code', c['site']),
        ('clerk', c['person']),
        ('board_words', c['phase_cue']),
    )
    return [
        'FIELD SOFTWARE EXPORT',
        'Pulled so the clerk can complete ' + c['kind'] + ', using computer software ' + c['software'] + '.',
        'Operator: ' + c['person'],
        'Compound: ' + c['place'],
        '',
        'Record fields',
        'gate_day=' + pairs[0][1],
        'haul=' + pairs[1][1],
        'file_as=' + pairs[2][1],
        'overall_completion=' + pairs[3][1],
        'name_on_placard=' + pairs[4][1],
        'weather=' + pairs[5][1],
        'open_or_pending=' + pairs[6][1],
        'structure_code=' + pairs[7][1],
        'clerk=' + pairs[8][1],
        'board_words=' + pairs[9][1],
        '',
        'Code book from the trailer binder',
        'gate_day is the next milestone written year-month-day.',
        'haul is the gear on the truck.',
        'file_as is how the report should be filed.',
        'overall_completion is the overall completion figure.',
        'name_on_placard is the log header name.',
        'weather is the sky word.',
        'open_or_pending is the count of items listed as open or pending.',
        'structure_code is the structure code.',
        'clerk is the person who exported the row.',
        'board_words are the stage words copied from the board.',
        '',
        c['length_note'],
        'A cracked snap-in hanger was bagged for the yard. The generator stays one more night.',
        'Landlord note: keep the gate chained and do not block the cattle guard.',
    ]


def lines_climb(c):
    opened = c['open_s']
    return [
        'CLIMB LOG',
        'Typed from the pocket book so the office can complete ' + c['kind'] + ' using computer software ' + c['software'] + '.',
        'Writer: ' + c['person'],
        'Where: the ' + c['place'],
        'Sky: ' + c['weather'],
        '',
        'Dawn entry',
        'Gate was unlocked. Harnesses latched. Drop zone kept clear of the trucks.',
        'Structure stencil ' + c['site'] + '.',
        'Gear note: ' + c['haul'] + '.',
        'Corner of the page, copied from the wall calendar, next milestone ' + c['date'] + '.',
        '',
        'Midday entry',
        'Margin figure for overall completion: ' + c['pct'] + '.',
        zed(
            c['open_items'],
            'Count of items listed as open or pending: ' + opened + '. I did not add any line before we drove out.',
            'Count of items listed as open or pending: ' + opened + '. I did not add a fresh line before we drove out.',
        ),
        '',
        'Afternoon entry',
        'The board in the truck says the stage is ' + c['phase_cue'] + '. We dressed cable and left the hoists on the pad.',
        '',
        'Log header',
        c['project'],
        '',
        'Office add-on: produce the ' + c['format_cue'] + ' from this log.',
        c['length_note'],
        'Do not retype an older week under this header.',
    ]


def lines_minutes(c):
    opened = c['open_s']
    return [
        'WEEKLY CALL MINUTES',
        c['person'] + ' kept the notes and will complete ' + c['kind'] + ', using computer software on the trailer laptop (' + c['software'] + ').',
        'Call held for the crew at the ' + c['place'] + '.',
        '',
        'Lodging first. Two trucks can stay in the yard overnight. Fuel receipts stay in the truck folder.',
        'Parking stays on the gravel, not in the ditch. A spare key for the job box is with the crew lead.',
        'The weather reading shared on the call was ' + c['weather'] + '.',
        'The wall calendar date they refused to move, the next milestone, is ' + c['date'] + '.',
        zed(
            c['open_items'],
            'The punch list was passed around and open or pending items total ' + opened + ', so the page stayed empty.',
            'The punch list was passed around and open or pending items total ' + opened + '. We did not add the cosmetic scuffs.',
        ),
        'Someone asked where the job stands. The field book answer was ' + c['phase_cue'] + ', and overall completion was given as ' + c['pct'] + '.',
        'Haul still to come: ' + c['haul'] + '.',
        'The carrier asked which job the crane belongs to. The log header in the minute book is ' + c['project'] + ' and the structure they named is ' + c['site'] + '.',
        '',
        'They want the ' + c['format_cue'] + ' on the share drive before the evening check.',
        c['length_note'],
        'The port-a-john pump is a separate chore and is not on the punch tally.',
    ]


def lines_punch(c):
    opened = c['open_s']
    return [
        'PUNCH REGISTER COVER',
        'This cover backs up the work packet at the ' + c['place'] + '.',
        'Complete ' + c['kind'] + ', using computer software ' + c['software'] + ', on the trailer desktop.',
        'Prepared by ' + c['person'] + '.',
        'Weather stamp: ' + c['weather'] + '.',
        '',
        zed(
            c['open_items'],
            'Footing line of the register: open or pending total ' + opened + '. No chore lines are filled in.',
            'Footing line of the register: open or pending total ' + opened + '. Chore wording stays on the sheets in the folder.',
        ),
        'The wall calendar square for the next milestone shows ' + c['date'] + '.',
        'Overall completion is marked ' + c['pct'] + ' in the corner of the placard.',
        'A red stamp on that placard reads ' + c['phase_cue'] + '.',
        'The structure stamp is ' + c['site'] + '.',
        'The placard on the cabinet is the log header ' + c['project'] + '.',
        'A tape note on the folder says to file the ' + c['format_cue'] + '.',
        c['length_note'],
        'Materials still to sort: ' + c['haul'] + '.',
        'Photos of the cabinet stay on the camera card.',
        'The landlord asked for the fence vine to be kept off the guy path. That request is a work detail, not a second tally.',
    ]


def lines_form(c):
    opened = c['open_s']
    return [
        'FIELD FORM 7C',
        'Paper form the clerk types into ' + c['software'] + '.',
        'Task printed on the screen: complete ' + c['kind'] + ', using computer software.',
        'Clerk: ' + c['person'],
        '',
        '[compound] ' + c['place'],
        '[weather] ' + c['weather'],
        '[next milestone] ' + c['date'],
        '[haul] ' + c['haul'],
        '[filing] ' + c['format_cue'],
        '[radio type] dual-band panel',
        '[overall completion] ' + c['pct'],
        '[landlord] gate chain on the north post',
        '[structure] ' + c['site'],
        '[helper] no night watch booked',
        '[stage] ' + c['phase_cue'],
        '[open or pending] ' + opened,
        '[log header] ' + c['project'],
        '[water] jug topped up at the yard',
        '',
        zed(
            c['open_items'],
            'Punch pad under the form is blank.',
            'Punch pad under the form holds the line text.',
        ),
        c['length_note'],
        'Remarks: the crane left before dusk. A spare hoisting grip is in the job box. Do not block the cattle guard.',
    ]


def lines_tailboard(c):
    opened = c['open_s']
    who = c['person']
    return [
        'TAILBOARD RECORD',
        'Recorder ' + who + '. After the talk, complete ' + c['kind'] + ' using computer software ' + c['software'] + '.',
        'Location of the talk: the ' + c['place'] + '. Weather called out as ' + c['weather'] + '.',
        '',
        'Safety points before the job figures',
        'Harnesses latched. Drop zone clear. First-aid kit in the truck. Nobody under a suspended load.',
        'Radios on the quiet channel. Water jug topped up. Emergency step is to meet at the gate.',
        '',
        'Second voice: Next milestone is ' + c['date'] + '. I saw it on the dispatch card.',
        who + ': Gear still to lift includes ' + c['haul'] + '.',
        who + ': ' + zed(
            c['open_items'],
            'Open or pending comes to ' + opened + '. The punch card is blank.',
            'Open or pending comes to ' + opened + '. Read the card before anyone climbs.',
        ),
        who + ': Log header on the board is ' + c['project'] + '. Check gloves before the climb.',
        'Second voice: Overall completion is ' + c['pct'] + '. Leave the hoists where they sit if we pause.',
        'Second voice: Structure ' + c['site'] + '. The gate is already unlocked.',
        who + ': Stage today is ' + c['phase_cue'] + '. Wind is light enough to keep working.',
        who + ': Put the ' + c['format_cue'] + ' in ' + c['software'] + ' before we leave the yard.',
        c['length_note'],
    ]


def lines_delivery(c):
    opened = c['open_s']
    return [
        'DELIVERY AND HANG LOG',
        'Driver ' + c['person'] + ' will, from this log, complete ' + c['kind'] + ', using computer software ' + c['software'] + '.',
        'Drop: the ' + c['place'] + '.',
        'Road weather: ' + c['weather'] + '.',
        '',
        'Arrived with the load and had the landlord sign the gate slip. A wet pallet was refused and stayed on the truck.',
        'What was accepted: ' + c['haul'] + '.',
        zed(
            c['open_items'],
            'Back page line for items carried as open or pending: ' + opened + '. The back page has no item rows.',
            'Back page line for items carried as open or pending: ' + opened + '. Item rows stay on the paper back page.',
        ),
        'Dispatch card next milestone: ' + c['date'] + '.',
        'Structure printed on the bill of lading: ' + c['site'],
        'Bill of lading header, copied as the log header: ' + c['project'],
        'Margin note from the hang crew gives the stage as ' + c['phase_cue'] + ' and writes overall completion as ' + c['pct'] + '.',
        'Dispatch wants the ' + c['format_cue'] + ' attached to the same file as this log.',
        c['length_note'],
        'Mileage was not written on this sheet. The return trip uses the same truck.',
        'The driver kept the refused pallet on the truck for the return to the yard.',
    ]


def lines_portal(c):
    return [
        'PORTAL CAPTURE',
        'Application open on the laptop: ' + c['software'] + '.',
        c['person'] + ' must complete ' + c['kind'] + ', using computer software, before the entry window locks.',
        'Session compound shown in the banner: ' + c['place'] + '.',
        'Banner weather icon text: ' + c['weather'] + '.',
        '',
        'Title bar, which is the log header: ' + c['project'],
        'Right rail',
        'Next milestone field: ' + c['date'],
        'Filing field: ' + c['format_cue'],
        'Haul field: ' + c['haul'],
        '',
        'Center card',
        'Overall completion meter: ' + c['pct'],
        'Open or pending counter: ' + c['open_s'],
        zed(
            c['open_items'],
            'No lines sit behind that counter.',
            'Line text behind that counter stays on the paper copy.',
        ),
        'Photo attached of the ice bridge. Landlord note on the card: the dog is in the yard, do not leave the gate unlatched.',
        '',
        'Left rail',
        'Structure: ' + c['site'],
        'Stage field: ' + c['phase_cue'],
        'Helper field: no night watch booked',
        '',
        c['length_note'],
        'Footer: save after typing. Do not delete the landlord note.',
    ]


TEMPLATES = (
    lines_work_order,
    lines_email,
    lines_export,
    lines_climb,
    lines_minutes,
    lines_punch,
    lines_form,
    lines_tailboard,
    lines_delivery,
    lines_portal,
)


def assert_case(text, facts, pct_text, phase_cue, fmt_cue, kind):
    if not has_term(text, facts['project_name']):
        fail('missing project')
    if not has_term(text, facts['site_id']):
        fail('missing site')
    if not has_term(text, facts['next_milestone_date']):
        fail('missing date')
    if not has_term(text, phase_cue):
        fail('missing phase cue')
    if not has_term(text, fmt_cue):
        fail('missing format cue')
    if not has_term(text, pct_text):
        fail('missing percent')
    if not has_term(text, str(facts['open_items'])):
        fail('missing open')
    if kind not in text:
        fail('missing kind')
    if 'using computer software' not in text:
        fail('missing software phrase')
    if not facts['project_name'].strip() or not facts['site_id'].strip():
        fail('blank fact')
    if tuple(facts.keys()) != FACT_KEYS:
        fail('fact keys')
    phase = facts['phase']
    fmt = facts['report_format']
    for key, phrases in PHASE_CUES.items():
        if key == phase:
            continue
        for phrase in phrases:
            if has_term(text, phrase):
                fail('foreign phase cue')
    for key, phrases in FORMAT_CUES.items():
        if key == fmt:
            continue
        for phrase in phrases:
            if has_term(text, phrase):
                fail('foreign format cue')
    if '%' in pct_text:
        if text.count('%') < 1:
            fail('percent marks')
    elif '%' in text:
        fail('stray percent')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    seed = args.seed
    count = args.per_task
    if count < 0:
        fail('negative count')
    n = 0

    def take(mod):
        nonlocal n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        n += 1
        return int.from_bytes(digest[:4], 'big') % mod

    phase_shift = take(5)
    fmt_shift = take(2)
    project_off = take(10)
    site_off = take(10)
    person_off = take(10)
    soft_off = take(10)
    place_off = take(10)
    haul_off = take(10)
    weather_off = take(5)
    blobs = []
    seen_ids = set()
    folds = set()
    masks = {}
    phases_used = set()
    formats_used = set()
    for i in range(count):
        year = 2026 + take(3)
        month = 1 + take(12)
        day = 1 + take(28)
        pct = take(101)
        open_items = take(17)
        slot = i % 10
        if slot == 0:
            pct = 0
            open_items = 0
        elif slot == 1:
            pct = 100
            open_items = 1
        elif slot == 2:
            pct = 3
            open_items = 16
        elif slot == 3:
            pct = 99
            open_items = 2
            year = 2026
            month = 2
            day = 28
        elif slot == 4:
            year = 2028
            month = 1
            day = 1
        elif slot == 5:
            year = 2027
            month = 12
            day = 28
        if slot not in (0, 1, 2, 3) and open_items == pct:
            open_items = (open_items + 5) % 17
        if type(pct) is not int or type(open_items) is not int:
            fail('type')
        if pct < 0 or pct > 100 or open_items < 0:
            fail('range')
        date = f'{year:04d}-{month:02d}-{day:02d}'
        phase = PHASES[(i + phase_shift) % 5]
        phase_cue = PHASE_CUES[phase][i % 2]
        fmt = FORMATS[(i + fmt_shift) % 2]
        fmt_cue = FORMAT_CUES[fmt][(i // 2) % 2]
        if i % 2 == 0:
            pct_text = str(pct) + '%'
        else:
            pct_text = str(pct) + ' percent'
        if fmt == 'summary':
            length_note = SUMMARY_NOTES[slot]
        else:
            length_note = DETAIL_NOTES[slot]
        kind = KIND[slot]
        ctx = {
            'person': PEOPLE[(i + person_off) % 10],
            'place': PLACES[(i + place_off) % 10],
            'software': SOFTWARE[(i + soft_off) % 10],
            'site': SITES[(i + site_off) % 10],
            'project': PROJECTS[(i + project_off) % 10],
            'phase_cue': phase_cue,
            'pct': pct_text,
            'open_items': open_items,
            'open_s': str(open_items),
            'date': date,
            'format_cue': fmt_cue,
            'weather': WEATHER[(i + weather_off) % 5],
            'haul': HAUL[(i + haul_off) % 10],
            'length_note': length_note,
            'kind': kind,
        }
        text = pack(TEMPLATES[slot](ctx))
        facts = {
            'project_name': ctx['project'],
            'site_id': ctx['site'],
            'phase': phase,
            'percent_complete': pct,
            'open_items': open_items,
            'next_milestone_date': date,
            'report_format': fmt,
        }
        ident = f'v-1345-{i:02d}'
        if not valid_id(ident):
            fail('bad id')
        if ident in seen_ids:
            fail('dup id')
        seen_ids.add(ident)
        folded = fold_input(text)
        if folded in folds:
            fail('dup input')
        folds.add(folded)
        assert_case(text, facts, pct_text, phase_cue, fmt_cue, kind)
        masked = mask_wording(text)
        masks[masked] = masks.get(masked, 0) + 1
        phases_used.add(phase)
        formats_used.add(fmt)
        row = {
            'id': ident,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        }
        blobs.append(json.dumps(row, ensure_ascii=True))
    if count >= 2 and (len(phases_used) < 2 or len(formats_used) < 2):
        fail('enum variety')
    if count >= 2:
        for tally in masks.values():
            if tally * 2 > count:
                fail('wording variety')
    for blob in blobs:
        sys.stdout.write(blob)
        sys.stdout.write(NL)


if __name__ == '__main__':
    main()
