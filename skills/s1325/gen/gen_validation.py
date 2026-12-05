import argparse
import hashlib
import json
import string

# Blind checks for a telecom database extract against a field walk-through.

SAMPLE_NO = 1325

PREFIXES = [
    'DPU', 'ONU', 'BBU', 'OADM', 'CPE', 'ETH', 'POTS', 'MPLS', 'OC3',
    'APC', 'RECT', 'MDF', 'NID', 'ONT', 'OLT',
]

NAMES = [
    'North Annex', 'South Cage', 'East Vault', 'West Hut', 'Maple Hall',
    'Cedar Loft', 'Birch Room', 'Quarry Cage', 'Pond Gallery', 'Mill Loft',
    'Lark Gallery', 'Harbor Cage', 'Orchard Vault', 'Pine Hall', 'River Loft',
    'Stone Room', 'Copper Hall', 'Silver Loft', 'Granite Room', 'Willow Cage',
]

SITES = [
    'Elm Street CEV', 'Quarry Road Hut', 'Maple Exchange', 'Pond Street Node',
    'Cedar Meet Room', 'Milltown Vault', 'West Cabin Hut', 'Harbor Point Hut',
    'Birch Remote Hut', 'Larkspur Cage',
]

TECHS = [
    'Rowan Hale', 'Imani Brooks', 'Chris Pell', 'Noor Shah', 'Elliot Marsh',
    'Elena Voss', 'Marcus Adey', 'Helen Cho', 'Owen Briggs', 'Priya Nunez',
]

MARKERS = [
    'alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel',
    'india', 'juliet', 'kilo', 'lima', 'mike', 'november', 'oscar', 'papa',
    'quebec', 'romeo', 'sierra', 'tango', 'uniform', 'victor', 'whiskey',
    'xray', 'yankee', 'zulu', 'amber', 'birch', 'cedar', 'drift',
]

TITLES = [
    'Shop laptop NetLedger export',
    'Maintenance computer terminal log',
    'Office computer browser ticket',
    'Asset computer workbook download',
    'Inventory computer mail print',
    'Laptop packet with the docked scanner',
    'Bench computer pairwise listing',
    'Central computer CMMS screens',
    'Truck laptop closeout',
    'Field laptop service download',
]

DB_HEAD = [
    'Columns on the computer: asset, computer serial, computer location, lifecycle.',
    'Terminal columns: asset, then serial, then location, then lifecycle.',
    'Card order on the computer: lifecycle, then location, then serial, then asset.',
    'Workbook columns: serial, then location, then lifecycle, then asset.',
    'Mail lines that start with sys are the inventory computer: lifecycle, asset, serial, location.',
    'System line order: database token, asset, location, serial, flag.',
    'Paired rows from the bench computer: computer line, then walk-through line.',
    'CMMS pages from the central computer, computer line then walk-through line.',
    'Closeout blocks from the truck laptop: walk-through line, then computer line.',
    'JSON objects from the inventory computer, database array in system order.',
]

WALK_HEAD = [
    'Columns from the walk-through: asset, walk result, walk serial, walk location.',
    'Scan columns: asset, then result, then serial, then location.',
    'Walk card order: result, then location, then serial, then asset.',
    'Walk sheet columns: serial, then location, then result, then asset.',
    'Mail lines that start with aisle are the walk-through: result, asset, location, serial.',
    'Walk line order: walk token, asset, outcome, serial, location.',
    '',
    '',
    '',
    'JSON objects from the walk-through file, in aisle order.',
]

NOTES = [
    'Spare jumper spool stayed on the cart.',
    'Ladder was returned to the hook.',
    'The door was locked on the way out.',
    'Flashlight was left on the truck seat.',
    'Ground strap hung back on the peg.',
    'A spare fan sits outside this list.',
    'Crew washed up before the next stop.',
    'The ticket printer jammed once.',
    'Blue painter tape marks the ladder feet.',
    'Coffee was left in the truck.',
]

COMP_FMT = [
    '{tag},{serial},{loc},{cue}',
    'asset {tag} serial {serial} location {loc} lifecycle {cue}',
    'lifecycle {cue} / location {loc} / serial {serial} / asset {tag}',
    '{serial} | {loc} | {cue} | {tag}',
    'sys {cue} :: {tag} :: {serial} :: {loc}',
    'database {tag} location {loc} serial {serial} flag {cue}',
    'computer asset {tag} serial {serial} location {loc} flag {cue}',
    'screen {tag} stored serial {serial} stored location {loc} lifecycle flag {cue}',
    'lifecycle {cue}; asset {tag}; computer serial {serial}; computer location {loc}',
    None,
]

WALK_FMT = [
    '{tag},{cue},{fserial},{floc}',
    'asset {tag} result {cue} serial {fserial} location {floc}',
    'result {cue} / location {floc} / serial {fserial} / asset {tag}',
    '{fserial} | {floc} | {cue} | {tag}',
    'aisle {cue} :: {tag} :: {floc} :: {fserial}',
    'walk {tag} outcome {cue} serial {fserial} location {floc}',
    'walk asset {tag} outcome {cue} serial {fserial} location {floc}',
    'screen {tag} sticker serial {fserial} sticker location {floc} walk result {cue}',
    'walk result {cue}; asset {tag}; walk serial {fserial}; walk location {floc}',
    None,
]

PAIRED = [False, False, False, False, False, False, True, True, True, False]
WALK_FIRST = [False, False, False, False, False, False, False, False, True, False]

STATUS_CUES = {
    'active': ['in service', 'active', 'live'],
    'retired': ['retired', 'decommissioned', 'removed from service'],
}
CHECK_CUES = {
    'read': ['label read', 'read on site', 'found and read'],
    'not_found': ['not found on site', 'could not locate', 'no unit at location'],
}

MODES = {
    'ok_exact': ('active', 'read', 'same', 'same'),
    'ok_case_serial': ('active', 'read', 'case', 'same'),
    'ok_case_loc': ('active', 'read', 'same', 'case'),
    'ok_case_both': ('active', 'read', 'case', 'case'),
    'serial': ('active', 'read', 'diff', 'same'),
    'location': ('active', 'read', 'same', 'diff'),
    'both': ('active', 'read', 'diff', 'diff'),
    'missing': ('active', 'not_found', 'dash', 'dash'),
    'retired_gone': ('retired', 'not_found', 'dash', 'dash'),
    'retired_here': ('retired', 'read', 'same', 'same'),
    'retired_wrongplate': ('retired', 'read', 'diff', 'diff'),
}

PLANS = [
    ['ok_case_serial', 'serial', 'location', 'both', 'missing', 'retired_gone'],
    ['ok_exact', 'ok_case_serial', 'ok_case_loc', 'ok_case_both', 'retired_gone'],
    ['location', 'both', 'missing', 'retired_wrongplate', 'ok_case_both'],
    ['ok_exact', 'serial', 'retired_here', 'location', 'missing', 'both', 'retired_gone'],
    ['serial', 'location', 'both', 'missing', 'retired_wrongplate'],
    ['ok_case_loc', 'retired_here', 'missing'],
    ['ok_case_both', 'serial', 'location', 'both', 'missing', 'retired_gone', 'retired_wrongplate', 'retired_here'],
    ['ok_case_serial', 'ok_case_loc', 'retired_gone', 'serial'],
    ['both', 'missing', 'retired_wrongplate', 'ok_exact', 'location', 'retired_here'],
    ['ok_case_both', 'retired_gone', 'location'],
]

GEAR = 'Outside-plant crew checked the telecom gear against the inventory computer.'
ORDER = 'Computer lines are in database order.'
EXTRACT = 'System extract from the inventory computer, top to bottom.'
AISLE = 'Walk-through entries saved on that laptop, in aisle order.'
END = 'End of computer packet.'
JOB = 'Lark Line telecom equipment job'
WHO = 'Database verification run on the computer by'


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def digest(self):
        seed = self.seed
        n = self.n
        self.n += 1
        return hashlib.sha256(f"{seed}-{n}".encode()).digest()

    def rand(self, mod):
        return int.from_bytes(self.digest()[:4], 'big') % mod


def stated(text, phrase, ignore_case=False):
    if not phrase.strip():
        return False
    hay = text.lower() if ignore_case else text
    needle = phrase.lower() if ignore_case else phrase
    start = 0
    while True:
        i = hay.find(needle, start)
        if i < 0:
            return False
        before = hay[i - 1] if i else ''
        after_at = i + len(needle)
        after = hay[after_at] if after_at < len(hay) else ''
        if (before == '' or not before.isalnum()) and (after == '' or not after.isalnum()):
            return True
        start = i + 1


def cue_hits(line, cues):
    return [cue for cue in cues if stated(line, cue, True)]


def assert_static():
    cues = []
    for group in (STATUS_CUES, CHECK_CUES):
        for items in group.values():
            cues.extend(items)
    blobs = []
    blobs.extend(TITLES)
    blobs.extend(DB_HEAD)
    blobs.extend(WALK_HEAD)
    blobs.extend(NOTES)
    blobs.extend(MARKERS)
    blobs.extend(NAMES)
    blobs.extend(SITES)
    blobs.extend(TECHS)
    blobs.extend(PREFIXES)
    blobs.extend([GEAR, ORDER, EXTRACT, AISLE, END, JOB, WHO])
    for blob in blobs:
        if stated(blob, '-'):
            raise RuntimeError('static dash')
        for cue in cues:
            if stated(blob, cue, True):
                raise RuntimeError('static cue')


def make_tag(bag, used):
    span = len(PREFIXES) * 9000
    start = bag.rand(span)
    for step in range(span):
        n = (start + step) % span
        tag = PREFIXES[n % len(PREFIXES)] + '-' + str(1000 + (n // len(PREFIXES)) % 9000)
        if tag.casefold() not in used:
            used.add(tag.casefold())
            return tag
    raise RuntimeError('tag')


def make_serial(bag, used):
    for _ in range(30):
        block = bag.digest()
        serial = (
            string.ascii_uppercase[block[0] % 26]
            + string.ascii_lowercase[block[1] % 26]
            + str(1000 + int.from_bytes(block[2:4], 'big') % 9000)
            + string.ascii_uppercase[block[4] % 26]
        )
        if serial.casefold() not in used:
            used.add(serial.casefold())
            return serial
    raise RuntimeError('serial')


def make_rack(bag, used):
    start_r = bag.rand(9)
    start_u = bag.rand(40)
    for step in range(9 * 40):
        r = (start_r + step) % 9
        u = (start_u + step) % 40
        loc = 'R' + str(r + 1).zfill(2) + '-U' + str(u + 1).zfill(2)
        if loc.casefold() not in used:
            used.add(loc.casefold())
            return loc
    raise RuntimeError('rack')


def make_cabinet(bag, used):
    names = [name for name in NAMES if ('Cabinet ' + name).casefold() not in used]
    if not names:
        raise RuntimeError('cabinet')
    loc = 'Cabinet ' + names[bag.rand(len(names))]
    used.add(loc.casefold())
    return loc


def make_location(bag, used, rack):
    if rack:
        return make_rack(bag, used)
    return make_cabinet(bag, used)


def differ_serial(serial, bag, used):
    digits = [i for i, ch in enumerate(serial) if ch.isdigit()]
    span = len(digits) * 9
    start = bag.rand(span)
    for step in range(span):
        n = (start + step) % span
        chars = list(serial)
        pos = digits[n % len(digits)]
        chars[pos] = str((int(chars[pos]) + 1 + (n // len(digits))) % 10)
        cand = ''.join(chars)
        if cand.casefold() not in used:
            used.add(cand.casefold())
            return cand
    raise RuntimeError('serial change')


def is_rack(loc):
    return (
        len(loc) == 7
        and loc[0] == 'R'
        and loc[1:3].isdigit()
        and loc[3:5] == '-U'
        and loc[5:7].isdigit()
    )


def differ_location(loc, bag, used):
    if is_rack(loc):
        r = int(loc[1:3])
        u = int(loc[5:7])
        cands = [
            'R' + str(r) + '-U' + str(u).zfill(2),
            'R' + str(r).zfill(2) + '-U' + str((u % 40) + 1).zfill(2),
        ]
        for cand in cands:
            if cand != loc and cand.casefold() not in used:
                used.add(cand.casefold())
                return cand
        return make_rack(bag, used)
    names = [name for name in NAMES if ('Cabinet ' + name).casefold() not in used]
    if not names:
        raise RuntimeError('cabinet change')
    cand = 'Cabinet ' + names[bag.rand(len(names))]
    used.add(cand.casefold())
    return cand


def rack_for(name, idx, bag):
    if name == 'location':
        return idx % 2 == 0
    if name == 'both':
        return idx % 2 == 1
    if name == 'retired_wrongplate':
        return False
    return bag.rand(2) == 0


def apply_mode(value, mode, bag, used, kind):
    if mode == 'same':
        return value
    if mode == 'case':
        flipped = value.swapcase()
        if flipped == value or flipped.casefold() != value.casefold():
            raise RuntimeError('case flip')
        return flipped
    if mode == 'dash':
        return '-'
    if kind == 'serial':
        changed = differ_serial(value, bag, used)
    else:
        changed = differ_location(value, bag, used)
    if changed.casefold() == value.casefold():
        raise RuntimeError('mode unchanged')
    return changed


def json_line(pairs):
    parts = []
    for key, val in pairs:
        parts.append('"' + key + '":"' + val + '"')
    return '{' + ','.join(parts) + '}'


def fill_comp(style, rec):
    if style == 9:
        return json_line([
            ('asset', rec['asset_tag']),
            ('serial', rec['db_serial']),
            ('location', rec['db_location']),
            ('lifecycle', rec['status_cue']),
        ])
    return COMP_FMT[style].format(
        tag=rec['asset_tag'],
        serial=rec['db_serial'],
        loc=rec['db_location'],
        cue=rec['status_cue'],
    )


def fill_walk(style, rec):
    if style == 9:
        return json_line([
            ('asset', rec['asset_tag']),
            ('result', rec['field_cue']),
            ('serial', rec['field_serial']),
            ('location', rec['field_location']),
        ])
    return WALK_FMT[style].format(
        tag=rec['asset_tag'],
        cue=rec['field_cue'],
        fserial=rec['field_serial'],
        floc=rec['field_location'],
    )


def build_records(bag, idx):
    plan = PLANS[idx % len(PLANS)]
    style = idx % 10
    used = set()
    records = []
    for name in plan:
        status, check, ser_mode, loc_mode = MODES[name]
        rack = rack_for(name, idx, bag)
        tag = make_tag(bag, used)
        db_serial = make_serial(bag, used)
        db_location = make_location(bag, used, rack)
        field_serial = apply_mode(db_serial, ser_mode, bag, used, 'serial')
        field_location = apply_mode(db_location, loc_mode, bag, used, 'location')
        rec = {
            'asset_tag': tag,
            'db_serial': db_serial,
            'db_location': db_location,
            'db_status': status,
            'field_check': check,
            'field_serial': field_serial,
            'field_location': field_location,
            'status_cue': STATUS_CUES[status][bag.rand(3)],
            'field_cue': CHECK_CUES[check][bag.rand(3)],
        }
        records.append(rec)
    for rec in records:
        rec['comp'] = fill_comp(style, rec)
        rec['walk'] = fill_walk(style, rec)
    return records


def ordered_walks(bag, idx, records):
    if PAIRED[idx % 10] or len(records) < 2:
        return list(records)
    shift = 1 + bag.rand(len(records) - 1)
    return records[shift:] + records[:shift]


def marker_for(idx):
    word = MARKERS[idx % len(MARKERS)]
    extra = idx // len(MARKERS)
    if extra:
        word = word + ' ' + MARKERS[extra % len(MARKERS)]
    return word


def render(idx, records, walks):
    style = idx % 10
    lines = [
        TITLES[style],
        JOB + ' ' + marker_for(idx) + ' at ' + SITES[idx % len(SITES)] + '.',
        WHO + ' ' + TECHS[idx % len(TECHS)] + '.',
        GEAR,
        ORDER,
        DB_HEAD[style],
    ]
    if PAIRED[style]:
        for rec in records:
            pair = [rec['walk'], rec['comp']] if WALK_FIRST[style] else [rec['comp'], rec['walk']]
            lines.extend(pair)
            lines.append('')
    else:
        lines.append(EXTRACT)
        lines.extend(rec['comp'] for rec in records)
        lines.append('')
        lines.append(AISLE)
        if WALK_HEAD[style]:
            lines.append(WALK_HEAD[style])
        lines.extend(rec['walk'] for rec in walks)
        lines.append('')
    lines.append(NOTES[style])
    lines.append(END)
    return '\n'.join(lines)


def verify(text, records):
    status_all = STATUS_CUES['active'] + STATUS_CUES['retired']
    check_all = CHECK_CUES['read'] + CHECK_CUES['not_found']
    for rec in records:
        comp = rec['comp']
        walk = rec['walk']
        if text.count(comp) != 1 or text.count(walk) != 1 or comp == walk:
            raise RuntimeError('line count')
        if stated(comp, '-'):
            raise RuntimeError('computer dash')
        if cue_hits(comp, status_all) != [rec['status_cue']]:
            raise RuntimeError('status cue')
        if cue_hits(comp, check_all):
            raise RuntimeError('field cue on computer')
        if cue_hits(walk, check_all) != [rec['field_cue']]:
            raise RuntimeError('field cue')
        if cue_hits(walk, status_all):
            raise RuntimeError('status cue on walk')
        if rec['field_check'] == 'not_found':
            if rec['field_serial'] != '-' or rec['field_location'] != '-':
                raise RuntimeError('missing dash value')
            if not stated(walk, '-'):
                raise RuntimeError('dash not stated')
        elif stated(walk, '-'):
            raise RuntimeError('stray walk dash')
        for value in (rec['asset_tag'], rec['db_serial'], rec['db_location']):
            if not stated(comp, value):
                raise RuntimeError('computer fact')
        for value in (rec['asset_tag'], rec['field_serial'], rec['field_location']):
            if not stated(walk, value):
                raise RuntimeError('walk fact')
        for value in (
            rec['asset_tag'], rec['db_serial'], rec['db_location'],
            rec['field_serial'], rec['field_location'],
        ):
            if not value.strip() or not stated(text, value):
                raise RuntimeError('fact missing')
        if not stated(text, rec['status_cue'], True) or not stated(text, rec['field_cue'], True):
            raise RuntimeError('cue missing')


def facts_for(records):
    cleaned = []
    for rec in records:
        cleaned.append({
            'asset_tag': rec['asset_tag'],
            'db_serial': rec['db_serial'],
            'db_location': rec['db_location'],
            'db_status': rec['db_status'],
            'field_check': rec['field_check'],
            'field_serial': rec['field_serial'],
            'field_location': rec['field_location'],
        })
    return {'records': cleaned}


def folded(text):
    return ' '.join(text.split()).lower()


def template_of(text):
    out = []
    digit = False
    space = False
    for ch in text:
        if ch.isdigit():
            if not digit:
                out.append('0')
            digit = True
            space = False
        elif ch.isspace():
            if not space:
                out.append(' ')
            space = True
            digit = False
        else:
            out.append(ch)
            digit = False
            space = False
    return ''.join(out)


def ok_id(value):
    if not value.startswith('v-'):
        return False
    body = value[2:]
    if not body or len(body) > 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    assert_static()
    bag = Bag(args.seed)
    rows = []
    seen_fold = set()
    seen_id = set()
    seen_template = {}
    seen_status = set()
    seen_check = set()
    for idx in range(args.per_task):
        records = build_records(bag, idx)
        walks = ordered_walks(bag, idx, records)
        text = render(idx, records, walks)
        verify(text, records)
        row_id = 'v-1325-' + str(idx).zfill(2)
        row = {
            'id': row_id,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts_for(records),
        }
        if set(row) != {'id', 'sample_no', 'input', 'facts'} or not ok_id(row_id):
            raise RuntimeError('row shape')
        if type(row['sample_no']) is not int or row['sample_no'] != SAMPLE_NO:
            raise RuntimeError('sample')
        fold = folded(text)
        if fold in seen_fold or row_id in seen_id:
            raise RuntimeError('dup')
        seen_fold.add(fold)
        seen_id.add(row_id)
        key = template_of(text)
        seen_template[key] = seen_template.get(key, 0) + 1
        for rec in records:
            seen_status.add(rec['db_status'])
            seen_check.add(rec['field_check'])
        rows.append(row)
    if len(rows) >= 2 and max(seen_template.values()) > len(rows) // 2:
        raise RuntimeError('template')
    if rows and (seen_status != {'active', 'retired'} or seen_check != {'read', 'not_found'}):
        raise RuntimeError('enum')
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
