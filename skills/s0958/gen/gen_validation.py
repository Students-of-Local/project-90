#!/usr/bin/env python3
# Blind validation cases for retail purchase, sale, and requisition records.

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 958

STORES = (
    'Harborlight Supply Co',
    'Maple Street Market',
    'Northline Hardware Co',
    'Cedar and Rye Store',
    'Brightwell Outfitters',
    'Lakeside Mercantile',
    'Pinenut General Store',
    'Westfork Tools Co',
    'Orchard Lane Market',
    'Red Lantern Supply Co',
    'Kiln and Kettle Store',
    'Sandbar Outfitters',
    'Millrace Hardware Co',
    'Goldfinch Market',
)

ITEMS = (
    'Canned tomatoes',
    'Work boots',
    'Folding chairs',
    'Copy paper',
    'Shelf labels',
    'Broom heads',
    'Garden hose',
    'Paint rollers',
    'LED bulbs',
    'Trash liners',
    'Paper towels',
    'Ceramic mugs',
    'Wool socks',
    'Duct tape',
    'Extension cords',
    'Bird seed',
    'Hand soap',
    'Spiral notebooks',
    'Can openers',
    'Wooden spoons',
    'Mini flashlights',
    'Door mats',
    'Plant pots',
    'Ice melt',
    'Cotton gloves',
    'Key blanks',
    'Picture frames',
    'Storage bins',
    'Mop heads',
    'Light switches',
    'Tea tins',
    'Dog leashes',
    'Cutting boards',
    'Shower curtains',
    'Lamp shades',
    'Packing boxes',
    'Step stools',
    'Water filters',
    'Kitchen aprons',
    'Metal funnels',
)

CLERKS = (
    'J. Hale',
    'R. Okonkwo',
    'M. Chen',
    'S. Alvarez',
    'P. Novak',
    'L. Berger',
    'A. Idris',
    'C. Vogel',
    'N. Petrov',
    'D. Singh',
)

AREAS = (
    'front checkout',
    'garden aisle',
    'stockroom cage',
    'seasonal wall',
    'service desk',
    'loading dock',
)

LANES = ('north', 'south', 'east', 'west')

SUPPLIERS = (
    'Mill Creek Metals',
    'Oak Barrel Goods',
    'Fairwind Trading',
    'Lantern Hill Goods',
    'Blue Wagon Supply',
    'North Pier Goods',
)

MONTHS = (
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
)

CUES = {
    'purchase': ('purchase', 'bought', 'PO'),
    'sale': ('sale', 'sold', 'receipt'),
    'requisition': ('requisition', 'req', 'internal request'),
}

PLANS = (
    ('purchase', 'sale', 'requisition'),
    ('purchase', 'sale', 'requisition', 'purchase'),
    ('purchase', 'sale', 'requisition', 'sale', 'requisition'),
    ('purchase', 'sale', 'requisition'),
    ('purchase', 'sale', 'requisition', 'purchase', 'sale', 'requisition'),
    ('purchase', 'sale', 'requisition', 'sale'),
    ('purchase', 'sale', 'requisition', 'purchase', 'purchase'),
    ('purchase', 'sale', 'requisition'),
    ('purchase', 'sale', 'requisition', 'requisition'),
    ('purchase', 'sale', 'requisition', 'sale', 'sale', 'purchase'),
)

BANNED = (
    'quantity', 'amount', 'amounts', 'kind', 'entries',
    'total', 'price', 'cost', 'value', 'numerator', 'denominator',
)


class Deck:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def uint(self):
        self.n += 1
        digest = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        return int.from_bytes(digest[:8], 'big')

    def between(self, lo, hi):
        return lo + self.uint() % (hi - lo + 1)


def shuffled(deck, items):
    row = list(items)
    j = len(row) - 1
    while j > 0:
        k = deck.uint() % (j + 1)
        row[j], row[k] = row[k], row[j]
        j -= 1
    return row


def pick_qty(deck):
    roll = deck.uint() % 11
    large = deck.between(1100, 4200)
    small = deck.between(2, 240)
    if roll == 0:
        return large
    return small


def pick_cents(deck):
    dollars = deck.between(6, 840)
    rem = (0, 0, 0, 25, 50, 75)[deck.uint() % 6]
    return dollars * 100 + rem


def first(entries, kind):
    for entry in entries:
        if entry['kind'] == kind:
            return entry
    raise RuntimeError('kind')


def apply_edges(tid, entries):
    if tid == 1:
        entries[0]['qty'] = 1250
        entries[0]['protect_qty'] = True
        entries[1]['cents'] = 1250075
        entries[1]['protect_cents'] = True
    elif tid == 2:
        sale = first(entries, 'sale')
        sale['cents'] = -1850
        sale['protect_cents'] = True
    elif tid == 3:
        req = first(entries, 'requisition')
        req['qty'] = 1
        req['protect_qty'] = True
        sale = first(entries, 'sale')
        sale['cents'] = 75
        sale['protect_cents'] = True
        buy = first(entries, 'purchase')
        buy['qty'] = 2400
        buy['protect_qty'] = True
    elif tid == 4:
        req = first(entries, 'requisition')
        req['cents'] = 0
        req['protect_cents'] = True
    elif tid == 5:
        entries[0]['qty'] = 1000
        entries[0]['protect_qty'] = True
    elif tid == 6:
        sale = first(entries, 'sale')
        sale['qty'] = -3
        sale['cents'] = -2450
        sale['protect_qty'] = True
        sale['protect_cents'] = True
    elif tid == 7:
        buy = first(entries, 'purchase')
        buy['cents'] = 240050
        buy['protect_cents'] = True
    elif tid == 8:
        buy = first(entries, 'purchase')
        buy['cents'] = 25
        buy['protect_cents'] = True
    elif tid == 9:
        sale = first(entries, 'sale')
        sale['cents'] = 100000
        sale['protect_cents'] = True


def separate(entries, year):
    used_c = set()
    for entry in entries:
        if entry['protect_cents']:
            used_c.add(entry['cents'])
    for entry in entries:
        if entry['protect_cents']:
            continue
        cents = entry['cents']
        guard = 0
        while cents in used_c:
            cents += 25
            guard += 1
            if guard > 10000:
                raise RuntimeError('cents')
        entry['cents'] = cents
        used_c.add(cents)
    parts = set()
    for entry in entries:
        parts.add(abs(entry['cents']) // 100)
    used_q = set()
    for entry in entries:
        if entry['protect_qty']:
            used_q.add(entry['qty'])
    for entry in entries:
        if entry['protect_qty']:
            continue
        qty = entry['qty']
        guard = 0
        while qty in used_q or qty == 0 or abs(qty) == year or abs(qty) in parts:
            qty += 13
            guard += 1
            if guard > 10000:
                raise RuntimeError('qty')
        entry['qty'] = qty
        used_q.add(qty)
    used_slips = set()
    for entry in entries:
        slip = entry['slip']
        guard = 0
        while slip_clashes(slip, entries, used_slips, year):
            slip += 3
            guard += 1
            if guard > 10000:
                raise RuntimeError('slip')
        entry['slip'] = slip
        used_slips.add(slip)


def slip_clashes(slip, entries, used_slips, year):
    if slip in used_slips or slip == year:
        return True
    for other in entries:
        if slip == abs(other['qty']) or slip == abs(other['cents']) // 100:
            return True
    return False


def pick_day(day, entries):
    banned = set()
    for entry in entries:
        banned.add(entry['qty'])
        banned.add(abs(entry['qty']))
        banned.add(abs(entry['cents']) // 100)
    guard = 0
    while day in banned and guard < 28:
        day = 1 if day == 28 else day + 1
        guard += 1
    return day


def money_num(cents):
    whole = abs(cents)
    if whole == 0:
        return '0.00'
    dollars, rem = divmod(whole, 100)
    if rem == 0:
        return f'{dollars:,}'
    return f'{dollars:,}.{rem:02d}'


def format_qty(qty):
    body = f'{abs(qty):,}'
    if qty < 0:
        return '-' + body
    return body


def format_amt(cents, tid):
    num = money_num(cents)
    if cents < 0:
        return '-' + num + ' dollars'
    if tid % 2 == 0:
        return '$' + num
    return num + ' dollars'


def amount_value(cents):
    sign = -1 if cents < 0 else 1
    whole = abs(cents)
    dollars, rem = divmod(whole, 100)
    if rem == 0:
        return sign * dollars
    body = str(dollars) + '.' + f'{rem:02d}'
    if cents < 0:
        body = '-' + body
    return json.loads(body)


def unit_word(qty):
    if abs(qty) == 1:
        return 'unit'
    return 'units'


def when_text(month, day, year, tid):
    if tid % 3 == 0:
        return month + ' ' + str(day) + ', ' + str(year)
    if tid % 3 == 1:
        return str(day) + ' ' + month + ' ' + str(year)
    return str(day) + ' ' + month + ', ' + str(year)


def prose_line(entry):
    cue = entry['cue']
    item = entry['item']
    qty_s = entry['qty_s']
    amt_s = entry['amt_s']
    units = entry['units']
    if cue == 'bought':
        return 'We bought ' + qty_s + ' ' + units + ' of ' + item + ' for ' + amt_s + '.'
    if cue == 'sold':
        return 'We sold ' + qty_s + ' ' + units + ' of ' + item + ' for ' + amt_s + '.'
    if cue == 'purchase':
        return 'Logged purchase ' + item + ', ' + qty_s + ' ' + units + ', ' + amt_s + '.'
    if cue == 'sale':
        return 'Logged sale ' + item + ', ' + qty_s + ' ' + units + ', ' + amt_s + '.'
    if cue == 'requisition':
        return 'Logged requisition ' + item + ', ' + qty_s + ' ' + units + ', ' + amt_s + '.'
    if cue == 'PO':
        return 'PO lists ' + item + ', ' + qty_s + ' ' + units + ', ' + amt_s + '.'
    if cue == 'receipt':
        return 'Customer receipt lists ' + item + ', ' + qty_s + ' ' + units + ', ' + amt_s + '.'
    if cue == 'req':
        return 'Stock req lists ' + item + ', ' + qty_s + ' ' + units + ', ' + amt_s + '.'
    if cue == 'internal request':
        return 'An internal request lists ' + item + ', ' + qty_s + ' ' + units + ', ' + amt_s + '.'
    raise RuntimeError('cue')


def line_for(tid, entry):
    item = entry['item']
    cue = entry['cue']
    qty_s = entry['qty_s']
    amt_s = entry['amt_s']
    units = entry['units']
    slip = str(entry['slip'])
    lane = entry['lane']
    if tid == 0:
        return 'Ink line ' + cue + ', slip ' + slip + ': ' + item + '; ' + qty_s + ' ' + units + '; ' + amt_s + '.'
    if tid == 1:
        return 'Attached slip: ' + item + ', ' + qty_s + ' ' + units + ', ' + amt_s + ', marked ' + cue + ', slip ' + slip + '.'
    if tid == 2:
        return 'Office line: ' + amt_s + ' for ' + item + ', ' + qty_s + ' ' + units + ', marked ' + cue + '.'
    if tid == 3:
        return item + ', ' + cue + ', ' + qty_s + ' ' + units + ', ' + amt_s + ', lane ' + lane
    if tid == 4:
        return prose_line(entry)
    if tid == 5:
        return 'Card text: ' + cue + ' for ' + item + ' at ' + amt_s + ' covering ' + qty_s + ' ' + units + '.'
    if tid == 6:
        return 'Bullet ' + item + ' | ' + cue + ' | ' + amt_s + ' | ' + qty_s + ' ' + units + '.'
    if tid == 7:
        return 'Noted ' + amt_s + ', then ' + qty_s + ' ' + units + ', then ' + item + ', flagged ' + cue + '.'
    if tid == 8:
        return 'Form row ' + qty_s + ' ' + units + ', then ' + amt_s + ', then ' + cue + ', then ' + item + '.'
    if tid == 9:
        tail = ''
        if entry['kind'] == 'purchase':
            tail = ', supplier ' + entry['supplier']
        return 'Sheet row ' + item + '; ' + amt_s + '; ' + qty_s + ' ' + units + '; ' + cue + tail + '.'
    raise RuntimeError('template')


def document(tid, store, clerk, when, area, body):
    if tid == 0:
        parts = [
            'Counter book, afternoon leaf.',
            'Clerk ' + clerk + ' ruled this page on ' + when + ' at the ' + area + '.',
            'The leaf stays in the top drawer for ' + store + '.',
            body,
            'Written by hand. No summed line was added.',
        ]
    elif tid == 1:
        parts = [
            'Close packet. Slips clipped in the order they were counted.',
            'Shift date ' + when + '. Clerk ' + clerk + '. Area ' + area + '.',
            'Packet filed for ' + store + '.',
            'One slip was recopied because the carbon smeared. The lines below are the ones kept.',
            body,
            'Staple stays on. These slips are the record.',
        ]
    elif tid == 2:
        parts = [
            'To: store office',
            'From: ' + clerk,
            'Date: ' + when,
            'Subject: file copy for ' + store,
            '',
            'Please post the lines below on the daily record for the ' + area + '. I counted them before locking the doors.',
            '',
            body,
            '',
            'The clipped originals come in with the morning deposit.',
        ]
    elif tid == 3:
        parts = [
            'Raw register file for ' + store + ', pulled ' + when + ' by ' + clerk + ' at the ' + area + '.',
            'Codebook: fields run merchandise, then the record word, then the unit count, then the dollar figure, then the lane, and a comma followed by a space separates those fields.',
            body,
            'End of file. The rows above are the record. Do not append a summed line.',
        ]
    elif tid == 4:
        parts = [
            'Night handover, written by ' + clerk + ' for the opener.',
            'Door name ' + store + '. Business date ' + when + '. Area ' + area + '.',
            'Events are written in the order they happened.',
            'A walk up customer paid cash. No name was taken.',
            body,
            'Door is locked and the lights are down.',
        ]
    elif tid == 5:
        parts = [
            'Card box transcription.',
            'Band tag ' + store + ' / ' + when + ' / clerk ' + clerk + ' / ' + area + '.',
            'Cards were typed in the order they were pulled.',
            body,
            'Return the cards to the box after posting.',
        ]
    elif tid == 6:
        parts = [
            'Binder tab in the week folder.',
            'Location ' + store + '. Posted ' + when + '. Initial ' + clerk + '. Area ' + area + '.',
            'This leaf is the record. Do not recopy it onto a scratch pad.',
            'A pencil note says the front window was washed. It names no goods.',
            body,
            'Tab closed at the end of the shift.',
        ]
    elif tid == 7:
        parts = [
            'Phone memo taken at the service desk.',
            'Caller ' + clerk + '. Business date ' + when + '. Area ' + area + '.',
            'The desk was asked to keep the following lines, in this order, on the permanent record.',
            body,
            'File the memo under ' + store + '.',
        ]
    elif tid == 8:
        parts = [
            'Lined form, carbon still attached.',
            'House name ' + store + '.',
            'Business date ' + when + '.',
            'Prepared by ' + clerk + ' at the ' + area + '.',
            body,
            'Second carbon goes to the office. First carbon stays in the book.',
        ]
    elif tid == 9:
        parts = [
            'Manager review sheet.',
            store + ' asked for a clean record of ' + when + '. Reviewer ' + clerk + '. Area ' + area + '.',
            'Lines are written out so the book matches the floor.',
            body,
            'The reviewer initialed the sheet and put it in the day folder.',
        ]
    else:
        raise RuntimeError('template')
    return chr(10).join(parts)


def boundary(ch):
    return not ch.isalnum()


def phrase_count(text, phrase):
    if not phrase:
        return 0
    count = 0
    start = 0
    size = len(phrase)
    while start <= len(text) - size:
        at = text.find(phrase, start)
        if at < 0:
            return count
        before = text[at - 1] if at else ''
        after_at = at + size
        after = text[after_at] if after_at < len(text) else ''
        if boundary(before) and boundary(after):
            count += 1
        start = at + 1
    return count


def check_lines(text, entries):
    counts = {}
    for entry in entries:
        cue = entry['cue']
        counts[cue] = counts.get(cue, 0) + 1
        if entry['qty_s'] not in text or entry['amt_s'] not in text:
            raise RuntimeError('number')
        if entry['qty'] < 0 and not (entry['qty_s'].startswith('-') and entry['qty_s'][1].isdigit()):
            raise RuntimeError('neg')
        if entry['cents'] < 0 and not (entry['amt_s'].startswith('-') and entry['amt_s'][1].isdigit()):
            raise RuntimeError('neg')
    for cue, count in counts.items():
        if phrase_count(text, cue) < count:
            raise RuntimeError('cue')


def make_id(seed, index):
    digest = hashlib.sha256(f'{seed}-id-958-{index}'.encode()).hexdigest()
    return 'v-958-' + digest[:8] + '-' + f'{index:02d}'


def build_one(deck, seed, index, stores, clerks):
    tid = index % 10
    store = stores[index % len(stores)]
    clerk = clerks[index % len(clerks)]
    area = AREAS[deck.uint() % len(AREAS)]
    month = MONTHS[deck.uint() % 12]
    day = deck.between(1, 28)
    year = deck.between(2023, 2026)
    plan = PLANS[tid]
    pool = shuffled(deck, ITEMS)
    entries = []
    slot = 0
    for kind in plan:
        entries.append({
            'kind': kind,
            'cue': CUES[kind][(index + slot) % len(CUES[kind])],
            'item': pool[slot],
            'qty': pick_qty(deck),
            'cents': pick_cents(deck),
            'slip': deck.between(2400, 9800),
            'lane': LANES[deck.uint() % len(LANES)],
            'supplier': SUPPLIERS[deck.uint() % len(SUPPLIERS)],
            'protect_qty': False,
            'protect_cents': False,
        })
        slot += 1
    entries = shuffled(deck, entries)
    if tid == 0:
        entries.sort(key=lambda entry: {'sale': 0, 'requisition': 1, 'purchase': 2}[entry['kind']])
    apply_edges(tid, entries)
    separate(entries, year)
    day = pick_day(day, entries)
    for entry in entries:
        entry['qty_s'] = format_qty(entry['qty'])
        entry['amt_s'] = format_amt(entry['cents'], tid)
        entry['units'] = unit_word(entry['qty'])
    when = when_text(month, day, year, tid)
    lines = []
    for entry in entries:
        lines.append(line_for(tid, entry))
    text = document(tid, store, clerk, when, area, chr(10).join(lines))
    check_lines(text, entries)
    facts_entries = []
    for entry in entries:
        facts_entries.append({
            'kind': entry['kind'],
            'item': entry['item'],
            'quantity': entry['qty'],
            'amount': amount_value(entry['cents']),
        })
    return {
        'id': make_id(seed, index),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {'store': store, 'entries': facts_entries},
    }


def build_rows(seed, per_task):
    deck = Deck(seed)
    stores = shuffled(deck, STORES)
    clerks = shuffled(deck, CLERKS)
    rows = []
    index = 0
    while index < per_task:
        rows.append(build_one(deck, seed, index, stores, clerks))
        index += 1
    return rows


def id_ok(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    body = value[2:]
    if not body or len(body) > 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def hyphen_ok(text):
    i = 0
    while i < len(text):
        if text[i] == '-':
            if i + 1 >= len(text) or not text[i + 1].isdigit():
                return False
            if i > 0 and text[i - 1].isalnum():
                return False
        i += 1
    return True


def template_key(text):
    chars = []
    prev_digit = False
    for ch in text:
        if ch.isdigit():
            if not prev_digit:
                chars.append('0')
            prev_digit = True
        else:
            prev_digit = False
            chars.append(ch)
    return ' '.join(''.join(chars).split())


def audit(rows):
    ids = []
    folded = []
    keys = []
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise RuntimeError('shape')
        if type(row['sample_no']) is not int or row['sample_no'] != SAMPLE_NO:
            raise RuntimeError('sample')
        if not id_ok(row['id']):
            raise RuntimeError('id')
        text = row['input']
        if not isinstance(text, str) or not text.strip() or not hyphen_ok(text):
            raise RuntimeError('input')
        facts = row['facts']
        if set(facts) != {'store', 'entries'}:
            raise RuntimeError('facts')
        store = facts['store']
        if not isinstance(store, str) or not store.strip() or phrase_count(text, store) < 1:
            raise RuntimeError('store')
        entries = facts['entries']
        if not isinstance(entries, list) or not entries:
            raise RuntimeError('entries')
        kinds = []
        lowered = text.lower()
        for word in BANNED:
            if phrase_count(lowered, word):
                raise RuntimeError('word')
        for entry in entries:
            if set(entry) != {'kind', 'item', 'quantity', 'amount'}:
                raise RuntimeError('entry')
            kind = entry['kind']
            if kind not in CUES:
                raise RuntimeError('kind')
            kinds.append(kind)
            if not any(phrase_count(text, cue) for cue in CUES[kind]):
                raise RuntimeError('cue')
            item = entry['item']
            if not isinstance(item, str) or not item.strip() or phrase_count(text, item) != 1:
                raise RuntimeError('item')
            if type(entry['quantity']) is not int:
                raise RuntimeError('qty')
            amt = entry['amount']
            if type(amt) is not int and type(amt) is not float:
                raise RuntimeError('amt')
        if set(kinds) != {'purchase', 'sale', 'requisition'}:
            raise RuntimeError('kinds')
        ids.append(row['id'])
        folded.append(' '.join(text.split()).lower())
        keys.append(template_key(text))
    if len(set(ids)) != len(ids) or len(set(folded)) != len(folded):
        raise RuntimeError('unique')
    if len(rows) >= 2:
        counts = {}
        for key in keys:
            counts[key] = counts.get(key, 0) + 1
        if max(counts.values()) > len(rows) // 2:
            raise RuntimeError('template')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    rows = build_rows(args.seed, args.per_task)
    audit(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + chr(10))


if __name__ == '__main__':
    main()
