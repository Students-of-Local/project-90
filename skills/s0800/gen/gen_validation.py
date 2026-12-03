#!/usr/bin/env python3
import argparse
import datetime
import hashlib
import json
import sys

SAMPLE_NO = 800

PHYSICIANS = (
    'Dr. Helen Cho',
    'Dr. Samuel Adeyemi',
    'Dr. Priya Nandakumar',
    'Dr. Colette Brennan',
    'Dr. Jonah Feldman',
    'Dr. Amira Haddad',
    'Dr. Lars Eriksen',
    'Dr. Naomi Pell',
    'Dr. Victor Lang',
    'Dr. Esther Okonkwo',
    'Dr. Paul Szabo',
    'Dr. Ruth Calder',
    'Dr. Mateo Ibarra',
    'Dr. Claire Dunne',
)

PREFIXES = ('LX', 'QH', 'VF', 'BK', 'TM', 'WD', 'YC', 'JP', 'GS', 'ZM', 'HF', 'QC')

TECHS = (
    'A. Moss',
    'C. Quill',
    'R. Hart',
    'L. Nguyen',
    'P. Berg',
    'S. Solano',
    'D. Peck',
    'M. Idris',
    'K. Walsh',
    'E. Kemp',
)

REASONS = (
    'spells of unresponsiveness',
    'right hand numbness',
    'postoperative weakness',
    'memory lapses after a stumble',
    'tremor in the left foot',
    'follow up after a convulsion',
)

STATUSES = ('normal', 'abnormal', 'borderline')
IMPRESSIONS = ('normal', 'abnormal', 'inconclusive')

STATUS_CUES = {
    'normal': ('within normal', 'normal'),
    'abnormal': ('abnormal', 'prolonged', 'reduced'),
    'borderline': ('borderline', 'equivocal'),
}
IMPRESSION_CUES = {
    'normal': ('overall normal', 'no significant abnormality'),
    'abnormal': ('overall abnormal', 'abnormal study'),
    'inconclusive': ('inconclusive', 'non-diagnostic'),
}

# Tenths, inclusive start, exclusive stop. Whole tenths (x.0) are skipped later.
UNIT_RANGE = {
    'Hz': (21, 250),
    'uV': (4, 501),
    'ms': (8, 1201),
    'm/s': (201, 701),
    'mV': (4, 151),
}

STUDIES = (
    ('Routine EEG', (
        ('Posterior dominant rhythm', 'Hz'),
        ('Background amplitude', 'uV'),
        ('Photic driving response', 'Hz'),
        ('Hyperventilation buildup', 'Hz'),
    )),
    ('Sleep-deprived EEG', (
        ('Sleep spindle rate', 'Hz'),
        ('Vertex sharp amplitude', 'uV'),
        ('K-complex duration', 'ms'),
        ('Arousal count rate', 'Hz'),
    )),
    ('Ambulatory EEG', (
        ('Posterior rhythm', 'Hz'),
        ('Push-button amplitude', 'uV'),
        ('Spike repetition', 'Hz'),
        ('Button event rate', 'Hz'),
    )),
    ('Nerve conduction panel', (
        ('Peroneal distal latency', 'ms'),
        ('Radial sensory peak', 'uV'),
        ('Sural velocity', 'm/s'),
        ('Tibial F latency', 'ms'),
    )),
    ('Needle EMG screen', (
        ('Motor unit duration', 'ms'),
        ('Fibrillation rate', 'Hz'),
        ('Insertional burst', 'ms'),
        ('Recruitment frequency', 'Hz'),
    )),
    ('Pattern visual evoked potential', (
        ('Pattern P100 latency', 'ms'),
        ('Pattern P100 amplitude', 'uV'),
        ('N75 latency', 'ms'),
        ('Flash P2 latency', 'ms'),
    )),
    ('Brainstem auditory evoked response', (
        ('Wave I peak', 'ms'),
        ('Wave III peak', 'ms'),
        ('Wave V peak', 'ms'),
        ('Interpeak I-V', 'ms'),
    )),
    ('Median somatosensory evoked potential', (
        ('Erb point latency', 'ms'),
        ('N20 cortical peak', 'ms'),
        ('P37 latency', 'ms'),
        ('N20 amplitude', 'uV'),
    )),
    ('Long-term video EEG', (
        ('Ictal amplitude', 'uV'),
        ('Postictal slowing', 'Hz'),
        ('Spike rate', 'Hz'),
        ('Onset delay', 'ms'),
    )),
    ('Intraoperative neuromonitoring', (
        ('Baseline cortical peak', 'ms'),
        ('Cortical amplitude', 'uV'),
        ('Subcortical peak', 'ms'),
        ('Stimulus train rate', 'Hz'),
    )),
)


def digest(seed, n, label):
    return hashlib.sha256(f'{seed}-{n}-{label}'.encode()).digest()


def pick(seed, n, label, seq):
    raw = int.from_bytes(digest(seed, n, label)[:4], 'big')
    return seq[raw % len(seq)]


def num(seed, n, label, lo, hi):
    raw = int.from_bytes(digest(seed, n, label)[:4], 'big')
    return lo + raw % (hi - lo + 1)


def wordish(ch):
    return ch.isalnum()


def stated(text, phrase):
    if not phrase.strip():
        return False
    start = 0
    size = len(phrase)
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ''
        after_at = at + size
        after = text[after_at] if after_at < len(text) else ''
        if (not before or not wordish(before)) and (not after or not wordish(after)):
            return True
        start = at + 1


def require(text, phrase, label):
    if not stated(text, phrase):
        sys.stderr.write('missing %s\n' % label)
        sys.exit(1)


def measurement_value(seed, n, label, unit, used):
    lo, hi = UNIT_RANGE[unit]
    start = int.from_bytes(digest(seed, n, label)[:4], 'big')
    span = hi - lo
    step = 0
    while step < span:
        tenths = lo + (start + step) % span
        step += 1
        if tenths % 10 == 0:
            continue
        whole, frac = divmod(tenths, 10)
        text = f'{whole}.{frac}'
        if text in used:
            continue
        value = float(text)
        if str(value) != text or json.dumps(value) != text:
            continue
        used.add(text)
        return value, text
    sys.stderr.write('no measurement value\n')
    sys.exit(1)


def study_day(seed, n):
    year = num(seed, n, 'year', 2024, 2026)
    month = num(seed, n, 'month', 1, 12)
    day = num(seed, n, 'day', 1, 28)
    iso = datetime.date(year, month, day).isoformat()
    if iso == '2026-02-11':
        iso = '2026-02-12'
    return iso


def patient_code(seed, n):
    prefix = pick(seed, n, 'pref', PREFIXES)
    number = num(seed, n, 'pnum', 10000, 99999)
    if number == 30982:
        number = 30983
    return f'{prefix}-{number}'


def bench_note(tech, room, serial):
    return (
        f'Operator {tech}, room {room}, machine serial {serial}. '
        f'Filter high cut 70 Hz. Notch on. Paper speed 30 mm per second. '
        f'Spare electrodes 1, 2 and 3 stayed in the drawer. '
        f'Calibration square kept off the result register.'
    )


def block(c, liner):
    return '\n'.join(liner(m) for m in c['measures'])


def line_read(m):
    name = m['name']
    text = m['text']
    unit = m['unit']
    cue = m['cue']
    return f'{name} read {text} {unit}, call {cue}.'


def line_pipe(m):
    name = m['name']
    text = m['text']
    unit = m['unit']
    cue = m['cue']
    return f'{name} | {text} | {unit} | {cue}'


def line_showed(m):
    name = m['name']
    text = m['text']
    unit = m['unit']
    cue = m['cue']
    return f'During {name} the page showed {text} {unit} and the call is {cue}.'


def line_dots(m):
    name = m['name']
    text = m['text']
    unit = m['unit']
    cue = m['cue']
    return f'{name} ........ {text} {unit} ........ {cue}'


def line_came(m):
    name = m['name']
    text = m['text']
    unit = m['unit']
    cue = m['cue']
    return f'{name} came in at {text} {unit} ({cue}).'


def line_recorded(m):
    name = m['name']
    text = m['text']
    unit = m['unit']
    cue = m['cue']
    return f'{name} was recorded at {text} {unit} and called {cue}.'


def line_logged(m):
    name = m['name']
    text = m['text']
    unit = m['unit']
    cue = m['cue']
    return f'{name} logged {text} {unit} ({cue})'


def line_gap(m):
    name = m['name']
    text = m['text']
    unit = m['unit']
    cue = m['cue']
    return f'{name}    {text} {unit}    {cue}'


def line_arrow(m):
    name = m['name']
    text = m['text']
    unit = m['unit']
    cue = m['cue']
    return f'{name} -> {text} {unit} -> {cue}'


def line_measured(m):
    name = m['name']
    text = m['text']
    unit = m['unit']
    cue = m['cue']
    return f'{name} measured {text} {unit}, technologist mark {cue}.'


def render_letter(c):
    physician = c['physician']
    study_type = c['study_type']
    study_date = c['study_date']
    patient_ref = c['patient_ref']
    imp_cue = c['imp_cue']
    reason = c['reason']
    note = c['note']
    measures = block(c, line_read)
    return (
        'North Pier letterhead packet\n'
        'North Pier Neurophysiology Lab\n'
        f'The recording service will submit a report summarizing these test results to {physician}.\n'
        f'Referral concern: {reason}.\n'
        f'Chart {patient_ref}. Session day {study_date}. Examination {study_type}.\n'
        'Tracing register for the current study only:\n'
        f'{measures}\n'
        f'Impression the summary should carry to the physician: {imp_cue}.\n'
        'Ignore the yesterday booking; that tracing is not in this packet.\n'
        'Hand the finished report to the physician office the same day.\n'
        f'{note}\n'
    )


def render_print(c):
    physician = c['physician']
    study_type = c['study_type']
    study_date = c['study_date']
    patient_ref = c['patient_ref']
    imp_cue = c['imp_cue']
    reason = c['reason']
    note = c['note']
    measures = block(c, line_pipe)
    return (
        'Oak Bend bench printout\n'
        'Oak Bend Evoked Potential Bench\n'
        f'FILE {patient_ref}\n'
        f'CLOCK {study_date}\n'
        f'PROTOCOL {study_type}\n'
        f'Route the summarizing report of these test results to {physician} and submit it before the reading conference.\n'
        f'Referral concern: {reason}.\n'
        'TRACE | READING | UNIT | MARK\n'
        f'{measures}\n'
        f'PRINT NOTE: marked impression {imp_cue}.\n'
        'A prior calibration run is stored on the bench and is not part of this print.\n'
        f'{note}\n'
    )


def render_sheet(c):
    physician = c['physician']
    study_type = c['study_type']
    study_date = c['study_date']
    patient_ref = c['patient_ref']
    imp_cue = c['imp_cue']
    reason = c['reason']
    note = c['note']
    measures = block(c, line_showed)
    return (
        'Little Fork worksheet\n'
        'Little Fork EEG Service\n'
        'Draft for physician submission\n'
        f'Stated impression up front: {imp_cue}.\n'
        f'Submit the physician report once the test results below are summarized for {physician}.\n'
        f'Referral concern: {reason}.\n'
        'Test results to carry into the summary:\n'
        f'{measures}\n'
        f'Work order {study_type}.\n'
        f'Performed {study_date}.\n'
        f'Binder {patient_ref}.\n'
        'Scratch notes in the margin are not part of the worksheet.\n'
        'The lead tech signs after the physician copy is checked.\n'
        f'{note}\n'
    )


def render_packet(c):
    physician = c['physician']
    study_type = c['study_type']
    study_date = c['study_date']
    patient_ref = c['patient_ref']
    imp_cue = c['imp_cue']
    reason = c['reason']
    note = c['note']
    measures = block(c, line_dots)
    return (
        'Cedar Annex three-slip packet\n'
        'Cedar Annex Diagnostic Wing\n'
        'DOCUMENT A - referral slip\n'
        f'From {physician} to the recording lab. Concern: {reason}.\n'
        f'Requested examination {study_type} for chart {patient_ref}.\n'
        'DOCUMENT B - instrument register\n'
        f'Session day {study_date}. Current tracing only.\n'
        f'{measures}\n'
        'DOCUMENT C - submission slip\n'
        'Summarize the test results on Document B and submit the report to the physician named on Document A.\n'
        f'Impression line to place on that report: {imp_cue}.\n'
        'A blank extra page was left unscanned.\n'
        f'{note}\n'
    )


def render_fax(c):
    physician = c['physician']
    study_type = c['study_type']
    study_date = c['study_date']
    patient_ref = c['patient_ref']
    imp_cue = c['imp_cue']
    reason = c['reason']
    note = c['note']
    measures = block(c, line_came)
    return (
        'West Lantern fax cover\n'
        'West Lantern Recording Suite\n'
        f'TO PHYSICIAN: {physician}\n'
        f'RE: summarizing report of {study_type}\n'
        f'Fax the summarizing report of the test results and submit a copy to {physician}.\n'
        f'Referral concern: {reason}.\n'
        'Body copied from the download log:\n'
        f'{measures}\n'
        f'Chart {patient_ref}. Taken {study_date}.\n'
        f'Cover impression: {imp_cue}.\n'
        'Page count 4. The sender kept the original tracing; this fax is the summary source.\n'
        f'{note}\n'
    )


def render_narrative(c):
    physician = c['physician']
    study_type = c['study_type']
    study_date = c['study_date']
    patient_ref = c['patient_ref']
    imp_cue = c['imp_cue']
    reason = c['reason']
    note = c['note']
    measures = block(c, line_recorded)
    return (
        'Sandhill download narrative\n'
        'Sandhill Ambulatory Download Room\n'
        f'This narrative is the source for the report submitted to {physician}; it summarizes the test results.\n'
        f'Accession {patient_ref}. Calendar {study_date}. Examination {study_type}.\n'
        f'Referral concern: {reason}.\n'
        'The technologist wrote the result lines in prose so the summary would not depend on a grid:\n'
        f'{measures}\n'
        f'Closing line of the narrative: {imp_cue}.\n'
        'Headset pops during setup are not result lines.\n'
        f'{note}\n'
    )


def render_log(c):
    physician = c['physician']
    study_type = c['study_type']
    study_date = c['study_date']
    patient_ref = c['patient_ref']
    imp_cue = c['imp_cue']
    reason = c['reason']
    note = c['note']
    measures = block(c, line_logged)
    return (
        'Red Kettle timed case log\n'
        'Red Kettle Monitoring Room\n'
        f'From this log, submit a report to {physician} summarizing the test results.\n'
        f'Logged test {study_type}.\n'
        f'Log date {study_date}.\n'
        f'Case tag {patient_ref}.\n'
        f'Referral concern: {reason}.\n'
        'Entry window starts at minute 10. A later check sits at minute 40. Neither minute mark is a result.\n'
        'Timed register:\n'
        f'{measures}\n'
        f'Log impression for the report: {imp_cue}.\n'
        'Anesthetic notes stay in the anesthesia record, not in this log.\n'
        f'{note}\n'
    )


def render_courier(c):
    physician = c['physician']
    study_type = c['study_type']
    study_date = c['study_date']
    patient_ref = c['patient_ref']
    imp_cue = c['imp_cue']
    reason = c['reason']
    note = c['note']
    measures = block(c, line_gap)
    return (
        'Quarry Street courier log\n'
        'Quarry Street Nerve Lab\n'
        f'Courier packet: submit the report summarizing these test results to {physician}.\n'
        f'Contents cover {study_type} performed {study_date}, chart {patient_ref}.\n'
        f'Referral concern: {reason}.\n'
        'Register slips tucked in the packet:\n'
        f'{measures}\n'
        f'Packet impression stamp: {imp_cue}.\n'
        'A route slip for another clinic was removed before packing.\n'
        'Leave the packet with the physician clerk.\n'
        f'{note}\n'
    )


def render_card(c):
    physician = c['physician']
    study_type = c['study_type']
    study_date = c['study_date']
    patient_ref = c['patient_ref']
    imp_cue = c['imp_cue']
    reason = c['reason']
    note = c['note']
    measures = block(c, line_arrow)
    return (
        'Blue Lantern queue card\n'
        'Blue Lantern Intraop Desk\n'
        f'[exam] {study_type}\n'
        f'[when] {study_date}\n'
        f'[chart] {patient_ref}\n'
        f'[physician] {physician}\n'
        f'Referral concern: {reason}.\n'
        'Results the report must summarize:\n'
        f'{measures}\n'
        f'Card impression: {imp_cue}.\n'
        f'Action on this card: summarize the test results and submit the report to {physician}.\n'
        'The card replaces a sticky note that smeared and was discarded.\n'
        f'{note}\n'
    )


def render_memo(c):
    physician = c['physician']
    study_type = c['study_type']
    study_date = c['study_date']
    patient_ref = c['patient_ref']
    imp_cue = c['imp_cue']
    reason = c['reason']
    note = c['note']
    measures = block(c, line_measured)
    return (
        'Millrace reversed memo\n'
        'Millrace Clinical Neurodiagnostics\n'
        'Subject: test-result summary ready for submission\n'
        'Findings are listed before the routing block.\n'
        f'{measures}\n'
        f'Then the impression to print on the physician report: {imp_cue}.\n'
        'Routing block:\n'
        f'recipient {physician}\n'
        f'study {study_type}\n'
        f'day {study_date}\n'
        f'file {patient_ref}\n'
        f'Referral concern: {reason}.\n'
        f'Use this memo to submit a report to {physician} summarizing the test results.\n'
        'An earlier draft listed the routing block first and was set aside.\n'
        f'{note}\n'
    )


RENDERS = (
    render_letter,
    render_print,
    render_sheet,
    render_packet,
    render_fax,
    render_narrative,
    render_log,
    render_courier,
    render_card,
    render_memo,
)


def build(seed, n):
    layout_shift = int.from_bytes(digest(seed, 0, 'layout-shift')[:2], 'big') % len(RENDERS)
    study_shift = int.from_bytes(digest(seed, 0, 'study-shift')[:2], 'big') % len(STUDIES)
    study_type, pool = STUDIES[(n + study_shift) % len(STUDIES)]
    physician = pick(seed, n, 'phys', PHYSICIANS)
    study_date = study_day(seed, n)
    patient_ref = patient_code(seed, n)
    impression = IMPRESSIONS[n % 3]
    imp_cue = pick(seed, n, 'impcue', IMPRESSION_CUES[impression])
    reason = pick(seed, n, 'reason', REASONS)
    tech = pick(seed, n, 'tech', TECHS)
    room = num(seed, n, 'room', 2, 18)
    serial = num(seed, n, 'serial', 10000, 99999)
    start = int.from_bytes(digest(seed, n, 'start')[:2], 'big') % len(pool)
    count = 2 + int.from_bytes(digest(seed, n, 'count')[:2], 'big') % 3
    if count > len(pool):
        count = len(pool)
    chosen = [pool[(start + j) % len(pool)] for j in range(count)]
    used = set()
    measures = []
    j = 0
    while j < len(chosen):
        name, unit = chosen[j]
        status = STATUSES[(n + j) % 3]
        cue = pick(seed, n, f'cue{j}', STATUS_CUES[status])
        value, text = measurement_value(seed, n, f'val{j}', unit, used)
        measures.append({
            'name': name,
            'value': value,
            'unit': unit,
            'text': text,
            'status': status,
            'cue': cue,
        })
        j += 1
    ctx = {
        'physician': physician,
        'study_type': study_type,
        'study_date': study_date,
        'patient_ref': patient_ref,
        'imp_cue': imp_cue,
        'reason': reason,
        'note': bench_note(tech, room, serial),
        'measures': measures,
    }
    rendered = RENDERS[(n + layout_shift) % len(RENDERS)](ctx)
    require(rendered, study_type, 'study_type')
    require(rendered, study_date, 'study_date')
    require(rendered, physician, 'physician')
    require(rendered, patient_ref, 'patient_ref')
    require(rendered, imp_cue, 'impression')
    if imp_cue not in IMPRESSION_CUES[impression]:
        sys.stderr.write('bad impression cue\n')
        sys.exit(1)
    for m in measures:
        require(rendered, m['name'], 'name')
        require(rendered, m['text'], 'number')
        require(rendered, m['unit'], 'unit')
        require(rendered, m['cue'], 'status')
        if m['cue'] not in STATUS_CUES[m['status']]:
            sys.stderr.write('bad status cue\n')
            sys.exit(1)
    tag = digest(seed, n, 'id').hex()[:6]
    facts = {
        'study': {
            'study_type': study_type,
            'study_date': study_date,
        },
        'referring_physician': physician,
        'patient_ref': patient_ref,
        'measurements': [
            {
                'name': m['name'],
                'value': m['value'],
                'unit': m['unit'],
                'status': m['status'],
            }
            for m in measures
        ],
        'overall_impression': impression,
    }
    return {
        'id': f'v-t800-{n:02d}-{tag}',
        'sample_no': SAMPLE_NO,
        'input': rendered,
        'facts': facts,
    }


def whitespace_fold(text):
    out = []
    pending = False
    for ch in text:
        if ch.isspace():
            pending = True
            continue
        if pending:
            out.append(' ')
            pending = False
        out.append(ch)
    if pending:
        out.append(' ')
    return ''.join(out)


def input_template(text):
    chars = []
    run = False
    for ch in text:
        if ch.isdigit():
            run = True
            continue
        if run:
            chars.append('0')
            run = False
        chars.append(ch)
    if run:
        chars.append('0')
    return whitespace_fold(''.join(chars))


def id_ok(row_id):
    if not row_id.startswith('v-'):
        return False
    rest = row_id[2:]
    if not rest or len(rest) > 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def guard(rows):
    seen_ids = set()
    seen_inputs = set()
    impressions = set()
    statuses = set()
    templates = {}
    for row in rows:
        if not id_ok(row['id']) or row['id'] in seen_ids:
            sys.stderr.write('bad id\n')
            sys.exit(1)
        seen_ids.add(row['id'])
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            sys.stderr.write('bad keys\n')
            sys.exit(1)
        folded = ' '.join(row['input'].split()).lower()
        if folded in seen_inputs:
            sys.stderr.write('duplicate input\n')
            sys.exit(1)
        seen_inputs.add(folded)
        impressions.add(row['facts']['overall_impression'])
        for item in row['facts']['measurements']:
            statuses.add(item['status'])
        key = input_template(row['input'])
        templates[key] = templates.get(key, 0) + 1
    if len(rows) >= 2:
        if len(impressions) < 2 or len(statuses) < 2:
            sys.stderr.write('enum variety\n')
            sys.exit(1)
        if max(templates.values()) > len(rows) // 2:
            sys.stderr.write('template variety\n')
            sys.exit(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    rows = [build(args.seed, n) for n in range(args.per_task)]
    guard(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + '\n')


if __name__ == '__main__':
    main()
