import argparse
import hashlib
import json
import sys

PARTIES = [
    'Harborlight Provisions',
    'Mesa Clerk Goods',
    'Pinehollow Clinic',
    'Westford Cartage',
    'Cinder Apparel Works',
    'Oakbarrel Holdings',
    'Brightlane Tutors',
    'Redkettle Catering',
    'Glassmarch Studio',
    'Marlow Bindery',
    'Northwharf Storage',
    'Heronmarket Foods',
    'Fieldstone Oven',
    'Copperline Tools',
    'Asterlane Daycare',
    'Hillcrest Drygoods',
    'Sandpiper Marine',
    'Yellowbird Transit',
    'Kestrel Metrics',
    'Doverpage Books',
]

FOCUSES = [
    'unrecorded cash withdrawals',
    'inflated overtime charges',
    'missing deposit slips',
    'split purchase orders',
    'altered expense claims',
    'ghost employee wages',
    'diverted customer refunds',
    'understated drawer totals',
    'off-book side payments',
    'forged refund approvals',
]

SCENARIOS = [
    [
        ('invoice', 'yes', 'subject', 'pos'),
        ('bank statement', 'no', 'other', 'pos'),
        ('receipt', 'yes', 'other', 'pos'),
    ],
    [
        ('payroll record', 'yes', 'subject', 'pos'),
        ('contract', 'yes', 'other', 'pos'),
    ],
    [
        ('ledger entry', 'no', 'subject', 'pos'),
        ('invoice', 'yes', 'other', 'neg'),
    ],
    [
        ('bank statement', 'yes', 'other', 'neg'),
        ('receipt', 'no', 'subject', 'zero'),
    ],
    [
        ('receipt', 'no', 'other', 'zero'),
        ('payroll record', 'yes', 'subject', 'pos'),
        ('contract', 'no', 'subject', 'pos'),
        ('ledger entry', 'yes', 'other', 'neg'),
    ],
    [
        ('invoice', 'yes', 'other', 'pos'),
        ('receipt', 'no', 'other', 'same'),
        ('bank statement', 'no', 'subject', 'zero'),
    ],
    [
        ('contract', 'yes', 'subject', 'pos'),
        ('payroll record', 'no', 'other', 'pos'),
    ],
    [
        ('invoice', 'yes', 'other', 'neg'),
        ('bank statement', 'yes', 'subject', 'pos'),
        ('ledger entry', 'no', 'other', 'pos'),
        ('receipt', 'yes', 'other', 'zero'),
        ('payroll record', 'no', 'subject', 'neg'),
    ],
    [
        ('ledger entry', 'yes', 'subject', 'zero'),
        ('contract', 'no', 'other', 'neg'),
        ('invoice', 'yes', 'other', 'pos'),
    ],
    [
        ('receipt', 'yes', 'subject', 'pos'),
        ('bank statement', 'yes', 'other', 'pos'),
        ('payroll record', 'yes', 'other', 'neg'),
        ('ledger entry', 'no', 'subject', 'pos'),
    ],
]

YES_CUES = ['relates to the subject', 'linked to the subject']
NO_CUES = ['unrelated', 'no link']
CONTRACT_CUES = ['contract', 'agreement']
DATE_STYLES = [0, 1, 2, 3, 1, 2, 3, 0, 2, 1]
MONEY_STYLES = [0, 1, 2, 3, 0, 1, 2, 3, 1, 2]
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'


class Cursor:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.buf = b''
        self.block = b''
        self.fresh = True

    def next(self, mod):
        while len(self.buf) < 4:
            seed = self.seed
            n = self.n
            if self.fresh:
                self.block = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
                self.fresh = False
            else:
                self.block = hashlib.sha256(self.block).digest()
            self.buf += self.block
        value = int.from_bytes(self.buf[:4], 'big')
        self.buf = self.buf[4:]
        return value % mod


def file_code(index):
    chars = 'abcdefghijklmnopqrstuvwxyz'
    number = index
    parts = []
    while True:
        parts.append(chars[number % 26])
        number //= 26
        if number == 0:
            break
    parts.reverse()
    return ''.join(parts)


def format_date(year, month, day, style):
    if style == 0:
        return f'{year:04d}-{month:02d}-{day:02d}'
    if style == 1:
        return f'{day} {MONTHS[month - 1]} {year}'
    if style == 2:
        return f'{month:02d}/{day:02d}/{year}'
    return f'{day:02d}-{MONTHS[month - 1]}-{year}'


def money_text(amount, style):
    negative = amount < 0
    magnitude = abs(amount)
    if style == 1 or style == 2:
        body = f'{magnitude:,}'
    else:
        body = str(magnitude)
    if style == 2:
        if negative:
            return '$-' + body
        return '$' + body
    if style == 3:
        if negative:
            return 'USD -' + body
        return 'USD ' + body
    if negative:
        return '-' + body
    return body


def phrase_for(doc_type, cue):
    if doc_type == 'contract':
        if cue == 'agreement':
            return 'service agreement'
        return 'service contract'
    if doc_type == 'invoice':
        return 'vendor invoice'
    if doc_type == 'bank statement':
        return 'bank statement'
    if doc_type == 'ledger entry':
        return 'ledger line'
    if doc_type == 'receipt':
        return 'cash receipt'
    return 'staff payroll'


def header(kind, subject, focus, code):
    if kind == 0:
        return [
            'IMAGING LOG',
            'Place: West Annex file room',
            'File code ' + code,
            'This investigation file holds financial pages in scan order.',
            'Stamp smeared; second copy was not imaged.',
            'Matter ' + subject + '.',
            'Jacket note ' + focus + '.',
        ]
    if kind == 1:
        return [
            'NOTE FROM THE IMAGING DESK',
            'Place: imaging desk',
            'File code ' + code,
            'The investigation asked for financial pages and the folder order was kept.',
            'Coffee stain on the folder tab, text still readable.',
            'Inquiry ' + focus + '.',
            'Named on the request ' + subject + '.',
        ]
    if kind == 2:
        return [
            'DATA EXPORT',
            'Place: exports folder',
            'File code ' + code,
            'Raw export of financial pages from the investigation imaging set.',
            'Export reran after a jammed scanner; rows below are the clean pass.',
            'Read the column list before the rows.',
            'Inquiry ' + focus + '.',
            'Request names ' + subject + '.',
            'Columns left to right: tag, holder, kind, day, figure, tick.',
        ]
    if kind == 3:
        return [
            'CASE DIARY',
            'Place: night diary',
            'File code ' + code,
            'I opened the investigation jacket and read each financial page from the top.',
            'Handwriting on the prior page was too faint to copy.',
            'Jacket ' + subject + '.',
            'Spine ' + focus + '.',
            'Notes below follow the stack from top to bottom.',
        ]
    if kind == 4:
        return [
            'DOCUMENT DEMAND SCHEDULE',
            'Place: demand desk',
            'File code ' + code,
            'The investigation demand returned the financial pages listed here.',
            'Ribbon on the box was loose when the clerk signed.',
            'Respondent ' + subject + '.',
            'Concern ' + focus + '.',
            'Enclosures are listed as received.',
        ]
    if kind == 5:
        return [
            'PAYABLES PULL SHEET',
            'Place: payables cage',
            'File code ' + code,
            'Payables search for the investigation. Financial pages are in pull order.',
            'Cabinet B was locked; these came from cabinet A.',
            'Asked for ' + subject + '.',
            'Search note ' + focus + '.',
            'Rows follow the order pulled from the cabinet.',
        ]
    if kind == 6:
        return [
            'MEMORANDUM OF INTERVIEW',
            'Place: interview room B',
            'File code ' + code,
            'During the investigation interview the witness turned over financial pages in the order below.',
            'Witness paused, then continued with the stack.',
            'Witness spoke about ' + subject + '.',
            'Topic ' + focus + '.',
            'Items are written in the order the witness handed them over.',
        ]
    if kind == 7:
        return [
            'COLLECTION CHECKLIST',
            'Place: collection shelf',
            'File code ' + code,
            'Collection sheet for the investigation. Financial pages are logged in hand-off order.',
            'One blank slip was left in the tray and not logged.',
            'Under review ' + subject + '.',
            'Looking into ' + focus + '.',
            'Boxes were checked while the pages were in hand.',
        ]
    if kind == 8:
        return [
            'BINDER FACE SHEET',
            'Place: binder cart',
            'File code ' + code,
            'Investigation binder. Financial pages run front to back.',
            'Front pocket held a paper clip and nothing else.',
            'Binder ' + subject + '.',
            'Spine pencil ' + focus + '.',
            'Ribbons run from the front of the binder to the back.',
        ]
    return [
        'CUSTODIAN LETTER',
        'Place: records window',
        'File code ' + code,
        'The custodian boxed these financial pages for the investigation and listed them in box order.',
        'Box tape was already cut when the window received it.',
        'File ' + subject + '.',
        'Box note ' + focus + '.',
        'The box list follows the order packed.',
    ]


def item_line(kind, doc, money):
    doc_id = doc['doc_id']
    party = doc['party']
    phrase = doc['phrase']
    date = doc['date']
    rel = doc['rel']
    if kind == 0:
        return 'Page. Control ' + doc_id + '. Kind of page: ' + phrase + '. Named holder: ' + party + '. Day written: ' + date + '. Figure shown ' + money + '. Examiner tick: ' + rel + '.'
    if kind == 1:
        return 'Scan ' + doc_id + ' arrived with holder ' + party + ' on ' + date + ', figure ' + money + ', tick ' + rel + ', and the page is a ' + phrase + '.'
    if kind == 2:
        return doc_id + '|' + party + '|' + phrase + '|' + date + '|' + money + '|' + rel
    if kind == 3:
        return 'Margin note ' + rel + ' sits beside figure ' + money + '. Page kind ' + phrase + '. Holder ' + party + '. Day ' + date + '. Pencil tag ' + doc_id + '.'
    if kind == 4:
        return 'Received item. Kind ' + phrase + '. Sum ' + money + '. Day ' + date + '. Clerk tick ' + rel + '. Printed name ' + party + '. Tag ' + doc_id + '.'
    if kind == 5:
        return 'Pull row. Payee ' + party + '; ticket ' + doc_id + '; day ' + date + '; kind ' + phrase + '; tick ' + rel + '; figure ' + money + '.'
    if kind == 6:
        return 'Hand-off. The witness passed along ' + phrase + ' ' + doc_id + ', day ' + date + ', figure ' + money + ', spoken note ' + rel + '. Header name ' + party + '.'
    if kind == 7:
        return '[box] ' + party + ' // ' + doc_id + ' // ' + date + ' // ' + phrase + ' // ' + rel + ' // ' + money
    if kind == 8:
        return 'Ribbon ' + doc_id + '. ' + party + ' is the holder on this ' + phrase + '. Printed figure ' + money + '. Calendar ' + date + '. Margin says ' + rel + '.'
    return 'Enclosure ' + doc_id + '. Holder ' + party + '. Kind ' + phrase + '. Day shown ' + date + '. Tick ' + rel + '. Figure ' + money + '.'


def footer(kind):
    feet = [
        'End of imaging log.',
        'End of desk note.',
        'End of extract.',
        'Diary closed for the evening.',
        'End of schedule.',
        'End of pull sheet.',
        'Interview memo ends.',
        'End of checklist.',
        'End of binder list.',
        'Custodian letter ends.',
    ]
    return feet[kind]


def render(kind, subject, focus, code, docs):
    lines = header(kind, subject, focus, code)
    for doc in docs:
        money = money_text(doc['amount'], MONEY_STYLES[kind])
        lines.append(item_line(kind, doc, money))
    lines.append(footer(kind))
    return '\n'.join(lines)


def unique_id(cur, used):
    body = ''
    for _ in range(3):
        body += LETTERS[cur.next(24)]
    number = 10 + cur.next(80)
    doc_id = body + '-' + f'{number:02d}'
    while doc_id in used:
        doc_id += 'X'
    used.add(doc_id)
    return doc_id


def one_row(seed, index, t_shift, s_shift, p_shift, f_shift, yes_i, no_i, con_i):
    kind = (index + t_shift) % 10
    scenario = SCENARIOS[(index + s_shift) % 10]
    sub_index = (index + p_shift) % len(PARTIES)
    subject = PARTIES[sub_index]
    focus = FOCUSES[(index + f_shift) % len(FOCUSES)]
    cur = Cursor(seed, index)
    docs = []
    used = set()
    prev_amount = 0
    for j, spec in enumerate(scenario):
        doc_type, related, mode, amount_kind = spec
        doc_id = unique_id(cur, used)
        year = 2023 + cur.next(4)
        month = 1 + cur.next(12)
        day = 1 + cur.next(27)
        date = format_date(year, month, day, DATE_STYLES[kind])
        if amount_kind == 'zero':
            amount = 0
        elif amount_kind == 'same':
            amount = prev_amount
        elif amount_kind == 'neg':
            amount = -(40000 + cur.next(9000))
        else:
            amount = 30000 + cur.next(9000)
        prev_amount = amount
        if related == 'yes':
            rel = YES_CUES[yes_i % 2]
            yes_i += 1
        else:
            rel = NO_CUES[no_i % 2]
            no_i += 1
        cue = ''
        if doc_type == 'contract':
            cue = CONTRACT_CUES[con_i % 2]
            con_i += 1
        if mode == 'subject':
            party = subject
        else:
            party = PARTIES[(sub_index + 1 + j) % len(PARTIES)]
        docs.append({
            'doc_id': doc_id,
            'doc_type': doc_type,
            'party': party,
            'date': date,
            'amount': amount,
            'related': related,
            'phrase': phrase_for(doc_type, cue),
            'rel': rel,
        })
    if cur.next(2) == 1:
        docs.reverse()
    text = render(kind, subject, focus, file_code(index), docs)
    documents = []
    for doc in docs:
        documents.append({
            'doc_id': doc['doc_id'],
            'doc_type': doc['doc_type'],
            'party': doc['party'],
            'date': doc['date'],
            'amount': doc['amount'],
            'related': doc['related'],
        })
    row = {
        'id': 'v-s0173-' + f'{index:02d}',
        'sample_no': 173,
        'input': text,
        'facts': {
            'investigation': {'subject': subject, 'focus': focus},
            'documents': documents,
        },
    }
    return row, yes_i, no_i, con_i


def build_rows(seed, count):
    glob = Cursor(seed, -1)
    t_shift = glob.next(10)
    s_shift = glob.next(10)
    p_shift = glob.next(len(PARTIES))
    f_shift = glob.next(len(FOCUSES))
    yes_i = 0
    no_i = 0
    con_i = 0
    rows = []
    for index in range(count):
        row, yes_i, no_i, con_i = one_row(
            seed, index, t_shift, s_shift, p_shift, f_shift, yes_i, no_i, con_i,
        )
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
