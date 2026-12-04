"""Blind validation cases for customs-broker import packets, sample 162."""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 162

IMPORTERS = [
    'Harbor Supply Co',
    'Brightwater Trading Ltd',
    'Meridian Parts Corp',
    'Northgate Fabrication Inc',
    'Calder Ridge Imports Co',
    'Sable Mercantile Ltd',
    'Westford Outfitters Inc',
    'Pellam Wholesale Co',
    'Keel Yard Holdings Ltd',
    'Marden Crossing Co',
    'Solano Annex Inc',
    'Ives Bench Supply Inc',
]
EXPORTERS = [
    'Lumen Fasteners Ltd',
    'Valle Alto Exports',
    'Dorsal Alloys GmbH',
    'Sunrise Agro SA',
    'Kestrel Components Pte',
    'Ardent Fittings Co',
    'Tamarind Pantry Ltd',
    'Orion Rodworks AB',
    'Halyard Nets Ltd',
    'Cinder Forge GmbH',
    'Brant Basket Exports',
    'Nimbus Tooling Pte',
]
CARRIERS = {
    'sea': ['Nordhaven Lines', 'Blue Anchor Shipping', 'Keelwater Carriers', 'Halyard Marine'],
    'air': ['Skyline Lift Cargo', 'Cirrus Parcel', 'Highlane Carriage', 'Nimbus Parcel'],
    'truck': ['Redline Cartage', 'Granite Haulage', 'Milestone Cartage', 'Pember Cartage'],
}
MODE_CUES = {
    'sea': ['ocean freight', 'vessel', 'container ship', 'sea'],
    'air': ['air freight', 'flight', 'airline', 'air'],
    'truck': ['truck', 'road freight', 'trailer', 'border crossing by road'],
}
GOODS_CUES = {
    'general': ['general merchandise', 'hardware', 'consumer goods', 'machinery parts'],
    'food_product': ['food product', 'edible', 'fresh produce', 'processed food'],
    'steel_product': ['steel product', 'steel bars', 'steel coil', 'steel pipe'],
}
PREF_CUES = {
    'claimed': ['preferential tariff claimed', 'FTA claim: yes', 'free trade agreement rate requested'],
    'not_claimed': ['no preference claimed', 'FTA claim: no', 'general tariff rate only'],
}
DOC_CUES = {
    'commercial_invoice': ['commercial invoice', 'customs invoice'],
    'packing_list': ['packing list', 'packing slip'],
    'bill_of_lading': ['ocean bill of lading', 'bill of lading', 'B/L'],
    'air_waybill': ['air waybill', 'AWB'],
    'truck_manifest': ['truck manifest', 'cargo control document', 'CCD'],
    'certificate_of_origin': ['certificate of origin', 'origin certificate'],
    'health_certificate': ['health certificate', 'phytosanitary certificate'],
    'mill_certificate': ['mill test certificate', 'mill cert'],
    'pro_forma_invoice': ['pro forma invoice', 'proforma invoice'],
    'other_document': ['insurance certificate', 'delivery order', 'inspection note'],
}
COND_CUES = {
    'complete': ['checked OK', 'verified', 'reviewed - no issues'],
    'defective': ['unsigned', 'missing page', 'incomplete', 'illegible', 'no value shown', 'not stamped'],
}
PREFIX = {
    'commercial_invoice': 'INV',
    'packing_list': 'PL',
    'bill_of_lading': 'NSL',
    'air_waybill': '176',
    'truck_manifest': 'TM',
    'certificate_of_origin': 'ORG',
    'health_certificate': 'HC',
    'mill_certificate': 'MTC',
    'pro_forma_invoice': 'PF',
    'other_document': 'MISC',
}
FLAVOR = {
    'general': ['cabinet fittings', 'bracket sets', 'hinge packs'],
    'food_product': ['canned peaches', 'jarred peppers', 'dried lentils'],
    'steel_product': ['drawn rod bundles', 'flat bar bundles', 'angle lengths'],
}
WORDS = [
    'alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel',
    'india', 'juliet', 'kilo', 'lima', 'mike', 'november', 'oscar', 'papa',
    'quebec', 'romeo', 'sierra', 'tango', 'uniform', 'victor', 'whiskey', 'xray',
    'yankee', 'zulu',
]
MONTHS = [
    'March', 'April', 'June', 'July', 'August',
    'September', 'October', 'November', 'January', 'February',
]
HEADERS = [
    'BROKER WORKSHEET',
    'WAREHOUSE TRANSMITTAL',
    'JACKET SCHEDULE',
    'INTERNAL MEMORANDUM',
    'YARD ARRIVAL LOG',
    'COVER SHEET',
    'SPINDLE FILE NOTE',
    'CLIP SHEET',
    'BROKER REGISTER',
    'ENTRY TEAM LETTER',
]
PLACES = [
    'Lumen Terminal',
    'Eastwick Shed',
    'Marden Crossing',
    'Calder Wharf',
    'Solano Yard',
    'Keel Yard',
    'Pellam Dock',
    'Westford Gate',
    'Sable Annex',
    'Ives Bench',
]
CLOSERS = [
    'Loose staple re-clipped by the night desk.',
    'The sleeve was torn and the desk retaped it before filing.',
    'A tab was crooked and was straightened.',
    'Filed by the afternoon desk after a recount of the cartons.',
    'Gate clerk counted the cartons twice because the first tally was smudged.',
    'Cover was coffee-stained. Text underneath is still readable.',
    'The ribbon on the spindle was replaced before imaging.',
    'Clip was bent. The desk straightened it and left every paper in place.',
    'Register line was written in pencil and then inked.',
    'A corner was folded and then flattened before indexing.',
]
DOC_TITLES = [
    'Copies already clipped in this jacket, top to bottom',
    'Logged copies, top to bottom',
    'Schedule of copies already in the jacket',
    'Copies hole-punched into the jacket, in log order',
    'Attachments in hand',
    'In-file papers',
    'Copies on the spindle, in the order they were hole-punched',
    'Papers clipped to the front',
    'DOC TITLE / DOC NUMBER / CLERK COMMENT',
    'We already hold these copies',
]
ITEM_TITLES = [
    'Shipper face lines',
    'Lines from the shipper face',
    'Merchandise lines',
    'Face lines',
    'Carton contents named on the face',
    'Contents named on the face',
    'What the face lists',
    'Face detail',
    'FACE LINES',
    'Lines the shipper wrote on the face',
]
LABELS = [
    {'file': 'File reference', 'imp': 'Importer of record', 'exp': 'Foreign exporter', 'car': 'Carrier', 'mode': 'Transport mode', 'goods': 'Goods class', 'pref': 'Tariff treatment'},
    {'file': 'Jacket number', 'imp': 'Consignee', 'exp': 'Shipper', 'car': 'Booked line', 'mode': 'Move recorded', 'goods': 'Commodity class', 'pref': 'Preference on the entry'},
    {'file': 'Our file', 'imp': 'Consignee name', 'exp': 'Shipper name', 'car': 'Haulage or carriage', 'mode': 'How it moves', 'goods': 'What it is', 'pref': 'Duty block'},
    {'file': 'Shipment jacket', 'imp': 'Importer of record', 'exp': 'Supplier on the face', 'car': 'Carrier name', 'mode': 'Movement wording', 'goods': 'Product class', 'pref': 'Trade block'},
    {'file': 'Log jacket', 'imp': 'Importer', 'exp': 'Exporter', 'car': 'Carrier', 'mode': 'Mode of move', 'goods': 'Category', 'pref': 'Preference box'},
    {'file': 'Office file', 'imp': 'Importer of record', 'exp': 'Foreign exporter', 'car': 'Carrier', 'mode': 'Move', 'goods': 'Class', 'pref': 'Treatment'},
    {'file': 'Spindle file', 'imp': 'Importer of record', 'exp': 'Foreign exporter', 'car': 'Carriage', 'mode': 'Move reads', 'goods': 'Goods classed as', 'pref': 'Preference line'},
    {'file': 'Clip file', 'imp': 'Importer of record', 'exp': 'Foreign exporter', 'car': 'Carrier', 'mode': 'Transport mode', 'goods': 'Goods class', 'pref': 'Tariff treatment'},
    {'file': 'Register file', 'imp': 'Importer', 'exp': 'Exporter', 'car': 'Carrier', 'mode': 'Move', 'goods': 'Goods', 'pref': 'Preference'},
    {'file': 'Entry file', 'imp': 'Importer of record', 'exp': 'Exporter shown', 'car': 'Carrier', 'mode': 'Movement wording', 'goods': 'Goods wording', 'pref': 'Preference wording'},
]
ORDERS = [
    ('file', 'imp', 'exp', 'car', 'mode', 'goods', 'pref'),
    ('file', 'car', 'mode', 'imp', 'exp', 'goods', 'pref'),
    ('imp', 'exp', 'file', 'car', 'goods', 'mode', 'pref'),
    ('car', 'file', 'exp', 'imp', 'pref', 'goods', 'mode'),
    ('file', 'mode', 'goods', 'pref', 'imp', 'exp', 'car'),
    ('pref', 'goods', 'mode', 'car', 'exp', 'imp', 'file'),
    ('file', 'imp', 'exp', 'car', 'mode', 'goods', 'pref'),
    ('file', 'imp', 'exp', 'car', 'mode', 'goods', 'pref'),
    ('file', 'imp', 'exp', 'car', 'mode', 'goods', 'pref'),
    ('imp', 'exp', 'car', 'mode', 'goods', 'pref', 'file'),
]

# (doc_type, condition, link, forced cue or None). link is None, rev, or same.
SCENES = [
    {
        'mode': 'sea', 'goods': 'general', 'pref': 'claimed',
        'docs': [
            ('commercial_invoice', 'complete', None, 'customs invoice'),
            ('packing_list', 'complete', None, None),
            ('bill_of_lading', 'complete', None, 'ocean bill of lading'),
            ('certificate_of_origin', 'complete', None, 'certificate of origin'),
            ('pro_forma_invoice', 'complete', None, None),
        ],
    },
    {
        'mode': 'air', 'goods': 'food_product', 'pref': 'not_claimed',
        'docs': [
            ('commercial_invoice', 'defective', None, 'commercial invoice'),
            ('commercial_invoice', 'complete', 'rev', 'customs invoice'),
            ('packing_list', 'complete', None, None),
            ('air_waybill', 'complete', None, 'air waybill'),
            ('health_certificate', 'complete', None, 'phytosanitary certificate'),
            ('other_document', 'complete', None, 'insurance certificate'),
            ('certificate_of_origin', 'complete', None, None),
        ],
    },
    {
        'mode': 'truck', 'goods': 'steel_product', 'pref': 'claimed',
        'docs': [
            ('truck_manifest', 'defective', None, 'cargo control document'),
            ('mill_certificate', 'complete', None, 'mill test certificate'),
            ('bill_of_lading', 'complete', None, None),
            ('other_document', 'complete', None, 'delivery order'),
        ],
    },
    {
        'mode': 'sea', 'goods': 'food_product', 'pref': 'not_claimed',
        'docs': [
            ('commercial_invoice', 'complete', None, None),
            ('packing_list', 'complete', None, None),
            ('bill_of_lading', 'complete', None, None),
            ('health_certificate', 'defective', None, 'health certificate'),
        ],
    },
    {
        'mode': 'air', 'goods': 'general', 'pref': 'not_claimed',
        'docs': [
            ('pro_forma_invoice', 'complete', None, 'pro forma invoice'),
            ('other_document', 'complete', None, 'insurance certificate'),
            ('bill_of_lading', 'complete', None, 'bill of lading'),
        ],
    },
    {
        'mode': 'truck', 'goods': 'general', 'pref': 'not_claimed',
        'docs': [
            ('commercial_invoice', 'complete', None, None),
            ('packing_list', 'complete', None, None),
            ('packing_list', 'complete', 'same', None),
            ('truck_manifest', 'complete', None, 'cargo control document'),
            ('certificate_of_origin', 'complete', None, None),
            ('health_certificate', 'complete', None, None),
            ('mill_certificate', 'complete', None, None),
            ('pro_forma_invoice', 'complete', None, None),
            ('other_document', 'complete', None, 'inspection note'),
        ],
    },
    {
        'mode': 'sea', 'goods': 'steel_product', 'pref': 'claimed',
        'docs': [
            ('mill_certificate', 'defective', None, 'mill cert'),
            ('mill_certificate', 'complete', 'rev', 'mill test certificate'),
            ('commercial_invoice', 'defective', None, 'customs invoice'),
            ('packing_list', 'complete', None, None),
            ('bill_of_lading', 'defective', None, None),
            ('bill_of_lading', 'complete', 'rev', None),
            ('certificate_of_origin', 'complete', None, 'certificate of origin'),
        ],
    },
    {
        'mode': 'air', 'goods': 'general', 'pref': 'claimed',
        'docs': [
            ('commercial_invoice', 'complete', None, None),
            ('packing_list', 'complete', None, None),
            ('certificate_of_origin', 'defective', None, 'certificate of origin'),
            ('other_document', 'complete', None, 'delivery order'),
        ],
    },
    {
        'mode': 'truck', 'goods': 'food_product', 'pref': 'claimed',
        'docs': [
            ('commercial_invoice', 'complete', None, 'customs invoice'),
            ('packing_list', 'complete', None, None),
            ('packing_list', 'defective', None, None),
            ('truck_manifest', 'complete', None, 'truck manifest'),
            ('certificate_of_origin', 'complete', None, 'origin certificate'),
            ('health_certificate', 'complete', None, 'health certificate'),
        ],
    },
    {
        'mode': 'sea', 'goods': 'food_product', 'pref': 'claimed',
        'docs': [
            ('commercial_invoice', 'defective', None, 'customs invoice'),
            ('bill_of_lading', 'complete', None, 'ocean bill of lading'),
            ('health_certificate', 'complete', None, 'phytosanitary certificate'),
            ('pro_forma_invoice', 'complete', None, 'proforma invoice'),
            ('air_waybill', 'complete', None, 'AWB'),
        ],
    },
]


class Bag:
    def __init__(self, seed, n):
        block = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        parts = [block]
        for _ in range(32):
            block = hashlib.sha256(block).digest()
            parts.append(block)
        self.data = b''.join(parts)
        self.at = 0

    def uint(self):
        if self.at + 4 > len(self.data):
            self.data += hashlib.sha256(self.data[-32:]).digest()
        value = int.from_bytes(self.data[self.at:self.at + 4], 'big')
        self.at += 4
        return value

    def pick(self, seq):
        return seq[self.uint() % len(seq)]

    def num(self, lo, hi):
        return lo + self.uint() % (hi - lo + 1)


def commas(value):
    text = str(value)
    groups = []
    while text:
        groups.append(text[-3:])
        text = text[:-3]
    return ','.join(reversed(groups))


def batch_mark(n):
    return WORDS[n % 26] + '-' + WORDS[(n // 26) % 26] + '-' + WORDS[(n // 676) % 26]


def present(text, phrase):
    if not phrase.strip():
        return False
    start = 0
    size = len(phrase)
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ''
        after = text[at + size] if at + size < len(text) else ''
        if (before == '' or not before.isalnum()) and (after == '' or not after.isalnum()):
            return True
        start = at + 1


def present_ci(text, phrase):
    return present(text.lower(), phrase.lower())


def fresh_ref(dtype, bag, used):
    for _ in range(12):
        if dtype == 'air_waybill':
            ref = '176-' + str(bag.num(10000000, 99999999))
        elif dtype == 'bill_of_lading':
            ref = 'NSL' + str(bag.num(1000000, 9999999))
        else:
            ref = PREFIX[dtype] + '-' + str(bag.num(100000, 999999))
        if ref not in used:
            used.add(ref)
            return ref
    ref = PREFIX[dtype] + '-' + str(bag.num(10000000, 99999999))
    used.add(ref)
    return ref


def two_items(goods, bag):
    names = FLAVOR[goods]
    first = bag.uint() % len(names)
    second = (first + 1 + bag.uint() % (len(names) - 1)) % len(names)
    items = []
    for name in (names[first], names[second]):
        items.append((name, bag.num(12, 480), bag.num(1200, 24000)))
    return items


def make_docs(scene, bag):
    docs = []
    used = set()
    last_ref = {}
    last_show = {}
    for spec in scene['docs']:
        dtype, cond, link, forced = spec
        if link == 'rev':
            reference = last_ref[dtype] + '-R'
            used.add(reference)
            cue = forced or bag.pick(DOC_CUES[dtype])
            remark = bag.pick(COND_CUES[cond])
        elif link == 'same':
            reference = last_ref[dtype]
            cue, remark = last_show[dtype]
        else:
            reference = fresh_ref(dtype, bag, used)
            last_ref[dtype] = reference
            cue = forced or bag.pick(DOC_CUES[dtype])
            remark = bag.pick(COND_CUES[cond])
            last_show[dtype] = (cue, remark)
        docs.append({
            'doc_type': dtype,
            'reference': reference,
            'condition': cond,
            'cue': cue,
            'remark': remark,
        })
    return docs


def doc_lines(docs, style):
    if not docs:
        return ['(none logged)']
    out = []
    for i, doc in enumerate(docs, 1):
        cue = doc['cue']
        ref = doc['reference']
        remark = doc['remark']
        if style == 0:
            out.append(f'  {i} | {cue} | {ref} | {remark}')
        elif style == 1:
            out.append(f'Copy {i} -- title {cue}; number {ref}; remark {remark}')
        elif style == 2:
            out.append(f'Row {i}: [{cue}] ref {ref} / {remark}')
        elif style == 3:
            out.append(f'{i}) {cue} ... {ref} ... {remark}')
        elif style == 4:
            out.append(f'Held {i}: {cue} || {ref} || {remark}')
        elif style == 5:
            out.append(f'Paper {i} = {cue} # {ref} @ {remark}')
        elif style == 6:
            out.append(f'- {cue} / {ref} / {remark}')
        elif style == 7:
            out.append(f'({i}) {cue}')
            out.append(f'    id {ref}')
            out.append(f'    comment {remark}')
        elif style == 8:
            out.append(f'{cue} // {ref} // {remark}')
        else:
            out.append(f'Item {i}. Document title: {cue}. Document number: {ref}. Clerk comment: {remark}.')
    return out


def item_lines(items, style):
    out = []
    for i, (name, qty, price) in enumerate(items, 1):
        money = '$' + commas(price)
        if style % 3 == 0:
            out.append(f'  {i}. {name} | qty {qty} | {money}')
        elif style % 3 == 1:
            out.append(f'  sku line {i}: {name}, count {qty}, extension {money}')
        else:
            out.append(f'  ({i}) {name} x {qty} = {money}')
    return out


def party_lines(ctx, style):
    labels = LABELS[style]
    values = {
        'file': ctx['shipment'],
        'imp': ctx['importer'],
        'exp': ctx['exporter'],
        'car': ctx['carrier'],
        'mode': ctx['mode_cue'],
        'goods': ctx['goods_cue'],
        'pref': ctx['pref_cue'],
    }
    lines = []
    for key in ORDERS[style]:
        lines.append(f'{labels[key]}: {values[key]}')
    return lines


def tally_lines(ctx, style):
    money = '$' + commas(ctx['amount'])
    kilos = commas(ctx['kilos'])
    booking = 'BK-' + str(ctx['booking'])
    equip = 'EQ-' + str(ctx['equip'])
    face = 'SF-' + str(ctx['face'])
    if style % 2 == 0:
        return [
            f'Packages: {ctx["pieces"]}',
            f'Kilograms: {kilos}',
            f'Face amount: {money}',
            f'Shipper face no. {face}',
            f'Booking: {booking}',
            f'Equipment: {equip}',
            f'Day: {ctx["when"]}',
        ]
    return [
        f'Count {ctx["pieces"]} packages, {kilos} kilograms, face amount {money}.',
        f'Shipper face no. {face}. Booking {booking}. Equipment {equip}. Day {ctx["when"]}.',
    ]


def prose_lines(ctx, style):
    if style == 6:
        return [
            f'Jacket {ctx["shipment"]} is open on the entry desk.',
            f'Importer of record is {ctx["importer"]}.',
            f'The foreign exporter is {ctx["exporter"]}.',
            f'Carriage is {ctx["carrier"]}.',
            f'The move reads {ctx["mode_cue"]}.',
            f'Goods are classed as {ctx["goods_cue"]}.',
            f'The preference line reads {ctx["pref_cue"]}.',
        ]
    if style == 9:
        return [
            'Please index this arrival.',
            f'Put it under importer of record {ctx["importer"]}.',
            f'The exporter shown is {ctx["exporter"]}.',
            f'The carrier is {ctx["carrier"]}.',
            f'Movement wording is {ctx["mode_cue"]}.',
            f'Goods wording is {ctx["goods_cue"]}.',
            f'Preference wording is {ctx["pref_cue"]}.',
            f'Our file for this arrival is {ctx["shipment"]}.',
        ]
    return []


def arrange(style, parties, docs, items, tally, prose):
    if style == 0:
        return parties + tally + items + docs
    if style == 1:
        return parties + docs + items + tally
    if style == 2:
        return docs + parties + items + tally
    if style == 3:
        return items + parties + tally + docs
    if style == 4:
        return tally + parties + docs + items
    if style == 5:
        return items + docs + tally + parties
    if style == 6:
        return prose + parties + docs + tally + items
    if style == 7:
        return docs + items + parties + tally
    if style == 8:
        return tally + docs + parties + items
    return prose + items + docs + parties + tally


def render(style, ctx):
    parties = party_lines(ctx, style)
    docs = [DOC_TITLES[style]] + doc_lines(ctx['docs'], style)
    items = [ITEM_TITLES[style]] + item_lines(ctx['items'], style)
    tally = tally_lines(ctx, style)
    prose = prose_lines(ctx, style)
    lines = [
        HEADERS[style],
        'Office site: ' + PLACES[style],
        'Batch: ' + ctx['mark'],
    ]
    lines.extend(arrange(style, parties, docs, items, tally, prose))
    lines.append(CLOSERS[style])
    return '\n'.join(lines)


def assert_stated(text, ctx):
    for phrase in (ctx['shipment'], ctx['importer'], ctx['exporter'], ctx['carrier']):
        if not present(text, phrase):
            raise RuntimeError('string fact missing')
    for phrase in (ctx['mode_cue'], ctx['goods_cue'], ctx['pref_cue']):
        if not present_ci(text, phrase):
            raise RuntimeError('enum cue missing')
    for doc in ctx['docs']:
        if not present(text, doc['reference']):
            raise RuntimeError('reference missing')
        if not present_ci(text, doc['cue']) or not present_ci(text, doc['remark']):
            raise RuntimeError('document cue missing')


def build(seed, n):
    bag = Bag(seed, n)
    scene = SCENES[n % len(SCENES)]
    style = n % len(HEADERS)
    importer = bag.pick(IMPORTERS)
    exporter = bag.pick(EXPORTERS)
    carrier = bag.pick(CARRIERS[scene['mode']])
    shipment = 'SH-' + str(bag.num(71000, 89999))
    mode_cue = bag.pick(MODE_CUES[scene['mode']])
    goods_cue = bag.pick(GOODS_CUES[scene['goods']])
    pref_cue = bag.pick(PREF_CUES[scene['pref']])
    docs = make_docs(scene, bag)
    ctx = {
        'shipment': shipment,
        'importer': importer,
        'exporter': exporter,
        'carrier': carrier,
        'mode_cue': mode_cue,
        'goods_cue': goods_cue,
        'pref_cue': pref_cue,
        'docs': docs,
        'items': two_items(scene['goods'], bag),
        'pieces': bag.num(2, 48),
        'kilos': bag.num(150, 18000),
        'amount': bag.num(2000, 95000),
        'booking': bag.num(100000, 999999),
        'equip': bag.num(100000, 999999),
        'face': bag.num(100000, 999999),
        'when': str(bag.num(1, 27)) + ' ' + MONTHS[n % len(MONTHS)] + ' 2026',
        'mark': batch_mark(n),
    }
    text = render(style, ctx)
    assert_stated(text, ctx)
    facts = {
        'importer': importer,
        'shipment_ref': shipment,
        'exporter': exporter,
        'carrier': carrier,
        'mode': scene['mode'],
        'goods_category': scene['goods'],
        'preference_claim': scene['pref'],
        'received_documents': [
            {'doc_type': doc['doc_type'], 'reference': doc['reference'], 'condition': doc['condition']}
            for doc in docs
        ],
    }
    return text, facts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.exit(2)
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        row = {'id': f'v-t162-{n:02d}', 'sample_no': SAMPLE_NO, 'input': text, 'facts': facts}
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + '\n')


if __name__ == '__main__':
    main()
