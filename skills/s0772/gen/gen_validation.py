'''Validation cases for pharmacy patient profile packets.'''

import argparse
import datetime
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 772

PROFILE_CUES = {
    'new_patient': ('Profile: NEW', 'NEW PATIENT'),
    'existing_patient': ('Profile: EXISTING', 'EXISTING PATIENT'),
}
ORDER_CUES = {
    'active_order': ('Status: ACTIVE', 'active order'),
    'discontinued_by_prescriber': ('D/C by prescriber', 'discontinued by prescriber'),
}
ENTRY_CUES = {
    'listed': ('In profile', 'already on profile'),
    'not_listed': ('Missing from profile', 'not yet on profile'),
}

FIELD_NAMES = ['rx', 'drug', 'cls', 'last', 'days', 'order', 'entry']
SECTION_NAMES = ['head', 'action', 'name', 'date', 'cue', 'allergies', 'meds', 'close']
LETTERS = 'ABCDEF'
DAY_CHOICES = (7, 10, 14, 21, 28, 30, 60, 90)
MATCH_CLASSES = {'Penicillin', 'NSAID', 'Sulfa', 'Cephalosporin'}
BASE = datetime.date(2026, 1, 15)

ALLERGIES = [
    'Penicillin', 'NSAID', 'Latex', 'Sulfa', 'Codeine', 'Aspirin', 'Iodine',
    'Peanut', 'Morphine', 'Cephalosporin', 'Erythromycin', 'Shellfish',
]
FIRST = [
    'Helen', 'Marcus', 'Priya', 'Calvin', 'Naomi', 'Edith', 'Roland', 'Celeste',
    'Harvey', 'Ingrid', 'Pablo', 'Ruth', 'Leonard', 'Camille', 'Otto', 'Fern',
    'Silas', 'Adele', 'Walter', 'June',
]
MIDDLE = ['James', 'Louise', 'Kim', 'Anne', 'Paul', 'Cole', 'Marie', 'Dean', 'Blake', 'Ruth']
LAST = [
    'Pell', 'Crowe', 'Hartman', 'Okonkwo', 'Briggs', 'Voss', 'Langley', 'Petrov',
    'Shah', 'Nguyen', 'Callahan', 'Duarte', 'Feldman', 'Iqbal', 'Navarro', 'Cho',
    'Bergstrom', 'Almeida', 'Kowalski', 'Elwood',
]
PRESCRIBERS = [
    'Dr. Patrice Holm', 'Dr. Neil Okada', 'Dr. Sandra Guill', 'Dr. Evan Brooks',
    'Dr. Lila Chen', 'Dr. Marc Dalloway', 'Dr. Hope Kirsch', 'Dr. Tomas Ribeiro',
    'Dr. Caleb Frost', 'Dr. Nina Yen',
]
SLIPS = [
    'amber', 'birch', 'cedar', 'daisy', 'elm', 'fern', 'grove', 'hazel', 'iris',
    'juniper', 'kelp', 'laurel', 'maple', 'north', 'olive', 'pine', 'quill',
    'rowan', 'sage', 'thyme',
]
DRUGS = [
    ('Amoxicillin 500 mg capsule', 'Penicillin'),
    ('Lisinopril 10 mg tablet', 'ACE inhibitor'),
    ('Ibuprofen 600 mg tablet', 'NSAID'),
    ('Metformin 500 mg tablet', 'Biguanide'),
    ('Atorvastatin 20 mg tablet', 'Statin'),
    ('Levothyroxine 75 mcg tablet', 'Thyroid hormone'),
    ('Amlodipine 5 mg tablet', 'Calcium channel blocker'),
    ('Omeprazole 20 mg capsule', 'Proton pump inhibitor'),
    ('Sertraline 50 mg tablet', 'SSRI'),
    ('Warfarin 5 mg tablet', 'Anticoagulant'),
    ('Albuterol 90 mcg inhaler', 'Bronchodilator'),
    ('Gabapentin 300 mg capsule', 'Anticonvulsant'),
    ('Hydrochlorothiazide 25 mg tablet', 'Thiazide diuretic'),
    ('Losartan 50 mg tablet', 'ARB'),
    ('Metoprolol tartrate 50 mg tablet', 'Beta blocker'),
    ('Prednisone 20 mg tablet', 'Corticosteroid'),
    ('Azithromycin 250 mg tablet', 'Macrolide'),
    ('Ciprofloxacin 500 mg tablet', 'Fluoroquinolone'),
    ('Clopidogrel 75 mg tablet', 'Antiplatelet'),
    ('Furosemide 40 mg tablet', 'Loop diuretic'),
    ('Pantoprazole 40 mg tablet', 'Proton pump inhibitor'),
    ('Duloxetine 60 mg capsule', 'SNRI'),
    ('Montelukast 10 mg tablet', 'Leukotriene receptor antagonist'),
    ('Trazodone 100 mg tablet', 'Antidepressant'),
    ('Cephalexin 500 mg capsule', 'Cephalosporin'),
    ('Naproxen 500 mg tablet', 'NSAID'),
    ('Enalapril 5 mg tablet', 'ACE inhibitor'),
    ('Simvastatin 40 mg tablet', 'Statin'),
    ('Sulfamethoxazole 800 mg tablet', 'Sulfa'),
    ('Aspirin 81 mg tablet', 'NSAID'),
]
HEADER_WORDS = [
    {
        'rx': 'Rx', 'drug': 'Medication', 'cls': 'Class', 'last': 'Last fill',
        'days': 'Days', 'order': 'Prescriber order', 'entry': 'Jacket note',
    },
    {
        'rx': 'Number', 'drug': 'Drug and strength', 'cls': 'Therapy class',
        'last': 'Filled on', 'days': 'Supply', 'order': 'Order state', 'entry': 'File note',
    },
    {
        'rx': 'Script', 'drug': 'Product', 'cls': 'Group', 'last': 'Recent fill',
        'days': 'Day count', 'order': 'Current order', 'entry': 'Jacket standing',
    },
]
ESTABLISH = [
    'Open the jacket: establish a patient profile and record the list of medications taken by this individual patient.',
    'Mail desk: establish a patient profile from this packet and attach the list of medications taken by this individual patient.',
    'Claims desk: establish a patient profile from the download, including the list of medications taken by this individual patient.',
    'Clinic letter: establish a patient profile for this individual patient and capture the list of medications taken.',
    'Night queue: establish a patient profile and post the list of medications taken by this individual patient.',
    'Incoming resident: establish a patient profile and the list of medications taken by this individual patient.',
    'Transfer in: establish a patient profile at this store and copy the list of medications taken by this individual patient.',
    'First visit audit: establish a patient profile and the list of medications taken by this individual patient.',
    'Window drop off: establish a patient profile and enter the list of medications taken by this individual patient.',
    'First pack: establish a patient profile and check the list of medications taken by this individual patient.',
]
MAINTAIN = [
    'Shelf jacket: maintain the patient profile, including the list of medications taken by this individual patient.',
    'Mail desk: maintain the patient profile and reconcile the list of medications taken by this individual patient.',
    'Claims desk: maintain the patient profile from the download, including the list of medications taken by this individual patient.',
    'Clinic letter: maintain the patient profile for this individual patient and refresh the list of medications taken.',
    'Night queue: maintain the patient profile and correct the list of medications taken by this individual patient.',
    'Monthly cycle: maintain the patient profile and the list of medications taken by this individual patient.',
    'Transfer update: maintain the patient profile at this store and revise the list of medications taken by this individual patient.',
    'Audit pull: maintain the patient profile and the list of medications taken by this individual patient.',
    'Window refill: maintain the patient profile and correct the list of medications taken by this individual patient.',
    'Repack: maintain the patient profile and recheck the list of medications taken by this individual patient.',
]
SCENARIOS = [
    {'status': 'new_patient', 'nmeds': 2, 'disc': (), 'listed': (), 'nkda': False, 'match': True, 'days1': False, 'nall': 1, 'same_day': False},
    {'status': 'existing_patient', 'nmeds': 2, 'disc': (), 'listed': (0, 1), 'nkda': True, 'match': False, 'days1': False, 'nall': 0, 'same_day': True},
    {'status': 'new_patient', 'nmeds': 4, 'disc': (3,), 'listed': (), 'nkda': False, 'match': False, 'days1': True, 'nall': 3, 'same_day': False},
    {'status': 'existing_patient', 'nmeds': 5, 'disc': (4,), 'listed': (0, 1, 2), 'nkda': False, 'match': True, 'days1': False, 'nall': 2, 'same_day': False},
    {'status': 'new_patient', 'nmeds': 3, 'disc': (1,), 'listed': (), 'nkda': True, 'match': False, 'days1': False, 'nall': 0, 'same_day': False},
    {'status': 'existing_patient', 'nmeds': 3, 'disc': (1,), 'listed': (0, 1), 'nkda': False, 'match': True, 'days1': True, 'nall': 1, 'same_day': False},
    {'status': 'new_patient', 'nmeds': 6, 'disc': (2, 5), 'listed': (), 'nkda': False, 'match': True, 'days1': False, 'nall': 2, 'same_day': False},
    {'status': 'existing_patient', 'nmeds': 4, 'disc': (0, 3), 'listed': (0, 2), 'nkda': False, 'match': False, 'days1': False, 'nall': 3, 'same_day': False},
    {'status': 'new_patient', 'nmeds': 5, 'disc': (0, 4), 'listed': (), 'nkda': False, 'match': False, 'days1': False, 'nall': 4, 'same_day': False},
    {'status': 'existing_patient', 'nmeds': 6, 'disc': (1, 4), 'listed': (0, 1, 3), 'nkda': False, 'match': False, 'days1': False, 'nall': 2, 'same_day': False},
]


def _lh(*lines):
    return NL.join(lines)


SPECS = [
    {
        'letterhead': _lh('North Harbor Community Pharmacy', 'Oak Street profile desk'),
        'name_label': 'Name on the card',
        'date_label': 'Packet run',
        'cue_label': 'Registration flag',
        'allergy_label': 'Allergy line',
        'med_intro': 'Fills to post, top to bottom',
        'fmt': 'table',
        'sep': ' | ',
        'headers': 0,
        'order': ['rx', 'drug', 'cls', 'last', 'days', 'order', 'entry'],
        'sections': ['head', 'action', 'name', 'date', 'cue', 'allergies', 'meds', 'close'],
        'close': 'Compare each class with the allergy line, then file the jacket before the counter closes. Stopped therapy stays on this list so the jacket shows what the prescriber ended. This packet is only for the person named above.',
    },
    {
        'letterhead': _lh('Bayview Mail Service Pharmacy', 'Profile tote desk'),
        'name_label': 'Person named on the shipment',
        'date_label': 'Batch work date',
        'cue_label': 'File stamp',
        'allergy_label': 'Sensitivities recorded on the jacket',
        'med_intro': 'Medications taken, in jacket order',
        'fmt': 'blocks',
        'sep': ' | ',
        'headers': 0,
        'order': ['drug', 'cls', 'rx', 'days', 'last', 'entry', 'order'],
        'sections': ['head', 'action', 'meds', 'allergies', 'close', 'name', 'date', 'cue'],
        'close': 'Match the jacket to the shipment before the tote leaves the dock. Copy sensitivities in the printed order. Do not open a jacket for a relative who shares part of the name.',
    },
    {
        'letterhead': _lh('Red Cedar Pharmacy', 'Claims and profile download'),
        'name_label': 'Cardholder',
        'date_label': 'Download date',
        'cue_label': 'Jacket flag',
        'allergy_label': 'Allergy field from the header record',
        'med_intro': 'Medication rows from the switch download',
        'fmt': 'prose',
        'sep': ' | ',
        'headers': 1,
        'order': ['days', 'entry', 'order', 'last', 'cls', 'drug', 'rx'],
        'sections': ['head', 'cue', 'date', 'name', 'action', 'allergies', 'close', 'meds'],
        'close': 'The switch file is the source for the jacket. Read the header record, then each medication row underneath it. Leave stopped therapy in place so the list is complete.',
    },
    {
        'letterhead': _lh('Riverside Outpatient Pharmacy', 'Med reconciliation letters'),
        'name_label': 'Patient printed on the bottle',
        'date_label': 'Letter date',
        'cue_label': 'Profile line on the chart',
        'allergy_label': 'Sensitivities copied from the chart',
        'med_intro': 'Medications taken, as stated in the letter',
        'fmt': 'table',
        'sep': ' :: ',
        'headers': 1,
        'order': ['entry', 'drug', 'days', 'cls', 'rx', 'order', 'last'],
        'sections': ['head', 'name', 'allergies', 'action', 'meds', 'date', 'cue', 'close'],
        'close': 'The letter stands in for the chart when the clinic is closed. Post every medication row, including therapy the prescriber has ended, so the jacket matches the letter.',
    },
    {
        'letterhead': _lh('Hollis Corner Drug', 'Night profile queue'),
        'name_label': 'Footer name block',
        'date_label': 'List prepared',
        'cue_label': 'Shelf flag',
        'allergy_label': 'Allergy entries, print order',
        'med_intro': 'Fill register, read down the page',
        'fmt': 'blocks',
        'sep': ' | ',
        'headers': 2,
        'order': ['last', 'rx', 'entry', 'drug', 'order', 'days', 'cls'],
        'sections': ['meds', 'allergies', 'head', 'action', 'close', 'cue', 'date', 'name'],
        'close': 'The night tech files this queue before opening. Read the register from top to bottom and keep ended therapy visible on the list.',
    },
    {
        'letterhead': _lh('Linden Long Term Care Pharmacy', 'Monthly cycle jackets'),
        'name_label': 'Resident',
        'date_label': 'Cycle date',
        'cue_label': 'Census flag',
        'allergy_label': 'Allergy band',
        'med_intro': 'Medications taken for this cycle',
        'fmt': 'prose',
        'sep': ' | ',
        'headers': 2,
        'order': ['cls', 'drug', 'order', 'entry', 'days', 'rx', 'last'],
        'sections': ['head', 'action', 'cue', 'name', 'close', 'meds', 'date', 'allergies'],
        'close': 'Cycle fill uses this jacket for the coming month. The allergy band is the source for sensitivities. Keep ended therapy on the list for the nurse.',
    },
    {
        'letterhead': _lh('Maple and Third Pharmacy', 'Transfer window'),
        'name_label': 'Person transferring in',
        'date_label': 'Transfer date',
        'cue_label': 'Receiving flag',
        'allergy_label': 'Allergies sent with the transfer',
        'med_intro': 'Medications taken, enclosed with the transfer',
        'fmt': 'table',
        'sep': ' / ',
        'headers': 2,
        'order': ['order', 'last', 'drug', 'rx', 'entry', 'cls', 'days'],
        'sections': ['head', 'date', 'cue', 'action', 'name', 'meds', 'close', 'allergies'],
        'close': 'Receiving uses this cover when a person moves from another store. Post the enclosed medications and keep ended therapy on the list.',
    },
    {
        'letterhead': _lh('South Depot Pharmacy', 'Profile audit bench'),
        'name_label': 'Subject of the audit',
        'date_label': 'Worksheet date',
        'cue_label': 'Audit flag',
        'allergy_label': 'Allergy row on the audit sheet',
        'med_intro': 'Medications taken, audit sample order',
        'fmt': 'blocks',
        'sep': ' | ',
        'headers': 1,
        'order': ['drug', 'days', 'cls', 'entry', 'last', 'order', 'rx'],
        'sections': ['allergies', 'head', 'name', 'action', 'date', 'meds', 'cue', 'close'],
        'close': 'The audit bench checks jackets pulled from the shelf. Read the worksheet as printed and keep ended therapy on the list.',
    },
    {
        'letterhead': _lh('Carter Family Pharmacy', 'Drop off window'),
        'name_label': 'Window ticket for',
        'date_label': 'Drop-off date',
        'cue_label': 'Ticket flag',
        'allergy_label': 'Allergies told at the window',
        'med_intro': 'Medications taken, as written on the ticket',
        'fmt': 'prose',
        'sep': ' | ',
        'headers': 0,
        'order': ['rx', 'entry', 'days', 'order', 'drug', 'last', 'cls'],
        'sections': ['head', 'action', 'close', 'name', 'allergies', 'cue', 'date', 'meds'],
        'close': 'The window clerk typed this ticket during drop off. File it on the jacket and keep ended therapy visible.',
    },
    {
        'letterhead': _lh('West Ridge Pharmacy', 'Blister pack cell'),
        'name_label': 'Pack cell patient',
        'date_label': 'Cell run date',
        'cue_label': 'Cell flag',
        'allergy_label': 'Allergies on the pack ticket',
        'med_intro': 'Medications taken, pack order',
        'fmt': 'table',
        'sep': ' ; ',
        'headers': 0,
        'order': ['cls', 'last', 'entry', 'days', 'rx', 'drug', 'order'],
        'sections': ['head', 'meds', 'action', 'allergies', 'name', 'close', 'date', 'cue'],
        'close': 'The pack cell reads this ticket while filling the card. Check the allergy line before sealing the pack and keep ended therapy on the list.',
    },
]


def fail(msg):
    raise SystemExit('gen_validation: ' + msg)


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        seed = self.seed
        n = self.n
        self.n += 1
        return hashlib.sha256(f"{seed}-{n}".encode()).digest()

    def num(self, lo, hi):
        raw = int.from_bytes(self.take()[:4], 'big')
        return lo + raw % (hi - lo + 1)

    def pick(self, seq):
        return seq[self.num(0, len(seq) - 1)]


def bounded(text, snippet):
    if not snippet:
        return False
    start = 0
    size = len(snippet)
    while True:
        at = text.find(snippet, start)
        if at < 0:
            return False
        before_ok = at == 0 or (not text[at - 1].isalnum())
        end = at + size
        after_ok = end == len(text) or (not text[end].isalnum())
        if before_ok and after_ok:
            return True
        start = at + 1


def no_digits(label, text):
    for ch in text:
        if ch.isdigit():
            fail('digit in ' + label)


def check_specs():
    if len(SPECS) != 10 or len(ESTABLISH) != 10 or len(MAINTAIN) != 10 or len(SCENARIOS) != 10:
        fail('spec len')
    if len(HEADER_WORDS) != 3:
        fail('header sets')
    for words in HEADER_WORDS:
        if sorted(words) != sorted(FIELD_NAMES):
            fail('headers')
        no_digits('header', ' '.join(words.values()))
    for spec in SPECS:
        if sorted(spec['sections']) != sorted(SECTION_NAMES) or len(spec['sections']) != len(SECTION_NAMES):
            fail('sections')
        if sorted(spec['order']) != sorted(FIELD_NAMES) or len(spec['order']) != len(FIELD_NAMES):
            fail('order')
        if spec['fmt'] not in ('table', 'blocks', 'prose'):
            fail('fmt')
        if spec['headers'] not in (0, 1, 2):
            fail('header index')
        no_digits('static', spec['letterhead'] + spec['name_label'] + spec['date_label'] + spec['cue_label'] + spec['allergy_label'] + spec['med_intro'] + spec['close'] + spec['sep'])
    for line in ESTABLISH + MAINTAIN:
        no_digits('action', line)
        if 'list of medications taken' not in line or 'individual patient' not in line:
            fail('action coverage')
    for line in ESTABLISH:
        if 'establish a patient profile' not in line or 'maintain the patient profile' in line:
            fail('establish wording')
    for line in MAINTAIN:
        if 'maintain the patient profile' not in line or 'establish a patient profile' in line:
            fail('maintain wording')
    for sc in SCENARIOS:
        if sc['nmeds'] < 2 or sc['nmeds'] > 6:
            fail('nmeds')
        for index in sc['disc'] + sc['listed']:
            if index < 0 or index >= sc['nmeds']:
                fail('index')
        if sc['nkda'] and (sc['match'] or sc['nall'] != 0):
            fail('nkda')
        if (not sc['nkda']) and sc['nall'] < 1:
            fail('nall')
        if sc['status'] not in PROFILE_CUES:
            fail('scenario status')
    for group in (PROFILE_CUES, ORDER_CUES, ENTRY_CUES):
        for cues in group.values():
            if len(cues) < 2:
                fail('cues')
            for cue in cues:
                no_digits('cue', cue)


def choose_drugs(bag, scenario):
    order = sorted(range(len(DRUGS)), key=lambda i: bag.take())
    if scenario['match']:
        first = None
        for index in order:
            if DRUGS[index][1] in MATCH_CLASSES:
                first = index
                break
        if first is None:
            fail('match drug')
        picked = [first]
        for index in order:
            if index == first:
                continue
            picked.append(index)
            if len(picked) == scenario['nmeds']:
                break
    else:
        picked = list(order[:scenario['nmeds']])
    if len(picked) != scenario['nmeds']:
        fail('drugs')
    return [DRUGS[index] for index in picked]


def choose_allergies(bag, scenario, drugs):
    if scenario['nkda']:
        return ['NKDA']
    chosen = []
    if scenario['match']:
        chosen.append(drugs[0][1])
    banned = set(chosen)
    if not scenario['match']:
        for drug, cls in drugs:
            banned.add(cls)
            for allergy in ALLERGIES:
                if allergy == cls or bounded(drug, allergy):
                    banned.add(allergy)
    pool = [allergy for allergy in ALLERGIES if allergy not in banned]
    need = scenario['nall'] - len(chosen)
    if need < 0 or need > len(pool):
        fail('allergy need')
    if need:
        order = sorted(range(len(pool)), key=lambda i: bag.take())
        for pos in order[:need]:
            chosen.append(pool[pos])
    if len(chosen) != scenario['nall']:
        fail('allergy count')
    for allergy in chosen:
        if allergy.strip() == '':
            fail('blank allergy')
    return chosen


def person_name(bag, used, two_part):
    for _ in range(80):
        first = bag.pick(FIRST)
        last = bag.pick(LAST)
        if two_part:
            name = first + ' ' + last
        else:
            middle = bag.pick(MIDDLE)
            if middle == first or middle == last:
                continue
            name = first + ' ' + middle + ' ' + last
        if name not in used:
            used.add(name)
            return name
    fail('name')


def next_rx(bag, used_rx):
    for _ in range(30):
        number = bag.num(200000, 899999)
        rx = 'RX-' + str(number)
        if rx not in used_rx:
            used_rx.add(rx)
            return rx
    fail('rx')


def phrase(med, key):
    if key == 'days':
        return med['days'] + ' days'
    if key == 'cls':
        return 'class ' + med['cls']
    if key == 'last':
        return 'last fill ' + med['last']
    if key in ('rx', 'drug', 'order', 'entry'):
        return med[key]
    fail('phrase')


def block_line(med, key):
    if key == 'days':
        return 'Days ' + med['days']
    if key == 'cls':
        return 'Class ' + med['cls']
    if key == 'last':
        return 'Last fill ' + med['last']
    if key == 'drug':
        return 'Medication ' + med['drug']
    if key == 'rx':
        return 'Rx ' + med['rx']
    if key == 'order':
        return 'Prescriber order ' + med['order']
    if key == 'entry':
        return 'Jacket note ' + med['entry']
    fail('block')


def format_meds(spec, meds):
    order = spec['order']
    if spec['fmt'] == 'table':
        headers = HEADER_WORDS[spec['headers']]
        rows = [spec['sep'].join(headers[key] for key in order)]
        for med in meds:
            rows.append(spec['sep'].join(med[key] for key in order))
        return NL.join(rows)
    if spec['fmt'] == 'blocks':
        chunks = []
        for pos, med in enumerate(meds):
            lines = ['Item ' + LETTERS[pos]]
            for key in order:
                lines.append(block_line(med, key))
            chunks.append(NL.join(lines))
        return (NL + NL).join(chunks)
    if spec['fmt'] == 'prose':
        lines = []
        for pos, med in enumerate(meds):
            bits = [phrase(med, key) for key in order]
            lines.append('Item ' + LETTERS[pos] + ': ' + '; '.join(bits) + '.')
        return NL.join(lines)
    fail('fmt')


def render(spec, ctx):
    head = spec['letterhead'] + NL + ctx['slip'] + NL + 'Prescriber on the hard copy: ' + ctx['prescriber']
    parts = {
        'head': head,
        'action': ctx['action'],
        'name': spec['name_label'] + NL + ctx['name'],
        'date': spec['date_label'] + NL + ctx['date'],
        'cue': spec['cue_label'] + NL + ctx['cue'],
        'allergies': spec['allergy_label'] + NL + ctx['allergies'],
        'meds': spec['med_intro'] + NL + format_meds(spec, ctx['meds']),
        'close': spec['close'],
    }
    return (NL + NL).join(parts[name] for name in spec['sections'])


def is_iso(value):
    if len(value) != 10 or value[4] != '-' or value[7] != '-':
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def build_one(bag, index, scenario, spec, template, used_names, used_rx):
    status = scenario['status']
    name = person_name(bag, used_names, index % 3 == 0)
    prescriber = bag.pick(PRESCRIBERS)
    drugs = choose_drugs(bag, scenario)
    as_of = BASE + datetime.timedelta(days=bag.num(0, 320))
    as_of_s = as_of.isoformat()
    profile_cue = PROFILE_CUES[status][(index // 2) % 2]
    action = ESTABLISH[template] if status == 'new_patient' else MAINTAIN[template]
    slip = 'Internal slip ' + SLIPS[index % len(SLIPS)] + ' ' + SLIPS[(index * 5 + 3) % len(SLIPS)]
    render_meds = []
    prescriptions = []
    order_cues = []
    entry_cues = []
    for med_i, (drug, cls) in enumerate(drugs):
        discontinued = med_i in scenario['disc']
        order_status = 'discontinued_by_prescriber' if discontinued else 'active_order'
        if status == 'new_patient':
            entry_status = 'not_listed'
        elif med_i in scenario['listed']:
            entry_status = 'listed'
        else:
            entry_status = 'not_listed'
        if scenario['days1'] and med_i == 0:
            days = 1
        else:
            days = bag.pick(DAY_CHOICES)
        if discontinued:
            delta = bag.num(120, 400)
        elif scenario['same_day'] and med_i == 0:
            delta = 0
        else:
            delta = bag.num(1, 40)
        filled = as_of - datetime.timedelta(days=delta)
        order_cue = ORDER_CUES[order_status][(index + med_i) % 2]
        entry_cue = ENTRY_CUES[entry_status][(index + med_i + 1) % 2]
        rx_number = next_rx(bag, used_rx)
        render_meds.append({
            'rx': rx_number,
            'drug': drug,
            'cls': cls,
            'last': filled.isoformat(),
            'days': str(days),
            'order': order_cue,
            'entry': entry_cue,
        })
        prescriptions.append({
            'rx_number': rx_number,
            'drug': drug,
            'drug_class': cls,
            'last_fill_date': filled.isoformat(),
            'days_supply': days,
            'order_status': order_status,
            'profile_entry': entry_status,
        })
        order_cues.append(order_cue)
        entry_cues.append(entry_cue)
    allergies = choose_allergies(bag, scenario, drugs)
    ctx = {
        'slip': slip,
        'prescriber': prescriber,
        'action': action,
        'name': name,
        'date': as_of_s,
        'cue': profile_cue,
        'allergies': ', '.join(allergies),
        'meds': render_meds,
    }
    text = render(spec, ctx)
    facts = {
        'patient_name': name,
        'profile_status': status,
        'as_of_date': as_of_s,
        'allergies': allergies,
        'prescriptions': prescriptions,
    }
    row = {
        'id': 'v-t' + str(SAMPLE_NO) + '-' + str(index).zfill(2),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }
    meta = {
        'profile_cue': profile_cue,
        'order_cues': order_cues,
        'entry_cues': entry_cues,
    }
    verify_one(row, meta)
    return row


def verify_one(row, meta):
    text = row['input']
    facts = row['facts']
    if list(row.keys()) != ['id', 'sample_no', 'input', 'facts']:
        fail('row keys')
    if list(facts.keys()) != ['patient_name', 'profile_status', 'as_of_date', 'allergies', 'prescriptions']:
        fail('fact keys')
    name = facts['patient_name']
    status = facts['profile_status']
    if type(name) is not str or name.strip() == '' or not bounded(text, name):
        fail('patient')
    if type(facts['as_of_date']) is not str or not is_iso(facts['as_of_date']) or not bounded(text, facts['as_of_date']):
        fail('as of')
    if not bounded(text, meta['profile_cue']):
        fail('profile cue')
    for value, cues in PROFILE_CUES.items():
        for cue in cues:
            if cue == meta['profile_cue']:
                continue
            if cue in text:
                fail('extra profile cue')
    if status == 'new_patient':
        if 'establish a patient profile' not in text or 'maintain the patient profile' in text:
            fail('establish row')
    else:
        if 'maintain the patient profile' not in text or 'establish a patient profile' in text:
            fail('maintain row')
    if 'list of medications taken' not in text or 'individual patient' not in text:
        fail('list wording')
    allergies = facts['allergies']
    if type(allergies) is not list or len(allergies) < 1:
        fail('allergies')
    joined = ', '.join(allergies)
    if joined not in text:
        fail('allergy line')
    for allergy in allergies:
        if type(allergy) is not str or allergy.strip() == '' or not bounded(text, allergy):
            fail('allergy')
    rxs = facts['prescriptions']
    if type(rxs) is not list or len(rxs) < 2 or len(rxs) > 6:
        fail('rx count')
    if len(rxs) != len(meta['order_cues']) or len(rxs) != len(meta['entry_cues']):
        fail('cue count')
    pos = 0
    snippets = [facts['as_of_date']]
    as_of = datetime.date.fromisoformat(facts['as_of_date'])
    for med_i, rx in enumerate(rxs):
        if list(rx.keys()) != ['rx_number', 'drug', 'drug_class', 'last_fill_date', 'days_supply', 'order_status', 'profile_entry']:
            fail('rx keys')
        for key in ('rx_number', 'drug', 'drug_class', 'last_fill_date'):
            if type(rx[key]) is not str or rx[key].strip() == '':
                fail('rx string')
        if not is_iso(rx['last_fill_date']):
            fail('fill date')
        filled = datetime.date.fromisoformat(rx['last_fill_date'])
        if filled > as_of:
            fail('future fill')
        if type(rx['days_supply']) is not int or rx['days_supply'] < 1:
            fail('days')
        if rx['order_status'] not in ORDER_CUES or rx['profile_entry'] not in ENTRY_CUES:
            fail('enum')
        if status == 'new_patient' and rx['profile_entry'] != 'not_listed':
            fail('new entry')
        for key in ('rx_number', 'drug', 'drug_class', 'last_fill_date'):
            if not bounded(text, rx[key]):
                fail('missing ' + key)
        if not bounded(text, meta['order_cues'][med_i]) or not bounded(text, meta['entry_cues'][med_i]):
            fail('med cue')
        if ORDER_CUES[rx['order_status']][0] != meta['order_cues'][med_i] and ORDER_CUES[rx['order_status']][1] != meta['order_cues'][med_i]:
            fail('order cue map')
        if ENTRY_CUES[rx['profile_entry']][0] != meta['entry_cues'][med_i] and ENTRY_CUES[rx['profile_entry']][1] != meta['entry_cues'][med_i]:
            fail('entry cue map')
        at = text.find(rx['rx_number'], pos)
        if at < 0:
            fail('rx order')
        pos = at + len(rx['rx_number'])
        snippets.append(rx['rx_number'])
        snippets.append(rx['drug'])
        snippets.append(rx['last_fill_date'])
    stripped = text
    for snippet in sorted(set(snippets), key=len, reverse=True):
        stripped = stripped.replace(snippet, ' ')
    for rx in rxs:
        if not bounded(stripped, str(rx['days_supply'])):
            fail('days hidden')
    for banned in ('new_patient', 'existing_patient', 'active_order', 'discontinued_by_prescriber', 'not_listed', 'days_supply', 'drug_class', 'as_of_date', 'patient_name', 'profile_status', 'profile_entry', 'order_status'):
        if banned in text:
            fail('schema leak')
    if len(text) < 400:
        fail('short')


def wording_key(text):
    out = []
    digit = False
    for ch in text:
        if ch.isdigit():
            if not digit:
                out.append('0')
            digit = True
        else:
            out.append(ch)
            digit = False
    return ' '.join(''.join(out).split())


def check_rows(rows, per_task):
    if len(rows) != per_task:
        fail('count')
    seen_input = set()
    seen_id = set()
    wording = {}
    statuses = set()
    orders = set()
    entries = set()
    for row in rows:
        if row['sample_no'] != SAMPLE_NO:
            fail('sample')
        rid = row['id']
        if rid in seen_id:
            fail('dup id')
        seen_id.add(rid)
        if not rid.startswith('v-'):
            fail('id prefix')
        body = rid[2:]
        if not (1 <= len(body) <= 40):
            fail('id len')
        for ch in body:
            if not (ch.isalnum() or ch == '-'):
                fail('id char')
        folded = ' '.join(row['input'].lower().split())
        if folded in seen_input:
            fail('dup input')
        seen_input.add(folded)
        key = wording_key(row['input'])
        wording[key] = wording.get(key, 0) + 1
        statuses.add(row['facts']['profile_status'])
        for rx in row['facts']['prescriptions']:
            orders.add(rx['order_status'])
            entries.add(rx['profile_entry'])
    if per_task >= 2:
        if len(statuses) < 2 or len(orders) < 2 or len(entries) < 2:
            fail('enum coverage')
        limit = per_task / 2
        for count in wording.values():
            if count > limit:
                fail('wording')


def build_rows(seed, per_task):
    check_specs()
    bag = Bag(seed)
    shift = bag.num(0, 9)
    used_names = set()
    used_rx = set()
    rows = []
    for index in range(per_task):
        scenario = SCENARIOS[index % len(SCENARIOS)]
        template = (index + shift) % len(SPECS)
        rows.append(build_one(bag, index, scenario, SPECS[template], template, used_names, used_rx))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 1:
        return 0
    rows = build_rows(args.seed, args.per_task)
    check_rows(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
