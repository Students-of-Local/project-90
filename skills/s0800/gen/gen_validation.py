# Blind validation rows for neurodiagnostic report submission, family s0800.
import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 800

STUDY_ORDER = ['eeg', 'nerve_conduction', 'evoked_potential', 'sleep_study']
DELIVERY_ORDER = ['portal', 'fax']
CRITICAL_ORDER = ['yes', 'no']

STUDY_CUES = {
    'eeg': ['EEG', 'electroencephalogram'],
    'nerve_conduction': ['nerve conduction', 'NCS/EMG', 'EMG'],
    'evoked_potential': ['evoked potential', 'SSEP', 'BAEP', 'VEP'],
    'sleep_study': ['polysomnography', 'PSG', 'sleep study'],
}
DELIVERY_CUES = {
    'portal': ['Send report by: portal', 'EHR inbox'],
    'fax': ['Send report by: fax', 'fax to office'],
}
CRITICAL_CUES = {
    'yes': ['Critical finding: yes', 'critical finding present'],
    'no': ['Critical finding: no', 'no critical finding'],
}

FACT_KEYS = [
    'study_type',
    'patient_id',
    'physician',
    'delivery_preference',
    'critical_finding',
    'findings',
]
ITEM_KEYS = ['parameter', 'value', 'low', 'high']
SECTION_KEYS = [
    'head',
    'intro',
    'physician',
    'delivery',
    'patient',
    'findings',
    'study',
    'critical',
    'middle',
    'close',
]

# name, low tenths, high tenths, integer display, allow negative, cap tenths
CATALOGS = {
    'eeg': [
        ('Posterior dominant rhythm (Hz)', 80, 120, False, False, None),
        ('Beta activity (uV)', 50, 250, False, False, None),
        ('Theta amplitude (uV)', 10, 60, False, False, None),
        ('Delta amplitude (uV)', 5, 40, False, False, None),
        ('Spike frequency (per min)', 0, 40, True, False, None),
        ('Photic driving (Hz)', 50, 200, False, False, None),
        ('Baseline offset (uV)', -20, 20, False, True, None),
    ],
    'nerve_conduction': [
        ('Median motor distal latency (ms)', 30, 45, False, False, None),
        ('Median motor amplitude (mV)', 40, 150, False, False, None),
        ('Ulnar F-wave latency (ms)', 240, 320, False, False, None),
        ('Sural sensory amplitude (uV)', 50, 200, False, False, None),
        ('Peroneal conduction velocity (m/s)', 400, 600, True, False, None),
        ('Tibial distal latency (ms)', 30, 60, False, False, None),
    ],
    'evoked_potential': [
        ('Tibial cortical latency (ms)', 380, 480, False, False, None),
        ('Pattern reversal latency (ms)', 900, 1150, False, False, None),
        ('Brainstem wave five latency (ms)', 50, 62, False, False, None),
        ('Brainstem interpeak latency (ms)', 38, 46, False, False, None),
        ('Cortical response amplitude (uV)', 5, 50, False, False, None),
        ('Occipital response amplitude (uV)', 20, 120, False, False, None),
    ],
    'sleep_study': [
        ('Sleep onset latency (min)', 0, 200, True, False, None),
        ('REM latency (min)', 700, 1200, True, False, None),
        ('Apnea hypopnea index (events/h)', 0, 50, False, False, None),
        ('Nadir saturation (percent)', 900, 960, True, False, 1000),
        ('Sleep efficiency (percent)', 800, 950, True, False, 1000),
        ('Periodic limb index (events/h)', 0, 150, False, False, None),
        ('Wake after sleep onset (min)', 0, 400, True, False, None),
    ],
}

PLAN = [
    ('inside', ['inside', 'inside']),
    ('outside', ['below', 'above', 'at_low']),
    ('mixed', ['at_high', 'inside']),
    ('inside', ['inside']),
    ('outside', ['at_low', 'above']),
    ('mixed', ['above', 'inside', 'below', 'at_high']),
    ('inside', ['inside', 'inside', 'inside']),
    ('outside', ['at_high', 'below']),
    ('mixed', ['below', 'inside']),
    ('outside', ['above', 'at_low', 'at_high']),
]

PHYSICIANS = [
    'Dr. Alvarez',
    'Dr. Okafor Reyes',
    'Dr. Chen',
    'Dr. Patel Shah',
    'Dr. Brooks',
    'Dr. Ibarra',
    'Dr. Nguyen',
    'Dr. Adler',
    'Dr. Kowalski',
    'Dr. Mensah',
    'Dr. Holm',
    'Dr. Varga',
    'Dr. Okonkwo',
    'Dr. Sato',
    'Dr. Bergstrom',
]
TECHS = [
    'R. Pell',
    'M. Cho',
    'A. Ivers',
    'S. Lang',
    'K. Duarte',
    'J. Okada',
    'T. Berg',
    'N. Shah',
    'E. Costa',
    'P. Nilsen',
]
PLACES = [
    'Linden room',
    'West annex',
    'Cedar bay',
    'Millrace suite',
    'Quarry pavilion',
    'North lamp lab',
    'Orchard wing',
    'Pine corridor',
    'Redwood clinic',
    'Sable overnight unit',
]
HEADS = [
    'Linden Neurophysiology bench packet',
    'West Annex acquisition handoff',
    'Cedar Bay measurement packet',
    'Millrace recording register',
    'Quarry Pavilion transcription',
    'North Lamp desk packet',
    'Orchard Wing technologist sheet',
    'Pine Corridor tape copy',
    'Redwood clinic routing packet',
    'Sable overnight register',
]
INTROS = [
    'Use this packet to submit the report to the physician and to summarize the test results.',
    'The physician report still needs to be submitted, and the test results still need a summary.',
    'From these entries, submit the report and summarize the results for the physician.',
    'Summarize the test results in the report that will be submitted to the physician.',
    'These measurements are the basis for the summary report submitted to the physician.',
    'Prepare the summary of test results and submit that report to the physician named in this packet.',
    'Hold this register until the test results are summarized and the report is submitted to the physician.',
    'Submission of the physician report depends on a summary of the test results copied here.',
    'Do not file the tracing until the results are summarized and the report is submitted to the physician.',
    'This is the source document for submitting a physician report that summarizes the test results.',
]
CLOSES = [
    'End of the alpha sheet.',
    'End of the bravo slip.',
    'End of the cedar log.',
    'End of the dune transcription.',
    'End of the ember handoff.',
    'End of the flint copy.',
    'End of the gorse worksheet.',
    'End of the heath transcription.',
    'End of the iris addendum.',
    'End of the juniper packet.',
]
PHYS_LINES = [
    'Report recipient: {physician}.',
    'The referring physician on the order is {physician}.',
    '{physician} is listed to receive the submitted report.',
    'Address the summary to {physician}.',
    'Reading physician named for submission: {physician}.',
    'Clinic physician {physician} requested this test.',
    'Hand the finished report to {physician}.',
    'Physician of record for this packet is {physician}.',
    'Submission target: {physician}.',
    'The person who should receive the report is {physician}.',
]
PAT_LINES = [
    'Patient sticker {patient_id}.',
    'Identity band {patient_id} matched the face sheet.',
    'Tracing labeled {patient_id}.',
    'Registration number on the order is {patient_id}.',
    'The packet cover shows {patient_id}.',
    'Armband read {patient_id} at the start of the test.',
    'File the source under {patient_id}.',
    'Demographics block lists {patient_id}.',
    'Order barcode resolves to {patient_id}.',
    'Worksheet header patient {patient_id}.',
]
MIDDLES = [
    'Recorded at {place} by technologist {tech}. Clinical reason: {reason}. {acq}',
    'Site {place}. Operator {tech}. Reason on the face sheet: {reason}. {acq}',
    'Room {place}. Running tech {tech}. Visit reason: {reason}. {acq}',
    'Location note {place}. Staff {tech}. Why the test was ordered: {reason}. {acq}',
    'Bench {place}. Technologist on duty: {tech}. Complaint: {reason}. {acq}',
    'Department area {place}. Signed by {tech}. Indication: {reason}. {acq}',
    'Suite {place}. Acquisition by {tech}. History line: {reason}. {acq}',
    'Wing {place}. Tech on the schedule: {tech}. Order indication: {reason}. {acq}',
    'Bay name {place}. Performed by {tech}. Stated reason: {reason}. {acq}',
    'Unit {place}. Recorder {tech}. Clinic reason: {reason}. {acq}',
]
FINDING_HEADERS = [
    'Measurement register. Each measured result is printed before its reference interval, and the interval runs from the lower limit to the upper limit.',
    'Measurement register. The reference interval is printed before the measured result. The interval runs from the lower limit to the upper limit.',
    'Channel log. The machine result follows the measure name, then the reference interval from the lower limit to the upper limit.',
    'Printout column order after the measure name: upper reference limit, lower reference limit, machine result. ULN is the upper reference limit. LLN is the lower reference limit.',
    'Narrative register. The machine result is stated first and the reference interval follows, from the lower limit to the upper limit.',
    'Column order after the measure name: lower reference limit, machine result, upper reference limit.',
    'Dash log. The machine result follows the measure, then the reference interval from the lower limit to the upper limit.',
    'Bracket copy. Inside the brackets the lower reference limit is followed by the upper reference limit. The machine result follows the equals sign.',
    'Slash register. Fields are the measure, the reference interval from the lower limit to the upper limit, then the machine result.',
    'Stacked cells. Under each measure are the machine result, the lower reference limit, and the upper reference limit.',
]
ACQ = {
    'eeg': 'Scalp electrodes were applied for a resting trace, then hyperventilation and photic stimulation. Impedances were acceptable and the machine measurements were copied onto this packet.',
    'nerve_conduction': 'The limb was warm before surface electrodes and a supramaximal stimulus were used. Marks at the stimulation sites were left in place, and the machine measurements were copied onto this packet.',
    'evoked_potential': 'Averaged responses were replicated while the patient stayed still. Latencies and amplitudes were taken from the instrument and copied onto this packet.',
    'sleep_study': 'Lights out and lights on were marked, and respiratory effort, airflow, oximetry, and limb movement were scored. The resulting measurements were copied onto this packet.',
}
REASONS = {
    'eeg': 'spells of unresponsiveness',
    'nerve_conduction': 'limb numbness',
    'evoked_potential': 'a sensory pathway question from clinic',
    'sleep_study': 'daytime somnolence',
}
WORDS = ['ash', 'birch', 'clove', 'elm', 'fir', 'kelp', 'lark', 'moss', 'newt', 'oak']
PREFIXES = [
    'Order line: ',
    'Schedule board: ',
    'Requisition procedure: ',
    'Tape header: ',
    'Routing strip: ',
    'Routing strip says to place the finished summary in the ',
    'Routing strip says to ',
    ' once the summary is signed.',
    'Worksheet flag reads ',
    ' on the technologist line.',
    'Worksheet flag notes ',
    ' before the packet leaves the bench.',
    'Place the paper copy in basket ',
]
ORDERS = [
    ['head', 'intro', 'physician', 'delivery', 'patient', 'findings', 'study', 'critical', 'middle', 'close'],
    ['findings', 'intro', 'patient', 'critical', 'physician', 'study', 'delivery', 'middle', 'head', 'close'],
    ['intro', 'middle', 'head', 'study', 'findings', 'delivery', 'critical', 'physician', 'patient', 'close'],
    ['critical', 'head', 'physician', 'findings', 'delivery', 'patient', 'study', 'intro', 'middle', 'close'],
    ['head', 'patient', 'findings', 'physician', 'critical', 'delivery', 'study', 'intro', 'middle', 'close'],
    ['delivery', 'head', 'findings', 'study', 'patient', 'critical', 'physician', 'middle', 'intro', 'close'],
    ['physician', 'patient', 'head', 'critical', 'findings', 'delivery', 'study', 'middle', 'intro', 'close'],
    ['study', 'physician', 'patient', 'delivery', 'findings', 'critical', 'head', 'middle', 'intro', 'close'],
    ['findings', 'delivery', 'physician', 'study', 'critical', 'patient', 'middle', 'head', 'intro', 'close'],
    ['critical', 'study', 'delivery', 'findings', 'physician', 'patient', 'intro', 'middle', 'head', 'close'],
]


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def next_int(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        return int.from_bytes(digest, 'big')


def each_cue():
    for table in (STUDY_CUES, DELIVERY_CUES, CRITICAL_CUES):
        for cues in table.values():
            for cue in cues:
                yield cue


def check_static():
    if len(ORDERS) != 10 or len(PLAN) != 10:
        raise RuntimeError('layout count')
    for order in ORDERS:
        if len(order) != len(SECTION_KEYS) or set(order) != set(SECTION_KEYS):
            raise RuntimeError('section order')
    blobs = []
    blobs.extend(HEADS)
    blobs.extend(INTROS)
    blobs.extend(CLOSES)
    blobs.extend(PHYS_LINES)
    blobs.extend(PAT_LINES)
    blobs.extend(MIDDLES)
    blobs.extend(FINDING_HEADERS)
    blobs.extend(PLACES)
    blobs.extend(TECHS)
    blobs.extend(WORDS)
    blobs.extend(PHYSICIANS)
    blobs.extend(ACQ.values())
    blobs.extend(REASONS.values())
    blobs.extend(PREFIXES)
    for catalog in CATALOGS.values():
        for param in catalog:
            blobs.append(param[0])
            if param[1] >= param[2]:
                raise RuntimeError('range')
    for blob in blobs:
        for cue in each_cue():
            if cue in blob:
                raise RuntimeError('static cue leak')


def unit_of(name):
    left = name.rindex('(') + 1
    right = name.rindex(')')
    return name[left:right]


def from_tenths(t, integer):
    if integer:
        if abs(t) % 10 != 0:
            raise RuntimeError('off lattice')
        if t < 0:
            number = -((-t) // 10)
        else:
            number = t // 10
        text = str(number)
    else:
        neg = t < 0
        a = -t if neg else t
        whole, frac = divmod(a, 10)
        text = str(whole) + '.' + str(frac)
        if neg:
            text = '-' + text
        number = float(text)
    if json.dumps(number) != text:
        raise RuntimeError('number text')
    return number, text


def choose_tenths(low_t, high_t, mode, draw, integer, allow_negative, cap_t):
    step = 10 if integer else 1
    if mode == 'at_low':
        val = low_t
    elif mode == 'at_high':
        val = high_t
    elif mode == 'inside':
        steps = (high_t - low_t) // step
        if steps < 2:
            val = low_t + step
        else:
            k = 1 + draw.next_int() % (steps - 1)
            val = low_t + k * step
    elif mode == 'below':
        k = 1 + draw.next_int() % 8
        val = low_t - k * step
    elif mode == 'above':
        k = 1 + draw.next_int() % 12
        val = high_t + k * step
    else:
        raise RuntimeError('mode')
    if not allow_negative and val < 0:
        val = 0
    if cap_t is not None and val > cap_t:
        val = cap_t
    if integer:
        if val < 0:
            val = -(((-val) // 10) * 10)
        else:
            val = (val // 10) * 10
    return val


def find_param(catalog, name):
    for param in catalog:
        if param[0] == name:
            return param
    raise RuntimeError('missing param')


def study_line(cue, variant):
    prefixes = [
        'Order line: ',
        'Schedule board: ',
        'Requisition procedure: ',
        'Tape header: ',
    ]
    return prefixes[variant % 4] + cue + '.'


def delivery_line(cue):
    if cue == 'Send report by: portal' or cue == 'Send report by: fax':
        return 'Routing strip: ' + cue + '.'
    if cue == 'EHR inbox':
        return 'Routing strip says to place the finished summary in the ' + cue + '.'
    if cue == 'fax to office':
        return 'Routing strip says to ' + cue + ' once the summary is signed.'
    raise RuntimeError('delivery cue')


def critical_line(cue):
    if cue == 'Critical finding: yes' or cue == 'Critical finding: no':
        return 'Worksheet flag reads ' + cue + ' on the technologist line.'
    if cue == 'critical finding present' or cue == 'no critical finding':
        return 'Worksheet flag notes ' + cue + ' before the packet leaves the bench.'
    raise RuntimeError('critical cue')


def basket(index):
    primary = WORDS[index % 10]
    if index < 10:
        return 'Place the paper copy in basket ' + primary + '.'
    extra = WORDS[(index // 10) % 10]
    return 'Place the paper copy in basket ' + primary + ' ' + extra + '.'


def render_findings(style, items):
    lines = [FINDING_HEADERS[style]]
    for it in items:
        name = it['parameter']
        tv = it['tv']
        lo = it['lo']
        hi = it['hi']
        unit = it['unit']
        if style == 0:
            lines.append(name)
            lines.append('    ' + tv + ' ' + unit)
            lines.append('    reference interval ' + lo + ' ' + unit + ' to ' + hi + ' ' + unit)
        elif style == 1:
            lines.append(name + '    ' + lo + ' ' + unit + ' to ' + hi + ' ' + unit + '    ' + tv + ' ' + unit)
        elif style == 2:
            lines.append(name + ': ' + tv + ' ' + unit + '; interval ' + lo + ' ' + unit + ' to ' + hi + ' ' + unit + '.')
        elif style == 3:
            lines.append(name + '    ULN ' + hi + ' ' + unit + '    LLN ' + lo + ' ' + unit + '    machine ' + tv + ' ' + unit)
        elif style == 4:
            lines.append('Machine ' + tv + ' ' + unit + ' on ' + name + ', reference interval ' + lo + ' ' + unit + ' to ' + hi + ' ' + unit + '.')
        elif style == 5:
            lines.append(name + '    lower ' + lo + ' ' + unit + '    machine ' + tv + ' ' + unit + '    upper ' + hi + ' ' + unit)
        elif style == 6:
            lines.append('- ' + name + ' -- ' + tv + ' ' + unit + ' -- interval ' + lo + ' ' + unit + ' to ' + hi + ' ' + unit)
        elif style == 7:
            lines.append(name + ' [' + lo + ' ' + unit + ' to ' + hi + ' ' + unit + '] = ' + tv + ' ' + unit)
        elif style == 8:
            lines.append(name + ' / ' + lo + ' ' + unit + ' to ' + hi + ' ' + unit + ' / ' + tv + ' ' + unit)
        elif style == 9:
            lines.append(name)
            lines.append('    machine ' + tv + ' ' + unit)
            lines.append('    lower reference ' + lo + ' ' + unit)
            lines.append('    upper reference ' + hi + ' ' + unit)
        else:
            raise RuntimeError('style')
    return NL.join(lines)


def blank_join(parts):
    return (NL + NL).join(parts)


def render_document(template, index, ctx, items):
    physician = ctx['physician']
    patient_id = ctx['patient_id']
    middle = MIDDLES[template]
    middle = middle.replace('{place}', ctx['place'])
    middle = middle.replace('{tech}', ctx['tech'])
    middle = middle.replace('{reason}', ctx['reason'])
    middle = middle.replace('{acq}', ctx['acq'])
    blocks = {
        'head': HEADS[template],
        'intro': INTROS[template],
        'physician': PHYS_LINES[template].replace('{physician}', physician),
        'delivery': delivery_line(ctx['delivery_cue']),
        'patient': PAT_LINES[template].replace('{patient_id}', patient_id),
        'findings': render_findings(template, items),
        'study': study_line(ctx['study_cue'], template),
        'critical': critical_line(ctx['critical_cue']),
        'middle': middle,
        'close': CLOSES[template] + ' ' + basket(index),
    }
    parts = []
    for key in ORDERS[template]:
        part = blocks[key]
        if not part.strip():
            raise RuntimeError('empty section')
        parts.append(part)
    return blank_join(parts)


def make_patient_id(draw, used, index):
    for _ in range(12):
        number = 10000 + draw.next_int() % 90000
        pid = 'P-' + str(number)
        if pid not in used:
            used.add(pid)
            return pid
    number = 10000 + index
    pid = 'P-' + str(number)
    while pid in used:
        number += 1
        pid = 'P-' + str(number)
    used.add(pid)
    return pid


def make_id(index):
    rest = 's800-' + f'{index:02d}'
    if len(rest) > 40:
        digest = hashlib.sha256(str(index).encode()).hexdigest()
        rest = 's800-' + digest[:20]
    return 'v-' + rest


def build_row(seed, index, offsets, used, occ, flags):
    kind, plan_modes = PLAN[index % 10]
    plan_modes = list(plan_modes)
    study = STUDY_ORDER[(index + offsets['study']) % 4]
    delivery = DELIVERY_ORDER[(index + offsets['delivery']) % 2]
    critical = CRITICAL_ORDER[(index + offsets['critical']) % 2]
    template = (index + offsets['template']) % 10
    physician = PHYSICIANS[(index + offsets['physician']) % len(PHYSICIANS)]
    tech = TECHS[(index + offsets['tech']) % len(TECHS)]
    place = PLACES[template]
    occ[study] = occ[study] + 1
    occ[delivery] = occ[delivery] + 1
    occ[critical] = occ[critical] + 1
    study_cues = STUDY_CUES[study]
    delivery_cues = DELIVERY_CUES[delivery]
    critical_cues = CRITICAL_CUES[critical]
    study_cue = study_cues[(occ[study] + offsets['cue']) % len(study_cues)]
    delivery_cue = delivery_cues[(occ[delivery] + offsets['cue']) % len(delivery_cues)]
    critical_cue = critical_cues[(occ[critical] + offsets['cue']) % len(critical_cues)]
    catalog = CATALOGS[study]
    start = (index + offsets['param']) % len(catalog)
    rotated = []
    for step in range(len(catalog)):
        rotated.append(catalog[(start + step) % len(catalog)])
    special = False
    if study == 'eeg' and kind != 'inside' and not flags['special']:
        special = True
        flags['special'] = True
    selected = []
    if special:
        baseline = find_param(catalog, 'Baseline offset (uV)')
        spike = find_param(catalog, 'Spike frequency (per min)')
        selected.append((baseline, 'below'))
        selected.append((spike, 'at_low'))
        seen = set(['Baseline offset (uV)', 'Spike frequency (per min)'])
        for param, mode in zip(rotated, plan_modes):
            if param[0] in seen:
                continue
            selected.append((param, mode))
            seen.add(param[0])
            if len(selected) >= 4:
                break
    else:
        for param, mode in zip(rotated, plan_modes):
            selected.append((param, mode))
    draw = Draw(seed + '-r' + str(index))
    patient_id = make_patient_id(draw, used, index)
    findings = []
    items = []
    for param, mode in selected:
        name, low_t, high_t, integer, allow_negative, cap_t = param
        value_t = choose_tenths(low_t, high_t, mode, draw, integer, allow_negative, cap_t)
        value_num, value_text = from_tenths(value_t, integer)
        low_num, low_text = from_tenths(low_t, integer)
        high_num, high_text = from_tenths(high_t, integer)
        findings.append({
            'parameter': name,
            'value': value_num,
            'low': low_num,
            'high': high_num,
        })
        items.append({
            'parameter': name,
            'tv': value_text,
            'lo': low_text,
            'hi': high_text,
            'unit': unit_of(name),
        })
    ctx = {
        'physician': physician,
        'patient_id': patient_id,
        'place': place,
        'tech': tech,
        'reason': REASONS[study],
        'acq': ACQ[study],
        'study_cue': study_cue,
        'delivery_cue': delivery_cue,
        'critical_cue': critical_cue,
    }
    text = render_document(template, index, ctx, items)
    facts = {
        'study_type': study,
        'patient_id': patient_id,
        'physician': physician,
        'delivery_preference': delivery,
        'critical_finding': critical,
        'findings': findings,
    }
    return {
        'id': make_id(index),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def build(seed, per_task):
    check_static()
    top = Draw(seed)
    offsets = {
        'study': top.next_int() % 4,
        'delivery': top.next_int() % 2,
        'critical': top.next_int() % 2,
        'physician': top.next_int() % len(PHYSICIANS),
        'cue': top.next_int(),
        'template': top.next_int() % 10,
        'tech': top.next_int() % len(TECHS),
        'param': top.next_int(),
    }
    used = set()
    occ = {
        'eeg': 0,
        'nerve_conduction': 0,
        'evoked_potential': 0,
        'sleep_study': 0,
        'portal': 0,
        'fax': 0,
        'yes': 0,
        'no': 0,
    }
    flags = {'special': False}
    rows = []
    for index in range(per_task):
        rows.append(build_row(seed, index, offsets, used, occ, flags))
    return rows


def has_token(text, token):
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        end = i + len(token)
        prev = text[i - 1] if i else ''
        nxt = text[end] if end < len(text) else ''
        if prev in '0123456789.':
            start = i + 1
            continue
        if nxt in '0123456789.':
            start = i + 1
            continue
        if prev == '-' and not token.startswith('-'):
            start = i + 1
            continue
        return True


def matched_values(text, table):
    hits = []
    for key, cues in table.items():
        for cue in cues:
            if cue in text:
                hits.append((key, cue))
    kept = []
    for key, cue in hits:
        covered = False
        for _key2, cue2 in hits:
            if cue != cue2 and cue in cue2:
                covered = True
                break
        if not covered:
            kept.append(key)
    return set(kept)


def id_ok(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    allowed = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-'
    for ch in rest:
        if ch not in allowed:
            return False
    return True


def fold_input(text):
    return ' '.join(text.lower().split())


def wording_key(text):
    out = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                out.append('0')
            in_digits = True
            in_space = False
        elif ch.isspace():
            if out and not in_space:
                out.append(' ')
            in_digits = False
            in_space = True
        else:
            out.append(ch)
            in_digits = False
            in_space = False
    if out and out[-1] == ' ':
        out.pop()
    return ''.join(out)


def validate(rows, per_task):
    errors = []
    if len(rows) != per_task:
        errors.append('count')
    ids = []
    folded = []
    wording = {}
    studies = set()
    deliveries = set()
    criticals = set()
    saw_below = False
    saw_low = False
    saw_inside = False
    saw_high = False
    saw_above = False
    saw_neg = False
    saw_zero = False
    for row in rows:
        if set(row.keys()) != set(['id', 'sample_no', 'input', 'facts']):
            errors.append('row keys')
            continue
        if 'expected' in row:
            errors.append('forbidden key')
        if not id_ok(row['id']):
            errors.append('id')
        ids.append(row['id'])
        if row['sample_no'] != SAMPLE_NO or type(row['sample_no']) is not int:
            errors.append('sample')
        text = row['input']
        if type(text) is not str or len(text) < 500:
            errors.append('input size')
            continue
        folded.append(fold_input(text))
        key = wording_key(text)
        wording[key] = wording.get(key, 0) + 1
        facts = row['facts']
        if list(facts.keys()) != FACT_KEYS:
            errors.append('fact keys')
            continue
        study = facts['study_type']
        delivery = facts['delivery_preference']
        critical = facts['critical_finding']
        if study not in STUDY_CUES or delivery not in DELIVERY_CUES or critical not in CRITICAL_CUES:
            errors.append('enum')
        studies.add(study)
        deliveries.add(delivery)
        criticals.add(critical)
        if type(facts['patient_id']) is not str or not facts['patient_id'].strip():
            errors.append('patient')
        if type(facts['physician']) is not str or not facts['physician'].strip():
            errors.append('physician')
        if facts['patient_id'] not in text or facts['physician'] not in text:
            errors.append('string fact missing')
        if matched_values(text, STUDY_CUES) != set([study]):
            errors.append('study cue')
        if matched_values(text, DELIVERY_CUES) != set([delivery]):
            errors.append('delivery cue')
        if matched_values(text, CRITICAL_CUES) != set([critical]):
            errors.append('critical cue')
        findings = facts['findings']
        if type(findings) is not list or len(findings) < 1:
            errors.append('findings')
            continue
        for item in findings:
            if list(item.keys()) != ITEM_KEYS:
                errors.append('item keys')
                continue
            name = item['parameter']
            if type(name) is not str or not name.strip() or name not in text:
                errors.append('parameter')
            for number in (item['value'], item['low'], item['high']):
                if type(number) not in (int, float):
                    errors.append('number type')
                    continue
                token = json.dumps(number)
                if not has_token(text, token):
                    errors.append('number missing')
            value = item['value']
            low = item['low']
            high = item['high']
            if not low < high:
                errors.append('interval')
            if value < low:
                saw_below = True
            elif value == low:
                saw_low = True
            elif value == high:
                saw_high = True
            elif value > high:
                saw_above = True
            else:
                saw_inside = True
            if value < 0:
                saw_neg = True
            if value == 0:
                saw_zero = True
    if len(set(ids)) != len(ids):
        errors.append('duplicate id')
    if len(set(folded)) != len(folded):
        errors.append('duplicate input')
    if per_task >= 2:
        if len(studies) < 2 or len(deliveries) < 2 or len(criticals) < 2:
            errors.append('enum variety')
        most = max(wording.values()) if wording else 0
        if most * 2 > per_task:
            errors.append('wording')
    if per_task >= 4 and len(studies) < 4:
        errors.append('study coverage')
    if per_task >= 10:
        if not (saw_below and saw_low and saw_inside and saw_high and saw_above and saw_neg and saw_zero):
            errors.append('edges')
    return errors


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', dest='per_task', type=int, required=True)
    args = parser.parse_args(argv)
    if args.per_task < 0:
        return 2
    rows = build(args.seed, args.per_task)
    errors = validate(rows, args.per_task)
    if errors:
        sys.stderr.write(NL.join(errors) + NL)
        return 1
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
