#!/usr/bin/env python3
'''Blind validation cases for customs-broker import document logs, sample 162.'''
import argparse
import hashlib
import json
import sys

NL = '\n'
SAMPLE_NO = 162

MODE_CUES = {
    'ocean': ('ocean', 'sea freight', 'vessel', 'container ship'),
    'air': ('air freight', 'air cargo', 'by air'),
    'truck': ('truck', 'road freight', 'highway'),
}
PREF_CUES = {
    'yes': ('preferential rate claimed', 'FTA claim: yes', 'claiming preference'),
    'no': ('no preferential claim', 'FTA claim: no', 'general rate only'),
}
DOC_CUES = {
    'commercial_invoice': ('customs invoice', 'Commercial Invoice'),
    'packing_list': ('Packing List',),
    'certificate_of_origin': ('COO', 'Certificate of Origin'),
    'bill_of_lading': ('Bill of Lading', 'B/L', 'ocean bill'),
    'air_waybill': ('AWB', 'Air Waybill'),
    'truck_manifest': ('Truck Manifest', 'cargo manifest', 'e-manifest'),
    'power_of_attorney': ('POA', 'Power of Attorney'),
    'importer_security_filing': ('ISF', 'Importer Security Filing'),
}
STATUS_CUES = {
    'received': ('on file', 'in folder', 'received'),
    'not_received': ('not received', 'missing', 'outstanding'),
    'data_only': ('data only', 'details only', 'not yet drafted'),
}
EXTRAS = {
    'not_received': ('chased', 'left a message', 'still out'),
    'received': ('copy fastened', 'scan stored', 'jacket holds a copy'),
    'data_only': ('figures held', 'form not drawn', 'numbers only so far'),
}
# Mixes are fixed so request, compile, on-file and not-required all occur for
# customs invoices, certificates of origin and cargo-control documents.
# The seed only changes order, names, figures and which cue wording is used.
PROFILES = (
    ('ocean', 'yes', (
        ('commercial_invoice', 'not_received'),
        ('certificate_of_origin', 'not_received'),
        ('bill_of_lading', 'received'),
        ('packing_list', 'data_only'),
        ('power_of_attorney', 'received'),
        ('importer_security_filing', 'data_only'),
        ('air_waybill', 'not_received'),
    )),
    ('air', 'no', (
        ('air_waybill', 'not_received'),
        ('commercial_invoice', 'data_only'),
        ('certificate_of_origin', 'not_received'),
        ('packing_list', 'received'),
        ('power_of_attorney', 'data_only'),
        ('truck_manifest', 'received'),
        ('bill_of_lading', 'data_only'),
    )),
    ('truck', 'yes', (
        ('truck_manifest', 'not_received'),
        ('certificate_of_origin', 'data_only'),
        ('commercial_invoice', 'received'),
        ('packing_list', 'not_received'),
        ('power_of_attorney', 'not_received'),
        ('importer_security_filing', 'received'),
        ('bill_of_lading', 'received'),
    )),
    ('ocean', 'no', (
        ('importer_security_filing', 'not_received'),
        ('commercial_invoice', 'data_only'),
        ('certificate_of_origin', 'data_only'),
        ('bill_of_lading', 'data_only'),
        ('packing_list', 'received'),
        ('power_of_attorney', 'received'),
        ('air_waybill', 'received'),
    )),
    ('air', 'yes', (
        ('air_waybill', 'data_only'),
        ('certificate_of_origin', 'not_received'),
        ('commercial_invoice', 'received'),
        ('packing_list', 'data_only'),
        ('power_of_attorney', 'not_received'),
        ('truck_manifest', 'not_received'),
        ('importer_security_filing', 'data_only'),
    )),
    ('truck', 'no', (
        ('truck_manifest', 'received'),
        ('commercial_invoice', 'not_received'),
        ('certificate_of_origin', 'received'),
        ('packing_list', 'data_only'),
        ('power_of_attorney', 'data_only'),
        ('bill_of_lading', 'not_received'),
        ('air_waybill', 'data_only'),
    )),
    ('ocean', 'yes', (
        ('commercial_invoice', 'received'),
        ('packing_list', 'received'),
        ('certificate_of_origin', 'received'),
        ('bill_of_lading', 'received'),
        ('power_of_attorney', 'received'),
        ('importer_security_filing', 'received'),
        ('air_waybill', 'not_received'),
        ('truck_manifest', 'data_only'),
    )),
    ('air', 'yes', (
        ('commercial_invoice', 'not_received'),
        ('air_waybill', 'received'),
        ('certificate_of_origin', 'not_received'),
        ('packing_list', 'not_received'),
        ('power_of_attorney', 'data_only'),
    )),
    ('truck', 'yes', (
        ('truck_manifest', 'data_only'),
        ('commercial_invoice', 'data_only'),
        ('certificate_of_origin', 'received'),
        ('packing_list', 'received'),
        ('power_of_attorney', 'received'),
        ('air_waybill', 'not_received'),
        ('importer_security_filing', 'not_received'),
    )),
    ('ocean', 'no', (
        ('bill_of_lading', 'not_received'),
        ('importer_security_filing', 'data_only'),
        ('commercial_invoice', 'received'),
        ('certificate_of_origin', 'not_received'),
        ('packing_list', 'not_received'),
        ('power_of_attorney', 'data_only'),
        ('air_waybill', 'data_only'),
        ('truck_manifest', 'received'),
    )),
)
ADJS = (
    'Pebble', 'Lantern', 'Copperline', 'Fairmeadow', 'Redcliff', 'Stonebridge',
    'Westmill', 'Brightcedar', 'Lowland', 'Oakmont', 'Hearth', 'Kindling',
)
MIDS = ('Court', 'Hill', 'Ridge', 'Field', 'Creek', 'Glen', 'Point', 'Brook', 'Park', 'Dale')
NOUNS = (
    'Goods', 'Trading', 'Mills', 'Stores', 'Pantry', 'Outfitters',
    'Hardware', 'Textiles', 'Metals', 'Supply',
)
SUFS = ('Co', 'Ltd', 'Inc', 'LLC', 'Corp')
PREFIXES = ('CFS', 'JOB', 'LOT', 'IMP', 'BKG', 'WHS', 'DSK', 'NTE', 'PKG', 'CLM')
GOODS = (
    'stoneware bowls', 'wool blankets', 'brass hinges', 'paper notebooks',
    'cotton towels', 'glass jars', 'rubber gaskets', 'wooden spoons',
    'tea tins', 'linen napkins',
)
PORTS = (
    'Savannah', 'Halifax', 'Newark', 'Oakland', 'Norfolk', 'Chicago',
    'Laredo', 'Detroit', 'Memphis', 'Rotterdam', 'Charleston', 'Baltimore',
)
HTS = (
    '4820.10', '6912.00', '6203.42', '9403.60', '8302.10',
    '4901.99', '7013.49', '4419.00', '6302.60', '0902.30',
)
SHIPPERS = (
    'Hale Kiln Works', 'Mesa Loom', 'Kindred Mill', 'Porto Bench',
    'Sable Hutch', 'Quill Foundry', 'Nimble Spool', 'Dune Cooperage',
    'Aster Bindery', 'Lumen Glass',
)
MONTHS = (
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
)
DOC_N = {
    'commercial_invoice': 80101,
    'packing_list': 80102,
    'certificate_of_origin': 80103,
    'bill_of_lading': 80104,
    'air_waybill': 80105,
    'truck_manifest': 80106,
    'power_of_attorney': 80107,
    'importer_security_filing': 80108,
}


def fail(msg):
    sys.stderr.write(msg + NL)
    sys.exit(1)


def take(seed, n, span):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], 'big') % span


def pick(seed, n, options):
    return options[take(seed, n, len(options))]


def rotated(seed, n, options, slot):
    shift = take(seed, n, len(options))
    return options[(slot + shift) % len(options)]


def bounded(text, phrase, ignore_case=False):
    if not phrase or not phrase.strip():
        return False
    hay = text.lower() if ignore_case else text
    needle = phrase.lower() if ignore_case else phrase
    start = 0
    nlen = len(needle)
    while True:
        i = hay.find(needle, start)
        if i < 0:
            return False
        before = hay[i - 1] if i else ''
        after_at = i + nlen
        after = hay[after_at] if after_at < len(hay) else ''
        if (not before or not before.isalnum()) and (not after or not after.isalnum()):
            return True
        start = i + 1


def permute(items, seed, row):
    out = list(items)
    if len(out) < 2:
        return out
    k = take(seed, 70000 + row, len(out))
    out = out[k:] + out[:k]
    for i in range(len(out) - 1, 0, -1):
        j = take(seed, 71000 + row * 20 + i, i + 1)
        out[i], out[j] = out[j], out[i]
    return out


def commas(n):
    return '{:,}'.format(n)


def importer_name(seed, row):
    shift = take(seed, 10000 + row, 6)
    adj = ADJS[(shift + row) % len(ADJS)]
    noun = NOUNS[(shift * 2 + row) % len(NOUNS)]
    suf = SUFS[(shift + row) % len(SUFS)]
    if (shift + row) % 2:
        mid = MIDS[(shift + row) % len(MIDS)]
        return '{} {} {} {}'.format(adj, mid, noun, suf)
    return '{} {} {}'.format(adj, noun, suf)


def mode_cue_for(seed, mode, row):
    seen = [i for i, item in enumerate(PROFILES) if item[0] == mode]
    slot = seen.index(row % len(PROFILES))
    return rotated(seed, 60000, MODE_CUES[mode], slot)


def pref_cue_for(seed, pref, row):
    seen = [i for i, item in enumerate(PROFILES) if item[1] == pref]
    slot = seen.index(row % len(PROFILES))
    return rotated(seed, 61000, PREF_CUES[pref], slot)


def doc_cue(seed, doc_type, mode, row):
    opts = list(DOC_CUES[doc_type])
    if doc_type == 'bill_of_lading' and mode != 'ocean':
        opts = [c for c in opts if c != 'ocean bill']
    if doc_type == 'truck_manifest' and mode != 'truck':
        opts = [c for c in opts if c != 'Truck Manifest']
    return rotated(seed, DOC_N[doc_type], tuple(opts), row // 3)


def status_cue(seed, status, row, j):
    return rotated(seed, 82000 + len(status), STATUS_CUES[status], row + j)


def line_for(layout, i, doc):
    n = i + 1
    a = doc['cue']
    b = doc['status_cue']
    extra = doc['extra']
    if layout == 0:
        return '{}. {} -- {}; {}'.format(n, a, b, extra)
    if layout == 1:
        return '- {} / {} ({})'.format(b, a, extra)
    if layout == 2:
        return '{} | mark {} | {}'.format(a, b, extra)
    if layout == 3:
        return '[ ] {} [{}] {}'.format(a, b, extra)
    if layout == 4:
        return '{:02d}  {}    {}    {}'.format(n, a, b, extra)
    if layout == 5:
        return '* {} -> {} ({})'.format(a, b, extra)
    if layout == 6:
        return '{}) {} :: {} ({})'.format(n, b, a, extra)
    if layout == 7:
        return '{} = {}; {}'.format(a, b, extra)
    if layout == 8:
        return '{} << {} ;; {}'.format(b, a, extra)
    return '#{} {} // {} // {}'.format(n, a, b, extra)


def header_for(layout, c):
    if layout == 0:
        lines = [
            'From: Entry desk, Northwind Brokerage',
            'Sent: {}'.format(c['date']),
            'To: {}'.format(c['importer']),
            '',
            'Jacket {} needs the import papers sorted before the entry is sent.'.format(c['ref']),
            'Carriage on the header is {}. Duty worksheet shows {}.'.format(c['mode_cue'], c['pref_cue']),
            'Goods: {}. Piece count {}. Value USD {}. Unloading {}. HTS {}. Shipper {}.'.format(
                c['goods'], c['qty'], c['amt'], c['port'], c['hts'], c['shipper']),
            'Sort what the shipper still owes from what we can build here.',
            '',
            'Read the lines in order:',
        ]
    elif layout == 1:
        lines = [
            'INTERNAL MEMO {}'.format(c['date']),
            '',
            'Customer {}'.format(c['importer']),
            'Jacket {}'.format(c['ref']),
            'Place {}'.format(c['port']),
            'Move {}'.format(c['mode_cue']),
            'Duty {}'.format(c['pref_cue']),
            'Merchandise {}; pieces {}; USD {}; HTS {}; shipper {}.'.format(
                c['goods'], c['qty'], c['amt'], c['hts'], c['shipper']),
            'The memo is the source for both a request to the outside party and an in-house build.',
            '',
            'Status before the document name:',
        ]
    elif layout == 2:
        lines = [
            'ARRIVAL CARD',
            'Logged {} at {}'.format(c['date'], c['port']),
            '',
            '{} is the jacket for {}.'.format(c['ref'], c['importer']),
            'Service named: {}.'.format(c['mode_cue']),
            'Rate note: {}.'.format(c['pref_cue']),
            'Description: {}. Pieces {}. Declared USD {}. HTS {}. Shipper {}.'.format(
                c['goods'], c['qty'], c['amt'], c['hts'], c['shipper']),
            'Use the card to chase outside parties and to build any document we only hold as figures.',
            '',
            'Document schedule',
        ]
    elif layout == 3:
        lines = [
            'NIGHT DESK CHECKLIST',
            'Firm {}'.format(c['importer']),
            'Number {}'.format(c['ref']),
            'Via {} into {} on {}'.format(c['mode_cue'], c['port'], c['date']),
            'Duty mark {}'.format(c['pref_cue']),
            'Load {}, count {}, USD {}. HTS {}. Shipper {}.'.format(
                c['goods'], c['qty'], c['amt'], c['hts'], c['shipper']),
            'Night desk will ask outside parties for gaps and build the rest in house.',
            '',
            'Mark each line as printed:',
        ]
    elif layout == 4:
        lines = [
            'IMPORT REGISTER {}'.format(c['date']),
            '',
            '{} / {} / {}'.format(c['ref'], c['port'], c['mode_cue']),
            '{}'.format(c['pref_cue']),
            '{}; {} ctns; USD {}; HTS {}; shipper {}'.format(
                c['goods'], c['qty'], c['amt'], c['hts'], c['shipper']),
            'Party {}'.format(c['importer']),
            'Register used to request gaps and to compile in-house drafts.',
            '',
            'No.  Document                      Mark',
        ]
    elif layout == 5:
        lines = [
            '{}'.format(c['date']),
            '',
            'Clerk at {}'.format(c['importer']),
            '',
            'Re: jacket {}'.format(c['ref']),
            '',
            'We are lining up import documents for {}.'.format(c['goods']),
            'Quantity {}. Value USD {}. They discharge at {}.'.format(c['qty'], c['amt'], c['port']),
            'Movement is {}. The duty line is {}.'.format(c['mode_cue'], c['pref_cue']),
            'HTS {}. Shipper {}.'.format(c['hts'], c['shipper']),
            'Letter asks the clerk to send gaps and leaves in-house builds to us.',
            '',
            'Keep the shipper list in this order:',
        ]
    elif layout == 6:
        lines = [
            'PACKET FACE',
            'Prepared {} for the import desk.'.format(c['date']),
            '',
            'Name on the entry: {}'.format(c['importer']),
            'File number: {}'.format(c['ref']),
            'Discharge {}'.format(c['port']),
            'Pieces {}'.format(c['qty']),
            'Value USD {}'.format(c['amt']),
            'Goods {}'.format(c['goods']),
            'HTS {}. Shipper {}.'.format(c['hts'], c['shipper']),
            'How the freight moves: {}'.format(c['mode_cue']),
            'Duty treatment on the face: {}'.format(c['pref_cue']),
            'Face sheet drives the request list and the in-house build list.',
            '',
            'Lines stay in the order below.',
        ]
    elif layout == 7:
        lines = [
            'WAREHOUSE TALLY',
            '{}'.format(c['date']),
            'Bin for {}'.format(c['ref']),
            '',
            '{} at {}'.format(c['importer'], c['port']),
            'Freight {}'.format(c['mode_cue']),
            'Duty box says {}'.format(c['pref_cue']),
            'Contents {}'.format(c['goods']),
            'Cartons {}. Value USD {}. HTS {}. Shipper {}.'.format(
                c['qty'], c['amt'], c['hts'], c['shipper']),
            'Tally separates outside asks from in-house builds.',
            '',
            'Tally',
        ]
    elif layout == 8:
        lines = [
            'BROKER DAY SHEET',
            '{} ;; jacket {} ;; {}'.format(c['importer'], c['ref'], c['date']),
            'Discharge {}. {}. {} pieces. USD {}. HTS {}. Shipper {}.'.format(
                c['port'], c['goods'], c['qty'], c['amt'], c['hts'], c['shipper']),
            'Movement named {}.'.format(c['mode_cue']),
            'Duty named {}.'.format(c['pref_cue']),
            'Day sheet is what we use to request gaps and compile drafts.',
            '',
            'Each document is listed once, in the order below.',
        ]
    else:
        lines = [
            'WORK ORDER',
            'Duty on the order: {}'.format(c['pref_cue']),
            'Routing on the order: {}'.format(c['mode_cue']),
            'Opened {}'.format(c['date']),
            'Place {}'.format(c['port']),
            'Our number {}'.format(c['ref']),
            'Customer {}'.format(c['importer']),
            'Merchandise {}, {} cartons, USD {}, HTS {}, shipper {}.'.format(
                c['goods'], c['qty'], c['amt'], c['hts'], c['shipper']),
            'Work order covers a request to the outside party and an in-house compile.',
            '',
            'Use only the list below, from top to bottom.',
        ]
    return NL.join(lines)


def check_header(header):
    for group in STATUS_CUES.values():
        for cue in group:
            if bounded(header, cue, True):
                fail('status cue in header: ' + cue)
    for group in DOC_CUES.values():
        for cue in group:
            if bounded(header, cue, True):
                fail('document cue in header: ' + cue)


def check_text(text, header, body, facts, docs):
    check_header(header)
    mode = facts['transport_mode']
    pref = facts['claims_preference']
    for name, cues in MODE_CUES.items():
        hits = [cue for cue in cues if bounded(text, cue, True)]
        if name == mode and not hits:
            fail('missing mode cue for ' + mode)
        if name != mode and hits:
            fail('mode clash ' + name + ' ' + ','.join(hits))
    for name, cues in PREF_CUES.items():
        hits = [cue for cue in cues if bounded(text, cue, True)]
        if name == pref and not hits:
            fail('missing preference cue for ' + pref)
        if name != pref and hits:
            fail('preference clash ' + name + ' ' + ','.join(hits))
    if not bounded(text, facts['shipment_ref']) or not bounded(text, facts['importer']):
        fail('string fact missing')
    lines = [line for line in body.splitlines() if line.strip()]
    if len(lines) != len(docs):
        fail('line count')
    for line, doc in zip(lines, docs):
        if not bounded(line, doc['cue'], True) or not bounded(line, doc['status_cue'], True):
            fail('line does not state its document')
    keys = {'shipment_ref', 'importer', 'transport_mode', 'claims_preference', 'documents'}
    if set(facts) != keys or not facts['shipment_ref'].strip() or not facts['importer'].strip():
        fail('facts shape')
    if not facts['documents']:
        fail('empty documents')
    for item in facts['documents']:
        if set(item) != {'doc_type', 'status'}:
            fail('document keys')
        if item['doc_type'] not in DOC_CUES or item['status'] not in STATUS_CUES:
            fail('document enum')


def template_of(text):
    chars = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            while i < len(text) and text[i].isdigit():
                i += 1
            chars.append('0')
        else:
            chars.append(text[i])
            i += 1
    return ' '.join(''.join(chars).split())


def make_id(seed, row):
    digest = hashlib.sha256(f"{seed}-{100000 + row}".encode()).hexdigest()[:8]
    body = 't162-{}-{:02d}'.format(digest, row)
    if not (1 <= len(body) <= 40):
        fail('bad id')
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            fail('bad id')
    return 'v-' + body


def build(seed, row):
    mode, pref, spec = PROFILES[row % len(PROFILES)]
    layout = row % 10
    ordered = permute(spec, seed, row)
    day = 1 + take(seed, 30000 + row, 27)
    month = pick(seed, 31000 + row, MONTHS)
    year = 2024 + take(seed, 32000 + row, 3)
    date = '{} {} {}'.format(day, month, year)
    docs = []
    for j, pair in enumerate(ordered):
        doc_type, status = pair
        phrase = pick(seed, 90000 + row * 40 + j, EXTRAS[status])
        extra = '{} {}'.format(phrase, date) if status == 'not_received' else phrase
        docs.append({
            'doc_type': doc_type,
            'status': status,
            'cue': doc_cue(seed, doc_type, mode, row),
            'status_cue': status_cue(seed, status, row, j),
            'extra': extra,
        })
    ctx = {
        'importer': importer_name(seed, row),
        'ref': '{}-{}'.format(
            PREFIXES[row % len(PREFIXES)],
            30000 + row * 1000 + take(seed, 20000 + row, 900)),
        'mode_cue': mode_cue_for(seed, mode, row),
        'pref_cue': pref_cue_for(seed, pref, row),
        'date': date,
        'qty': str(12 + take(seed, 40000 + row, 400)),
        'amt': commas(1500 + take(seed, 41000 + row, 90000)),
        'goods': pick(seed, 50000 + row, GOODS),
        'port': pick(seed, 51000 + row, PORTS),
        'hts': pick(seed, 52000 + row, HTS),
        'shipper': pick(seed, 53000 + row, SHIPPERS),
    }
    header = header_for(layout, ctx)
    body = NL.join(line_for(layout, i, doc) for i, doc in enumerate(docs))
    text = (header + NL + body).strip()
    facts = {
        'shipment_ref': ctx['ref'],
        'importer': ctx['importer'],
        'transport_mode': mode,
        'claims_preference': pref,
        'documents': [
            {'doc_type': doc['doc_type'], 'status': doc['status']} for doc in docs
        ],
    }
    check_text(text, header, body, facts, docs)
    return {
        'id': make_id(seed, row),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        fail('per-task')
    rows = [build(args.seed, row) for row in range(args.per_task)]
    seen_ids = set()
    seen_inputs = set()
    seen_templates = {}
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'} or row['sample_no'] != SAMPLE_NO:
            fail('row shape')
        if row['id'] in seen_ids:
            fail('duplicate id')
        folded = ' '.join(row['input'].lower().split())
        if folded in seen_inputs:
            fail('duplicate input')
        seen_ids.add(row['id'])
        seen_inputs.add(folded)
        key = template_of(row['input'])
        seen_templates[key] = seen_templates.get(key, 0) + 1
    if len(rows) >= 2 and max(seen_templates.values()) > len(rows) // 2:
        fail('variety')
    if args.per_task >= 10:
        modes = {row['facts']['transport_mode'] for row in rows}
        prefs = {row['facts']['claims_preference'] for row in rows}
        kinds = {item['doc_type'] for row in rows for item in row['facts']['documents']}
        states = {item['status'] for row in rows for item in row['facts']['documents']}
        if modes != set(MODE_CUES) or prefs != set(PREF_CUES):
            fail('enum cover')
        if kinds != set(DOC_CUES) or states != set(STATUS_CUES):
            fail('enum cover docs')
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + NL)


if __name__ == '__main__':
    main()
