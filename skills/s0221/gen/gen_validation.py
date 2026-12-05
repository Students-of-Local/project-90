#!/usr/bin/env python3
'''Blind validation cases for preparing audit findings reports.'''

import argparse
import hashlib
import json


SAMPLE_NO = 221

CLIENTS = [
    'Northline Freight Inc',
    'Calder Birch Co',
    'Westfield Grain Inc',
    'Pellam Manufacturing Co',
    'Oak Street Pharmacy Inc',
    'Red Cedar Lumber Co',
    'Summit Civic Utilities',
    'Brightwater Dairy Inc',
    'Lantern Hill Bakery Co',
    'Marlow Transit Inc',
    'Fielding Paper Co',
    'Copper Lane Hardware Inc',
    'Sable Point Fisheries',
    'Hearthstone Tile Co',
    'Vesper Medical Supply Inc',
    'Quarry Road Aggregates Co',
    'Elm Parish Printing Inc',
    'Goldfinch Apparel Co',
    'Twin River Cold Storage Inc',
    'Harbor Supply Co',
]

PERIODS = [
    'December 31, 2024',
    'December 31, 2023',
    'June 30, 2024',
    'June 30, 2025',
    'March 31, 2024',
    'March 31, 2025',
    'September 30, 2024',
    'September 30, 2023',
    'January 31, 2025',
    'April 30, 2024',
    'July 31, 2024',
    'October 31, 2024',
]

FIELDWORK = [
    'February 12, 2025',
    'January 16, 2025',
    'August 8, 2024',
    'November 7, 2023',
    'May 21, 2024',
    'July 15, 2025',
    'October 2, 2024',
    'March 13, 2025',
    'September 9, 2024',
    'April 17, 2025',
]

ACCOUNTS = [
    'Cash',
    'Accounts Receivable',
    'Accounts Payable',
    'Prepaid Insurance',
    'Inventory',
    'Accrued Payroll',
    'Notes Payable',
    'Deferred Revenue',
    'Equipment',
    'Allowance for Doubtful Accounts',
    'Sales',
    'Cost of Goods Sold',
    'Other Accrued Liabilities',
    'Prepaid Rent',
    'Investments',
    'Customer Deposits',
    'Interest Payable',
    'Unearned Rent',
    'Land',
    'Buildings',
    'Accumulated Depreciation',
    'Salaries Payable',
    'Taxes Payable',
    'Supplies',
    'Common Stock',
    'Retained Earnings',
    'Advertising Expense',
    'Rent Expense',
    'Notes Receivable',
    'Marketable Securities',
]

REFS = [
    'A-1', 'B-2', 'C-3', 'D-4', 'E-5', 'F-6', 'G-7', 'H-8',
    'J-3', 'K-4', 'L-5', 'M-6', 'N-8', 'P-2', 'R-1', 'S-7',
    'T-4', 'U-9', 'W-6', 'Y-5', 'C-1', 'D-2', 'K-1', 'G-4',
    'F-1', 'H-3', 'L-8', 'N-2', 'P-7', 'R-6',
]

DATE_NUMS = {2, 7, 8, 9, 12, 13, 15, 16, 17, 21, 30, 31, 2023, 2024, 2025}

CUES = {
    'cutoff_error': ['cutoff', 'recorded in the wrong period'],
    'unrecorded_item': ['unrecorded', 'not recorded'],
    'misclassification': ['misclassified', 'reclass'],
    'valuation_error': ['valuation', 'write-down', 'impairment'],
    'no_cause_noted': ['agreed to support', 'no cause noted', 'no exception'],
}

NOTES = {
    'cutoff': [
        'The shipping log shows a cutoff problem on the final deliveries.',
        'Testing found a cutoff miss against the midnight bill count.',
    ],
    'recorded in the wrong period': [
        'That invoice was recorded in the wrong period.',
        'The receipt was recorded in the wrong period per the carrier date.',
    ],
    'unrecorded': [
        'A vendor bill is unrecorded.',
        'The accrual is unrecorded.',
    ],
    'not recorded': [
        'The credit memo was not recorded.',
        'The last receipt was not recorded.',
    ],
    'misclassified': [
        'The balance was misclassified between two lines.',
        'A deposit was misclassified as income.',
    ],
    'reclass': [
        'The line needs a reclass to the proper caption.',
        'Propose a reclass within the liability group.',
    ],
    'valuation': [
        'The price test supports a different valuation.',
        'Specialist valuation is under the ledger.',
    ],
    'write-down': [
        'Damaged units need a write-down.',
        'The aging supports a write-down.',
    ],
    'impairment': [
        'The model shows an impairment.',
        'An impairment reduces this carrying amount.',
    ],
    'agreed to support': [
        'The balance agreed to support.',
        'Every selection agreed to support.',
    ],
    'no cause noted': [
        'On this line no cause noted.',
        'Tie complete and no cause noted.',
    ],
    'no exception': [
        'The confirm came back with no exception.',
        'Sample items showed no exception.',
    ],
}

CAUSES = [
    ['no_cause_noted', 'cutoff_error', 'unrecorded_item', 'valuation_error'],
    ['cutoff_error', 'misclassification'],
    ['cutoff_error', 'unrecorded_item', 'misclassification', 'valuation_error', 'no_cause_noted'],
    ['unrecorded_item', 'cutoff_error', 'misclassification'],
    ['valuation_error', 'unrecorded_item', 'no_cause_noted'],
    ['misclassification', 'valuation_error', 'cutoff_error', 'unrecorded_item', 'no_cause_noted', 'cutoff_error'],
    ['unrecorded_item', 'misclassification'],
    ['valuation_error', 'misclassification', 'unrecorded_item', 'no_cause_noted'],
    ['no_cause_noted', 'no_cause_noted', 'no_cause_noted'],
    ['cutoff_error', 'valuation_error', 'misclassification', 'unrecorded_item', 'no_cause_noted'],
]

STYLES = [
    'dollar', 'comma', 'plain', 'dollar', 'plain',
    'comma', 'dollar', 'comma', 'plain', 'dollar',
]


class Draw:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def rand(self, mod):
        digest = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        self.n += 1
        return int.from_bytes(digest, 'big') % mod


def shuffled(draw, pool):
    items = list(pool)
    i = len(items) - 1
    while i > 0:
        j = draw.rand(i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def fmt_num(n, style):
    n = int(n)
    negative = n < 0
    a = abs(n)
    if style == 'plain':
        body = str(a)
    else:
        body = f'{a:,}'
    if negative:
        body = '-' + body
    if style == 'dollar':
        return '$' + body
    return body


def money_phrase(n, style):
    shown = fmt_num(n, style)
    if style == 'dollar':
        return shown
    return shown + ' dollars'


def _free(used, b, a):
    if abs(b) in DATE_NUMS or abs(a) in DATE_NUMS:
        return False
    if b == a:
        return b not in used
    if b in used or a in used:
        return False
    return True


def _commit(used, b, a):
    if b != 0:
        used.add(b)
    if a != 0 and a != b:
        used.add(a)


def pick_mag(draw, used, lo, hi, step, negate):
    if lo % step:
        lo += step - (lo % step)
    if hi <= lo:
        hi = lo + step * 50
    span = (hi - lo) // step
    start = draw.rand(span)
    k = 0
    while k < span:
        mag = lo + ((start + k) % span) * step
        val = -mag if negate else mag
        if val not in used and mag not in DATE_NUMS:
            return mag
        k += 1
    mag = lo
    guard = 0
    while guard < 100000:
        val = -mag if negate else mag
        if val not in used and mag not in DATE_NUMS:
            return mag
        mag += step
        guard += 1
    return mag


def pair_with_diff(draw, used, diff, higher, negative):
    lo = 20000
    step = 100
    span = 5000
    start = draw.rand(span)
    k = 0
    while k < span:
        mag = lo + ((start + k) % span) * step
        if higher == 'aud':
            b = mag
            a = mag + diff
        else:
            b = mag + diff
            a = mag
        if negative:
            b = -b
            a = -a
        if _free(used, b, a):
            _commit(used, b, a)
            return b, a
        k += 1
    mag = lo + (start % span) * step
    if higher == 'aud':
        b = mag
        a = mag + diff
    else:
        b = mag + diff
        a = mag
    if negative:
        b = -b
        a = -a
    bump = 0
    step_dir = -step if negative else step
    guard = 0
    while guard < 100000:
        if _free(used, b + bump, a + bump):
            b = b + bump
            a = a + bump
            _commit(used, b, a)
            return b, a
        bump += step_dir
        guard += 1
    _commit(used, b, a)
    return b, a


def cross_zero(draw, used):
    span = 4000
    step = 100
    start = draw.rand(span)
    start2 = draw.rand(span)
    k = 0
    while k < span:
        mag1 = 10000 + ((start + k) % span) * step
        mag2 = 20000 + ((start2 + k) % span) * step
        b = -mag1
        a = mag2
        if _free(used, b, a):
            _commit(used, b, a)
            return b, a
        k += 1
    b = -10000 - (start % span) * step
    a = 20000 + (start2 % span) * step
    bump = 0
    guard = 0
    while guard < 100000:
        if _free(used, b - bump, a + bump):
            b = b - bump
            a = a + bump
            _commit(used, b, a)
            return b, a
        bump += step
        guard += 1
    _commit(used, b, a)
    return b, a


def spec_for(draw, scenario, slot, materiality, trivial):
    if scenario == 8:
        return 'equal', 0, 'aud'
    if scenario == 6:
        if slot == 0:
            return 'book_zero', 0, 'aud'
        return 'aud_zero', 0, 'aud'
    if scenario == 3:
        diff = 1 + draw.rand(trivial - 1)
        higher = 'aud' if draw.rand(2) == 0 else 'book'
        return 'diff', diff, higher
    if scenario == 5:
        diff = trivial + 1 + draw.rand(materiality - trivial - 1)
        higher = 'aud' if slot % 2 == 0 else 'book'
        return 'diff', diff, higher
    if scenario == 9:
        table = [
            ('diff', materiality, 'aud'),
            ('diff', trivial, 'book'),
            ('diff', materiality + 1, 'aud'),
            ('diff', 1, 'book'),
            ('equal', 0, 'aud'),
        ]
        return table[slot]
    if scenario == 4:
        if slot == 2:
            return 'equal_neg', 0, 'aud'
        diff = materiality + 1000 + draw.rand(20) * 200
        higher = 'aud' if slot == 0 else 'book'
        return 'diff_neg', diff, higher
    if scenario == 1:
        diff = materiality + 500 + draw.rand(25) * 200
        higher = 'aud' if slot == 0 else 'book'
        return 'diff', diff, higher
    if scenario == 0:
        if slot == 0:
            return 'equal', 0, 'aud'
        if slot == 1:
            diff = materiality + 1000 + draw.rand(20) * 250
            return 'diff', diff, 'aud'
        if slot == 2:
            diff = trivial + 1 + draw.rand(materiality - trivial - 1)
            return 'diff', diff, 'book'
        diff = 1 + draw.rand(trivial - 1)
        return 'diff', diff, 'aud'
    if scenario == 2:
        if slot == 0:
            return 'diff', materiality + 2500, 'aud'
        if slot == 1:
            diff = trivial + 1 + draw.rand(materiality - trivial - 1)
            return 'diff', diff, 'book'
        if slot == 2:
            return 'diff', max(1, trivial // 2), 'aud'
        if slot == 3:
            return 'diff', materiality + trivial, 'book'
        return 'equal', 0, 'aud'
    if slot == 0:
        return 'diff', materiality + 7500, 'aud'
    if slot == 1:
        return 'diff', materiality + 1200, 'book'
    if slot == 2:
        return 'cross', 0, 'aud'
    return 'diff', max(1, trivial // 4), 'aud'


def realize(draw, used, kind, diff, higher, materiality):
    if kind == 'equal':
        mag = pick_mag(draw, used, 20000, 800000, 100, False)
        used.add(mag)
        return mag, mag
    if kind == 'equal_neg':
        mag = pick_mag(draw, used, 20000, 800000, 100, True)
        used.add(-mag)
        return -mag, -mag
    if kind == 'book_zero':
        lo = materiality + 1000
        mag = pick_mag(draw, used, lo, 900000, 100, False)
        flip = draw.rand(2)
        audited = mag
        if flip == 1 and -mag not in used:
            audited = -mag
        used.add(audited)
        return 0, audited
    if kind == 'aud_zero':
        lo = materiality + 1000
        if lo < 20000:
            lo = 20000
        mag = pick_mag(draw, used, lo, 900000, 100, False)
        flip = draw.rand(2)
        book = mag
        if flip == 1 and -mag not in used:
            book = -mag
        used.add(book)
        return book, 0
    if kind == 'cross':
        return cross_zero(draw, used)
    negative = kind == 'diff_neg'
    return pair_with_diff(draw, used, diff, higher, negative)


def choose_note(draw, cause, differs, slot):
    pick = draw.rand(6)
    if cause == 'no_cause_noted' and differs:
        cue = 'no cause noted'
    elif cause == 'no_cause_noted':
        pair = ['agreed to support', 'no exception']
        cue = pair[pick % 2]
    else:
        options = CUES[cause]
        cue = options[pick % len(options)]
    sentences = NOTES[cue]
    return sentences[slot % len(sentences)]


def build_entries(draw, scenario, materiality, trivial, style, names, refs):
    causes = CAUSES[scenario]
    used = set()
    used.add(materiality)
    used.add(trivial)
    entries = []
    slot = 0
    while slot < len(causes):
        cause = causes[slot]
        kind, diff, higher = spec_for(draw, scenario, slot, materiality, trivial)
        book, audited = realize(draw, used, kind, diff, higher, materiality)
        differs = book != audited
        note = choose_note(draw, cause, differs, slot)
        entry = {
            'ref': refs[slot],
            'account': names[slot],
            'book': book,
            'audited': audited,
            'cause': cause,
            'book_s': fmt_num(book, style),
            'aud_s': fmt_num(audited, style),
            'note': note,
        }
        entries.append(entry)
        slot += 1
    i = len(entries) - 1
    while i > 0:
        j = draw.rand(i + 1)
        entries[i], entries[j] = entries[j], entries[i]
        i -= 1
    return entries


def pick_decoy(draw, banned):
    start = draw.rand(25)
    k = 0
    while k < 25:
        v = 13 + ((start + k) % 25)
        if v not in banned and v not in DATE_NUMS:
            return v
        k += 1
    return 29


def _join(lines):
    cleaned = []
    for line in lines:
        cleaned.append(line.rstrip())
    return chr(10).join(cleaned).strip()


def render_0(c):
    client = c['client']
    period = c['period']
    mat = c['mat']
    triv = c['triv']
    decoy = c['decoy']
    fieldwork = c['fieldwork']
    rows = c['rows']
    lines = [
        'LEAD SHEET',
        f'Entity under audit: {client}',
        f'Balance-sheet date {period}',
        f'Fieldwork finished {fieldwork} at the Maple Street office.',
        '',
        'Purpose. This lead sheet collects ledger amounts and tested amounts so the manager can draft the detailed findings write-up from the schedule below.',
        'Procedures on this section were confirmation, recalculation, and a scan of bills dated near the balance-sheet date. The senior tied each line to the document file before writing the note at the right.',
        '',
        f'Planning memo figure for overall materiality: {mat}. Planning memo figure for the clearly trivial threshold: {triv}. Hours charged to the section: {decoy}.',
        '',
        'Schedule of accounts tested. Columns are index, account, general ledger, tested amount, and note. Amounts are in dollars.',
        'Index | Account | General ledger | Tested amount | Note',
    ]
    for r in rows:
        ref = r['ref']
        account = r['account']
        book_s = r['book_s']
        aud_s = r['aud_s']
        note = r['note']
        lines.append(f'{ref} | {account} | {book_s} | {aud_s} | {note}')
    lines.append('')
    lines.append('Tickmark legend. G ties to the general ledger extract. T ties to the testing page. The legend does not change the notes above.')
    lines.append('Preparer: N. Lang. Review is still open, so no report language has been issued from this sheet.')
    lines.append('Binder AR.')
    return _join(lines)


def render_1(c):
    client = c['client']
    period = c['period']
    mat = c['mat']
    triv = c['triv']
    decoy = c['decoy']
    fieldwork = c['fieldwork']
    rows = c['rows']
    lines = [
        'REVIEW NOTES',
        f'To: engagement manager. From: P. Okonkwo, senior on {client}.',
        f'Re: test results as of {period}, left in raw form for the findings package.',
        f'Fieldwork finished {fieldwork} at the River Road plant.',
        '',
        'I recalculated the accruals and compared the ledger with the invoices in the voucher packet. Nothing here is ranked by size. Please turn these notes into the detailed report after you read them.',
        '',
        f'Opinion materiality copied from planning is {mat}. Clearly trivial threshold copied from planning is {triv}. Sample count was {decoy} items.',
        '',
    ]
    n = 1
    for r in rows:
        account = r['account']
        aud_s = r['aud_s']
        book_s = r['book_s']
        ref = r['ref']
        note = r['note']
        lines.append(
            f'Item {n}. Account {account}. Tested amount {aud_s}. Client books {book_s}. Index {ref}. {note}'
        )
        n += 1
    lines.append('')
    lines.append('I did not draft opinion language. Binder AP. End of notes.')
    return _join(lines)


def render_2(c):
    client = c['client']
    period = c['period']
    mat = c['mat']
    triv = c['triv']
    decoy = c['decoy']
    fieldwork = c['fieldwork']
    rows = c['rows']
    tab = chr(9)
    lines = [
        'STAFF MESSAGE',
        'From: R. Ellis, audit senior',
        'To: engagement file',
        f'Subject: {client} account testing for the findings report',
        '',
        f'We closed the section for the period ended {period}. Fieldwork finished {fieldwork} in the second-floor room. Budget for the section was {decoy} hours.',
        'Tests were vouching to invoices and matching totals to the trial balance. I am sending the grid, not a report. No report has been typed yet.',
        '',
        f'Opinion-level planning amount {mat}. Clearly trivial line {triv}.',
        '',
        'Columns, in order, separated by tabs: account, index, tested amount, books, comment.',
    ]
    for r in rows:
        account = r['account']
        ref = r['ref']
        aud_s = r['aud_s']
        book_s = r['book_s']
        note = r['note']
        lines.append(tab.join([account, ref, aud_s, book_s, note]))
    lines.append('')
    lines.append('Please sort the material items yourself when you prepare the detailed report on audit findings. Binder GL.')
    return _join(lines)


def render_3(c):
    client = c['client']
    period = c['period']
    mat = c['mat']
    triv = c['triv']
    decoy = c['decoy']
    fieldwork = c['fieldwork']
    rows = c['rows']
    lines = [
        'TESTING BLOCKS',
        f'Client name on the binder cover: {client}.',
        f'Reporting date {period}.',
        f'Fieldwork finished {fieldwork} in the west conference room.',
        'These blocks are the open testing comments. The detailed findings report still has to be written from them. Each block is one account. Source documents sit in the red folder. I left the totals to the person who writes the report.',
        f'Planning overall materiality {mat}. Planning clearly trivial threshold {triv}. Staff on the section: {decoy}.',
        '',
    ]
    for r in rows:
        ref = r['ref']
        aud_s = r['aud_s']
        book_s = r['book_s']
        account = r['account']
        note = r['note']
        lines.append('---')
        lines.append(f'Workpaper {ref}')
        lines.append(f'Audited figure {aud_s}')
        lines.append(f'Books figure {book_s}')
        lines.append(f'Account name {account}')
        lines.append(note)
    lines.append('---')
    lines.append('End of blocks. No total column was added. Preparer: S. Patel. Binder TB.')
    return _join(lines)


def render_4(c):
    client = c['client']
    period = c['period']
    mat = c['mat']
    triv = c['triv']
    decoy = c['decoy']
    fieldwork = c['fieldwork']
    rows = c['rows']
    lines = [
        'NARRATIVE TIE-OUT',
        f'We tested {client} for the year ended {period}.',
        f'Fieldwork finished {fieldwork} at the Quarry Road field room.',
        'The narrative below is the raw tie-out. A detailed report of findings comes later, after review. We matched the ledger to confirms and to vendor statements. Narrative form is what the file had room for this week.',
        f'Overall materiality on this engagement is {mat}. Clearly trivial threshold on this engagement is {triv}. Confirms mailed: {decoy}.',
        '',
    ]
    for r in rows:
        ref = r['ref']
        account = r['account']
        book_s = r['book_s']
        aud_s = r['aud_s']
        note = r['note']
        lines.append(
            f'On index {ref}, {account} is {book_s} on the client books and {aud_s} after testing. {note}'
        )
    lines.append('')
    lines.append('No adjusting entry has been posted by the engagement team from this narrative. Preparer: M. Brennan. Binder CF.')
    return _join(lines)


def render_5(c):
    client = c['client']
    period = c['period']
    mat = c['mat']
    triv = c['triv']
    decoy = c['decoy']
    fieldwork = c['fieldwork']
    rows = c['rows']
    lines = [
        'EXPORT LINES',
        f'Pulled from the trial-balance archive for {client}.',
        f'Archive uses the period end {period}.',
        f'Fieldwork finished {fieldwork} at the downtown desk.',
        'The export is unsorted evidence. Whoever prepares the detailed findings report has to classify it. Columns were reordered from the software default.',
        f'Copied from planning: trivial waiver amount {triv}; statement materiality {mat}.',
        f'Rows in the extract, including blanks the software counted: {decoy}.',
        'Column order is tested amount, book amount, account, index, comment. Amounts are in dollars.',
    ]
    for r in rows:
        aud_s = r['aud_s']
        book_s = r['book_s']
        account = r['account']
        ref = r['ref']
        note = r['note']
        lines.append(f'{aud_s}, {book_s}, {account}, {ref}, {note}')
    lines.append('End of export. Preparer: C. Duarte. Binder PR.')
    return _join(lines)


def render_6(c):
    client = c['client']
    period = c['period']
    mat = c['mat']
    triv = c['triv']
    decoy = c['decoy']
    fieldwork = c['fieldwork']
    rows = c['rows']
    lines = [
        'OPEN ITEMS LIST',
        f'{client} field list for period {period}.',
        f'Fieldwork finished {fieldwork} at the Elm Street workspace.',
        'Open items only. This list is source material for the finished findings report. The list is the open testing comments after the partner walkthrough. Administrative chores are not mixed into the account lines.',
        f'Materiality used on the job is {mat}. Clearly trivial threshold used on the job is {triv}.',
        f'Open-item count, including chores kept off this list: {decoy}.',
        '',
    ]
    for r in rows:
        note = r['note']
        ref = r['ref']
        account = r['account']
        book_s = r['book_s']
        aud_s = r['aud_s']
        lines.append(
            f'* {note} Index {ref}, account {account}, books {book_s}, tested {aud_s}.'
        )
    lines.append('List stops here. Preparer: A. Shah. Binder FA.')
    return _join(lines)


def render_7(c):
    client = c['client']
    period = c['period']
    mat = c['mat']
    triv = c['triv']
    decoy = c['decoy']
    fieldwork = c['fieldwork']
    rows = c['rows']
    lines = [
        'SECTION MEMO',
        'Memorandum',
        f'The books of {client} were tied for {period}.',
        f'Fieldwork finished {fieldwork} at the Hearthstone field office.',
        'This memorandum stores the section results. The detailed report on audit findings will be prepared from it after the partner reads the notes. Section scope was the accounts the planning memo marked for testing.',
        f'User materiality {mat}. Clearly trivial threshold {triv}. Selections examined: {decoy}.',
        '',
    ]
    for r in rows:
        account = r['account']
        book_s = r['book_s']
        aud_s = r['aud_s']
        note = r['note']
        ref = r['ref']
        lines.append(
            f'{account}: per client TB {book_s}; per our testing {aud_s}. {note} Ref {ref}.'
        )
    lines.append('Distribution: file only. Preparer: J. Moreau. Binder INV.')
    return _join(lines)


def render_8(c):
    client = c['client']
    period = c['period']
    mat = c['mat']
    triv = c['triv']
    decoy = c['decoy']
    fieldwork = c['fieldwork']
    rows = c['rows']
    lines = [
        'CONFIRMATION TIE',
        'Third-party confirms and the related book tie.',
        f'Fieldwork finished {fieldwork} in the north workroom.',
        'Results follow. They still need to be turned into a detailed findings report. Confirms went to banks and customers. This tie compares the confirmed figure with the ledger. Report wording is not started.',
        '',
        'Account / books / tested / note / index',
    ]
    for r in rows:
        account = r['account']
        book_s = r['book_s']
        aud_s = r['aud_s']
        note = r['note']
        ref = r['ref']
        lines.append(f'{account} / {book_s} / {aud_s} / {note} / {ref}')
    lines.append('')
    lines.append(
        f'Planning amounts sit at the foot of this tie: clearly trivial threshold {triv}, overall materiality {mat}.'
    )
    lines.append(f'Confirms returned: {decoy}.')
    lines.append(f'Header on the source PDF: {client}.')
    lines.append(f'Period end printed on that PDF: {period}.')
    lines.append('Preparer: K. Ivers. Binder TAX.')
    return _join(lines)


def render_9(c):
    client = c['client']
    period = c['period']
    mat = c['mat']
    triv = c['triv']
    decoy = c['decoy']
    fieldwork = c['fieldwork']
    rows = c['rows']
    lines = [
        'PLANNING PACKET',
        'Excerpt from the planning packet plus the tested balances.',
        f'Fieldwork finished {fieldwork} at the Lantern Hill room.',
        f'For {period}, the planning packet names overall materiality of {mat}.',
        f'The same packet names a clearly trivial threshold of {triv}.',
        f'Team size listed in planning: {decoy}.',
        'The schedule below was added after testing. A detailed findings report has not been prepared yet. The packet holds the planning decision and the tested balances together because the report writer needs both. No conclusion is stated in this packet.',
        '',
        'Note | tested balance | book balance | index | account',
    ]
    for r in rows:
        note = r['note']
        aud_s = r['aud_s']
        book_s = r['book_s']
        ref = r['ref']
        account = r['account']
        lines.append(f'{note} | {aud_s} | {book_s} | {ref} | {account}')
    lines.append('')
    lines.append(f'Entity: {client}.')
    lines.append('Preparer: T. Brooks. Binder REV.')
    return _join(lines)


RENDERERS = [
    render_0, render_1, render_2, render_3, render_4,
    render_5, render_6, render_7, render_8, render_9,
]


def make_case(draw, seed, index):
    scenario = index % 10
    client = CLIENTS[draw.rand(len(CLIENTS))]
    period = PERIODS[draw.rand(len(PERIODS))]
    materiality = 30000 + draw.rand(170) * 1000
    trivial = 500 + draw.rand(12) * 250
    style = STYLES[scenario]
    n_accts = len(CAUSES[scenario])
    names = shuffled(draw, ACCOUNTS)[:n_accts]
    refs = shuffled(draw, REFS)[:n_accts]
    entries = build_entries(
        draw, scenario, materiality, trivial, style, names, refs
    )
    banned = {materiality, trivial}
    for entry in entries:
        banned.add(entry['book'])
        banned.add(entry['audited'])
    decoy = pick_decoy(draw, banned)
    ctx = {
        'client': client,
        'period': period,
        'mat': money_phrase(materiality, style),
        'triv': money_phrase(trivial, style),
        'decoy': str(decoy),
        'fieldwork': FIELDWORK[scenario],
        'rows': entries,
    }
    text = RENDERERS[scenario](ctx)
    accounts = []
    for entry in entries:
        accounts.append({
            'ref': entry['ref'],
            'account': entry['account'],
            'book_balance': entry['book'],
            'audited_balance': entry['audited'],
            'cause': entry['cause'],
        })
    facts = {
        'client': client,
        'period_end': period,
        'materiality': materiality,
        'trivial_threshold': trivial,
        'accounts': accounts,
    }
    digest = hashlib.sha256(f'{seed}-id-{index}'.encode()).hexdigest()
    row_id = 'v-' + digest[:8] + '-' + f'{index:02d}'
    return {
        'id': row_id,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args(argv)
    draw = Draw(args.seed)
    for index in range(args.per_task):
        print(json.dumps(make_case(draw, args.seed, index)))


if __name__ == '__main__':
    main()
