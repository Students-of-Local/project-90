#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

HOLDERS = [
    'Harlan Family',
    'Okonkwo Family',
    'Pell Household',
    'Voss Family',
    'Brennan Family',
    'Cho Family',
    'Ibarra Family',
    'Lang Household',
    'Moreau Family',
    'Sato Family',
    'Quinn Family',
    'Adler Household',
    'Nwosu Family',
    'Keene Family',
    'Barton Household',
    'Elwood Family',
    'Pereira Family',
    'Dunbar Household',
    'Solano Family',
    'McKay Family',
]

ITEMS = [
    'Mahogany Casket Model 4',
    'Pine Box',
    'Slate Cremation Urn',
    'Visitor Register Book',
    'Prayer Card Pack',
    'Memorial Folder Set',
    'Grey Steel Casket',
    'Flower Spray Stand',
    'Bronze Grave Plaque',
    'Embalming Supply Case',
    'Pallbearer Glove Set',
    'Flag Display Case',
    'Oak Wall Crucifix',
    'Keepsake Locket',
    'Register Stand',
    'White Dove Urn',
    'Cherry Casket',
    'Memorial Portrait Sleeve',
    'Guest Pen Set',
    'Casket Spray Saddle',
    'Temporary Grave Marker',
    'Acknowledgement Card Box',
    'Cap Panel Insert',
    'Velvet Interior Kit',
    'Plastic Urn Vault',
    'Laminated Obituary Card',
    'Choir Folder',
    'Aisle Candle Bundle',
    'Memorial Portrait Frame',
    'Green Burial Shroud',
]

CHARGE_BLURBS = [
    'professional services for the visitation',
    'embalming and dressing',
    'use of the chapel',
    'the hearse and lead car',
    'grave opening coordination',
    'weekend staff coverage',
    'refrigeration',
    'hairdressing',
    'registrar certificates',
    'a police escort',
    'the clergy honorarium',
    'the musician stipend',
    'the obituary placement',
    'a livestream of the service',
    'reception room rental',
]

PAYER_BLURBS = [
    'the sister',
    'the brother',
    'the insurer',
    'the preneed trust',
    'the estate executor',
    'the church fund',
    'the union benefit',
    'a cousin',
    'the aunt',
    'the nephew',
]

CREDIT_BLURBS = [
    'chapel courtesy',
    'returned flowers',
    'the veteran courtesy',
    'a duplicate fee',
    'the small balance',
    'the clergy courtesy',
    'a late fee reversal',
]

CUES = {
    'charge': ('charge', 'billed', 'cash advance'),
    'payment': ('payment received', 'paid by', 'deposit received'),
    'credit': ('credit', 'discount', 'write-off'),
}

PREFIXES = [
    'SV', 'FS', 'CA', 'PM', 'RC', 'DS', 'AR', 'LF',
    'MC', 'BK', 'IN', 'WO', 'NS', 'TR', 'GL', 'HB',
]

LOW = [18, 24, 35, 48, 65, 80, 95]
MID = [120, 180, 240, 310, 450, 640, 875, 990]
HIGH = [1200, 1450, 1680, 2100, 2450, 2800, 3250, 4100]

HOMES = [
    'Hearthside Funeral Home',
    'Lantern Hill Mortuary',
    'Cedar Row Funeral Home',
    'Stillwater Mortuary',
    'Marigold Chapel Mortuary',
    'Northbend Funeral Home',
    'Ashford Mortuary',
    'Kestrel Funeral Home',
    'Willowbend Funeral Home',
    'Redcliff Mortuary',
]

WINGS = ['north', 'south', 'east', 'west', 'upper', 'lower', 'inner', 'outer', 'front', 'rear']
ROOMS = ['chapel', 'parlor', 'office', 'vestry', 'annex', 'gallery', 'library', 'atrium', 'cloister', 'vestibule']
TONES = [
    'marigold', 'hearth', 'lantern', 'cedar', 'stillwater', 'ashford', 'kestrel', 'willow',
    'redcliff', 'harbor', 'ivory', 'birch', 'cobalt', 'linen', 'pearl', 'russet', 'sage',
    'thistle', 'copper', 'flint',
]
MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]
DAYS = [
    'first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth',
    'tenth', 'eleventh', 'twelfth', 'thirteenth', 'fourteenth', 'fifteenth', 'sixteenth',
    'seventeenth', 'eighteenth', 'nineteenth', 'twentieth', 'twenty-first', 'twenty-second',
    'twenty-third', 'twenty-fourth', 'twenty-fifth', 'twenty-sixth', 'twenty-seventh',
]
YEARS = [
    'twenty twenty', 'twenty twenty-one', 'twenty twenty-two', 'twenty twenty-three',
    'twenty twenty-four', 'twenty twenty-five', 'twenty twenty-six', 'twenty twenty-seven',
]

TYPE_PLANS = [
    ['charge', 'charge', 'payment', 'credit'],
    ['payment'],
    ['charge', 'payment', 'credit', 'charge', 'payment'],
    ['credit', 'charge', 'payment'],
    ['charge', 'credit'],
    ['payment', 'charge', 'credit', 'payment', 'charge', 'credit'],
    ['charge', 'payment', 'credit'],
    ['credit', 'payment'],
    ['charge', 'charge', 'payment', 'credit'],
    ['charge'],
]

ITEM_PLANS = [
    ['below', 'above'],
    ['at', 'over', 'below'],
    ['zero'],
    ['below', 'at', 'above', 'over'],
    ['at', 'zero'],
    ['above', 'below', 'at'],
    ['over', 'below'],
    ['zero'],
    ['at', 'above', 'below'],
    ['below', 'over', 'at', 'zero'],
]

MODES = [
    {
        'title': 'Family financial record',
        'lead': 'The arrangement desk keeps the family financial record in this folder beside the casket room shelf count.',
        'tail': 'Filed in the family folder at the arrangement desk.',
        'ledger_label': 'Posting register',
        'shelf_title': 'Casket room shelf count',
        'supplier': 'Hale Casket Wholesale',
        'first': 'ledger',
        'sep': ' | ',
        'paren': False,
        'banner': ('home', 'loc', 'dated'),
        'entry_cols': ('ref', 'phrase', 'money'),
        'entry_heads': ('Reference', 'Posting', 'Amount'),
        'item_cols': ('name', 'on_hand', 'reorder_point', 'par_level', 'cost'),
        'item_heads': ('Item', 'On hand', 'Reorder point', 'Par', 'Supplier cost'),
    },
    {
        'title': 'Shelf count sheet',
        'lead': 'Shelf figures were taken for the supplier call, and the open ledger for this family is behind them.',
        'tail': 'Left on the arrangement desk after the supplier call.',
        'ledger_label': 'Open family ledger',
        'shelf_title': 'Shelf count for the supplier call',
        'supplier': 'Northline Urn Supply',
        'first': 'shelf',
        'sep': ' | ',
        'paren': False,
        'banner': ('dated', 'home', 'loc'),
        'entry_cols': ('money', 'phrase', 'ref'),
        'entry_heads': ('Amount', 'Posting', 'Reference'),
        'item_cols': ('cost', 'par_level', 'reorder_point', 'on_hand', 'name'),
        'item_heads': ('Cost', 'Max', 'Min', 'Count', 'Item'),
    },
    {
        'title': 'Arrangement desk memorandum',
        'lead': 'Account papers for the family sit with the merchandise counted for restock.',
        'tail': 'Copied for the family folder and the merchandise cabinet.',
        'ledger_label': 'Posting register for the account papers',
        'shelf_title': 'Merchandise counted for restock',
        'supplier': 'Field and Pine Merchandise',
        'first': 'ledger',
        'sep': ' / ',
        'paren': False,
        'banner': ('loc', 'dated', 'home'),
        'entry_cols': ('phrase', 'ref', 'money'),
        'entry_heads': ('Posting', 'Reference', 'Amount'),
        'item_cols': ('name', 'reorder_point', 'on_hand', 'par_level', 'cost'),
        'item_heads': ('Item', 'Reorder at', 'On hand', 'Fill to', 'Cost'),
    },
    {
        'title': 'Weekly account papers',
        'lead': 'Weekly papers for this family include the postings and the shelves reviewed for restock.',
        'tail': 'Clipped with the weekly papers for this family.',
        'ledger_label': 'Weekly posting lines',
        'shelf_title': 'Shelves reviewed for restock',
        'supplier': 'Keeper Memorial Goods',
        'first': 'ledger',
        'sep': '    ',
        'paren': True,
        'banner': ('home', 'dated', 'loc'),
        'entry_cols': ('money', 'ref', 'phrase'),
        'entry_heads': ('Amount', 'Reference', 'Posting'),
        'item_cols': ('on_hand', 'name', 'reorder_point', 'par_level', 'cost'),
        'item_heads': ('Count', 'Item', 'Min', 'Max', 'Cost'),
    },
    {
        'title': 'Posting record',
        'lead': 'The posting record was copied with the merchandise count from the same morning.',
        'tail': 'Held at the arrangement desk with the posting record.',
        'ledger_label': 'Blotter lines',
        'shelf_title': 'Count of merchandise on hand',
        'supplier': 'Lumen Supply House',
        'first': 'shelf',
        'sep': ' | ',
        'paren': False,
        'banner': ('dated', 'loc', 'home'),
        'entry_cols': ('ref', 'money', 'phrase'),
        'entry_heads': ('Reference', 'Amount', 'Posting'),
        'item_cols': ('on_hand', 'reorder_point', 'par_level', 'cost', 'name'),
        'item_heads': ('On hand', 'Reorder at', 'Par', 'Supplier cost', 'Item'),
    },
    {
        'title': 'Folder transcript',
        'lead': 'Index cards for the family account and the casket room shelves were transcribed into this folder.',
        'tail': 'Placed back with the index cards after transcription.',
        'ledger_label': 'Transcribed account cards',
        'shelf_title': 'Transcribed shelf cards',
        'supplier': 'Orchard Casket Wholesale',
        'first': 'ledger',
        'sep': 'RULE',
        'paren': False,
        'banner': ('loc', 'home', 'dated'),
        'entry_cols': ('ref', 'phrase', 'money'),
        'entry_heads': ('Reference', 'Posting', 'Amount'),
        'item_cols': ('name', 'on_hand', 'reorder_point', 'par_level', 'cost'),
        'item_heads': ('Item', 'Count', 'Reorder point', 'Stock up to', 'Supplier cost'),
    },
    {
        'title': 'Two part arranger folder',
        'lead': 'The family ledger and the shelf count are clipped together for the arrangement desk.',
        'tail': 'Both parts stay in the same family folder.',
        'ledger_label': 'Part one, family ledger',
        'shelf_title': 'Part two, shelf count',
        'supplier': 'Bramble Memorial Supply',
        'first': 'ledger',
        'sep': ' .. ',
        'paren': False,
        'banner': ('home', 'loc', 'dated'),
        'entry_cols': ('phrase', 'money', 'ref'),
        'entry_heads': ('Posting', 'Amount', 'Reference'),
        'item_cols': ('name', 'par_level', 'on_hand', 'reorder_point', 'cost'),
        'item_heads': ('Item', 'Fill to', 'Count', 'Reorder at', 'Cost'),
    },
    {
        'title': 'Ledger export',
        'lead': 'This export pairs the family ledger with the shelf file used for the supplier call.',
        'tail': 'Stored with the family folder.',
        'ledger_label': 'Ledger export',
        'shelf_title': 'Shelf export for the supplier file',
        'supplier': 'Calder Urn and Casket',
        'first': 'shelf',
        'sep': '|',
        'paren': False,
        'banner': ('dated', 'home', 'loc'),
        'entry_cols': ('ref', 'money', 'phrase'),
        'entry_heads': ('Reference', 'Amount', 'Posting'),
        'item_cols': ('cost', 'par_level', 'reorder_point', 'on_hand', 'name'),
        'item_heads': ('Cost', 'Max', 'Reorder at', 'Count', 'Item'),
    },
    {
        'title': 'Account worksheet',
        'lead': 'The account worksheet and the shelf lines share one page in the family folder.',
        'tail': 'The worksheet stays in the family folder with the total lines still empty.',
        'ledger_label': 'Worksheet ledger lines',
        'shelf_title': 'Worksheet lines for the shelves',
        'supplier': 'Winter Street Casket House',
        'first': 'ledger',
        'sep': ' :: ',
        'paren': False,
        'banner': ('loc', 'home', 'dated'),
        'entry_cols': ('ref', 'money', 'phrase'),
        'entry_heads': ('Reference', 'Amount', 'Posting'),
        'item_cols': ('name', 'cost', 'on_hand', 'par_level', 'reorder_point'),
        'item_heads': ('Item', 'Supplier cost', 'On hand', 'Stock up to', 'Reorder point'),
    },
    {
        'title': 'Morning folder',
        'lead': 'Morning copy for the arrangement office, with the merchandise count ahead of the account record.',
        'tail': 'Routed to the arrangement office with the morning papers.',
        'ledger_label': 'Morning account record',
        'shelf_title': 'Morning count of merchandise',
        'supplier': 'Holloway Memorial Goods',
        'first': 'shelf',
        'sep': ' | ',
        'paren': False,
        'banner': ('home', 'dated', 'loc'),
        'entry_cols': ('phrase', 'ref', 'money'),
        'entry_heads': ('Note', 'Reference', 'Amount'),
        'item_cols': ('reorder_point', 'par_level', 'on_hand', 'cost', 'name'),
        'item_heads': ('Reorder point', 'Par', 'Count', 'Cost', 'Item'),
    },
]


def _whole(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        end = i + len(phrase)
        left = i == 0 or not (text[i - 1].isalnum() or text[i - 1] == '_')
        right = end == len(text) or not (text[end].isalnum() or text[end] == '_')
        if left and right:
            return True
        start = i + 1


def _static_ok():
    blobs = []
    blobs.extend(HOLDERS)
    blobs.extend(ITEMS)
    blobs.extend(CHARGE_BLURBS)
    blobs.extend(PAYER_BLURBS)
    blobs.extend(CREDIT_BLURBS)
    blobs.extend(HOMES)
    blobs.extend(WINGS)
    blobs.extend(ROOMS)
    blobs.extend(TONES)
    blobs.extend(MONTHS)
    blobs.extend(DAYS)
    blobs.extend(YEARS)
    for mode in MODES:
        for key in ('title', 'lead', 'tail', 'ledger_label', 'shelf_title', 'supplier'):
            blobs.append(mode[key])
        blobs.extend(mode['entry_heads'])
        blobs.extend(mode['item_heads'])
    cues = []
    for group in CUES.values():
        for cue in group:
            cues.append(cue)
    for blob in blobs:
        if any(ch.isdigit() for ch in blob) and blob not in ITEMS:
            raise RuntimeError('digit in static')
        for cue in cues:
            if _whole(blob, cue):
                raise RuntimeError('cue in static')
    for pool in (HOLDERS, ITEMS, CHARGE_BLURBS, PAYER_BLURBS, CREDIT_BLURBS, HOMES):
        for a in pool:
            if not a.strip() or a != a.strip() or ('-' in a and pool is HOLDERS):
                raise RuntimeError('bad string')
            for b in pool:
                if a != b and a in b:
                    raise RuntimeError('nested string')


_static_ok()


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def uint(self, bound):
        self.n += 1
        n = self.n
        seed = self.seed
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        return int.from_bytes(digest, 'big') % bound


def dollars(amount):
    return '$' + format(amount, ',')


def phrase_for(cue, blurb):
    if cue == 'paid by':
        return 'paid by ' + blurb
    if cue == 'cash advance':
        return 'cash advance for ' + blurb
    if cue == 'deposit received':
        return 'deposit received from ' + blurb
    if cue == 'payment received':
        return 'payment received from ' + blurb
    if cue == 'billed':
        return blurb + ', billed'
    if cue == 'charge':
        return 'charge for ' + blurb
    if cue == 'discount':
        return 'discount for ' + blurb
    if cue == 'credit':
        return 'credit for ' + blurb
    if cue == 'write-off':
        return 'write-off for ' + blurb
    raise RuntimeError('cue')


def shuffled_copy(bag, pool):
    items = list(pool)
    s = len(items) - 1
    while s > 0:
        t = bag.uint(s + 1)
        items[s], items[t] = items[t], items[s]
        s -= 1
    return items


def make_ref(bag, used):
    n = 100 + bag.uint(900)
    p = PREFIXES[bag.uint(len(PREFIXES))]
    ref = p + '-' + format(n, '03d')
    bump = 0
    while ref in used:
        bump += 1
        n2 = 100 + ((n + bump) % 900)
        p2 = PREFIXES[(PREFIXES.index(p) + bump) % len(PREFIXES)]
        ref = p2 + '-' + format(n2, '03d')
        if bump > 40:
            raise RuntimeError('ref')
    used.add(ref)
    return ref


def make_amount(bag, i, j):
    kind = (i + j) % 5
    if kind == 0:
        return 1500 + bag.uint(7500)
    if kind == 1:
        return 15 + bag.uint(70)
    if kind == 2:
        return 100 * (1 + bag.uint(9))
    return 100 + bag.uint(1400)


def make_item(bag, i, j, name, situation):
    force_min_gap = j == 0 and i % 4 == 0
    if situation == 'zero':
        reorder = 1 + bag.uint(6)
        gap = 1 if force_min_gap else 1 + bag.uint(5)
        par = reorder + gap
        on_hand = 0
    elif situation == 'at':
        reorder = 1 + bag.uint(7)
        gap = 1 if force_min_gap else 1 + bag.uint(5)
        par = reorder + gap
        on_hand = reorder
    elif situation == 'below':
        reorder = 2 + bag.uint(6)
        gap = 1 if force_min_gap else 1 + bag.uint(5)
        par = reorder + gap
        on_hand = bag.uint(reorder)
    elif situation == 'above':
        reorder = 1 + bag.uint(4)
        gap = 2 + bag.uint(4)
        par = reorder + gap
        on_hand = reorder + 1 + bag.uint(par - reorder - 1)
    elif situation == 'over':
        reorder = 1 + bag.uint(4)
        gap = 1 if force_min_gap else 1 + bag.uint(5)
        par = reorder + gap
        on_hand = par + 1 + bag.uint(4)
    else:
        raise RuntimeError(situation)
    if situation == 'above' and not (reorder < on_hand < par):
        raise RuntimeError('above')
    if situation == 'over' and not (on_hand > par > reorder):
        raise RuntimeError('over')
    if situation == 'at' and on_hand != reorder:
        raise RuntimeError('at')
    if situation == 'zero' and not (on_hand == 0 and reorder >= 1 and par > reorder):
        raise RuntimeError('zero')
    if situation == 'below' and not (0 <= on_hand < reorder < par):
        raise RuntimeError('below')
    band = (i + j) % 3
    table = (LOW, HIGH, MID)[band]
    unit = table[bag.uint(len(table))]
    return {
        'name': name,
        'on_hand': on_hand,
        'reorder_point': reorder,
        'par_level': par,
        'unit_cost': unit,
    }


def shown_money(entry, paren):
    money = dollars(entry['amount'])
    if paren and entry['typ'] == 'credit':
        return '(' + money + ')'
    return money


def item_cell(item, col):
    if col == 'name':
        return item['name']
    if col == 'cost':
        return dollars(item['unit_cost'])
    return str(item[col])


def render_table(heads, rows, sep):
    if sep == 'RULE':
        lines = [' | '.join(heads)]
        for row in rows:
            lines.append('--------')
            lines.append(' | '.join(row))
        return '\n'.join(lines)
    lines = [sep.join(heads)]
    for row in rows:
        lines.append(sep.join(row))
    return '\n'.join(lines)


def render(mode, ctx):
    entry_rows = []
    for entry in ctx['entries']:
        money = shown_money(entry, mode['paren'])
        data = {'ref': entry['ref'], 'phrase': entry['phrase'], 'money': money}
        entry_rows.append([data[col] for col in mode['entry_cols']])
    item_rows = []
    for item in ctx['items']:
        item_rows.append([item_cell(item, col) for col in mode['item_cols']])
    entry_block = [
        mode['ledger_label'],
        render_table(mode['entry_heads'], entry_rows, mode['sep']),
    ]
    item_block = [
        mode['shelf_title'],
        'Supplier: ' + mode['supplier'],
        render_table(mode['item_heads'], item_rows, mode['sep']),
    ]
    chunks = []
    for key in mode['banner']:
        chunks.append(ctx[key])
    chunks.extend(['', mode['title'], mode['lead'], '', ctx['holder'], ''])
    if mode['first'] == 'ledger':
        chunks.extend(entry_block)
        chunks.append('')
        chunks.extend(item_block)
    else:
        chunks.extend(item_block)
        chunks.append('')
        chunks.extend(entry_block)
    chunks.append('')
    chunks.append(mode['tail'])
    return '\n'.join(chunks) + '\n'


def digit_runs(text):
    runs = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            chars = []
            while i < len(text):
                if text[i].isdigit():
                    chars.append(text[i])
                    i += 1
                elif text[i] == ',' and chars and i + 1 < len(text) and text[i + 1].isdigit():
                    i += 1
                else:
                    break
            runs.append(int(''.join(chars)))
        else:
            i += 1
    return runs


def _count(values):
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return counts


def wording_key(text):
    chars = []
    i = 0
    raw = text.lower()
    while i < len(raw):
        if raw[i].isdigit():
            chars.append('0')
            while i < len(raw) and (raw[i].isdigit() or (raw[i] == ',' and i + 1 < len(raw) and raw[i + 1].isdigit())):
                i += 1
            continue
        if raw[i].isspace():
            if chars and chars[-1] != ' ':
                chars.append(' ')
            while i < len(raw) and raw[i].isspace():
                i += 1
            continue
        chars.append(raw[i])
        i += 1
    return ''.join(chars).strip()


def fold_case_space(text):
    chars = []
    for ch in text.lower():
        if ch.isspace():
            if chars and chars[-1] != ' ':
                chars.append(' ')
        else:
            chars.append(ch)
    return ''.join(chars).strip()


def verify_row(text, facts, entries, items, mode, ctx):
    holder = facts['account_holder']
    if holder not in text.splitlines():
        raise RuntimeError('holder line')
    if text.count(holder) != 1:
        raise RuntimeError('holder count')
    for bit in (
        ctx['home'], ctx['loc'], ctx['dated'], mode['title'], mode['lead'],
        mode['tail'], mode['supplier'], mode['ledger_label'], mode['shelf_title'],
    ):
        if bit not in text:
            raise RuntimeError('missing frame')
    for entry in entries:
        money = shown_money(entry, mode['paren'])
        if text.count(entry['ref']) != 1:
            raise RuntimeError('ref count')
        if not _whole(text, entry['cue']):
            raise RuntimeError('cue')
        matched = False
        for line in text.splitlines():
            if entry['ref'] not in line:
                continue
            if entry['phrase'] not in line or money not in line:
                raise RuntimeError('entry line')
            need = [int(entry['ref'].split('-')[1]), entry['amount']]
            if _count(digit_runs(line)) != _count(need):
                raise RuntimeError('entry runs')
            matched = True
        if not matched:
            raise RuntimeError('entry missing')
    for item in items:
        if text.count(item['name']) != 1:
            raise RuntimeError('item count')
        money = dollars(item['unit_cost'])
        matched = False
        for line in text.splitlines():
            if item['name'] not in line:
                continue
            if money not in line:
                raise RuntimeError('item money')
            need = digit_runs(item['name']) + [
                item['on_hand'], item['reorder_point'], item['par_level'], item['unit_cost'],
            ]
            if _count(digit_runs(line)) != _count(need):
                raise RuntimeError('item runs')
            matched = True
        if not matched:
            raise RuntimeError('item missing')
    if not any(item['on_hand'] <= item['reorder_point'] for item in items):
        raise RuntimeError('reorder')
    phrases = [entry['phrase'] for entry in entries]
    for a in phrases:
        for b in phrases:
            if a != b and a in b:
                raise RuntimeError('nested phrase')


def make_id(i):
    body = 't3347-' + format(i, '02d')
    if not 1 <= len(body) <= 40:
        raise RuntimeError('id')
    return 'v-' + body


def build(seed, count):
    bag = Bag(str(seed))
    cue_seen = {'charge': 0, 'payment': 0, 'credit': 0}
    rows = []
    wording = {}
    folded = {}
    for i in range(count):
        holder = HOLDERS[(i + bag.uint(len(HOLDERS))) % len(HOLDERS)]
        types = TYPE_PLANS[i % len(TYPE_PLANS)]
        situations = ITEM_PLANS[i % len(ITEM_PLANS)]
        entries = []
        used_refs = set()
        for j, typ in enumerate(types):
            cue = CUES[typ][cue_seen[typ] % len(CUES[typ])]
            cue_seen[typ] += 1
            if typ == 'charge':
                blurb = CHARGE_BLURBS[bag.uint(len(CHARGE_BLURBS))]
            elif typ == 'payment':
                blurb = PAYER_BLURBS[bag.uint(len(PAYER_BLURBS))]
            else:
                blurb = CREDIT_BLURBS[bag.uint(len(CREDIT_BLURBS))]
            phrase = phrase_for(cue, blurb)
            ref = make_ref(bag, used_refs)
            amount = make_amount(bag, i, j)
            entries.append({
                'ref': ref,
                'typ': typ,
                'cue': cue,
                'phrase': phrase,
                'amount': amount,
            })
        names = shuffled_copy(bag, ITEMS)[:len(situations)]
        items = []
        for j, situation in enumerate(situations):
            items.append(make_item(bag, i, j, names[j], situation))
        mode = MODES[i % len(MODES)]
        ctx = {
            'home': HOMES[i % len(HOMES)],
            'loc': 'Location ' + WINGS[i % len(WINGS)] + ' ' + ROOMS[(i * 3) % len(ROOMS)] + ', file tone ' + TONES[i % len(TONES)] + '.',
            'dated': 'Dated the ' + DAYS[i % len(DAYS)] + ' of ' + MONTHS[i % len(MONTHS)] + ', year ' + YEARS[i % len(YEARS)] + '.',
            'holder': holder,
            'entries': entries,
            'items': items,
        }
        text = render(mode, ctx)
        facts = {
            'account_holder': holder,
            'entries': [
                {'entry_ref': entry['ref'], 'entry_type': entry['typ'], 'amount': entry['amount']}
                for entry in entries
            ],
            'inventory': [
                {
                    'item_name': item['name'],
                    'on_hand': item['on_hand'],
                    'reorder_point': item['reorder_point'],
                    'par_level': item['par_level'],
                    'unit_cost': item['unit_cost'],
                }
                for item in items
            ],
        }
        verify_row(text, facts, entries, items, mode, ctx)
        row = {'id': make_id(i), 'sample_no': 938, 'input': text, 'facts': facts}
        key = wording_key(text)
        fold = fold_case_space(text)
        if key in wording or fold in folded:
            raise RuntimeError('collision')
        wording[key] = i
        folded[fold] = i
        rows.append(row)
    if count >= 1:
        seen = set()
        needs_order = False
        stocked = False
        for row in rows:
            for entry in row['facts']['entries']:
                seen.add(entry['entry_type'])
            for item in row['facts']['inventory']:
                if item['on_hand'] <= item['reorder_point']:
                    needs_order = True
                if item['on_hand'] > item['reorder_point']:
                    stocked = True
        if len(seen) < 2 or not needs_order or not stocked:
            raise RuntimeError('coverage')
    if count >= 2:
        groups = {}
        for row in rows:
            k = wording_key(row['input'])
            groups[k] = groups.get(k, 0) + 1
        if any(v * 2 > count for v in groups.values()):
            raise RuntimeError('wording')
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args(argv)
    if args.per_task < 0:
        parser.error('per-task must be >= 0')
    rows = build(args.seed, args.per_task)
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
