#!/usr/bin/env python3
"""Blind validation cases for customs-broker import document packets."""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 162

MODE_CUES = {
    'ocean': ['ocean', 'vessel', 'container'],
    'air': ['air freight', 'airport'],
    'truck': ['truck', 'land border'],
}
FTA_CUES = {
    'preference_claimed': ['FTA preference: yes', 'claiming FTA preference', 'USMCA claim'],
    'no_preference': ['FTA preference: no', 'no preference claimed', 'MFN duty only'],
}
DOC_CUES = {
    'commercial_invoice': 'Commercial Invoice',
    'packing_list': 'Packing List',
    'certificate_of_origin': 'Certificate of Origin',
    'bill_of_lading': 'Ocean Bill of Lading',
    'air_waybill': 'Air Waybill (AWB)',
    'truck_manifest': 'Truck Manifest',
    'isf_filing': 'ISF 10+2 Filing',
    'cargo_release': 'Cargo Release (CBP Form 3461)',
    'entry_summary': 'Entry Summary (CBP Form 7501)',
}
STATUS_CUES = {
    'on_file': ['received, complete', 'on file and complete'],
    'incomplete': ['received, incomplete', 'unsigned', 'missing fields'],
    'not_received': ['not received', 'outstanding', 'not started', 'not filed'],
}

IMPORTERS = [
    'Red Lantern Foods LLC',
    'Brightway Paper Corp',
    'Fieldstone Apparel Inc',
    'Copperline Hardware Co',
    'Westmill Packaging LLC',
    'Oak Street Lighting Corp',
    'Plover Medical Supply Inc',
    'Kindling Home Goods Co',
    'Sable Ridge Furniture LLC',
    'Marlow Glass Corp',
    'Tenderfoot Footwear Inc',
    'Highwater Pump Co',
    'Little Fork Electronics LLC',
    'Graybarrow Textiles Corp',
    'Finch Millwork Co',
    'Holcomb Spice Inc',
    'Quarry Stone Supply Co',
    'Field & Stone Inc',
]
SUPPLIERS = [
    'Mei Lin Weaving',
    'Taller Sol y Cobre',
    'Hana Precision Parts',
    'Osterwald Feinmechanik',
    'Atelier Duval',
    'Porto Linen Mill',
    'Hanbit Polymer',
    'Surya Casting',
    'Chao Phraya Ceramics',
    'Andes Wool Cooperative',
    'Valparaiso Fasteners',
    'Atlas Olive Press',
    'Ege Machine Shop',
    'Vistula Cable Plant',
    'Tajo Leather Atelier',
    'Formosa Resin Lab',
    'Batik Dye House',
    'Kite Loom Studio',
]
COUNTRIES = [
    'Vietnam', 'Mexico', 'Canada', 'Japan', 'Germany', 'Thailand', 'India',
    'South Korea', 'Portugal',
]
PREFIXES = ['CF', 'ENT', 'BKG', 'REF', 'JOB', 'DOCK', 'LOT', 'HBL', 'IMP', 'CUS', 'FIL', 'WRK']
MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]

# Fixed packets so every seed still exercises request and compile, both preference
# lines, every transport mode, wrong-mode papers, and a certificate that is on
# hand but not claimed. Order inside a packet is jacket order, not schema order.
SCENARIOS = [
    ('ocean', 'no_preference', 'Vietnam', [
        ('isf_filing', 'not_received'),
        ('bill_of_lading', 'incomplete'),
        ('commercial_invoice', 'on_file'),
        ('air_waybill', 'on_file'),
        ('certificate_of_origin', 'on_file'),
        ('packing_list', 'incomplete'),
        ('entry_summary', 'not_received'),
    ]),
    ('air', 'preference_claimed', 'Mexico', [
        ('certificate_of_origin', 'incomplete'),
        ('commercial_invoice', 'incomplete'),
        ('air_waybill', 'on_file'),
        ('packing_list', 'not_received'),
        ('entry_summary', 'incomplete'),
        ('truck_manifest', 'not_received'),
        ('cargo_release', 'on_file'),
    ]),
    ('truck', 'preference_claimed', 'Canada', [
        ('truck_manifest', 'on_file'),
        ('certificate_of_origin', 'on_file'),
        ('commercial_invoice', 'on_file'),
        ('entry_summary', 'on_file'),
        ('bill_of_lading', 'not_received'),
        ('packing_list', 'not_received'),
    ]),
    ('ocean', 'preference_claimed', 'Japan', [
        ('commercial_invoice', 'not_received'),
        ('certificate_of_origin', 'not_received'),
        ('bill_of_lading', 'not_received'),
        ('isf_filing', 'not_received'),
        ('packing_list', 'not_received'),
        ('cargo_release', 'not_received'),
        ('entry_summary', 'not_received'),
    ]),
    ('air', 'no_preference', 'Germany', [
        ('air_waybill', 'incomplete'),
        ('commercial_invoice', 'on_file'),
        ('packing_list', 'on_file'),
        ('certificate_of_origin', 'incomplete'),
        ('entry_summary', 'on_file'),
        ('isf_filing', 'incomplete'),
        ('cargo_release', 'incomplete'),
    ]),
    ('truck', 'no_preference', 'Thailand', [
        ('truck_manifest', 'incomplete'),
        ('commercial_invoice', 'incomplete'),
        ('packing_list', 'on_file'),
        ('entry_summary', 'not_received'),
        ('bill_of_lading', 'on_file'),
        ('certificate_of_origin', 'on_file'),
    ]),
    ('ocean', 'no_preference', 'India', [
        ('commercial_invoice', 'not_received'),
        ('bill_of_lading', 'on_file'),
        ('packing_list', 'incomplete'),
    ]),
    ('air', 'preference_claimed', 'South Korea', [
        ('air_waybill', 'not_received'),
        ('certificate_of_origin', 'on_file'),
        ('commercial_invoice', 'on_file'),
        ('cargo_release', 'not_received'),
        ('packing_list', 'incomplete'),
    ]),
    ('truck', 'preference_claimed', 'Mexico', [
        ('certificate_of_origin', 'incomplete'),
        ('truck_manifest', 'not_received'),
        ('entry_summary', 'incomplete'),
        ('commercial_invoice', 'on_file'),
        ('isf_filing', 'on_file'),
    ]),
    ('ocean', 'preference_claimed', 'Portugal', [
        ('cargo_release', 'incomplete'),
        ('packing_list', 'not_received'),
        ('commercial_invoice', 'on_file'),
        ('isf_filing', 'on_file'),
        ('bill_of_lading', 'incomplete'),
        ('certificate_of_origin', 'incomplete'),
    ]),
]

ASIDES = [
    'The dock clerk starred one page because the carton count disagreed with the pallet tag.',
    'A yellow slip says the driver left before the pouch was checked.',
    'The scanner cut off the bottom line of one page, but the stamps above it are intact.',
    'Someone clipped a blank sheet behind the last page.',
    'The folder tab was rewritten and the later spelling matches this docket.',
    'Rain smudged a corner of the first page. The middle stamps are clear.',
    'Two staple holes show an earlier sheet was removed before this set was copied.',
    'The runner dropped the packet and put the pages back in the order shown here.',
    'A pencil tick sits in the left margin beside the first page only.',
    'The copier darkened the header, but the body text can still be read.',
]

DOC_LINES = [
    'Pile {n} -- {doc}; the stamp reads {st}.',
    '({n}) {doc} [{st}]',
    'Sheet {n}: see {doc}. Margin note: {st}.',
    'Page {n} covers {doc}, marked {st}.',
    'Enclosure {n} = {doc} / clerk wrote {st}.',
    'Pouch item {n} >> {doc} << note {st}.',
    'Jacket line {n}: {doc} with the flag {st}.',
    '{n} | {doc} | {st}',
    'Item {n}. {doc} -- disposition {st}.',
    'Break {n}: {doc} shows the words {st}.',
]

KEYS = ['date', 'ref', 'importer', 'supplier', 'origin', 'mode_cue', 'fta_cue', 'docs', 'aside']


def layout_text():
    blocks = []

    def add(lines):
        blocks.append('\n'.join(lines))

    add([
        'CEDAR BRIDGE CUSTOMS BROKERS',
        'Jacket copy of an internal message',
        '',
        'From: traffic-desk@cedarbridge.example',
        'To: morning-window@cedarbridge.example',
        'Sent: {date}',
        'Subject: docket {ref}',
        '',
        '{importer} holds the power of attorney on this jacket. The seller on the pro forma is {supplier}. The origin box is filled in as {origin}.',
        '',
        'The booking describes the move as {mode_cue}. The duty line that was initialed says {fta_cue}.',
        '',
        '{aside}',
        '',
        'Pages were stacked in this order:',
        '',
        '{docs}',
        '',
        'The scale ticket shows 1,240 kg across 18 cartons. Use this jacket as the record.',
    ])
    add([
        'NORTH WHARF BROKERAGE',
        'Terminal slip copied into the jacket',
        '',
        'Slip date: {date}',
        'Our file: {ref}',
        '',
        'Consignee: {importer}',
        'Shipper: {supplier}',
        'Origin printed by the shipper: {origin}',
        '',
        'Move named on the slip: {mode_cue}',
        'Duty note typed on the slip: {fta_cue}',
        '',
        '{aside}',
        '',
        'Papers tied to the slip, top sheet first:',
        '',
        '{docs}',
        '',
        'Free time is 4 days. Demurrage balance -5 once that window ends. Yard slot is door 12.',
    ])
    add([
        'LAMPBLACK BROKERAGE',
        'Morning prep sheet',
        '',
        'Prepared {date}',
        '',
        'Seller {supplier}',
        'Origin country {origin}',
        'Importer {importer}',
        'Docket {ref}',
        '',
        'Move: {mode_cue}',
        'Duty note: {fta_cue}',
        '',
        'Product schedule code written in the margin: 6204.62.4011',
        '',
        '{aside}',
        '',
        'Jacket contents in clip order:',
        '',
        '{docs}',
        '',
        'Piece counts recorded were 12, 40, and 7.',
    ])
    add([
        'HILL ROUTE CUSTOMS',
        'Facsimile cover kept with the papers',
        '',
        'Sent {date}',
        'Docket {ref}',
        '',
        'Importer named on the commercial set: {importer}',
        'Seller named on the commercial set: {supplier}',
        'Origin column: {origin}',
        'Carriage wording: {mode_cue}',
        'Duty box copied from the note: {fta_cue}',
        '',
        '{aside}',
        '',
        'Pages off the machine, in send order:',
        '',
        '{docs}',
        '',
        'The cover sheet is numbered 0 and the stack has 6 pages. Toner on one page is light, but the stamps can still be read.',
    ])
    add([
        '{importer}',
        'Purchasing office',
        '{date}',
        '',
        'Hill Route Customs,',
        '',
        'Open docket {ref}. We bought these goods from {supplier}. The mill country is {origin}. This lot travels by {mode_cue}. Our duty instruction is {fta_cue}.',
        '',
        '{aside}',
        '',
        'The pile left on the counter is in this order:',
        '',
        '{docs}',
        '',
        'The scale at our dock showed 980 kg. Work from this pile and the docket above.',
    ])
    add([
        'YARD LOG',
        'Door 4 intake',
        '',
        'Logged {date}',
        'Pallet tag reference: {ref}',
        'Account: {importer}',
        'Vendor on the cartons: {supplier}',
        'Origin mark: {origin}',
        'Inbound method: {mode_cue}',
        'Duty scribble on the tag: {fta_cue}',
        '',
        '{aside}',
        '',
        'Paperwork pulled from the pouch, in the order pulled:',
        '',
        '{docs}',
        '',
        'Three pallets. Location aisle 6. The night crew did not add papers after this log.',
    ])
    add([
        'NIGHT WINDOW',
        'Lampblack Brokerage handoff',
        '',
        '{date}',
        '',
        'Spindle docket: {ref}',
        'Power of attorney: {importer}',
        'Shipper on the set: {supplier}',
        'Origin block: {origin}',
        'Move described as {mode_cue}',
        'Preference line copied as {fta_cue}',
        '',
        '{aside}',
        '',
        'Folder order from the top clip:',
        '',
        '{docs}',
        '',
        'A coffee stain sits on the back of the last page. The redwell had nothing else in it.',
    ])
    add([
        'hillroute-docket register export',
        'pulled {date}',
        '',
        'docket={ref}',
        'seller={supplier}',
        'origin={origin}',
        'ior={importer}',
        'move={mode_cue}',
        'preference={fta_cue}',
        '',
        '{aside}',
        '',
        'seq | paper | stamp',
        '{docs}',
        '',
        'The row count matches the jacket. Weight cell on the booking was 2,150 kg.',
    ])
    add([
        'EXAM HOLD COPY',
        'Desk copy for the broker',
        '',
        'Hold date {date}',
        'Tied to docket {ref}',
        '',
        'Importer {importer}',
        'Foreign seller {supplier}',
        'Origin {origin}',
        'Transport noted on the hold: {mode_cue}',
        'Preference noted on the hold: {fta_cue}',
        '',
        '{aside}',
        '',
        'Papers inventoried before the hold:',
        '',
        '{docs}',
        '',
        'Hold code 14. No sample was pulled. The inventory above is the full jacket.',
    ])
    add([
        'BOOKING DESK',
        'Pier Lane confirmation stapled to the jacket',
        '',
        'Confirmed {date}',
        'File beside the booking: {ref}',
        '',
        'Shipper {supplier}',
        'Consignee {importer}',
        'Place of origin: {origin}',
        'Service named on the booking: {mode_cue}',
        'Duty note the broker added: {fta_cue}',
        '',
        '{aside}',
        '',
        'Behind the booking page, the jacket holds these papers:',
        '',
        '{docs}',
        '',
        'Cutoff was 16:00. Volume on the booking is 640 cubic feet.',
    ])
    return blocks


LAYOUTS = layout_text()


def is_alnum(ch):
    return ('0' <= ch <= '9') or ('A' <= ch <= 'Z') or ('a' <= ch <= 'z')


def find_all(text, phrase, ignore_case=False):
    if not phrase or not phrase.strip():
        return []
    if ignore_case:
        hay = text.casefold()
        needle = phrase.casefold()
    else:
        hay = text
        needle = phrase
    found = []
    start = 0
    nlen = len(needle)
    while True:
        i = hay.find(needle, start)
        if i < 0:
            return found
        before = i == 0 or not is_alnum(hay[i - 1])
        end = i + nlen
        after = end == len(hay) or not is_alnum(hay[end])
        if before and after:
            found.append(i)
            start = end
        else:
            start = i + 1


def phrase_count(text, phrase, ignore_case=False):
    return len(find_all(text, phrase, ignore_case))


def fill(template, mapping):
    parts = template.split('{')
    out = [parts[0]]
    for part in parts[1:]:
        key, rest = part.split('}', 1)
        if key not in mapping:
            raise RuntimeError('placeholder')
        out.append(mapping[key])
        out.append(rest)
    return ''.join(out)


class Stream:
    def __init__(self, seed, n):
        self._buf = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
        self._i = 0

    def byte(self):
        if self._i >= len(self._buf):
            self._buf = hashlib.sha256(self._buf).digest()
            self._i = 0
        value = self._buf[self._i]
        self._i += 1
        return value


def shuffled(items, stream):
    data = list(items)
    i = len(data) - 1
    while i > 0:
        j = stream.byte() % (i + 1)
        data[i], data[j] = data[j], data[i]
        i -= 1
    return data


def take(pool, n, stream):
    order = shuffled(pool, stream)
    out = []
    k = 0
    while len(out) < n:
        name = order[k % len(order)]
        if k >= len(order):
            name = name + ' ' + str(k + 1)
        out.append(name)
        k += 1
    if len(set(out)) != len(out):
        raise RuntimeError('names')
    return out


class CueWheel:
    def __init__(self, shift):
        self.shift = shift
        self.seen = {}

    def pick(self, key, options):
        k = self.seen.get(key, 0)
        self.seen[key] = k + 1
        return options[(k + self.shift) % len(options)]


def all_cues():
    found = []
    for table in (MODE_CUES, FTA_CUES, STATUS_CUES):
        for options in table.values():
            found.extend(options)
    found.extend(DOC_CUES.values())
    return found


def library_check():
    if len(LAYOUTS) != 10 or len(DOC_LINES) != 10 or len(ASIDES) != 10 or len(SCENARIOS) != 10:
        raise RuntimeError('library size')
    mapping = {
        'date': 'QQDATE',
        'ref': 'QQREF',
        'importer': 'QQIMP',
        'supplier': 'QQSUP',
        'origin': 'QQORIGIN',
        'mode_cue': 'QQMODE',
        'fta_cue': 'QQFTA',
        'docs': 'QQDOCS',
        'aside': 'QQASIDE',
    }
    blob_parts = []
    for template in LAYOUTS:
        for key in KEYS:
            if template.count('{' + key + '}') != 1:
                raise RuntimeError('placeholder')
        blob_parts.append(fill(template, mapping))
    for pattern in DOC_LINES:
        blob_parts.append(pattern.format(n=1, doc='QQDOC', st='QQSTAT'))
    blob_parts.extend(ASIDES)
    blob = '\n'.join(blob_parts)
    for cue in all_cues():
        if phrase_count(blob, cue, True):
            raise RuntimeError('cue in template')
    for name in IMPORTERS + SUPPLIERS + COUNTRIES:
        if phrase_count(blob, name, False):
            raise RuntimeError('name in template')
    for mode, fta, origin, docs in SCENARIOS:
        if mode not in MODE_CUES or fta not in FTA_CUES or origin not in COUNTRIES:
            raise RuntimeError('scenario')
        seen = []
        for doc_type, status in docs:
            if doc_type in seen or doc_type not in DOC_CUES or status not in STATUS_CUES:
                raise RuntimeError('scenario docs')
            seen.append(doc_type)
        if not docs:
            raise RuntimeError('empty packet')


def choose_fta(wheel, fta, origin, i):
    if fta == 'preference_claimed' and i % 10 == 2:
        return 'USMCA claim'
    if fta == 'preference_claimed' and origin in ('Mexico', 'Canada'):
        return wheel.pick('fta-mx', FTA_CUES[fta])
    if fta == 'preference_claimed':
        return wheel.pick('fta-other', ['FTA preference: yes', 'claiming FTA preference'])
    return wheel.pick('fta-no', FTA_CUES[fta])


def make_date(stream):
    month = MONTHS[stream.byte() % 12]
    day = 1 + stream.byte() % 28
    year = 2024 + stream.byte() % 3
    return month + ' ' + str(day) + ', ' + str(year)


def make_ref(stream, i, used):
    for bump in range(40):
        number = 10000 + (stream.byte() * 256 + stream.byte() + bump * 17) % 90000
        ref = PREFIXES[(i + bump) % len(PREFIXES)] + '-' + str(number)
        if ref not in used:
            used.add(ref)
            return ref
    raise RuntimeError('ref space')


def render_docs(docs, style):
    pattern = DOC_LINES[style]
    lines = []
    n = 1
    for doc in docs:
        lines.append(pattern.format(n=n, doc=DOC_CUES[doc['doc_type']], st=doc['status_cue']))
        n += 1
    return '\n'.join(lines)


def expected_mode_counts(mode_cue, doc_types):
    counts = {mode_cue: 1}
    if 'bill_of_lading' in doc_types:
        counts['ocean'] = counts.get('ocean', 0) + 1
    if 'truck_manifest' in doc_types:
        counts['truck'] = counts.get('truck', 0) + 1
    return counts


def tally(items):
    counts = {}
    for item in items:
        counts[item] = counts.get(item, 0) + 1
    return counts


def audit_row(text, facts, mode_cue, fta_cue, docs):
    for key in ('shipment_ref', 'importer', 'supplier', 'origin_country'):
        if phrase_count(text, facts[key], False) != 1:
            raise RuntimeError('string fact')
    doc_types = [doc['doc_type'] for doc in docs]
    mode_want = expected_mode_counts(mode_cue, doc_types)
    for options in MODE_CUES.values():
        for cue in options:
            if phrase_count(text, cue, True) != mode_want.get(cue, 0):
                raise RuntimeError('mode cue')
    for options in FTA_CUES.values():
        for cue in options:
            want = 1 if cue == fta_cue else 0
            if phrase_count(text, cue, True) != want:
                raise RuntimeError('fta cue')
    for doc_type, cue in DOC_CUES.items():
        want = 1 if doc_type in doc_types else 0
        if phrase_count(text, cue, True) != want:
            raise RuntimeError('doc cue')
    status_want = tally(doc['status_cue'] for doc in docs)
    for options in STATUS_CUES.values():
        for cue in options:
            if phrase_count(text, cue, True) != status_want.get(cue, 0):
                raise RuntimeError('status cue')
    starts = []
    for doc in docs:
        hits = find_all(text, DOC_CUES[doc['doc_type']], True)
        if len(hits) != 1:
            raise RuntimeError('doc position')
        starts.append(hits[0])
    if starts != sorted(starts) or len(set(starts)) != len(starts):
        raise RuntimeError('doc order')
    for i, doc in enumerate(docs):
        begin = starts[i]
        end = starts[i + 1] if i + 1 < len(starts) else len(text)
        hits = [pos for pos in find_all(text, doc['status_cue'], True) if begin < pos < end]
        if len(hits) != 1:
            raise RuntimeError('status window')


def digit_fold(text):
    out = []
    in_digit = False
    for ch in text:
        if ch.isdigit():
            if not in_digit:
                out.append('0')
                in_digit = True
        else:
            in_digit = False
            out.append(ch)
    return ''.join(out)


def fold_space(text):
    out = []
    in_space = False
    for ch in text:
        if ch.isspace():
            if not in_space:
                out.append(' ')
                in_space = True
        else:
            in_space = False
            out.append(ch)
    return ''.join(out)


def input_template(text):
    return fold_space(digit_fold(text))


def normalized(text):
    return ' '.join(text.split()).lower()


def check_set(rows):
    if len(rows) < 2:
        return
    modes, ftas, doc_types, statuses = set(), set(), set(), set()
    temps, norms, ids = {}, set(), set()
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise RuntimeError('row keys')
        if row['id'] in ids or normalized(row['input']) in norms:
            raise RuntimeError('duplicate')
        ids.add(row['id'])
        norms.add(normalized(row['input']))
        facts = row['facts']
        modes.add(facts['mode'])
        ftas.add(facts['fta_preference'])
        for doc in facts['documents']:
            doc_types.add(doc['doc_type'])
            statuses.add(doc['status'])
        template = input_template(row['input'])
        temps[template] = temps.get(template, 0) + 1
    if len(modes) < 2 or len(ftas) < 2 or len(doc_types) < 2 or len(statuses) < 2:
        raise RuntimeError('enum variety')
    if max(temps.values()) > len(rows) // 2:
        raise RuntimeError('wording')


def build(seed, n):
    library_check()
    if n <= 0:
        return []
    importers = take(IMPORTERS, n, Stream(seed, '162-importers'))
    suppliers = take(SUPPLIERS, n, Stream(seed, '162-suppliers'))
    wheel = CueWheel(Stream(seed, '162-shift').byte())
    layout_rot = Stream(seed, '162-layout').byte() % len(LAYOUTS)
    style_rot = Stream(seed, '162-style').byte() % len(DOC_LINES)
    aside_rot = Stream(seed, '162-aside').byte()
    used_refs = set()
    rows = []
    for i in range(n):
        mode, fta, origin, pairs = SCENARIOS[i % len(SCENARIOS)]
        stream = Stream(seed, '162-row-' + str(i))
        mode_cue = wheel.pick('mode-' + mode, MODE_CUES[mode])
        fta_cue = choose_fta(wheel, fta, origin, i)
        docs = []
        for doc_type, status in pairs:
            docs.append({
                'doc_type': doc_type,
                'status': status,
                'status_cue': wheel.pick('st-' + status, STATUS_CUES[status]),
            })
        ref = make_ref(stream, i, used_refs)
        importer = importers[i]
        supplier = suppliers[i]
        text = fill(LAYOUTS[(i + layout_rot) % len(LAYOUTS)], {
            'date': make_date(stream),
            'ref': ref,
            'importer': importer,
            'supplier': supplier,
            'origin': origin,
            'mode_cue': mode_cue,
            'fta_cue': fta_cue,
            'docs': render_docs(docs, (i + style_rot) % len(DOC_LINES)),
            'aside': ASIDES[(i + aside_rot) % len(ASIDES)],
        })
        facts = {
            'shipment_ref': ref,
            'importer': importer,
            'supplier': supplier,
            'origin_country': origin,
            'mode': mode,
            'fta_preference': fta,
            'documents': [{'doc_type': doc['doc_type'], 'status': doc['status']} for doc in docs],
        }
        audit_row(text, facts, mode_cue, fta_cue, docs)
        body = 't162-' + f'{i:02d}'
        if not body or len(body) > 40:
            raise RuntimeError('id')
        rows.append({
            'id': 'v-' + body,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    check_set(rows)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args(argv)
    n = args.per_task if args.per_task > 0 else 0
    for row in build(args.seed, n):
        sys.stdout.write(json.dumps(row, ensure_ascii=False))
        sys.stdout.write('\n')


if __name__ == '__main__':
    main()
