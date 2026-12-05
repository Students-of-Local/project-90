import argparse
import hashlib
import json
import sys

NL = '''
'''

PRINTERS = [
    'Foothill Print Co',
    'Westmill Graphics',
    'Quarry Street Press',
    'Elmford Imaging',
    'Redoak Print Co',
    'Bramble Impressions',
    'Fairview Repro',
    'Kestrel Sheetfed',
    'Glassford Offset Ltd',
    'Pinehollow Graphics',
    'Marlow Commercial Print',
    'Oakbend Imaging',
    'Millrace Offset Ltd',
    'Silvermaple Litho',
    'Copperline Press',
    'Hearthstone Graphics',
]
PEOPLE = [
    'Avery Cole',
    'Jordan Hale',
    'Priya Sen',
    'Marcus Bell',
    'Elena Voss',
    'Samir Shah',
    'Nora Pell',
    'Chris Adeyemi',
]
JOBS = [
    'Spring Catalog',
    'Alumni Review',
    'County Fair Program',
    'Museum Gallery Guide',
    'Harvest Cookbook',
    'Transit Map Book',
    'Garden Quarterly',
    'Workshop Handbook',
    'River Festival Program',
    'Neighborhood Yearbook',
]
MONTH_DAYS = [0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
TEMPLATE_METHOD = [
    'electronic_transfer',
    'mail',
    'hand_delivery',
    'courier',
    'electronic_transfer',
    'mail',
    'hand_delivery',
    'courier',
    'electronic_transfer',
    'mail',
]
CUES = {
    'electronic_transfer': ['ftp', 'uploaded', 'electronic'],
    'mail': ['mailed', 'postal'],
    'hand_delivery': ['hand delivered', 'in person'],
    'courier': ['overnight', 'courier'],
}
YES_CUES = ['complete', 'all files included']
NO_CUES = ['missing', 'incomplete']
HEADERS = [
    'PREPRESS JOB JACKET',
    'FRONT COUNTER OUTGOING LOG',
    'FRONT DESK VISITOR SLIP',
    'LOADING DOCK WAYBILL',
    'IMAGING MEMO',
    'STUDIO MAILING NOTE',
    'PLATE ROOM BENCH LOG',
    'SHIPPING CLIPBOARD',
    'NIGHT RAIL CARD',
    'WINDOW DROP SHEET',
]
VERBS = [
    'Transmit the publication master for production into film and plates.',
    'Mail the publication master for production into film and plates.',
    'Deliver the publication master for production into film and plates.',
    'Deliver the publication master for production into film and plates.',
    'Transmit the publication master for production into film and plates.',
    'Mail the publication master for production into film and plates.',
    'Deliver the publication master for production into film and plates.',
    'Deliver the publication master for production into film and plates.',
    'Transmit the publication master for production into film and plates.',
    'Mail the publication master for production into film and plates.',
]
LABELS = [
    'Printer vendor',
    'Printer account',
    'Printer receiver',
    'Printer consignee',
    'Printer imager',
    'Printer addressee',
    'Printer plant',
    'Printer destination',
    'Printer house',
    'Sack printer',
]
DATE_LABELS = [
    'Dispatch date on the jacket',
    'Date stamped at the counter',
    'Date on the visitor slip',
    'Pickup date on the waybill',
    'Date in the memo',
    'Receipt date',
    'Date of arrival',
    'Date on the clipboard',
    'Date on the rail',
    'Date at the window',
]
LEADS = [
    'Jacket closeout says',
    'Counter note says',
    'Desk note says',
    'Carton note says',
    'Memo line says',
    'Studio line says',
    'Bench line says',
    'Clipboard line says',
    'Rail line says',
    'Window line says',
]
CLOSES = {
    'complete': 'the publication master is complete.',
    'all files included': 'all files included.',
    'missing': 'a font is missing.',
    'incomplete': 'the publication master is incomplete.',
}
METHOD_LINES = [
    {
        'ftp': 'The drop the operator used is ftp.',
        'uploaded': 'The copy was uploaded before the jacket closed.',
        'electronic': 'The path out of prepress is electronic.',
    },
    {
        'mailed': 'The clerk noted the piece was mailed before noon.',
        'postal': 'The clerk noted the piece went by postal service before noon.',
    },
    {
        'hand delivered': 'The runner hand delivered the bundle at the desk.',
        'in person': 'The runner came in person with the bundle.',
    },
    {
        'overnight': 'The dock booked overnight service for the carton.',
        'courier': 'The dock booked a courier for the carton.',
    },
    {
        'ftp': 'Send the packet over ftp.',
        'uploaded': 'The packet was uploaded to the plant folder.',
        'electronic': 'Move the packet by electronic means.',
    },
    {
        'mailed': 'The studio mailed the envelope this morning.',
        'postal': 'The studio used postal service for the envelope.',
    },
    {
        'hand delivered': 'Arrival note records hand delivered from the studio.',
        'in person': 'Arrival note records in person from the studio.',
    },
    {
        'overnight': 'Book overnight from the shipping desk.',
        'courier': 'Book a courier from the shipping desk.',
    },
    {
        'ftp': 'Channel marked on the rail is ftp.',
        'uploaded': 'Channel marked on the rail is an uploaded copy.',
        'electronic': 'Channel marked on the rail is electronic.',
    },
    {
        'mailed': 'The sack was mailed at the window.',
        'postal': 'The sack moved by postal service at the window.',
    },
]
FILLERS = [
    'Ink is black only. Stock is uncoated book. Trim is 8.5 by 11 inches.',
    'Stamp pad is red. The drawer is the left one. Bin label is spring.',
    'The badge was a blue sticker. The door used was the side door.',
    'The carton is brown. The tape is clear. The scale was busy.',
    'Use yellow paper for the memo. Leave the gray folder on the shelf.',
    'The staple sits at the top left. The receipt is the small white slip.',
    'After imaging, use rack C. The pencil stays on the bench.',
    'The clipboard is the metal one. The pallet is empty.',
    'Sign the margin in pencil. The lamp on the rail is on.',
    'Keep the pink carbon. The blotter is green.',
]
SCRATCHES = [
    'An earlier pencil scratch on the trim was crossed out.',
    'An earlier bin number was crossed out on the left margin.',
    'An earlier badge color was crossed out.',
    'An earlier carton count was crossed out.',
    'An earlier subject line was crossed out.',
    'An earlier staple position was crossed out.',
    'An earlier rack letter was crossed out.',
    'An earlier pallet spot was crossed out.',
    'An earlier lamp note was crossed out.',
    'An earlier blotter color was crossed out.',
]
TAILS = [
    'Jacket stays with the flat until imaging starts.',
    'The log sheet stays in the front drawer.',
    'Pin the slip to the board until the plate room collects it.',
    'White copy stays in the dock tray.',
    'File the memo behind the page plan.',
    'Staple the receipt to this note.',
    'Return the log to the bench drawer after imaging.',
    'This note is not a second packing list.',
    'The rail clears when the lead signs the margin.',
    'Store the carbon under the blotter.',
]
ORDERS = [
    ['meta', 'verb', 'method', 'close', 'who', 'when', 'scratch', 'filler', 'tail'],
    ['when', 'who', 'verb', 'close', 'method', 'meta', 'filler', 'scratch', 'tail'],
    ['who', 'when', 'meta', 'verb', 'method', 'close', 'scratch', 'tail', 'filler'],
    ['meta', 'who', 'method', 'verb', 'when', 'close', 'filler', 'tail', 'scratch'],
    ['close', 'verb', 'method', 'when', 'who', 'meta', 'scratch', 'filler', 'tail'],
    ['who', 'verb', 'when', 'method', 'close', 'scratch', 'meta', 'tail', 'filler'],
    ['when', 'meta', 'method', 'who', 'verb', 'close', 'tail', 'filler', 'scratch'],
    ['close', 'when', 'verb', 'who', 'method', 'filler', 'meta', 'scratch', 'tail'],
    ['method', 'verb', 'who', 'when', 'close', 'meta', 'tail', 'scratch', 'filler'],
    ['when', 'close', 'verb', 'method', 'who', 'scratch', 'filler', 'meta', 'tail'],
]
MARKS = [
    'north', 'south', 'east', 'west', 'river',
    'field', 'hill', 'lake', 'stone', 'bridge',
]
ALL_METHOD_CUES = [cue for group in CUES.values() for cue in group]
ALL_COMPLETE_CUES = YES_CUES + NO_CUES
META_LINES = [
    ('Title', 'Operator', 'Page count', 'Ticket'),
    ('Piece', 'Clerk', 'Sheets', 'Bin'),
    ('Brought for', 'Host', 'Flats', 'Slip'),
    ('Carton for', 'Packed by', 'Sheets', 'Waybill'),
    ('Subject', 'From', 'Pages', 'Reference'),
    ('Job', 'Writer', 'Sheets', 'Studio tag'),
    ('Waiting title', 'Bench lead', 'Flats', 'Bench tag'),
    ('Clipboard job', 'Left by', 'Sheets', 'Dock tag'),
    ('Rail title', 'Operator', 'Forms', 'Rail tag'),
    ('Sack title', 'Asked by', 'Sheets', 'Window tag'),
]


def digest(seed, n):
    return hashlib.sha256(f'{seed}-{n}'.encode()).digest()


def present(text, phrase, ignore_case=False):
    hay = text.lower() if ignore_case else text
    needle = phrase.lower() if ignore_case else phrase
    if not needle.strip():
        return False
    start = 0
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return False
        end = at + len(needle)
        before = hay[at - 1] if at else ''
        after = hay[end] if end < len(hay) else ''
        if (before == '' or not before.isalnum()) and (after == '' or not after.isalnum()):
            return True
        start = at + 1


def make_date(block, leap_day=False, month_end=False):
    year = 2024 + (block[0] % 4)
    month = 1 + (block[1] % 12)
    if leap_day:
        return '2024-02-29'
    leap = month == 2 and year % 4 == 0
    last = 29 if leap else MONTH_DAYS[month]
    day = last if month_end else 1 + (block[2] % last)
    return f'{year:04d}-{month:02d}-{day:02d}'


def guard(text, facts):
    printer = facts['printer']
    date = facts['dispatch_date']
    method = facts['method']
    complete = facts['complete']
    if text.count(printer) != 1 or not present(text, printer):
        raise SystemExit('printer not stated once')
    if text.count(date) != 1 or not present(text, date):
        raise SystemExit('date not stated once')
    if 'publication master' not in text or 'film and plates' not in text:
        raise SystemExit('task phrase missing')
    chosen_m = None
    for cue in CUES[method]:
        if present(text, cue, True):
            if chosen_m is not None:
                raise SystemExit('two method cues')
            chosen_m = cue
    if chosen_m is None:
        raise SystemExit('method cue missing')
    for cue in ALL_METHOD_CUES:
        if cue != chosen_m and present(text, cue, True):
            raise SystemExit('extra method cue ' + cue)
    chosen_c = None
    allowed = YES_CUES if complete == 'yes' else NO_CUES
    for cue in ALL_COMPLETE_CUES:
        if present(text, cue, True):
            if cue not in allowed or chosen_c is not None:
                raise SystemExit('complete cue clash ' + cue)
            chosen_c = cue
    if chosen_c is None:
        raise SystemExit('complete cue missing')
    if method == 'electronic_transfer' and 'Transmit ' not in text:
        raise SystemExit('transmit missing')
    if method == 'mail' and 'Mail ' not in text:
        raise SystemExit('mail verb missing')
    if method in ('hand_delivery', 'courier') and 'Deliver ' not in text:
        raise SystemExit('deliver verb missing')


def meta_block(kind, job, person, pages, ticket):
    title, who, count, tag = META_LINES[kind]
    return NL.join([
        f'{title}: {job}',
        f'{who}: {person}',
        f'{count}: {pages}',
        f'{tag}: {ticket}',
    ])


def build(seed, count):
    head = digest(seed, 0)
    flip = head[0] % 2
    shift = head[1] % len(PRINTERS)
    offsets = {
        'electronic_transfer': head[2] % 3,
        'mail': head[3] % 2,
        'hand_delivery': head[4] % 2,
        'courier': head[5] % 2,
    }
    yes_off = head[6] % 2
    no_off = head[7] % 2
    seen = {key: 0 for key in offsets}
    yes_seen = 0
    no_seen = 0
    tag = head[:3].hex()
    rows = []
    for i in range(count):
        block = digest(seed, i + 1)
        kind = i % 10
        method = TEMPLATE_METHOD[kind]
        mcue = CUES[method][(seen[method] + offsets[method]) % len(CUES[method])]
        seen[method] += 1
        complete = 'yes' if ((i % 2) ^ flip) == 0 else 'no'
        if complete == 'yes':
            ccue = YES_CUES[(yes_seen + yes_off) % 2]
            yes_seen += 1
        else:
            ccue = NO_CUES[(no_seen + no_off) % 2]
            no_seen += 1
        printer = PRINTERS[(shift + i) % len(PRINTERS)]
        person = PEOPLE[block[3] % len(PEOPLE)]
        job = JOBS[block[4] % len(JOBS)]
        pages = 12 + (block[5] % 240)
        ticket = 2400 + int.from_bytes(block[6:8], 'big') % 7000
        date = make_date(block, leap_day=(kind == 7), month_end=(kind == 3))
        parts = {
            'meta': meta_block(kind, job, person, pages, ticket),
            'verb': VERBS[kind],
            'method': METHOD_LINES[kind][mcue],
            'close': LEADS[kind] + ' ' + CLOSES[ccue],
            'who': LABELS[kind] + NL + printer,
            'when': DATE_LABELS[kind] + NL + date,
            'scratch': SCRATCHES[kind],
            'filler': FILLERS[kind],
            'tail': TAILS[kind],
        }
        chunks = [HEADERS[kind]]
        chunks.extend(parts[key] for key in ORDERS[kind])
        if i >= 10:
            chunks.append('Batch folio ' + MARKS[i % 10] + ' ' + MARKS[(i // 10) % 10] + '.')
        text = NL.join(chunks)
        facts = {
            'printer': printer,
            'method': method,
            'dispatch_date': date,
            'complete': complete,
        }
        guard(text, facts)
        rows.append({
            'id': f'v-{tag}-{i:02d}',
            'sample_no': 1139,
            'input': text,
            'facts': facts,
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + NL)


if __name__ == '__main__':
    main()
