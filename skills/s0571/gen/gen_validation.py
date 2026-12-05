#!/usr/bin/env python3
"""Blind validation rows for family s0571, sample 571.

Layouts are chart packets, memos, conference sheets, transcripts, letters,
chart extracts, supervision audits, faxes, quarterly reviews, and work orders.
They are not a repeated labeled fact list.
"""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 571
NL = chr(10)

FIRST_NAMES = [
    'Calder', 'Nia', 'Rowan', 'Sable', 'Idris',
    'Tess', 'Hugo', 'Leona', 'Micah', 'Willa',
]
LAST_NAMES = [
    'Voss', 'Pellam', 'Keene', 'Orth', 'Molnar',
    'Quillan', 'Brant', 'Vetch', 'Solano', 'Trent',
]
CONCERNS = [
    'panic spells',
    'persistent worry about family health and trouble staying asleep',
    'persistent low mood',
    'worry that interrupts sleep',
    'grief after a family death',
    'irritability during the workday',
    'nightmares following a collision',
    'social withdrawal since spring',
    'trouble focusing during class',
    'fear of leaving the apartment',
]
FORM_BANK = [
    'Informed Consent',
    'Release of Information',
    'Treatment Plan',
    'Notice of Privacy Practices',
    'Safety Plan',
    'Telehealth Agreement',
    'Financial Agreement',
    'Emergency Contact Card',
    'Outcome Measure Log',
    'Crisis Protocol',
    'Collateral Contact Log',
    'Limits of Confidentiality',
]
RISK_CUES = {
    'low': ('risk low', 'low risk'),
    'moderate': ('risk moderate', 'moderate risk'),
    'high': ('risk high', 'high risk'),
}
STATUS_CUES = {
    'complete': ('signed', 'filed', 'complete'),
    'pending': ('awaiting', 'pending'),
    'missing': ('not on file', 'missing'),
}
STATUSES = ('complete', 'pending', 'missing')
FACT_KEYS = (
    'client_name',
    'report_date',
    'presenting_concern',
    'assessment_score',
    'risk_level',
    'session_count',
    'forms',
)
NEEDED = [
    'title', 'task', 'color', 'name', 'date',
    'concern', 'score', 'risk', 'sessions', 'forms',
]
FORM_COUNTS = [1, 5, 3, 4, 2, 3, 4, 2, 5, 3]
STATUS_MODES = [
    'cycle', 'cycle', 'cycle', 'complete', 'missing',
    'pending', 'cycle', 'cycle', 'cycle', 'cycle',
]
RISKS = [
    'low', 'high', 'moderate', 'low', 'high',
    'moderate', 'high', 'moderate', 'low', 'high',
]


def frame(title, task, color, name, date, concern, score, risk, sessions, order, form_lead, form_style):
    return {
        'title': title,
        'task': task,
        'color': color,
        'name': name,
        'date': date,
        'concern': concern,
        'score': score,
        'risk': risk,
        'sessions': sessions,
        'order': order,
        'form_lead': form_lead,
        'form_style': form_style,
    }


FRAMES = [
    frame(
        'NORTHWHARF COUNSELING CHART PACKET',
        'Use this packet to write the intake report on the client and to maintain the required paperwork.',
        'The folder was pulled after the noon meeting in the small conference room.',
        'The intake note lists the client as {client_name}.',
        'The report date is {report_date}.',
        'The presenting concern on the intake note is {presenting_concern}.',
        'The total on the standardized intake assessment is {assessment_score}.',
        'The clinician stamp says {risk_cue}.',
        'Attendance book: {session_count} sessions logged.',
        ['title', 'task', 'forms', 'risk', 'name', 'sessions', 'concern', 'date', 'score', 'color'],
        'Required forms in packet order:',
        0,
    ),
    frame(
        'HARBOR LANE SATELLITE MESSAGE',
        'The clinician must write the progress report on the client and maintain the required paperwork from the notes below.',
        'A phone message from the front desk said the client arrived early and waited in the lobby.',
        '{client_name} is the client on the intake note.',
        'Date the report with report date {report_date}.',
        'Intake note presenting concern, copied exactly, {presenting_concern}.',
        'Testing recorded {assessment_score} as the standardized intake assessment total.',
        '{risk_cue} is the clinician stamp on the intake note.',
        'There are {session_count} sessions logged for this episode.',
        ['title', 'forms', 'task', 'date', 'name', 'sessions', 'risk', 'concern', 'score', 'color'],
        'Paperwork register in packet order:',
        1,
    ),
    frame(
        'WEST ORCHARD CASE CONFERENCE SHEET',
        'After the meeting, write the case report on the client and maintain the required paperwork in packet order.',
        'Coffee was left in the conference room and the whiteboard was wiped before anyone sat down.',
        'Intake note header names {client_name} as the client.',
        'Use {report_date} as the report date.',
        'Do not paraphrase this presenting concern from the intake note: {presenting_concern}.',
        'Standardized intake assessment total came out to {assessment_score}.',
        'The clinician stamp says {risk_cue}.',
        'The tally of sessions logged is {session_count}.',
        ['title', 'concern', 'color', 'task', 'risk', 'name', 'score', 'forms', 'sessions', 'date'],
        'Keep this packet order for the forms.',
        2,
    ),
    frame(
        'MILLCROSS OUTPATIENT HUDDLE TRANSCRIPT',
        'Speaker A: The huddle asked the writer to write the treatment report on the client and maintain the required paperwork.',
        'Speaker B: The recorder was turned off before anyone discussed the folder.',
        'Speaker A: Write the report about the client {client_name} from the intake note.',
        'Speaker B: Report date printed on the draft: {report_date}.',
        'Speaker A: The intake note gives the presenting concern as {presenting_concern}.',
        'Speaker B: {assessment_score} is the standardized intake assessment total on the score sheet.',
        'Speaker A: {risk_cue} is the clinician stamp on the intake note.',
        'Speaker B: {session_count} sessions logged appear on the card.',
        ['title', 'sessions', 'score', 'forms', 'concern', 'task', 'name', 'date', 'risk', 'color'],
        'Speaker A: Form sequence in the packet:',
        3,
    ),
    frame(
        'RED CEDAR LETTER TO THE RECORDS DESK',
        'This letter asks the desk to maintain the required paperwork while the clinician will write the report on the client.',
        'Records desk, this note accompanies the chart from the corner office.',
        'Client on the intake note: {client_name}.',
        'Put the report date {report_date} under the letterhead.',
        'Presenting concern from the intake note, exact wording, {presenting_concern}.',
        'Score sheet shows standardized intake assessment total {assessment_score}.',
        'The clinician stamp says {risk_cue}.',
        'Session card total is {session_count} sessions logged.',
        ['date', 'title', 'task', 'name', 'concern', 'score', 'risk', 'sessions', 'forms', 'color'],
        'Enclosures follow in packet order.',
        4,
    ),
    frame(
        'LANTERN BRIDGE ELECTRONIC CHART EXTRACT',
        'Worklist item is to write the chart report on the client, then maintain the required paperwork to match the register.',
        'The extract was printed single sided and placed in the writer bin.',
        'CLIENT>> The folder tab, copied from the intake note, reads {client_name}.',
        'REPORTDATE>> Header report date {report_date}.',
        'CONCERN>> Verbatim presenting concern from the intake note follows. {presenting_concern}.',
        'TESTING>> The examiner circled {assessment_score} for the standardized intake assessment total.',
        'STAMP>> {risk_cue} is the clinician stamp on the intake note.',
        'ATTENDANCE>> Scheduler confirms {session_count} sessions logged.',
        ['title', 'name', 'sessions', 'forms', 'date', 'risk', 'task', 'concern', 'score', 'color'],
        'Chart register in packet order:',
        5,
    ),
    frame(
        'STONEFERRY SUPERVISION AUDIT',
        'The supervisee must write the supervision report on the client and maintain the required paperwork on the audit card.',
        'Supervision met in the inner office and ran longer than the scheduled hour.',
        'The supervisee is reporting on client {client_name} as written in the intake note.',
        'The supervision report uses report date {report_date}.',
        'Concern phrase in the intake note: {presenting_concern}.',
        'Enter {assessment_score} wherever the report cites the standardized intake assessment total.',
        'The clinician stamp says {risk_cue}.',
        'Episode length is {session_count} sessions logged.',
        ['title', 'forms', 'concern', 'score', 'sessions', 'risk', 'date', 'name', 'task', 'color'],
        'Audit the forms in this packet order.',
        6,
    ),
    frame(
        'QUIET HOUR TRANSFER FAX',
        'Records asked the writer to write the transfer report on the client and maintain the required paperwork before sending the fax.',
        'The fax machine in the records alcove had just been cleared.',
        'The wrist label matches the intake note for {client_name}.',
        'Send the report with report date {report_date}.',
        'Keep the presenting concern exactly as the intake note has it. {presenting_concern}.',
        'The second page circles the standardized intake assessment total of {assessment_score}.',
        '{risk_cue} is the clinician stamp on the intake note.',
        'Hash marks add up to {session_count} sessions logged.',
        ['title', 'forms', 'risk', 'sessions', 'score', 'concern', 'date', 'name', 'color', 'task'],
        'Fax register in packet order:',
        7,
    ),
    frame(
        'BRAMBLE STREET QUARTERLY FILE REVIEW',
        'The quarterly duty is to write the review report on the client and maintain the required paperwork listed here.',
        'The review took place in the library carrel at the end of the hall.',
        'Quarterly review client, per the intake note: {client_name}.',
        'This quarterly report uses report date {report_date}.',
        'The intake note presenting concern is {presenting_concern}.',
        'The grid cell for the standardized intake assessment total holds {assessment_score}.',
        'The clinician stamp says {risk_cue}.',
        'The reviewer counted {session_count} sessions logged.',
        ['title', 'sessions', 'risk', 'forms', 'score', 'date', 'concern', 'name', 'color', 'task'],
        'File review forms in packet order:',
        8,
    ),
    frame(
        'FIELDNOTE WORK ORDER FOR THE WRITER',
        'Close the work order to write the report on the client and maintain the required paperwork.',
        'The work order was pinned to the board above the writer desk.',
        'The work order client from the intake note is {client_name}.',
        'Work order report date: {report_date}.',
        'Paste the intake note presenting concern without edits. {presenting_concern}.',
        'Use {assessment_score}, the standardized intake assessment total, when writing the report.',
        '{risk_cue} is the clinician stamp on the intake note.',
        'The report should cite {session_count} sessions logged.',
        ['title', 'task', 'forms', 'score', 'sessions', 'risk', 'concern', 'date', 'name', 'color'],
        'Work order paperwork in packet order:',
        9,
    ),
]


def num(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest, 'big')


def shuffled(items, seed, salt):
    out = list(items)
    span = len(out)
    for i in range(span - 1, 0, -1):
        j = num(seed, salt + i) % (i + 1)
        out[i], out[j] = out[j], out[i]
    return out


def has_phrase(text, phrase):
    return find_phrase(text, phrase) >= 0


def find_phrase(text, phrase):
    if phrase == '':
        return -1
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return -1
        end = i + len(phrase)
        left = i == 0 or not (text[i - 1].isalnum() or text[i - 1] == '_')
        right = end == len(text) or not (text[end].isalnum() or text[end] == '_')
        if left and right:
            return i
        start = i + 1


def count_phrase(text, phrase):
    count = 0
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return count
        end = i + len(phrase)
        left = i == 0 or not (text[i - 1].isalnum() or text[i - 1] == '_')
        right = end == len(text) or not (text[end].isalnum() or text[end] == '_')
        if left and right:
            count += 1
            start = end
        else:
            start = i + 1


def fold_input(text):
    return ' '.join(text.lower().split())


def wording_key(text, collapse_runs):
    chars = []
    prev_space = False
    prev_digit = False
    for ch in text:
        if ch.isdigit():
            if collapse_runs:
                if not prev_digit:
                    chars.append('0')
            else:
                chars.append('0')
            prev_digit = True
            prev_space = False
        elif ch.isspace():
            prev_digit = False
            if not prev_space:
                chars.append(' ')
                prev_space = True
        else:
            prev_digit = False
            prev_space = False
            chars.append(ch)
    return ''.join(chars).strip()


def fill(template, values):
    out = []
    i = 0
    span = len(template)
    while i < span:
        if template[i] == '{':
            j = template.find('}', i)
            if j < 0:
                raise SystemExit('bad template')
            key = template[i + 1:j]
            out.append(str(values[key]))
            i = j + 1
        else:
            out.append(template[i])
            i += 1
    return ''.join(out)


def render_forms(forms, style):
    bits = []
    for form in forms:
        name = form['form_name']
        cue = form['cue']
        if style == 0:
            bits.append('- ' + name + ' -- ' + cue)
        elif style == 1:
            bits.append('Folder line for ' + name + ' shows ' + cue + '.')
        elif style == 2:
            bits.append(name + ' [' + cue + ']')
        elif style == 3:
            bits.append('Clerk marked ' + name + ' as ' + cue + '.')
        elif style == 4:
            bits.append('Enclosure ' + name + ' with the mark ' + cue + '.')
        elif style == 5:
            bits.append(name + ' || ' + cue)
        elif style == 6:
            bits.append('Audit card: ' + name + ' :: ' + cue + '.')
        elif style == 7:
            bits.append('Beside the printed form ' + name + ' the register says ' + cue + '.')
        elif style == 8:
            bits.append(name + ' carries the mark ' + cue + '.')
        else:
            bits.append('Paperwork cell ' + name + ': ' + cue + '.')
    if style == 2:
        return ' | '.join(bits)
    if style == 5:
        return ' // '.join(bits)
    return NL.join(bits)


def render_frame(spec, values, forms):
    body = render_forms(forms, spec['form_style'])
    form_text = spec['form_lead'] + NL + body
    parts = []
    for key in spec['order']:
        if key == 'forms':
            parts.append(form_text)
        else:
            parts.append(fill(spec[key], values))
    return NL.join(parts)


def make_date(seed, i):
    fixed = {0: '2024-01-01', 1: '2026-09-09', 8: '2025-05-05'}
    if i in fixed:
        return fixed[i]
    year = 2024 + num(seed, 4000 + i) % 3
    month = 1 + num(seed, 4100 + i) % 9
    day = 1 + num(seed, 4200 + i) % 9
    return '%04d-%02d-%02d' % (year, month, day)


def make_score(seed, i):
    fixed = {0: 0, 7: 36, 8: 1}
    if i in fixed:
        return fixed[i]
    return 8 + num(seed, 2000 + i) % 20


def make_sessions(seed, i):
    fixed = {1: 0, 7: 1, 8: 24}
    if i in fixed:
        return fixed[i]
    return 3 + num(seed, 3000 + i) % 15


def make_id(seed, i):
    token = '%08x' % (num(seed, 9000 + i) % (16 ** 8))
    return 'v-571-' + token + '-' + ('%02d' % i)


def valid_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def valid_date(value):
    if len(value) != 10 or value[4] != '-' or value[7] != '-':
        return False
    year, month, day = value.split('-')
    if not (year.isdigit() and month.isdigit() and day.isdigit()):
        return False
    if int(month) < 1 or int(month) > 12 or int(day) < 1 or int(day) > 28:
        return False
    return True


def check_bank():
    for left in FORM_BANK:
        for right in FORM_BANK:
            if left != right and has_phrase(right, left):
                raise SystemExit('form name overlap')


def check_frames():
    if len(FRAMES) != 10:
        raise SystemExit('frame count')
    titles = []
    for spec in FRAMES:
        if sorted(spec['order']) != sorted(NEEDED):
            raise SystemExit('frame order')
        if spec['title'] in titles:
            raise SystemExit('dup title')
        titles.append(spec['title'])


def status_hits(window):
    hits = []
    for status in STATUSES:
        for cue in STATUS_CUES[status]:
            if has_phrase(window, cue):
                hits.append(status)
    return hits


def check_rows(rows):
    if not rows:
        raise SystemExit('no rows')
    ids = []
    folds = []
    risks = []
    statuses = []
    groups_run = {}
    groups_each = {}
    for row in rows:
        if set(row.keys()) != set(['id', 'sample_no', 'input', 'facts']):
            raise SystemExit('row keys')
        if 'expected' in row or 'expected' in row['facts']:
            raise SystemExit('unexpected key')
        if row['sample_no'] != SAMPLE_NO or type(row['sample_no']) is not int:
            raise SystemExit('sample_no')
        if not valid_id(row['id']) or row['id'] in ids:
            raise SystemExit('id')
        ids.append(row['id'])
        text = row['input']
        if not isinstance(text, str) or text.strip() == '':
            raise SystemExit('input')
        if '{' in text or '}' in text:
            raise SystemExit('unfilled template')
        folded = fold_input(text)
        if folded in folds:
            raise SystemExit('dup input')
        folds.append(folded)
        for collapse in (True, False):
            key = wording_key(text, collapse)
            bucket = groups_run if collapse else groups_each
            bucket[key] = bucket.get(key, 0) + 1
        facts = row['facts']
        if set(facts.keys()) != set(FACT_KEYS):
            raise SystemExit('facts keys')
        client = facts['client_name']
        date = facts['report_date']
        concern = facts['presenting_concern']
        score = facts['assessment_score']
        sessions = facts['session_count']
        risk = facts['risk_level']
        forms = facts['forms']
        if type(client) is not str or client.strip() == '' or not has_phrase(text, client):
            raise SystemExit('client_name')
        if type(date) is not str or not valid_date(date) or not has_phrase(text, date):
            raise SystemExit('report_date')
        if type(concern) is not str or concern.strip() == '' or not has_phrase(text, concern):
            raise SystemExit('presenting_concern')
        if type(score) is not int or not has_phrase(text, str(score)):
            raise SystemExit('assessment_score')
        if type(sessions) is not int or not has_phrase(text, str(sessions)):
            raise SystemExit('session_count')
        if str(score) in date.split('-') or str(sessions) in date.split('-'):
            raise SystemExit('date collision')
        if risk not in RISK_CUES:
            raise SystemExit('risk_level')
        found_levels = []
        for level in RISK_CUES:
            for cue in RISK_CUES[level]:
                if has_phrase(text, cue):
                    found_levels.append(level)
        if found_levels != [risk]:
            raise SystemExit('risk cue')
        if 'write' not in text or 'report' not in text or 'client' not in text:
            raise SystemExit('report coverage')
        if 'maintain' not in text or 'required paperwork' not in text:
            raise SystemExit('paperwork coverage')
        if type(forms) is not list or len(forms) < 1:
            raise SystemExit('forms')
        positions = []
        for form in forms:
            if set(form.keys()) != set(['form_name', 'status']):
                raise SystemExit('form keys')
            form_name = form['form_name']
            status = form['status']
            if type(form_name) is not str or form_name.strip() == '':
                raise SystemExit('form_name')
            if status not in STATUS_CUES:
                raise SystemExit('status')
            pos = find_phrase(text, form_name)
            if pos < 0:
                raise SystemExit('form missing')
            if positions and pos <= positions[-1]:
                raise SystemExit('form order')
            positions.append(pos)
            statuses.append(status)
        for idx, form in enumerate(forms):
            start = positions[idx]
            end = positions[idx + 1] if idx + 1 < len(positions) else len(text)
            hits = status_hits(text[start:end])
            if hits != [form['status']]:
                raise SystemExit('status cue')
        risks.append(risk)
    limit = len(rows)
    for bucket in (groups_run, groups_each):
        for count in bucket.values():
            if count * 2 > limit:
                raise SystemExit('wording variety')
    if len(set(risks)) < 2 or len(set(statuses)) < 2:
        raise SystemExit('enum variety')


def build_rows(seed, n):
    if n < 1 or n > 10:
        raise SystemExit('per-task must be from 1 to 10')
    check_bank()
    check_frames()
    firsts = shuffled(FIRST_NAMES, seed, 100)
    lasts = shuffled(LAST_NAMES, seed, 180)
    concerns = shuffled(CONCERNS, seed, 260)
    frame_order = shuffled(list(range(10)), seed, 70)
    risk_shift = num(seed, 42) % 2
    status_shift = num(seed, 43) % 2
    rows = []
    for i in range(n):
        client = firsts[i] + ' ' + lasts[i]
        concern = concerns[i]
        date = make_date(seed, i)
        score = make_score(seed, i)
        sessions = make_sessions(seed, i)
        risk = RISKS[i]
        risk_cue = RISK_CUES[risk][(i + risk_shift) % 2]
        count = FORM_COUNTS[i]
        mode = STATUS_MODES[i]
        bank = shuffled(FORM_BANK, seed, 6000 + i * 40)
        forms = []
        for j in range(count):
            if mode == 'cycle':
                status = STATUSES[(i + j + status_shift) % 3]
            else:
                status = mode
            cues = STATUS_CUES[status]
            cue = cues[(i + j + status_shift) % len(cues)]
            forms.append({
                'form_name': bank[j],
                'status': status,
                'cue': cue,
            })
        spec = FRAMES[frame_order[i]]
        text = render_frame(spec, {
            'client_name': client,
            'report_date': date,
            'presenting_concern': concern,
            'assessment_score': score,
            'session_count': sessions,
            'risk_cue': risk_cue,
        }, forms)
        facts_forms = []
        for form in forms:
            facts_forms.append({
                'form_name': form['form_name'],
                'status': form['status'],
            })
        facts = {
            'client_name': client,
            'report_date': date,
            'presenting_concern': concern,
            'assessment_score': score,
            'risk_level': risk,
            'session_count': sessions,
            'forms': facts_forms,
        }
        rows.append({
            'id': make_id(seed, i),
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args(argv)
    rows = build_rows(args.seed, args.per_task)
    check_rows(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main(sys.argv[1:])
