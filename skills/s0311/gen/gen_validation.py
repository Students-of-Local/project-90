import argparse
import hashlib
import json

NL = chr(10)
TAB = chr(9)
SAMPLE_NO = 311

KEY = {'primary_key': 'PRIMARY KEY', 'foreign_key': 'FOREIGN KEY', 'no_key': 'no key'}
NUL = {'not_null': 'NOT NULL', 'nullable': 'nullable'}
CARD = {'single': 'one row per parent', 'multiple': 'many rows per parent'}
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
SCRIBES = ['A. Cole', 'R. Singh', 'M. Alvarez', 'J. Okonkwo', 'S. Berg', 'L. Nguyen']
BENCHES = ['counter', 'dock', 'floor', 'vault', 'yard', 'clinic']
SLATES = ['amber', 'birch', 'cedar', 'drift', 'ember', 'flint', 'grove', 'hazel', 'ivory', 'juniper', 'kelp', 'linen', 'maple', 'north', 'olive', 'pearl', 'quartz', 'river', 'spruce', 'thorn']


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Rng:
    def __init__(self, seed, n):
        self.h = digest(seed, n)
        self.buf = b''

    def take(self, k):
        while len(self.buf) < k:
            self.buf += self.h
            self.h = hashlib.sha256(self.h).digest()
        out = self.buf[:k]
        self.buf = self.buf[k:]
        return out

    def __call__(self, mod):
        return int.from_bytes(self.take(4), 'big') % mod


def shuffle(items, rng):
    items = list(items)
    i = len(items) - 1
    while i > 0:
        j = rng(i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def show_num(n, commas):
    text = str(n)
    if not commas:
        return text
    parts = []
    while text:
        parts.append(text[-3:])
        text = text[:-3]
    return ','.join(reversed(parts))


def pack(system, process, tables, rels, steps):
    return {'system': system, 'process': process, 'tables': tables, 'rels': rels, 'steps': steps}


def tbl(name, cols):
    return {'name': name, 'columns': cols}


DOMAINS = [
    pack('Northline Provisions', 'Wholesale Desk Cycle', [
        tbl('buyer_account', [('buyer_id', 'INT', 'primary_key'), ('buyer_name', 'VARCHAR', 'no_key'), ('opened_on', 'DATE', 'no_key'), ('credit_amt', 'DECIMAL', 'no_key')]),
        tbl('sales_order', [('order_id', 'INT', 'primary_key'), ('buyer_id', 'INT', 'foreign_key'), ('placed_on', 'DATE', 'no_key'), ('order_amt', 'DECIMAL', 'no_key'), ('line_count', 'INT', 'no_key')]),
        tbl('shipment_box', [('box_id', 'INT', 'primary_key'), ('order_id', 'INT', 'foreign_key'), ('packed_at', 'TIMESTAMP', 'no_key'), ('box_code', 'VARCHAR', 'no_key')]),
    ], [('sales_order', 'buyer_account', 'not_null', 'multiple'), ('shipment_box', 'sales_order', 'nullable', 'single')], ['Take Buyer Call', 'Build Sales Order', 'Reserve Goods', 'Stage Shipment', 'Confirm Dispatch']),
    pack('Hartwell Glass Co', 'Furnace Batch Release', [
        tbl('client_file', [('client_id', 'INT', 'primary_key'), ('client_name', 'VARCHAR', 'no_key'), ('enrolled_on', 'DATE', 'no_key')]),
        tbl('furnace_batch', [('batch_id', 'INT', 'primary_key'), ('client_id', 'INT', 'foreign_key'), ('poured_on', 'DATE', 'no_key'), ('glass_weight', 'DECIMAL', 'no_key'), ('piece_count', 'INT', 'no_key'), ('logged_at', 'TIMESTAMP', 'no_key')]),
        tbl('anneal_note', [('note_id', 'INT', 'primary_key'), ('batch_id', 'INT', 'foreign_key'), ('note_text', 'VARCHAR', 'no_key')]),
    ], [('furnace_batch', 'client_file', 'not_null', 'multiple'), ('anneal_note', 'furnace_batch', 'nullable', 'single')], ['Log Color Request', 'Confirm Recipe', 'Pour Batch', 'Anneal Load', 'Sign Release']),
    pack('Pier 9 Storage', 'Dock Booking Lane', [
        tbl('shipper_firm', [('shipper_id', 'INT', 'primary_key'), ('shipper_name', 'VARCHAR', 'no_key'), ('since_on', 'DATE', 'no_key')]),
        tbl('voyage_booking', [('booking_id', 'INT', 'primary_key'), ('shipper_id', 'INT', 'foreign_key'), ('sail_on', 'DATE', 'no_key'), ('quoted_amt', 'DECIMAL', 'no_key'), ('crate_count', 'INT', 'no_key')]),
        tbl('dock_receipt', [('receipt_id', 'INT', 'primary_key'), ('booking_id', 'INT', 'foreign_key'), ('issued_at', 'TIMESTAMP', 'no_key'), ('clerk_name', 'VARCHAR', 'no_key')]),
    ], [('voyage_booking', 'shipper_firm', 'not_null', 'multiple'), ('dock_receipt', 'voyage_booking', 'nullable', 'single')], ['Open Booking', 'Assign Berth', 'Cut Off Cargo', 'Issue Receipt']),
    pack('Elm Street Apothecary', 'Script Intake Lane', [
        tbl('patient_file', [('patient_id', 'INT', 'primary_key'), ('patient_name', 'VARCHAR', 'no_key'), ('born_on', 'DATE', 'no_key'), ('registered_at', 'TIMESTAMP', 'no_key'), ('body_weight', 'DECIMAL', 'no_key')]),
        tbl('script_fill', [('fill_id', 'INT', 'primary_key'), ('patient_id', 'INT', 'foreign_key'), ('drug_code', 'VARCHAR', 'no_key'), ('days_supply', 'INT', 'no_key'), ('copay_amt', 'DECIMAL', 'no_key'), ('filled_on', 'DATE', 'no_key')]),
        tbl('counsel_note', [('counsel_id', 'INT', 'primary_key'), ('patient_id', 'INT', 'foreign_key'), ('counsel_text', 'VARCHAR', 'no_key'), ('noted_at', 'TIMESTAMP', 'no_key')]),
    ], [('script_fill', 'patient_file', 'not_null', 'multiple'), ('counsel_note', 'patient_file', 'nullable', 'single')], ['Receive Script', 'Release Bottle']),
    pack('Kite Field Crews', 'Job Close Wave 2', [
        tbl('crew_member', [('crew_id', 'INT', 'primary_key'), ('crew_name', 'VARCHAR', 'no_key'), ('hired_on', 'DATE', 'no_key')]),
        tbl('job_ticket', [('ticket_id', 'INT', 'primary_key'), ('crew_id', 'INT', 'foreign_key'), ('opened_on', 'DATE', 'no_key'), ('labor_hours', 'DECIMAL', 'no_key'), ('opened_at', 'TIMESTAMP', 'no_key')]),
        tbl('part_usage', [('usage_id', 'INT', 'primary_key'), ('ticket_id', 'INT', 'foreign_key'), ('part_code', 'VARCHAR', 'no_key'), ('part_qty', 'INT', 'no_key')]),
    ], [('job_ticket', 'crew_member', 'nullable', 'multiple'), ('part_usage', 'job_ticket', 'not_null', 'single')], ['Open Job', 'Assign Crew', 'Log Parts', 'Close Job']),
    pack('Lumen County Records', 'Deed Accession', [
        tbl('donor_party', [('donor_id', 'INT', 'primary_key'), ('donor_name', 'VARCHAR', 'no_key'), ('gifted_on', 'DATE', 'no_key')]),
        tbl('accession_lot', [('lot_id', 'INT', 'primary_key'), ('donor_id', 'INT', 'foreign_key'), ('received_on', 'DATE', 'no_key'), ('box_count', 'INT', 'no_key')]),
        tbl('holding_box', [('box_id', 'INT', 'primary_key'), ('lot_id', 'INT', 'foreign_key'), ('shelf_code', 'VARCHAR', 'no_key'), ('logged_at', 'TIMESTAMP', 'no_key')]),
        tbl('gift_deed', [('deed_id', 'INT', 'primary_key'), ('lot_id', 'INT', 'foreign_key'), ('deed_text', 'VARCHAR', 'no_key'), ('appraised_amt', 'DECIMAL', 'no_key')]),
    ], [('accession_lot', 'donor_party', 'not_null', 'multiple'), ('holding_box', 'accession_lot', 'not_null', 'multiple'), ('gift_deed', 'accession_lot', 'nullable', 'single')], ['Log Gift Offer', 'Assign Lot Number', 'Shelve Boxes', 'File Deed', 'Publish Finding Aid', 'Close Accession']),
    pack('Pebblebrook Water Works', 'Outage Dispatch', [
        tbl('service_premise', [('premise_id', 'INT', 'primary_key'), ('street_text', 'VARCHAR', 'no_key'), ('set_on', 'DATE', 'no_key')]),
        tbl('utility_account', [('account_id', 'INT', 'primary_key'), ('premise_id', 'INT', 'foreign_key'), ('account_name', 'VARCHAR', 'no_key'), ('opened_on', 'DATE', 'no_key'), ('balance_amt', 'DECIMAL', 'no_key')]),
        tbl('meter_event', [('event_id', 'INT', 'primary_key'), ('account_id', 'INT', 'foreign_key'), ('read_at', 'TIMESTAMP', 'no_key'), ('usage_qty', 'INT', 'no_key')]),
    ], [('utility_account', 'service_premise', 'not_null', 'multiple'), ('meter_event', 'utility_account', 'nullable', 'single')], ['Take Outage Call', 'Open Work Order', 'Dispatch Fitter', 'Post Meter Read', 'Close Outage']),
    pack('Red Lantern Kitchens', 'Banquet Setup Run', [
        tbl('host_party', [('party_id', 'INT', 'primary_key'), ('party_name', 'VARCHAR', 'no_key'), ('since_on', 'DATE', 'no_key')]),
        tbl('banquet_event', [('event_id', 'INT', 'primary_key'), ('party_id', 'INT', 'foreign_key'), ('event_on', 'DATE', 'no_key'), ('guest_count', 'INT', 'no_key'), ('deposit_amt', 'DECIMAL', 'no_key')]),
        tbl('dish_line', [('dish_id', 'INT', 'primary_key'), ('event_id', 'INT', 'foreign_key'), ('dish_code', 'VARCHAR', 'no_key'), ('plated_at', 'TIMESTAMP', 'no_key')]),
        tbl('seating_card', [('card_id', 'INT', 'primary_key'), ('event_id', 'INT', 'foreign_key'), ('seat_code', 'VARCHAR', 'no_key'), ('held_at', 'TIMESTAMP', 'no_key')]),
    ], [('banquet_event', 'host_party', 'not_null', 'multiple'), ('dish_line', 'banquet_event', 'not_null', 'multiple'), ('seating_card', 'banquet_event', 'nullable', 'single')], ['Book Event', 'Confirm Menu', 'Stage Dishes', 'Serve Course', 'Clear Hall', 'Send Invoice']),
    pack('Summit Pack Outfitters', 'Gear Rental Desk', [
        tbl('club_member', [('member_id', 'INT', 'primary_key'), ('member_name', 'VARCHAR', 'no_key'), ('joined_on', 'DATE', 'no_key')]),
        tbl('gear_rental', [('rental_id', 'INT', 'primary_key'), ('member_id', 'INT', 'foreign_key'), ('deposit_amt', 'DECIMAL', 'no_key'), ('rented_on', 'DATE', 'no_key')]),
        tbl('gear_line', [('gear_row_id', 'INT', 'primary_key'), ('rental_id', 'INT', 'foreign_key'), ('gear_sku', 'VARCHAR', 'no_key'), ('gear_qty', 'INT', 'no_key')]),
        tbl('pickup_slip', [('slip_id', 'INT', 'primary_key'), ('rental_id', 'INT', 'foreign_key'), ('issued_at', 'TIMESTAMP', 'no_key'), ('slip_note', 'VARCHAR', 'no_key')]),
    ], [('gear_rental', 'club_member', 'not_null', 'multiple'), ('gear_line', 'gear_rental', 'not_null', 'multiple'), ('pickup_slip', 'gear_rental', 'nullable', 'single')], ['Greet Member', 'Scan Gear', 'Sign Waiver', 'Hand Over Gear']),
    pack('Willow Park Rooms', 'Referral Visit Loop', [
        tbl('room_site', [('site_id', 'INT', 'primary_key'), ('site_name', 'VARCHAR', 'no_key'), ('opened_on', 'DATE', 'no_key')]),
        tbl('referral_note', [('note_id', 'INT', 'primary_key'), ('site_id', 'INT', 'foreign_key'), ('sent_on', 'DATE', 'no_key'), ('priority_code', 'VARCHAR', 'no_key')]),
        tbl('visit_slot', [('slot_id', 'INT', 'primary_key'), ('note_id', 'INT', 'foreign_key'), ('slot_at', 'TIMESTAMP', 'no_key'), ('fee_amt', 'DECIMAL', 'no_key'), ('wait_days', 'INT', 'no_key')]),
    ], [('referral_note', 'room_site', 'not_null', 'multiple'), ('visit_slot', 'referral_note', 'nullable', 'single')], ['Receive Referral', 'Review Chart', 'Book Visit']),
]

INTROS = [
    '{s} supplied the workshop extract for {p}.',
    'Workbook for {p} at {s}.',
    'Profile of {s} for {p}.',
    'Mail about {p} at {s}.',
    'Appendix for {p} kept by {s}.',
    'Ticket on {p} for the {s} application.',
    'Grids for {p} taken from {s}.',
    'Transcript of {p} at {s}.',
    'Packet for {p} filed by {s}.',
    'Review of {p} at {s}.',
]
ASKS = [
    'Create supporting documentation from the notes: metadata, diagrams of entity relationships, the business process, and the process flow.',
    'Create supporting documentation from the sheets, with the process flow and the business process beside diagrams of entity relationships and the metadata.',
    'Create supporting documentation from the profile so metadata, the business process, diagrams of entity relationships, and the process flow are covered.',
    'Create supporting documentation from the mail: the business process, metadata, the process flow, and diagrams of entity relationships.',
    'Create supporting documentation from the appendix. Cover diagrams of entity relationships, then metadata, the process flow, and the business process.',
    'Create supporting documentation from the ticket. The process flow depends on the business process, the metadata, and diagrams of entity relationships.',
    'Create supporting documentation from the grids: metadata, then diagrams of entity relationships, the process flow, and the business process.',
    'Create supporting documentation from the transcript, which holds the business process, the process flow, metadata, and diagrams of entity relationships.',
    'Create supporting documentation from the packet: diagrams of entity relationships, metadata, the business process, and the process flow.',
    'Create supporting documentation from the review. Bring the process flow, metadata, diagrams of entity relationships, and the business process into one set.',
]
NOISE = [
    'The oak room booking ran long and the scribe kept the clipped sequence.',
    'Sheet tabs were renamed twice before this export was frozen.',
    'The profiler kept every populated column and skipped blank loads.',
    'A later mail only confirmed this same extract.',
    'Page breaks were removed when this appendix was copied.',
    'The reporter attached screen captures.',
    'Grid filters were cleared before the export.',
    'Hallway chatter was left out of the transcript.',
    'The sponsor struck the pencil notes in the margin.',
    'The chair asked for the packet before noon.',
]
ENDS = ['End of minutes.', 'End of workbook.', 'End of profile.', 'End of mail.', 'End of appendix.', 'End of ticket.', 'End of grids.', 'End of transcript.', 'End of packet.', 'End of review.']
ORDER = [
    ('cat', 'rel', 'step'),
    ('cat', 'step', 'rel'),
    ('step', 'cat', 'rel'),
    ('cat', 'rel', 'step'),
    ('step', 'cat', 'rel'),
    ('cat', 'step', 'rel'),
    ('cat', 'rel', 'step'),
    ('step', 'cat', 'rel'),
    ('cat', 'step', 'rel'),
    ('cat', 'rel', 'step'),
]
TITLES = [
    {'cat': 'Minutes catalog', 'rel': 'Minutes links', 'step': 'Minutes cards'},
    {'cat': 'Sheet catalog', 'rel': 'Sheet links', 'step': 'Sheet cards'},
    {'cat': 'Profile catalog', 'rel': 'Profile links', 'step': 'Profile cards'},
    {'cat': 'Mail catalog', 'rel': 'Mail links', 'step': 'Mail cards'},
    {'cat': 'Appendix catalog', 'rel': 'Appendix links', 'step': 'Appendix cards'},
    {'cat': 'Ticket catalog', 'rel': 'Ticket links', 'step': 'Ticket cards'},
    {'cat': 'Grid catalog', 'rel': 'Grid links', 'step': 'Grid cards'},
    {'cat': 'Spoken catalog', 'rel': 'Spoken links', 'step': 'Spoken cards'},
    {'cat': 'Form catalog', 'rel': 'Form links', 'step': 'Form cards'},
    {'cat': 'Review catalog', 'rel': 'Review links', 'step': 'Review cards'},
]


def place_columns(raw, rng, mode):
    cols = [{'name': name, 'source_type': typ, 'key_constraint': kind} for name, typ, kind in raw]
    cols = shuffle(cols, rng)
    pk_at = None
    for i, col in enumerate(cols):
        if col['key_constraint'] == 'primary_key':
            pk_at = i
            break
    if pk_at is None:
        return cols
    if mode == 'later' and pk_at == 0 and len(cols) > 1:
        cols.append(cols.pop(0))
    elif mode == 'first' and pk_at != 0:
        cols.insert(0, cols.pop(pk_at))
    return cols


def build(domain, rng, layout):
    tables = shuffle(domain['tables'], rng)
    rel_src = shuffle(domain['rels'], rng)
    pos = {table['name']: i for i, table in enumerate(tables)}
    if rel_src and not any(pos[child] < pos[parent] for child, parent, _nul, _card in rel_src):
        child, parent = rel_src[0][0], rel_src[0][1]
        i, j = pos[child], pos[parent]
        tables[i], tables[j] = tables[j], tables[i]
    entities = []
    for ti, table in enumerate(tables):
        if ti == 0:
            mode = 'later'
        elif ti == 1:
            mode = 'first'
        else:
            mode = 'any'
        entities.append({'name': table['name'], 'columns': place_columns(table['columns'], rng, mode)})
    pk_of = {}
    for table in domain['tables']:
        for name, _typ, kind in table['columns']:
            if kind == 'primary_key':
                pk_of[table['name']] = name
    relationships = []
    bridges = []
    for child, parent, nul, card in rel_src:
        relationships.append({'child_entity': child, 'parent_entity': parent, 'fk_nullability': nul, 'child_rows': card})
        bridges.append(pk_of[parent])
    names = domain['steps']
    order = shuffle(list(range(len(names))), rng)
    if order and order[0] == 0:
        order = order[1:] + order[:1]
    steps = []
    for i in order:
        prior = '(start)' if i == 0 else names[i - 1]
        steps.append({'name': names[i], 'follows': prior})
    volumes = {}
    for table in domain['tables']:
        volumes[table['name']] = 1000 + rng(50000)
    ticket = 10000 + rng(90000)
    year = 2024 + rng(3)
    month = rng(12)
    day = 1 + rng(28)
    if layout % 2 == 0:
        when = '{} {} {}'.format(day, MONTHS[month], year)
    else:
        when = '{}-{:02d}-{:02d}'.format(year, month + 1, day)
    scribe = SCRIBES[rng(len(SCRIBES))]
    benches = {}
    for step in steps:
        benches[step['name']] = BENCHES[rng(len(BENCHES))]
    facts = {'system_name': domain['system'], 'process_name': domain['process'], 'entities': entities, 'relationships': relationships, 'process_steps': steps}
    return {'facts': facts, 'bridges': bridges, 'volumes': volumes, 'ticket': ticket, 'when': when, 'scribe': scribe, 'benches': benches}


def header(layout, ctx):
    nouns = ['Minutes', 'Workbook', 'Profile', 'Mail', 'Appendix', 'Ticket', 'Grid', 'Transcript', 'Form', 'Review']
    roles = ['Scribe', 'Clerk', 'Analyst', 'Sender', 'Editor', 'Reporter', 'Exporter', 'Interviewer', 'Sponsor', 'Chair']
    verbs = ['Session', 'Prepared', 'Captured', 'Sent', 'Revised', 'Opened', 'Pulled', 'Recorded', 'Filed', 'Reviewed']
    return NL.join([
        '{} folder {}'.format(nouns[layout], ctx['slate']),
        'Control DW-{}'.format(ctx['ticket']),
        '{} {}'.format(verbs[layout], ctx['when']),
        '{} {}'.format(roles[layout], ctx['scribe']),
    ])


def table_open(layout, name, vol):
    if layout == 0:
        return ['Minutes table {} planning volume {}'.format(name, vol)]
    if layout == 1:
        return ['SHEET group {}'.format(name), 'vol {}'.format(vol)]
    if layout == 2:
        return ['profile block {} :: volume {}'.format(name, vol)]
    if layout == 3:
        return ['Quoted extract {} (volume {})'.format(name, vol)]
    if layout == 4:
        return ['A-table {} | volume {}'.format(name, vol)]
    if layout == 5:
        return ['Ticket block {}'.format(name), 'volume {}'.format(vol)]
    if layout == 6:
        return ['GRID {}'.format(name), 'volume{}{}'.format(TAB, vol)]
    if layout == 7:
        return ['Speaker says dictionary table {} volume {}'.format(name, vol)]
    if layout == 8:
        return ['Form field table {}'.format(name), 'Form field volume {}'.format(vol)]
    return ['Review block {} planning volume {}'.format(name, vol)]


def col_line(layout, col):
    name = col['name']
    typ = col['source_type']
    mark = KEY[col['key_constraint']]
    if layout == 0:
        return '- {} stored as {} ; marking {}'.format(name, typ, mark)
    if layout == 1:
        return '{},{},{}'.format(name, typ, mark)
    if layout == 2:
        return '{} :: {} :: {}'.format(mark, typ, name)
    if layout == 3:
        return '    {} // {} // {}'.format(name, mark, typ)
    if layout == 4:
        return '    {} .. {} .. {}'.format(typ, name, mark)
    if layout == 5:
        return '* {} [{}] [{}]'.format(name, mark, typ)
    if layout == 6:
        return '{}{}{}{}{}'.format(name, TAB, typ, TAB, mark)
    if layout == 7:
        return 'Speaker: column {} carries {} and is stored as {}.'.format(name, mark, typ)
    if layout == 8:
        return 'Form column {} | stored {} | marking {}'.format(name, typ, mark)
    return '{} is stored as {} and carries {}.'.format(name, typ, mark)


def rel_line(layout, rel, via):
    child = rel['child_entity']
    parent = rel['parent_entity']
    empty = NUL[rel['fk_nullability']]
    volume = CARD[rel['child_rows']]
    if layout == 0:
        return 'child table {} via {} ; parent table {} ; {} ; {}'.format(child, via, parent, empty, volume)
    if layout == 1:
        return '{},{},{},{},{}'.format(child, via, parent, empty, volume)
    if layout == 2:
        return 'parent table {} ; child table {} via {} ; {} ; {}'.format(parent, child, via, empty, volume)
    if layout == 3:
        return '{} via {} // parent table {} // {} // {}'.format(child, via, parent, empty, volume)
    if layout == 4:
        return 'parent {} <= child {} via {} | {} | {}'.format(parent, child, via, empty, volume)
    if layout == 5:
        return 'child {} via {} => parent {} | {} | {}'.format(child, via, parent, empty, volume)
    if layout == 6:
        return '{}{}{}{}{}{}{}{}{}'.format(parent, TAB, child, TAB, via, TAB, empty, TAB, volume)
    if layout == 7:
        return 'Speaker: child table {} via {} with parent table {}. Empty rule {}. {}.'.format(child, via, parent, empty, volume)
    if layout == 8:
        return 'Form link parent {} ; form link child {} via {} ; {} ; {}'.format(parent, child, via, empty, volume)
    return 'Child table {} via {} points at parent table {}, with {} and {}.'.format(child, via, parent, empty, volume)


def step_line(layout, step, bench):
    name = step['name']
    prior = step['follows']
    if layout == 0:
        return 'listed step {} ; prior step {} ; bench {}'.format(name, prior, bench)
    if layout == 1:
        return '{},{},{}'.format(name, prior, bench)
    if layout == 2:
        return 'card {} :: predecessor {} :: bench {}'.format(name, prior, bench)
    if layout == 3:
        return '{} // predecessor {} // bench {}'.format(name, prior, bench)
    if layout == 4:
        return 'card {} | predecessor {} | bench {}'.format(name, prior, bench)
    if layout == 5:
        return '* {} [{}] bench {}'.format(name, prior, bench)
    if layout == 6:
        return '{}{}{}{}{}'.format(name, TAB, prior, TAB, bench)
    if layout == 7:
        return 'Speaker: listed card {}. The prior step is {}. Bench {}.'.format(name, prior, bench)
    if layout == 8:
        return 'Form card {} ; predecessor {} ; bench {}'.format(name, prior, bench)
    return 'Card {} names prior step {} at bench {}.'.format(name, prior, bench)


def catalog(layout, facts, volumes, commas):
    chunks = []
    if layout == 1:
        chunks.append('source_column,stored_as,marking')
    elif layout == 6:
        chunks.append('source_column{}stored_as{}marking'.format(TAB, TAB))
    for index, entity in enumerate(facts['entities']):
        if index:
            chunks.append('')
        vol = show_num(volumes[entity['name']], commas)
        chunks.extend(table_open(layout, entity['name'], vol))
        for col in entity['columns']:
            chunks.append(col_line(layout, col))
    return NL.join(chunks)


def links(layout, facts, bridges):
    lines = []
    if layout == 1:
        lines.append('child_table,via_column,parent_table,empty_rule,volume_rule')
    elif layout == 6:
        lines.append('parent_table{}child_table{}via_column{}empty_rule{}volume_rule'.format(TAB, TAB, TAB, TAB))
    for rel, via in zip(facts['relationships'], bridges):
        lines.append(rel_line(layout, rel, via))
    return NL.join(lines)


def cards(layout, facts, benches):
    lines = []
    if layout == 1:
        lines.append('listed_step,prior_step,bench')
    elif layout == 6:
        lines.append('listed_step{}prior_step{}bench'.format(TAB, TAB))
    for step in facts['process_steps']:
        lines.append(step_line(layout, step, benches[step['name']]))
    return NL.join(lines)


def render(layout, ctx):
    facts = ctx['facts']
    commas = layout % 2 == 0
    blocks = {
        'cat': catalog(layout, facts, ctx['volumes'], commas),
        'rel': links(layout, facts, ctx['bridges']),
        'step': cards(layout, facts, ctx['benches']),
    }
    parts = [
        header(layout, ctx),
        '',
        INTROS[layout].format(s=facts['system_name'], p=facts['process_name']),
        ASKS[layout],
        NOISE[layout],
        '',
    ]
    for key in ORDER[layout]:
        parts.append(TITLES[layout][key])
        parts.append(blocks[key])
        parts.append('')
    parts.append(ENDS[layout])
    return NL.join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = ap.parse_args()
    picker = Rng(args.seed, 'shift')
    dom_order = shuffle(list(range(len(DOMAINS))), picker)
    lay_order = shuffle(list(range(10)), picker)
    for n in range(args.per_task):
        domain = DOMAINS[dom_order[n % len(dom_order)]]
        layout = lay_order[n % 10]
        ctx = build(domain, Rng(args.seed, n), layout)
        ctx['slate'] = SLATES[n % len(SLATES)]
        text = render(layout, ctx)
        row = {'id': 'v-t311-{:02d}'.format(n), 'sample_no': SAMPLE_NO, 'input': text, 'facts': ctx['facts']}
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
