import argparse
import hashlib
import json
import sys

NL = chr(10)

def digest_int(seed, n):
    raw = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(raw, 'big')


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def bits(self):
        value = digest_int(self.seed, self.n)
        self.n += 1
        return value

    def pick(self, options):
        return options[self.bits() % len(options)]

    def shuffle(self, items):
        pool = list(items)
        last = len(pool) - 1
        while last > 0:
            swap = self.bits() % (last + 1)
            pool[last], pool[swap] = pool[swap], pool[last]
            last -= 1
        return pool


SEQ_POOL = (13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97)

STAMPS = ('amber folio', 'birch folio', 'quill folio', 'drift folio')

SQL_CUES = {
    'text': ('VARCHAR', 'CHAR', 'TEXT'),
    'integer': ('INT', 'INTEGER', 'BIGINT', 'SMALLINT'),
    'decimal': ('DECIMAL', 'NUMERIC'),
    'date': ('DATE',),
    'timestamp': ('TIMESTAMP', 'TIMESTAMPTZ'),
    'boolean': ('BOOLEAN', 'BIT'),
}

KEY_CUES = {
    'primary_key': ('PK', 'PRIMARY KEY'),
    'foreign_key': ('FK', 'FOREIGN KEY'),
    'plain': ('no key',),
}

NULL_CUES = {
    'required': ('NOT NULL',),
    'optional': ('nullable', 'NULL allowed'),
}

UNIQ_CUES = {
    'unique': ('UNIQUE', 'one row per parent'),
    'not_unique': ('many rows per parent',),
}

COL_WORDS = {
    'table': 'table',
    'column': 'column',
    'type': 'storage',
    'key': 'identifier mark',
    'null': 'empty rule',
}

REL_WORDS = {
    'parent': 'referenced table',
    'child': 'holding table',
    'uniq': 'row pattern',
    'null': 'empty rule',
}

STEP_WORDS = {
    'seq': 'run number',
    'name': 'activity',
    'lane': 'team',
}

SPECS = (
    {
        'process_name': 'Northwind Yard Receiving',
        'sorted': False,
        'columns': (
            ('vendor_file', 'vendor_id', 'integer', 'primary_key', 'required'),
            ('vendor_file', 'since_on', 'date', 'plain', 'optional'),
            ('work_order', 'work_id', 'integer', 'primary_key', 'required'),
            ('work_order', 'vendor_id', 'integer', 'foreign_key', 'required'),
            ('work_order', 'rush_flag', 'boolean', 'plain', 'optional'),
        ),
        'rels': (
            ('vendor_file', 'work_order', 'not_unique', 'required'),
        ),
        'steps': (
            ('Stage Receipt', 'Receiving Crew'),
            ('Open Ticket', 'Yard Office'),
            ('Match Vendor', 'Billing Office'),
        ),
    },
    {
        'process_name': 'Lumen Field Ticket Closeout',
        'sorted': False,
        'columns': (
            ('ticket_case', 'ticket_id', 'text', 'primary_key', 'required'),
            ('ticket_case', 'logged_at', 'timestamp', 'plain', 'required'),
            ('ticket_case', 'shift_id', 'text', 'foreign_key', 'optional'),
            ('crew_shift', 'shift_id', 'text', 'primary_key', 'required'),
            ('crew_shift', 'headcount', 'integer', 'plain', 'optional'),
        ),
        'rels': (
            ('crew_shift', 'ticket_case', 'unique', 'optional'),
        ),
        'steps': (
            ('Book Window', 'Dispatch Desk'),
            ('Site Visit', 'Field Techs'),
            ('Close Ticket', 'Dispatch Desk'),
            ('File Photos', 'Field Techs'),
        ),
    },
    {
        'process_name': 'Cedar Annex Vendor Onboarding',
        'sorted': False,
        'columns': (
            ('supplier_file', 'supplier_id', 'integer', 'primary_key', 'required'),
            ('supplier_file', 'legal_name', 'text', 'plain', 'required'),
            ('site_record', 'site_id', 'integer', 'primary_key', 'required'),
            ('site_record', 'supplier_id', 'integer', 'foreign_key', 'required'),
            ('bank_note', 'note_id', 'text', 'primary_key', 'required'),
            ('bank_note', 'supplier_id', 'integer', 'foreign_key', 'optional'),
            ('bank_note', 'opened_on', 'date', 'plain', 'optional'),
        ),
        'rels': (
            ('supplier_file', 'site_record', 'not_unique', 'required'),
            ('supplier_file', 'bank_note', 'unique', 'optional'),
        ),
        'steps': (
            ('Collect Papers', 'Vendor Desk'),
            ('Approve Site', 'Finance Office'),
        ),
    },
    {
        'process_name': 'Bramble Fork Payroll Cutoff',
        'sorted': True,
        'columns': (
            ('pay_period', 'period_id', 'integer', 'primary_key', 'required'),
            ('pay_period', 'ends_on', 'date', 'plain', 'required'),
            ('deduction_row', 'period_id', 'integer', 'foreign_key', 'required'),
            ('deduction_row', 'deduct_amt', 'decimal', 'plain', 'required'),
            ('deduction_row', 'pretax_flag', 'boolean', 'plain', 'optional'),
        ),
        'rels': (
            ('pay_period', 'deduction_row', 'unique', 'required'),
        ),
        'steps': (
            ('Freeze Hours', 'People Ops'),
            ('Calc Deductions', 'Payroll Desk'),
            ('Review Exceptions', 'Payroll Desk'),
            ('Post Ledger', 'Finance Office'),
            ('Send Advices', 'People Ops'),
        ),
    },
    {
        'process_name': 'Ironside Clinic Referral Intake',
        'sorted': False,
        'columns': (
            ('patient_file', 'patient_id', 'integer', 'primary_key', 'required'),
            ('patient_file', 'birth_on', 'date', 'plain', 'optional'),
            ('referral_note', 'referral_id', 'text', 'primary_key', 'required'),
            ('referral_note', 'patient_id', 'integer', 'foreign_key', 'required'),
            ('referral_note', 'urgent_flag', 'boolean', 'plain', 'optional'),
            ('lab_draw', 'draw_id', 'integer', 'primary_key', 'required'),
            ('lab_draw', 'referral_id', 'text', 'foreign_key', 'optional'),
            ('lab_draw', 'drawn_at', 'timestamp', 'plain', 'required'),
        ),
        'rels': (
            ('patient_file', 'referral_note', 'not_unique', 'required'),
            ('referral_note', 'lab_draw', 'not_unique', 'optional'),
        ),
        'steps': (
            ('Register Patient', 'Clinic Desk'),
            ('Write Referral', 'Clinic Desk'),
            ('Send to Lab', 'Lab Bench'),
        ),
    },
    {
        'process_name': 'Plover Station Parts Requisition',
        'sorted': False,
        'columns': (
            ('bin_location', 'bin_id', 'text', 'primary_key', 'required'),
            ('bin_location', 'aisle_code', 'text', 'plain', 'optional'),
            ('part_request', 'request_id', 'integer', 'primary_key', 'required'),
            ('part_request', 'bin_id', 'text', 'foreign_key', 'required'),
            ('part_request', 'qty_asked', 'integer', 'plain', 'required'),
            ('part_request', 'unit_cost', 'decimal', 'plain', 'optional'),
        ),
        'rels': (
            ('bin_location', 'part_request', 'not_unique', 'required'),
        ),
        'steps': (
            ('Pick Bin', 'Stores Crew'),
            ('Price Line', 'Buying Desk'),
            ('Reserve Stock', 'Stores Crew'),
            ('Release Pick', 'Buying Desk'),
        ),
    },
    {
        'process_name': 'Marlow Glass Claim Review',
        'sorted': False,
        'columns': (
            ('claim_file', 'claim_id', 'text', 'primary_key', 'required'),
            ('claim_file', 'filed_on', 'date', 'plain', 'required'),
            ('claim_file', 'open_flag', 'boolean', 'plain', 'optional'),
            ('payment_line', 'pay_id', 'integer', 'primary_key', 'required'),
            ('payment_line', 'claim_id', 'text', 'foreign_key', 'required'),
            ('payment_line', 'pay_amt', 'decimal', 'plain', 'required'),
            ('adjuster_note', 'note_id', 'text', 'primary_key', 'required'),
            ('adjuster_note', 'claim_id', 'text', 'foreign_key', 'optional'),
            ('adjuster_note', 'note_body', 'text', 'plain', 'optional'),
        ),
        'rels': (
            ('claim_file', 'payment_line', 'not_unique', 'required'),
            ('claim_file', 'adjuster_note', 'unique', 'optional'),
        ),
        'steps': (
            ('Open Claim', 'Claims Unit'),
            ('Price Damage', 'Claims Unit'),
            ('Issue Payment', 'Finance Office'),
            ('Record Comment', 'Claims Unit'),
        ),
    },
    {
        'process_name': 'Sable River Grant Drawdown',
        'sorted': False,
        'columns': (
            ('award_file', 'award_id', 'text', 'primary_key', 'required'),
            ('award_file', 'awarded_on', 'date', 'plain', 'optional'),
            ('draw_request', 'draw_id', 'integer', 'primary_key', 'required'),
            ('draw_request', 'award_id', 'text', 'foreign_key', 'optional'),
            ('draw_request', 'draw_amt', 'decimal', 'plain', 'required'),
            ('draw_request', 'sent_at', 'timestamp', 'plain', 'optional'),
        ),
        'rels': (
            ('award_file', 'draw_request', 'not_unique', 'optional'),
        ),
        'steps': (
            ('Log Award', 'Grants Desk'),
            ('Request Draw', 'Grants Desk'),
            ('Confirm Wire', 'Finance Office'),
        ),
    },
    {
        'process_name': 'Kestrel Mill Shift Handoff',
        'sorted': False,
        'columns': (
            ('crew_roster', 'roster_id', 'integer', 'primary_key', 'required'),
            ('crew_roster', 'crew_name', 'text', 'plain', 'required'),
            ('handoff_note', 'note_id', 'text', 'primary_key', 'required'),
            ('handoff_note', 'roster_id', 'integer', 'foreign_key', 'required'),
            ('handoff_note', 'noted_at', 'timestamp', 'plain', 'required'),
        ),
        'rels': (
            ('crew_roster', 'handoff_note', 'unique', 'required'),
        ),
        'steps': (
            ('Write Handoff', 'Mill Office'),
            ('Confirm Roster', 'Shift Lead'),
        ),
    },
    {
        'process_name': 'Dunbar Civic Permit Issuance',
        'sorted': False,
        'columns': (
            ('permit_file', 'permit_id', 'text', 'primary_key', 'required'),
            ('permit_file', 'issued_on', 'date', 'plain', 'optional'),
            ('review_task', 'task_id', 'integer', 'primary_key', 'required'),
            ('review_task', 'permit_id', 'text', 'foreign_key', 'required'),
            ('review_task', 'due_on', 'date', 'plain', 'optional'),
            ('fee_line', 'fee_id', 'integer', 'primary_key', 'required'),
            ('fee_line', 'permit_id', 'text', 'foreign_key', 'optional'),
            ('fee_line', 'fee_amt', 'decimal', 'plain', 'required'),
            ('fee_line', 'paid_flag', 'boolean', 'plain', 'required'),
        ),
        'rels': (
            ('permit_file', 'review_task', 'not_unique', 'required'),
            ('permit_file', 'fee_line', 'unique', 'optional'),
        ),
        'steps': (
            ('Accept Application', 'Permit Window'),
            ('Assign Review', 'Permit Window'),
            ('Check Zoning', 'Planning Desk'),
            ('Assess Fee', 'Cashier Desk'),
            ('Mark Paid', 'Cashier Desk'),
            ('Issue Permit', 'Permit Window'),
        ),
    },
)

INTROS = (
    'Modeling packet used to prepare column metadata, an entity-relationship diagram, the business-process note, and the process-flow diagram.',
    'Mail forward from the subject-area workshop. Build the metadata sheet, the relationship diagram, the business-process description, and the flow diagram from the notes below.',
    'Workbook paste. The documentation set needs metadata, a relationship diagram, a business-process page, and a flow diagram.',
    'Partial dictionary export. Make metadata, an entity-relationship diagram, business-process documentation, and a process-flow diagram from it.',
    'Sketch pad from the modeling session. Produce metadata, the entity-relationship diagram, the business-process writeup, and the process-flow diagram.',
    'Charter attachment for the warehouse specialist. Deliver metadata, an entity-relationship diagram, the business-process record, and a process-flow diagram.',
    'Desk bundle for the documentation request. Requested work products are metadata, an entity-relationship diagram, a business-process outline, and a process-flow diagram.',
    'Excerpt file from the catalog and the activity log. Documentation needed includes metadata, an entity-relationship diagram, the business process, and the process flow.',
    'Review packet for the warehouse file. Please prepare metadata, the entity-relationship diagram, business-process documentation, and the process-flow diagram.',
    'Typed workshop log for the warehouse file. Create metadata, an entity-relationship diagram, the business-process notes, and a process-flow diagram.',
)

OUTROS = (
    'End of modeling packet.',
    'End of forwarded notes.',
    'End of workbook paste.',
    'End of dictionary export.',
    'End of sketch pad.',
    'End of charter attachment.',
    'End of desk bundle.',
    'End of excerpt file.',
    'End of review packet.',
    'End of typed log.',
)

STATUSES = (
    'Packet status',
    'Mail status',
    'Sheet status',
    'Export status',
    'Sketch status',
    'Charter status',
    'Bundle status',
    'File status',
    'Review status',
    'Log status',
)

TITLE_LABELS = (
    'PROCESS TITLE',
    'TITLE LINE',
    'NAMED PROCESS',
    'HEADING',
    'SUBJECT LINE',
    'PROCESS NAME',
    'AREA NAME',
    'PROCESS LABEL',
    'NAME LINE',
    'WORK NAME',
)

TITLE_NOTES = (
    'The business process title is the next line, copied as written.',
    'Next line is the business process title, copied without change.',
    'Copy the next line as the business process title.',
    'The next line holds the business process title exactly.',
    'Business process title follows on the next line, unchanged.',
    'Use the next line verbatim as the business process title.',
    'The following line is the business process title.',
    'Business process title, exact, on the next line.',
    'Take the next line as the business process title.',
    'Exact business process title on the next line.',
)

COL_LABELS = (
    'ATTRIBUTE EXCERPT',
    'SHEET ATTRIBUTES',
    'DICTIONARY LINES',
    'METADATA LINES',
    'COLUMN BLOCK',
    'STORAGE BLOCK',
    'CATALOG BLOCK',
    'EXCERPT ROWS',
    'COLUMN LIST',
    'TABLE DUMP',
)

COL_NOTES = (
    'Attribute lines follow the excerpt order.',
    'Keep the attribute order as it appears here.',
    'Attribute blocks stay in this order.',
    'Attribute order below is the excerpt order.',
    'The attribute order matches the source excerpt.',
    'Leave the attributes in the order shown.',
    'Shown order is the excerpt order for attributes.',
    'Attributes stay in source order.',
    'This order is the order of the excerpt.',
    'Keep attributes in the printed order.',
)

REL_LABELS = (
    'LINK EXCERPT',
    'LINK MAP',
    'LINK LINES',
    'LINK BLOCK',
    'LINK LIST',
    'RELATION BLOCK',
    'REFERENCE BLOCK',
    'LINK ROWS',
    'LINK SET',
    'LINK DUMP',
)

REL_GLOSSES = (
    'Referenced table is the target. Holding table stores the link.',
    'The link targets the referenced table. The holding table keeps that link.',
    'Target of the link: referenced table. Stored on: holding table.',
    'Look up the referenced table as the target. The holding table carries the link.',
    'Referenced means the target table. Holding means the table that carries the link.',
    'A link names a referenced table and lives on a holding table.',
    'The referenced table is the target. The holding table is where the link is stored.',
    'Target table is called the referenced table. The table storing the link is the holding table.',
    'Referenced table: target. Holding table: where the link is kept.',
    'The holding table stores a link toward the referenced table.',
)

REL_NOTES = (
    'Link lines follow the excerpt order.',
    'Keep the link order as it appears here.',
    'Leave the link blocks in this order.',
    'Link order below is the excerpt order.',
    'The link order matches the source excerpt.',
    'Leave the links in the order shown.',
    'Shown order is the excerpt order for links.',
    'Links stay in source order.',
    'This order is the order of the link excerpt.',
    'Keep links in the printed order.',
)

STEP_LABELS = (
    'ACTIVITY EXCERPT',
    'SWIMLANE LOG',
    'FLOW LINES',
    'LANE LINES',
    'FLOW BLOCK',
    'STEP BLOCK',
    'MOVEMENT BLOCK',
    'EVENT ROWS',
    'EVENT LIST',
    'EVENT DUMP',
)

FLOW_NOTES = (
    'A smaller run number happens earlier.',
    'Lower run numbers come first when the flow is drawn.',
    'Draw the flow by increasing run number.',
    'The flow order follows the run number from low to high.',
    'Run number orders the flow, low before high.',
    'When drawing the flow, a low run number comes before a high one.',
    'Sort the flow by run number, low to high.',
    'The earlier activity is the one with the lower run number.',
    'Flow order uses the run number, smaller first.',
    'Place activities along the flow from a low run number to a high run number.',
)

STEP_NOTES = (
    'Activity lines follow the capture order.',
    'Keep the activity order as it was captured.',
    'Leave the activity blocks in capture order.',
    'Activity order below is the capture order.',
    'The activity order matches the capture log.',
    'Leave the activities in the order captured.',
    'Shown order is the capture order for activities.',
    'Activities stay in capture order.',
    'This order is the capture order.',
    'Keep activities in the printed capture order.',
)

LEGENDS = (
    'On each line the cells run @.',
    'Read each line as @.',
    'Cell order for a line is @.',
    'From left to right the cells are @.',
    'The line is arranged as @.',
    'Parse the line as @.',
    'Across the line the cells are @.',
    'Line contents, in order, are @.',
    'Each recorded line uses @.',
    'Order of cells on a line: @.',
)

BLOCK_NOTES = (
    'Each record is a block. A cell label is followed by its value.',
    'Records are stacked, and each cell puts its label before its value.',
    'A block holds one record. Labels precede values inside the block.',
    'Read a block as one record, with the label before the value.',
    'Blocks are records. Inside a block, the label comes before the value.',
    'Each block is one record and the label precedes the value.',
    'A record stands as a block of label and value lines.',
    'Inside each block the label comes first and the value follows.',
    'One block equals one record, label before value.',
    'The block lists a label and then the value for each cell.',
)

SEPS = (
    ' | ',
    ' ; ',
    ' / ',
    ' :: ',
    ' -- ',
    ' ~ ',
    ' // ',
    ' .. ',
    ' == ',
    ' @@ ',
)

MULTILINE = (True, False, True, False, True, False, True, False, True, False)

SECTION_ORDERS = (
    ('title', 'columns', 'rels', 'steps'),
    ('steps', 'rels', 'columns', 'title'),
    ('rels', 'steps', 'title', 'columns'),
    ('columns', 'title', 'steps', 'rels'),
    ('title', 'rels', 'columns', 'steps'),
    ('steps', 'title', 'rels', 'columns'),
    ('columns', 'steps', 'rels', 'title'),
    ('rels', 'columns', 'title', 'steps'),
    ('title', 'steps', 'rels', 'columns'),
    ('steps', 'columns', 'title', 'rels'),
)

COL_ORDERS = (
    ('table', 'column', 'type', 'key', 'null'),
    ('column', 'table', 'null', 'type', 'key'),
    ('type', 'key', 'null', 'column', 'table'),
    ('null', 'table', 'column', 'key', 'type'),
    ('key', 'type', 'table', 'null', 'column'),
    ('column', 'null', 'table', 'type', 'key'),
    ('table', 'type', 'key', 'column', 'null'),
    ('null', 'key', 'type', 'table', 'column'),
    ('type', 'column', 'null', 'key', 'table'),
    ('key', 'column', 'table', 'type', 'null'),
)

REL_ORDERS = (
    ('parent', 'child', 'uniq', 'null'),
    ('child', 'parent', 'null', 'uniq'),
    ('uniq', 'null', 'parent', 'child'),
    ('null', 'child', 'parent', 'uniq'),
    ('parent', 'uniq', 'child', 'null'),
    ('child', 'uniq', 'null', 'parent'),
    ('uniq', 'parent', 'child', 'null'),
    ('null', 'parent', 'uniq', 'child'),
    ('child', 'null', 'uniq', 'parent'),
    ('parent', 'null', 'uniq', 'child'),
)

STEP_ORDERS = (
    ('seq', 'name', 'lane'),
    ('name', 'lane', 'seq'),
    ('lane', 'seq', 'name'),
    ('seq', 'lane', 'name'),
    ('name', 'seq', 'lane'),
    ('lane', 'name', 'seq'),
    ('lane', 'seq', 'name'),
    ('seq', 'name', 'lane'),
    ('name', 'lane', 'seq'),
    ('seq', 'lane', 'name'),
)


def make_layouts():
    built = []
    for i in range(10):
        built.append({
            'intro': INTROS[i],
            'outro': OUTROS[i],
            'status': STATUSES[i],
            'title_label': TITLE_LABELS[i],
            'title_note': TITLE_NOTES[i],
            'col_label': COL_LABELS[i],
            'col_note': COL_NOTES[i],
            'rel_label': REL_LABELS[i],
            'rel_note': REL_NOTES[i],
            'rel_gloss': REL_GLOSSES[i],
            'step_label': STEP_LABELS[i],
            'step_note': STEP_NOTES[i],
            'flow_note': FLOW_NOTES[i],
            'order': SECTION_ORDERS[i],
            'col_order': COL_ORDERS[i],
            'rel_order': REL_ORDERS[i],
            'step_order': STEP_ORDERS[i],
            'sep': SEPS[i],
            'legend': LEGENDS[i],
            'block_note': BLOCK_NOTES[i],
            'multiline': MULTILINE[i],
        })
    return tuple(built)


LAYOUTS = make_layouts()


def render_rows(layout, order, words, parts_list):
    lines = []
    if layout['multiline']:
        lines.append(layout['block_note'])
        for parts in parts_list:
            for item in order:
                lines.append(words[item] + ' ' + parts[item])
            lines.append('end record')
    else:
        phrase = ', then '.join(words[item] for item in order)
        lines.append(layout['legend'].replace('@', phrase))
        for parts in parts_list:
            cells = [parts[item] for item in order]
            lines.append(layout['sep'].join(cells))
    return lines


def render(layout, case, stamp):
    columns = []
    for col in case['columns']:
        columns.append({
            'table': col['table_name'],
            'column': col['column_name'],
            'type': col['type_cue'],
            'key': col['key_cue'],
            'null': col['null_cue'],
        })
    rels = []
    for rel in case['relationships']:
        rels.append({
            'parent': rel['parent_table'],
            'child': rel['child_table'],
            'uniq': rel['uniq_cue'],
            'null': rel['null_cue'],
        })
    steps = []
    for step in case['process_steps']:
        steps.append({
            'seq': str(step['sequence_no']),
            'name': step['step_name'],
            'lane': step['lane'],
        })
    blocks = {
        'title': [
            layout['title_label'],
            layout['title_note'],
            case['process_name'],
        ],
        'columns': [layout['col_label'], layout['col_note']] + render_rows(
            layout, layout['col_order'], COL_WORDS, columns
        ),
        'rels': [layout['rel_label'], layout['rel_gloss'], layout['rel_note']] + render_rows(
            layout, layout['rel_order'], REL_WORDS, rels
        ),
        'steps': [layout['step_label'], layout['flow_note'], layout['step_note']] + render_rows(
            layout, layout['step_order'], STEP_WORDS, steps
        ),
    }
    lines = [layout['intro'], layout['status'] + ' ' + stamp, '']
    for name in layout['order']:
        lines.extend(blocks[name])
        lines.append('')
    lines.append(layout['outro'])
    return NL.join(lines)


def public_facts(case):
    columns = []
    for col in case['columns']:
        columns.append({
            'table_name': col['table_name'],
            'column_name': col['column_name'],
            'sql_type': col['sql_type'],
            'key_role': col['key_role'],
            'nullability': col['nullability'],
        })
    relationships = []
    for rel in case['relationships']:
        relationships.append({
            'parent_table': rel['parent_table'],
            'child_table': rel['child_table'],
            'fk_uniqueness': rel['fk_uniqueness'],
            'fk_nullability': rel['fk_nullability'],
        })
    steps = []
    for step in case['process_steps']:
        steps.append({
            'step_name': step['step_name'],
            'lane': step['lane'],
            'sequence_no': step['sequence_no'],
        })
    return {
        'process_name': case['process_name'],
        'columns': columns,
        'relationships': relationships,
        'process_steps': steps,
    }


def build_row(draw, index):
    spec = SPECS[index % len(SPECS)]
    layout = LAYOUTS[index % len(LAYOUTS)]
    columns = []
    for table_name, column_name, sql_type, key_role, nullability in spec['columns']:
        columns.append({
            'table_name': table_name,
            'column_name': column_name,
            'sql_type': sql_type,
            'key_role': key_role,
            'nullability': nullability,
            'type_cue': draw.pick(SQL_CUES[sql_type]),
            'key_cue': draw.pick(KEY_CUES[key_role]),
            'null_cue': draw.pick(NULL_CUES[nullability]),
        })
    relationships = []
    for parent_table, child_table, fk_uniqueness, fk_nullability in spec['rels']:
        relationships.append({
            'parent_table': parent_table,
            'child_table': child_table,
            'fk_uniqueness': fk_uniqueness,
            'fk_nullability': fk_nullability,
            'uniq_cue': draw.pick(UNIQ_CUES[fk_uniqueness]),
            'null_cue': draw.pick(NULL_CUES[fk_nullability]),
        })
    count = len(spec['steps'])
    numbers = draw.shuffle(SEQ_POOL)[:count]
    if spec['sorted']:
        numbers = sorted(numbers)
    elif numbers == sorted(numbers):
        numbers[0], numbers[1] = numbers[1], numbers[0]
    steps = []
    for pair, number in zip(spec['steps'], numbers):
        steps.append({
            'step_name': pair[0],
            'lane': pair[1],
            'sequence_no': number,
        })
    stamp = draw.pick(STAMPS)
    case = {
        'process_name': spec['process_name'],
        'columns': columns,
        'relationships': relationships,
        'process_steps': steps,
    }
    return {
        'id': f'v-t311-{index:02d}',
        'sample_no': 311,
        'input': render(layout, case, stamp),
        'facts': public_facts(case),
    }


def build_rows(seed, count):
    draw = Draw(seed)
    rows = []
    for index in range(count):
        rows.append(build_row(draw, index))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row))
        sys.stdout.write(NL)


if __name__ == '__main__':
    main()
