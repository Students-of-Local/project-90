import argparse
import hashlib
import json

SAMPLE_NO = 1139
NL = chr(10)

PUBLICATIONS = [
    'Cedar Ridge Civic Bulletin',
    'Northline Trade Digest',
    'Elm Street Parish Newsletter',
    'Millworks Product Catalog',
    'Lakeshore Alumni Magazine',
    'Red Oak Field Guide',
    'Westbridge Annual Report',
    'Ironwood Technical Manual',
    'Southbank Arts Calendar',
    'Clearwater Utility Handbook',
    'Fairgrounds Event Program',
    'Brookfield Zoning Code',
    'Orchard Hill Cookbook',
    'Station Twelve Safety Manual',
    'Copperline Museum Guide',
    'Ashford County Directory',
]

PRINTERS = [
    'Hartwell Press Ltd',
    'Oakmont Litho Co',
    'Pellinore Plate Works Ltd',
    'Sable Quinn Print Co',
    'Northfork Bindery Ltd',
    'Calder Imaging Co',
    'Voss Prepress Ltd',
    'Meridian Plate Co',
    'Harrow Finch Ltd',
    'Dunwick Imagesetter Co',
    'Bellweather Litho Ltd',
    'Crosby Plate Co',
]

METHODS = [
    ('ftp', 'ftp', 'transmit'),
    ('email', 'email', 'transmit'),
    ('courier', 'express carrier', 'deliver'),
    ('mail', 'usps', 'mail'),
    ('hand_delivery', 'hand delivered', 'deliver'),
    ('ftp', 'sftp', 'transmit'),
    ('email', 'attached', 'transmit'),
    ('courier', 'overnight', 'deliver'),
    ('mail', 'postal', 'mail'),
    ('hand_delivery', 'dropped off', 'deliver'),
]

STATUSES = [
    ('received', 'receipt confirmed'),
    ('failed', 'bounced'),
    ('pending', 'awaiting receipt'),
    ('received', 'signed for'),
    ('failed', 'not received'),
    ('failed', 'transfer failed'),
    ('received', 'received by printer'),
    ('received', 'signed for'),
    ('pending', 'no confirmation yet'),
    ('pending', 'awaiting receipt'),
]

FILE_PLANS = [
    [('cover', 'pdf'), ('body', 'pdf'), ('index', 'pdf'), ('ads', 'pdf')],
    [('front', 'pdf'), ('text', 'indd'), ('legal', 'pdf')],
    [('jacket', 'tif'), ('insides', 'pdf')],
    [('section_a', 'pdf'), ('section_b', 'pdf'), ('section_c', 'eps')],
    [('folio', 'pdf'), ('appendix', 'pdf')],
    [('prelims', 'ps'), ('matter', 'pdf'), ('notes', 'pdf')],
    [('master', 'pdf')],
    [('siga', 'indd'), ('sigb', 'pdf')],
    [('outer', 'pdf'), ('inner', 'tif'), ('insert', 'pdf')],
    [('bag', 'eps'), ('forms', 'pdf')],
]

TAGS = [
    'linden',
    'maple',
    'birch',
    'alder',
    'spruce',
    'poplar',
    'willow',
    'chestnut',
    'walnut',
    'sequoia',
]

ORDERS = [
    ('header', 'date', 'action', 'method', 'status', 'manifest_title', 'manifest', 'extra'),
    ('header', 'date', 'method', 'manifest_title', 'manifest', 'action', 'status', 'extra'),
    ('header', 'method', 'action', 'date', 'manifest_title', 'manifest', 'status', 'extra'),
    ('header', 'action', 'manifest_title', 'manifest', 'date', 'status', 'method', 'extra'),
    ('header', 'manifest_title', 'manifest', 'method', 'action', 'status', 'date', 'extra'),
    ('header', 'date', 'status', 'action', 'manifest_title', 'manifest', 'method', 'extra'),
    ('header', 'action', 'method', 'date', 'status', 'manifest_title', 'manifest', 'extra'),
    ('header', 'manifest_title', 'manifest', 'date', 'method', 'status', 'action', 'extra'),
    ('header', 'status', 'date', 'manifest_title', 'manifest', 'method', 'action', 'extra'),
    ('header', 'method', 'manifest_title', 'manifest', 'status', 'date', 'action', 'extra'),
]

MANIFEST_TITLES = [
    'Imposition manifest',
    'Send inventory',
    'Case contents',
    'Pieces packed',
    'Folder inventory',
    'Put list',
    'File line',
    'Packing list',
    'Piece tally',
    'Stack list',
]


def u64(seed, n):
    digest = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    return int.from_bytes(digest[:8], 'big')


def initials(title):
    return ''.join(word[0] for word in title.split()).lower()


def dispatch_date(seed, i):
    h = u64(seed, f'date-{i}')
    year = 2024 + (h % 3)
    month = 1 + ((h // 3) % 12)
    day = 1 + ((h // 36) % 28)
    return f'{year:04d}-{month:02d}-{day:02d}'


def page_phrase(pages):
    if pages == 1:
        return '1 page'
    return f'{pages} pages'


def page_count(seed, i, k):
    kind = i % 10
    if kind == 3 and k == 0:
        return 1
    h = u64(seed, f'page-{i}-{k}')
    if kind == 0 and k == 3:
        return 500 + (h % 400)
    if kind == 6:
        return 8 + (h % 240)
    return 2 + (h % 320)


def build_files(seed, i, publication):
    kind = i % 10
    stem = initials(publication)
    sep = '-' if kind == 8 else '_'
    files = []
    for k, (role, ext) in enumerate(FILE_PLANS[kind]):
        files.append({
            'name': f'{stem}{sep}{role}.{ext}',
            'pages': page_count(seed, i, k),
        })
    return files


def file_block(kind, files):
    lines = []
    if kind == 9:
        for item in files:
            lines.append(item['name'])
            lines.append(page_phrase(item['pages']))
        return NL.join(lines)
    for item in files:
        name = item['name']
        pages = item['pages']
        phrase = page_phrase(pages)
        if kind == 0:
            lines.append(f'{name}  page count {pages}')
        elif kind == 1:
            lines.append(f'{name} runs {phrase}')
        elif kind == 2:
            lines.append(f'{name} contains {phrase}')
        elif kind == 3:
            lines.append(f'{name} ({phrase})')
        elif kind == 4:
            lines.append(f'{name}    total {phrase}')
        elif kind == 5:
            lines.append(f'{name} listed at {phrase}')
        elif kind == 6:
            lines.append(f'{name} holds {phrase}')
        elif kind == 7:
            lines.append(f'page count {pages} for {name}')
        else:
            lines.append(f'{name} / {phrase}')
    return NL.join(lines)


def header_for(kind, code):
    heads = [
        (
            'PREPRESS JOB JACKET',
            'Imagesetter queue, shop copy',
            'Prepared by the desktop publishing desk for the imagesetter.',
        ),
        (
            'OUTGOING MESSAGE LOG',
            'Publications desk copy',
            'Captured from the desktop publishing outbox.',
        ),
        (
            'CARRIER WAYBILL',
            'Freight desk copy',
            'Passed from the desktop publishing desk to the carrier.',
        ),
        (
            'MAILROOM OUTGOING BOOK',
            'Single piece entry',
            'Entered by the desktop publishing desk in the mailroom book.',
        ),
        (
            'FRONT DESK SLIP',
            'Plate department counter',
            'Walked over from the desktop publishing desk.',
        ),
        (
            'TRANSFER CONSOLE',
            'Prepress session retain',
            'Opened by the desktop publishing desk on the console.',
        ),
        (
            'SHIFT NOTE',
            'Single file master',
            'Written by the desktop publishing desk at shift change.',
        ),
        (
            'DRIVER RUN SHEET',
            'Night window',
            'Given to the driver by the desktop publishing desk.',
        ),
        (
            'POSTAL DESK TICKET',
            'Outgoing production piece',
            'Stamped by the desktop publishing desk at the postal window.',
        ),
        (
            'PLATE ROOM RECEIVING DOCKET',
            'Counter copy',
            'Laid on the counter by the desktop publishing desk.',
        ),
    ]
    lines = list(heads[kind])
    lines.append('Desk code ' + str(code))
    lines.append('Plant batch ' + TAGS[kind])
    return NL.join(lines)


def party_lines(kind, publication, printer):
    if kind == 1:
        return [
            'Outbox title: ' + publication,
            'Addressed plant: ' + printer,
        ]
    if kind == 3:
        return [
            'Carton addressee ' + printer,
            'Label title ' + publication,
        ]
    if kind == 5:
        return [
            'Session title: ' + publication,
            'Remote plant: ' + printer,
        ]
    if kind == 7:
        return [
            'Stop plant ' + printer,
            'Case title ' + publication,
        ]
    if kind == 9:
        return [
            'Bag title: ' + publication,
            'Room plant: ' + printer,
        ]
    return []


def action_for(kind, publication, printer, method_cue):
    if kind == 0:
        sentence = (
            'Jacket note: Transmit the publication master for '
            + publication
            + ' to the printer '
            + printer
            + ' for production into film and plates.'
        )
    elif kind == 1:
        sentence = (
            'Log note: Transmit the publication master to the printer '
            'for production into film and plates before the imagesetter closes.'
        )
    elif kind == 2:
        sentence = (
            'Waybill note: deliver the publication master for '
            + publication
            + ' to the printer '
            + printer
            + ' for production into film and plates.'
        )
    elif kind == 3:
        sentence = (
            'Book note: mail the publication master to the printer '
            'for production into film and plates.'
        )
    elif kind == 4:
        sentence = (
            'Slip note: deliver the publication master for '
            + publication
            + ' to the printer '
            + printer
            + ' for production into film and plates.'
        )
    elif kind == 5:
        sentence = (
            'Console note: Transmit the publication master to the printer '
            'for production into film and plates.'
        )
    elif kind == 6:
        sentence = (
            'Shift note: Transmit the '
            + method_cue
            + ' publication master for '
            + publication
            + ' to the printer '
            + printer
            + ' for production into film and plates.'
        )
    elif kind == 7:
        sentence = (
            'Run note: deliver the publication master to the printer '
            'for production into film and plates during the night window.'
        )
    elif kind == 8:
        sentence = (
            'Ticket note: mail the publication master for '
            + publication
            + ' to the printer '
            + printer
            + ' for production into film and plates.'
        )
    else:
        sentence = (
            'Docket note: deliver the publication master to the printer '
            'for production into film and plates.'
        )
    lines = party_lines(kind, publication, printer)
    lines.append(sentence)
    return NL.join(lines)


def method_line_for(kind, method_cue):
    labels = [
        'Channel code',
        'Route code',
        'Requested service',
        'Postage mark',
        'Messenger entry',
        'Protocol used',
        'Bundle style',
        'Service level',
        'Dispatch class',
        'Arrival note',
    ]
    return labels[kind] + ' ' + method_cue


def status_line_for(kind, status_cue):
    labels = [
        'Plate room mark',
        'Host mark',
        'Dock mark',
        'Return card',
        'Bin mark',
        'Console mark',
        'Plant mark',
        'Gate mark',
        'Tracking mark',
        'Counter mark',
    ]
    return labels[kind] + ' ' + status_cue


def date_line_for(kind, date):
    labels = [
        'Queue date',
        'Log stamp',
        'Pickup date',
        'Book date',
        'Slip date',
        'Session date',
        'Note date',
        'Run date',
        'Ticket date',
        'Docket date',
    ]
    return labels[kind] + ' ' + date


def extra_for(kind):
    extras = [
        'Work-and-turn form. Process color. Gloss text stock. Bleed is included. Release plates only after the film density check.',
        'Fonts are outlined. Crop marks stay on. The log remains in the outgoing tray until a clean copy is accepted.',
        'Pack the case upright. Do not set other jobs on top. Leave the waybill open on the board.',
        'Use a rigid carton. Do not fold the flats. File the green card with the book.',
        'The counter took the folder from the messenger. The plate bin line is the plant result.',
        'Binary mode. One file at a time. Do not open a second session until prepress reviews the console.',
        'Single form only. The imagesetter should not look for a second file. Burn the plate after the film density is accepted on the light table.',
        'Keep the case upright on the truck. The night window closes when the gate log is initialed.',
        'Flat carton. No folds. Leave the ticket on the spindle until a card comes back.',
        'Screen angles are marked on the bag. Output film before plates are burned. Stack order matches the list.',
    ]
    return extras[kind]


def build_input(kind, seed, i, publication, printer, date, method_cue, status_cue, files):
    code = 1000 + (u64(seed, f'job-{i}') % 9000)
    blocks = {
        'header': header_for(kind, code),
        'date': date_line_for(kind, date),
        'action': action_for(kind, publication, printer, method_cue),
        'method': method_line_for(kind, method_cue),
        'status': status_line_for(kind, status_cue),
        'manifest_title': MANIFEST_TITLES[kind],
        'manifest': file_block(kind, files),
        'extra': extra_for(kind),
    }
    return NL.join(blocks[key] for key in ORDERS[kind]).rstrip() + NL


def build_row(seed, i):
    kind = i % 10
    publication = PUBLICATIONS[u64(seed, f'pub-{i}') % len(PUBLICATIONS)]
    printer = PRINTERS[u64(seed, f'prn-{i}') % len(PRINTERS)]
    method, method_cue, _verb = METHODS[kind]
    status, status_cue = STATUSES[kind]
    date = dispatch_date(seed, i)
    files = build_files(seed, i, publication)
    text = build_input(
        kind, seed, i, publication, printer, date, method_cue, status_cue, files
    )
    return {
        'id': f'v-t1139-{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {
            'publication': publication,
            'printer': printer,
            'method': method,
            'dispatch_date': date,
            'receipt_status': status,
            'files': files,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(build_row(args.seed, i), ensure_ascii=True))


if __name__ == '__main__':
    main()
