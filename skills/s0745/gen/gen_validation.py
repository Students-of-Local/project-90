import argparse
import datetime
import hashlib
import json

SAMPLE = 745

KIND_CUES = {
    'final artwork': ['final artwork', 'delivered final'],
    'working draft': ['working draft', 'WIP file'],
    'photo': ['photograph', 'photo shoot image'],
    'duplicate copy': ['duplicate copy', 'dupe'],
}
APPR_CUES = {
    'signed off': ['client signed off', 'sign-off received'],
    'awaiting sign-off': ['awaiting sign-off', 'sign-off pending'],
}
LIC_CUES = {
    'owned': ['owned in-house', 'own work'],
    'licensed': ['stock license active', 'license current'],
    'license expired': ['stock license expired', 'license lapsed'],
}
ALL_CUES = [cue for table in (KIND_CUES, APPR_CUES, LIC_CUES) for opts in table.values() for cue in opts]

CLIENTS = [
    'Bramble Mill', 'Sable County Fair', 'Ivy Street Books', 'Red Kettle Diner',
    'Cinder Lane', 'Yellow Pier Market', 'Glasshouse Pottery', 'North Elm Library',
    'Plover Transit', 'Hearthstone Bakery', 'Kindling Outfitters', 'Blue Heron Inn',
    'Marigold Press', 'Little Anvil Toys', 'Paperwhistle Cards', 'Southwind Marina',
    'Orchard Street Clinic', 'Fennel and Rye', 'Copper Lantern', 'Westbrook Grain',
]
FINAL_PIECES = [
    'Logo Lockup', 'Cover Spread', 'Label Set', 'Wordmark', 'Masthead', 'Pack Face',
    'Poster Comp', 'Card Face', 'Window Cling', 'Hang Tag', 'Menu Board', 'Vehicle Panel',
]
DRAFT_PIECES = [
    'Banner Study', 'Layout Pass', 'Interior Grid', 'Poster Study', 'Flyer Pass',
    'Site Frame', 'Menu Study', 'Sign Study', 'Spread Pass', 'Deck Pass',
]
PHOTO_BITS = [
    'Ramp View', 'Staff Group', 'Counter Stack', 'Window Display', 'Kiln Shot',
    'Van Exterior', 'Booth Detail', 'Aisle End', 'Night Sign', 'Table Setup',
]
FINAL_EXT = ['.ai', '.pdf', '.eps', '.svg']
DRAFT_EXT = ['.psd', '.indd', '.ai', '.fig']
PHOTO_EXT = ['.jpg', '.tif', '.png', '.cr2']
SUFFIXES = [' copy', ' (2)', ' - Copy', ' copy 2']
WHO = ['Ada Pell', 'Luis Okonkwo', 'Jon Hart', 'Cara Ibarra', 'Ned Cho', 'Ann Voss', 'Mo Berg', 'Ruth Salim']
SLEEVES = ['flat sleeve', 'mailing tube', 'clam shell', 'deep drawer']
NOTES = [
    'Scanned from the flat-file drawer.',
    'Brought over during the room change.',
    'The sleeve sticker was faded.',
    'Sat behind the printed sample.',
    'Tagged when the cabinet was shifted.',
    'No pencil note on the sleeve.',
]
STUDIOS = [
    'Lumen and Grain Studio', 'Northroom Graphics', 'Paper Lantern Studio',
    'Lowtide Design', 'Second Shelf Studio', 'Bright Parcel Graphics',
    'Oakline Design Office', 'Fieldnote Design Office',
]
PLACES = [
    'elm cabinet', 'cedar cabinet', 'birch cabinet', 'alder cabinet', 'maple cabinet',
    'spruce cabinet', 'poplar cabinet', 'willow cabinet', 'hazel cabinet', 'rowan cabinet',
    'aspen cabinet', 'larch cabinet',
]
DRAWERS = [
    'red tab', 'blue tab', 'green tab', 'gold tab', 'gray tab', 'ivory tab',
    'navy tab', 'rust tab', 'olive tab', 'plum tab', 'sand tab', 'ink tab',
]
LABELS = [
    {'name': 'Piece title', 'kind': 'Recorded class', 'date': 'Saved on', 'approval': 'Client mark', 'license': 'Usage note'},
    {'name': 'Shelf title', 'kind': 'Piece class', 'date': 'Date on file', 'approval': 'Client line', 'license': 'Usage entry'},
    {'name': 'Registered piece', 'kind': 'Sleeve class', 'date': 'Date stamp', 'approval': 'Client check', 'license': 'Usage notation'},
    {'name': 'Sleeve title', 'kind': 'Class on sleeve', 'date': 'Saved stamp', 'approval': 'Client notation', 'license': 'Usage line'},
]
OPENERS = [
    'Please maintain the archive of images, photos and previous work products on this shelf.',
    'Work order: maintain the archive of images, photos and previous work products before the cabinet is relabeled.',
    'The production lead asked the studio to maintain the archive of images, photos and previous work products shown here.',
    'Use this register to maintain the archive of images, photos and previous work products for the active accounts.',
    'Tonight the pass is to maintain the archive of images, photos and previous work products, then return the sleeves.',
    'Note from the archive desk: maintain the archive of images, photos and previous work products in the order printed.',
    'Client services sent this packet so we can maintain the archive of images, photos and previous work products.',
]
HEADS = [
    'Each piece below is one register row. Keep the printed order.',
    'Print order is the register order. One piece, one row.',
    'Do not resort these pieces. The printed sequence is the register.',
    'The rows below stay in shelf order, one piece each.',
]
CLOSERS = [
    'Return the sleeves to the cabinet when the pass is done.',
    'The studio manager keeps the cabinet key.',
    'No vendor bill is attached to this packet.',
    'Questions stay with the archive desk.',
    'The printed sequence is the one that goes back on the shelf.',
]


class Bag:
    def __init__(self, seed, n):
        self.seed = str(seed)
        self.n = int(n)
        self.k = 0

    def _num(self):
        self.k += 1
        seed, n = self.seed, self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        mixed = hashlib.sha256(digest + b':' + str(self.k).encode()).digest()
        return int.from_bytes(mixed[:8], 'big')

    def rand(self, lo, hi):
        return lo + self._num() % (hi - lo + 1)

    def pick(self, items):
        return items[self.rand(0, len(items) - 1)]

    def shuffle(self, items):
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.rand(0, i)
            out[i], out[j] = out[j], out[i]
        return out


def appears(text, phrase):
    if not phrase or not phrase.strip():
        return False
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ''
        after_at = found + len(phrase)
        after = text[after_at] if after_at < len(text) else ''
        if (not before or not before.isalnum()) and (not after or not after.isalnum()):
            return True
        start = found + 1


def contains_cue(name):
    low = name.lower()
    return any(appears(low, cue.lower()) for cue in ALL_CUES)


def split_ext(name):
    dot = name.rfind('.')
    return name[:dot], name[dot:]


def with_suffix(name, suffix):
    stem, ext = split_ext(name)
    return stem + suffix + ext


def with_comma(value):
    text = str(value)
    parts = []
    while text:
        parts.append(text[-3:])
        text = text[:-3]
    return ','.join(reversed(parts))


def mint(names, base):
    stem0, ext0 = split_ext(base)
    name = base
    guard = 0
    while guard < 40 and (
        any(appears(name.lower(), other.lower()) or appears(other.lower(), name.lower()) for other in names)
        or contains_cue(name)
    ):
        guard += 1
        name = f'{stem0} mark {guard}{ext0}'
        if contains_cue(name):
            name = f'Shelfpiece {guard}{ext0}'
    names.append(name)
    return name


def cue_for(table, value, n, slot):
    options = table[value]
    return options[(n + slot) % len(options)]


def on_day(day, offset):
    return (day + datetime.timedelta(days=offset)).isoformat()


def pick_cutoff(bag, n):
    day = datetime.date(2018, 5, 1) + datetime.timedelta(days=bag.rand(0, 2100))
    if n % 7 == 0:
        return datetime.date(day.year, 1, 1)
    if n % 7 == 1:
        return datetime.date(day.year, day.month, 1)
    return day


def make_name(bag, rec, n, clients, names, stems):
    kind = rec['kind']
    role = rec['role']
    client = clients[bag.rand(0, 1)]
    if kind == 'duplicate copy':
        base = stems[bag.rand(0, len(stems) - 1)]
        return mint(names, with_suffix(base, bag.pick(SUFFIXES)))
    if kind == 'photo':
        if role == 'photo' and n % 5 == 1:
            base = f"{client} {bag.pick(FINAL_PIECES)}{bag.pick(PHOTO_EXT)}"
        elif role == 'photo' and n % 5 == 4:
            bit = bag.pick(PHOTO_BITS).replace(' ', '_').lower()
            base = f"{bit}_{bag.rand(1, 99):02d}{bag.pick(PHOTO_EXT)}"
        elif role == 'photo' and bag.rand(0, 1) == 0:
            bit = bag.pick(PHOTO_BITS).replace(' ', '_').lower()
            base = f"{bit}_{bag.rand(1, 99):02d}{bag.pick(PHOTO_EXT)}"
        else:
            base = f"{bag.pick(PHOTO_BITS)} {bag.rand(1000, 8999)}{bag.pick(PHOTO_EXT)}"
        return mint(names, base)
    if kind == 'final artwork' and role == 'final-signed' and n % 5 == 0:
        return mint(names, f"{bag.pick(PHOTO_BITS)} {bag.rand(10, 99)}{bag.pick(FINAL_EXT)}")
    if kind == 'final artwork':
        return mint(names, f"{client} {bag.pick(FINAL_PIECES)}{bag.pick(FINAL_EXT)}")
    return mint(names, f"{client} {bag.pick(DRAFT_PIECES)}{bag.pick(DRAFT_EXT)}")


def build_files(bag, n, cutoff):
    slot = 0

    def add(kind, approval, license_value, offset, role):
        nonlocal slot
        slot += 1
        return {
            'kind': kind,
            'approval': approval,
            'license': license_value,
            'last_modified': on_day(cutoff, offset),
            'kind_cue': cue_for(KIND_CUES, kind, n, slot),
            'approval_cue': cue_for(APPR_CUES, approval, n, slot),
            'license_cue': cue_for(LIC_CUES, license_value, n, slot),
            'role': role,
        }

    live = 'owned' if n % 2 == 0 else 'licensed'
    other = 'licensed' if live == 'owned' else 'owned'
    signed_offset = 0 if n % 4 == 1 else -bag.rand(20, 400)
    records = [
        add('final artwork', 'signed off', live, signed_offset, 'final-signed'),
        add('final artwork', 'awaiting sign-off', other, bag.rand(-12, 180), 'final-wait'),
        add('working draft', 'awaiting sign-off', bag.pick(['owned', 'licensed']), -1, 'draft-before'),
        add('working draft', 'signed off', bag.pick(['owned', 'licensed']), 0, 'draft-equal'),
        add('working draft', 'signed off', bag.pick(['owned', 'licensed']), 1, 'draft-after'),
        add('working draft', 'signed off', bag.pick(['owned', 'licensed']), -bag.rand(45, 420), 'draft-far'),
        add('photo', 'signed off', bag.pick(['owned', 'licensed']), bag.rand(-80, 80), 'photo'),
        add('duplicate copy', 'signed off', bag.pick(['owned', 'licensed']), bag.rand(-25, 25), 'dupe'),
    ]
    expired_kind = ['final artwork', 'working draft', 'photo', 'duplicate copy'][n % 4]
    if expired_kind == 'working draft':
        expired_off = -bag.rand(30, 240)
    elif expired_kind == 'final artwork':
        expired_off = -bag.rand(15, 200)
    else:
        expired_off = bag.rand(-20, 20)
    records.append(add(expired_kind, 'signed off', 'license expired', expired_off, 'expired'))
    if expired_kind != 'duplicate copy':
        records.append(add('duplicate copy', 'signed off', 'license expired', bag.rand(-8, 8), 'expired-dupe'))

    first = bag.rand(0, len(CLIENTS) - 1)
    second = (first + 1 + bag.rand(0, len(CLIENTS) - 2)) % len(CLIENTS)
    clients = [CLIENTS[first], CLIENTS[second]]
    names = []
    stems = []
    for rec in records:
        if rec['kind'] == 'duplicate copy':
            continue
        rec['file_name'] = make_name(bag, rec, n, clients, names, stems)
        stems.append(rec['file_name'])
    for rec in records:
        if rec['kind'] == 'duplicate copy':
            rec['file_name'] = make_name(bag, rec, n, clients, names, stems)
    return bag.shuffle(records)


def field_pairs(rec, labs):
    return [
        (labs['name'], rec['file_name']),
        (labs['kind'], rec['kind_cue']),
        (labs['date'], rec['last_modified']),
        (labs['approval'], rec['approval_cue']),
        (labs['license'], rec['license_cue']),
    ]


def extras(bag):
    return [
        ('Packer', bag.pick(WHO)),
        ('Kilobytes', with_comma(bag.rand(80, 60000))),
        ('Sleeve', bag.pick(SLEEVES)),
    ]


def render_cards(bag, files, labs):
    blocks = []
    for index, rec in enumerate(files, 1):
        pairs = bag.shuffle(field_pairs(rec, labs) + extras(bag))
        lines = [f'Sleeve {index}']
        lines.extend(f'{label}: {value}' for label, value in pairs)
        if bag.rand(0, 2) != 0:
            lines.append('Note: ' + bag.pick(NOTES))
        blocks.append('\n'.join(lines))
    return '\n\n'.join(blocks)


def render_tsv(bag, files, labs):
    keys = bag.shuffle(['name', 'kind', 'date', 'approval', 'license', 'packer', 'kilo', 'sleeve'])
    headers = {
        'name': labs['name'], 'kind': labs['kind'], 'date': labs['date'],
        'approval': labs['approval'], 'license': labs['license'],
        'packer': 'Packer', 'kilo': 'Kilobytes', 'sleeve': 'Sleeve',
    }
    rows = ['\t'.join(headers[key] for key in keys)]
    for rec in files:
        extra = {label: value for label, value in extras(bag)}
        data = {
            'name': rec['file_name'], 'kind': rec['kind_cue'], 'date': rec['last_modified'],
            'approval': rec['approval_cue'], 'license': rec['license_cue'],
            'packer': extra['Packer'], 'kilo': extra['Kilobytes'], 'sleeve': extra['Sleeve'],
        }
        rows.append('\t'.join(data[key] for key in keys))
    return '\n'.join(rows)


def render_inline(bag, files, labs, sep):
    blocks = []
    for index, rec in enumerate(files, 1):
        pairs = bag.shuffle(field_pairs(rec, labs) + [('Packer', bag.pick(WHO))])
        lines = [f'Entry {index}', sep.join(f'{label}: {value}' for label, value in pairs)]
        if bag.rand(0, 2) == 0:
            lines.append('Note: ' + bag.pick(NOTES))
        blocks.append('\n'.join(lines))
    return '\n\n'.join(blocks)


def render_meeting(bag, files, labs):
    blocks = []
    for index, rec in enumerate(files, 1):
        pairs = bag.shuffle(field_pairs(rec, labs))
        lines = [f'Handout item {index}']
        lines.extend(f'{value} << {label}' for label, value in pairs)
        if bag.rand(0, 1) == 0:
            lines.append('Margin: ' + bag.pick(NOTES))
        blocks.append('\n'.join(lines))
    return '\n\n'.join(blocks)


def render_dam(bag, files, labs):
    keys = bag.shuffle(['name', 'kind', 'date', 'approval', 'license'])
    letters = ['A', 'B', 'C', 'D', 'E']
    guide = '; '.join(f'{letter} = {labs[key]}' for letter, key in zip(letters, keys))
    lines = [f'Export columns: {guide}.']
    for rec in files:
        data = {
            'name': rec['file_name'], 'kind': rec['kind_cue'], 'date': rec['last_modified'],
            'approval': rec['approval_cue'], 'license': rec['license_cue'],
        }
        bits = [f'{letter}: {data[key]}' for letter, key in zip(letters, keys)]
        if bag.rand(0, 1) == 0:
            bits.append('packer ' + bag.pick(WHO))
        lines.append(' // '.join(bits))
    return '\n'.join(lines)


def render_boxes(bag, files, labs):
    lines = []
    for index, rec in enumerate(files, 1):
        pairs = bag.shuffle(field_pairs(rec, labs) + [('Sleeve', bag.pick(SLEEVES))])
        body = ' ~ '.join(f'{label}: {value}' for label, value in pairs)
        lines.append(f'Crate line {index} ~ {body} ~ packer {bag.pick(WHO)}')
    return '\n'.join(lines)


def policy_text(n, day):
    stated_day = day.isoformat()
    options = [
        f'Retention policy: working drafts modified before {stated_day} are stale.',
        f'Cabinet door policy: working drafts modified before {stated_day} are stale.',
        f'Shelf policy for this pass: working drafts modified before {stated_day} are stale.',
        f'Posted retention policy: working drafts modified before {stated_day} are stale.',
        f'Policy sheet from the archive desk: working drafts modified before {stated_day} are stale.',
    ]
    return options[n % len(options)]


def render_body(bag, n, files, labs):
    kind = n % 7
    if kind == 0:
        return render_cards(bag, files, labs)
    if kind == 1:
        return render_tsv(bag, files, labs)
    if kind == 2:
        return render_inline(bag, files, labs, ' // ')
    if kind == 3:
        return render_inline(bag, files, labs, ' :: ')
    if kind == 4:
        return render_meeting(bag, files, labs)
    if kind == 5:
        return render_dam(bag, files, labs)
    return render_boxes(bag, files, labs)


def assemble(n, policy, body):
    studio = STUDIOS[n % len(STUDIOS)]
    where = f'{PLACES[n % len(PLACES)]}, {DRAWERS[(n * 3) % len(DRAWERS)]}'
    head = '\n'.join([
        studio,
        'Shelf register for the design archive',
        f'Location: {where}.',
        OPENERS[n % len(OPENERS)],
        HEADS[n % len(HEADS)],
    ])
    closer = CLOSERS[n % len(CLOSERS)]
    place = n % 3
    if place == 0:
        chunks = [head, policy, body, closer]
    elif place == 1:
        chunks = [head, body, closer, policy]
    else:
        chunks = [head, policy, closer, body]
    return '\n\n'.join(chunks)


def build(seed, n):
    seed = str(seed)
    n = int(n)
    bag = Bag(seed, n)
    cutoff = pick_cutoff(bag, n)
    records = build_files(bag, n, cutoff)
    labs = LABELS[n % len(LABELS)]
    text = assemble(n, policy_text(n, cutoff), render_body(bag, n, records, labs))
    files = [
        {
            'file_name': rec['file_name'],
            'kind': rec['kind'],
            'last_modified': rec['last_modified'],
            'approval': rec['approval'],
            'license': rec['license'],
        }
        for rec in records
    ]
    digest = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:6]
    return {
        'id': f'v-t745-{n:02d}-{digest}',
        'sample_no': SAMPLE,
        'input': text,
        'facts': {'stale_before': cutoff.isoformat(), 'files': files},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n), ensure_ascii=False))


if __name__ == '__main__':
    main()
