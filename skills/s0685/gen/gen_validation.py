import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 685

STATUSES = ('active', 'transferred', 'withdrawn')

CUES = {
    'active': ('currently enrolled', 'active'),
    'transferred': ('transferred out', 'transfer'),
    'withdrawn': ('withdrawn', 'withdrawal'),
}

CLAUSES = {
    'currently enrolled': 'the child is currently enrolled for the term',
    'active': 'the child is active for the term',
    'transferred out': 'the child transferred out before this week',
    'transfer': 'the file is a transfer from another school',
    'withdrawn': 'the child is withdrawn from the roll',
    'withdrawal': 'a withdrawal was completed by the office',
}

SCHOOLS = (
    'Cedar Lane Elementary',
    'North Fork Elementary',
    'Hilltop Elementary',
    'Riverside Elementary',
    'Oak Bend Elementary',
    'Willow Park Elementary',
    'Maple Court Elementary',
    'Pine Street Elementary',
    'Lakeside Elementary',
    'Brookside Elementary',
)

TEACHERS = (
    'Marcia Ellison',
    'Robert Hale',
    'June Patel',
    'Owen Briggs',
    'Clara Nguyen',
    'Helen Cho',
    'Samuel Ortiz',
    'Ruth Keller',
    'Patrick Okonkwo',
    'Diane Frost',
)

LINE_NAMES = (
    'legal name',
    'date of birth',
    'home address',
    'parent or guardian',
    'immunization dates',
)

FIELD_CYCLE = (5, 4, 2, 0, 5, 3, 1, 5, 4, 2)
GRADE_CYCLE = (14, 0, 7, 3, 21, 1, 9, 0, 16, 6)

TEMPLATES = [
    '''
    {school}
    Homeroom cumulative folder cover

    Pupil {sid}
    Homeroom teacher {teacher}

    {membership}

    This cover sits on the student records {teacher} maintains. Laws on pupil files, the district policies for cumulative folders, and the administrative regulations for homeroom files all govern this packet. The work is to keep the student records accurate and complete. Inside the folder are the cumulative card, the attendance register, and the grade book.

    The inner face names these required lines: {lines}. The clerk wrote this tally of filled lines: {fields}.

    Attendance register. Total written on the record is {recorded}. Daily entries are rolled into months as {days}. Sum of the daily entries is {computed}.

    Grade book proof. Entries that show a valid mark and a date come to {grades}.
    ''',
    '''
    Registrar packet for the records week
    {school}
    To {teacher}
    Pupil {sid}

    Please maintain these student records before the week closes. The attached sheets are the grade book proof, the attendance register, the cumulative card, and a copy of the rules.

    Entries that show a valid mark and a date come to {grades}.

    The figure already written on the record is {recorded}. Daily entries are rolled into months as {days}. Adding the daily entries produces {computed}. The written figure and the added daily entries stay side by side so the register can be reconciled.

    Required lines are {lines}. Filled lines, marked on the card flap, total {fields}.

    {membership}

    Accurate and complete student records are what laws, the district policies, and the administrative regulations require of this homeroom.
    ''',
    '''
    Records maintenance checklist
    Site {school}
    Teacher {teacher}
    Pupil {sid}

    Use this checklist to maintain accurate and complete student records. The office posted the authorities in this order: administrative regulations for elementary files, district policies on cumulative cards, and laws on pupil records. Clipped behind the checklist are the grade book, the attendance register, and the cumulative card.

    Entries that show a valid mark and a date: {grades}.

    Year figure written on the record: {recorded}. Daily entries rolled into months: {days}. The daily entries add to {computed}.

    The required lines are {lines}. The checklist count of filled lines is {fields}.

    {membership}
    ''',
    '''
    Attendance and folder reconciliation
    {school}
    Prepared by {teacher}
    Pupil {sid}

    {teacher} uses this packet to maintain student records so they stay accurate and complete. Laws require the attendance page to be checked against the daily entries, district policies require the cumulative lines, and administrative regulations require every kept grade to show a valid mark and a date. The packet holds the attendance register, the cumulative card, and the grade book.

    Header figure written on the record: {recorded}. Daily entries are rolled into months as {days}. Addition of the daily entries comes to {computed}. The cumulative card lists {lines}. Filled lines counted on the card come to {fields}. The grade book shows {grades} entries with a valid mark and a date.

    {membership}
    ''',
    '''
    Conference folder before family meetings
    {school}

    {teacher} maintains the student records for {sid} so the homeroom copy stays accurate and complete. Laws, district policies, and administrative regulations all require that work. The conference folder holds the attendance book, the grade book, and the cumulative card.

    Handwritten year figure on the record: {recorded}. Daily entries are rolled into months as {days}. The added daily entries come to {computed}. Where the written figure and the added daily entries disagree, the book is corrected before the meeting.

    The grade book holds {grades} entries that show a valid mark and a date. The cumulative card lists {lines}. Filled lines noted in the margin come to {fields}.

    {membership}
    ''',
    '''
    Cumulative binder tab
    {school}
    Pupil {sid}
    Teacher {teacher}

    This tab is how {teacher} maintains accurate and complete student records. The binder opens onto pupil-record laws, then the district policies, then the administrative regulations, and then the cumulative card, the attendance register, and the grade book.

    The required lines are {lines}. Filled lines counted on the tab come to {fields}.

    Register figure written on the record: {recorded}. Daily entries are rolled into months as {days}. Daily entries add up to {computed}.

    Entries that show a valid mark and a date come to {grades}.

    {membership}
    ''',
    '''
    Homeroom records log
    {school}

    {teacher} opened the student records for {sid} during the morning records block. The block exists so the teacher can maintain accurate and complete student records, which laws, district policies, and administrative regulations require. On the desk are the attendance register, the grade book, and the cumulative card.

    Figure written on the record during the block: {recorded}. Daily entries are rolled into months as {days}. The addition line shows {computed}.

    The grade book has {grades} entries that show a valid mark and a date. The cumulative card names {lines}. Filled lines counted during the block come to {fields}.

    {membership}
    ''',
    '''
    Monitoring sample for a records visit
    Site {school}
    Teacher {teacher}
    Pupil {sid}

    The sample tests whether the homeroom can maintain accurate and complete student records. Reviewers read laws, then district policies, then administrative regulations. The sample sleeve contains the cumulative card, the attendance register, and the grade book.

    The required lines are {lines}. Filled lines shown to the reviewers come to {fields}.

    The cumulative card states the following. {membership}

    Figure written on the record in the sleeve: {recorded}. Daily entries are rolled into months as {days}. Added daily entries in the sleeve total {computed}. Both the written figure and the added daily entries remain in the sleeve.

    Entries that show a valid mark and a date come to {grades}.
    ''',
    '''
    Homeroom file jacket
    {school}
    Jacket for {sid}
    Teacher {teacher}

    {teacher} uses this jacket to maintain accurate and complete student records for the homeroom. District policies speak to a complete card, laws speak to accurate attendance, and administrative regulations speak to grades that keep a valid mark and a date. The jacket holds the cumulative card, the attendance register, and the grade book.

    Required lines on the jacket: {lines}. Filled lines counted on the jacket come to {fields}.
    Figure written on the record inside the jacket: {recorded}.
    Daily entries rolled into months: {days}.
    Jacket addition of the daily entries is {computed}.
    Entries that show a valid mark and a date: {grades}.

    {membership}
    ''',
    '''
    End-of-term note on the homeroom file
    {teacher} certifies the student records for {sid} at {school}. The note says the file was maintained so it can be offered as accurate and complete under laws, district policies, and administrative regulations. Attached are the attendance register, the grade book, and the cumulative card.

    The attendance register was read two ways. Figure written on the record for this term: {recorded}. Daily entries are rolled into months as {days}. The certified sum of the daily entries is {computed}. The grade book was counted where a valid mark and a date both appear, and that count is {grades}. The cumulative card lists {lines}. Filled lines counted for the certification come to {fields}.

    {membership}
    ''',
]


def draw(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def dedent(text):
    lines = text.strip(NL).split(NL)
    indents = []
    for line in lines:
        if line.strip():
            indents.append(len(line) - len(line.lstrip(' ')))
    cut = min(indents) if indents else 0
    kept = []
    for line in lines:
        if line.strip():
            kept.append(line[cut:])
        else:
            kept.append('')
    return NL.join(kept).strip()


def month_parts(total, salt):
    count = 9
    if total == 0:
        return [0] * count
    base = total // count
    extra = total % count
    parts = [base + (1 if i < extra else 0) for i in range(count)]
    rot = salt % count
    return parts[rot:] + parts[:rot]


def line_list(index):
    start = index % len(LINE_NAMES)
    names = LINE_NAMES[start:] + LINE_NAMES[:start]
    return ', '.join(names[:-1]) + ', and ' + names[-1]


def membership_sentence(cue):
    clause = CLAUSES[cue]
    return clause[0].upper() + clause[1:] + '.'


def number_token(text, token):
    start = 0
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        left = text[found - 1] if found else ''
        end = found + len(token)
        right = text[end] if end < len(text) else ''
        if not left.isdigit() and not right.isdigit():
            return True
        start = found + 1


def phrase_token(text, phrase):
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        left = text[found - 1] if found else ' '
        end = found + len(phrase)
        right = text[end] if end < len(text) else ' '
        if not left.isalnum() and not right.isalnum():
            return True
        start = found + 1


def normalize_wording(text):
    out = []
    prev_digit = False
    prev_space = False
    for ch in text:
        if ch.isdigit():
            if not prev_digit:
                out.append('0')
            prev_digit = True
            prev_space = False
        elif ch.isspace():
            if not prev_space:
                out.append(' ')
            prev_space = True
            prev_digit = False
        else:
            out.append(ch)
            prev_digit = False
            prev_space = False
    return ''.join(out).strip()


def assert_stated(text, facts, cue):
    if facts['student_id'] not in text:
        raise RuntimeError('student id missing')
    if not phrase_token(text, cue):
        raise RuntimeError('cue missing')
    for phrases in CUES.values():
        for phrase in phrases:
            if phrase == cue:
                continue
            if phrase_token(text, phrase):
                raise RuntimeError('extra cue')
    for key in (
        'required_fields_present',
        'attendance_recorded_total',
        'attendance_computed_total',
        'grade_entries_valid',
    ):
        if not number_token(text, str(facts[key])):
            raise RuntimeError('number missing')


def build(seed, index):
    primary = draw(seed, index + 1)
    status = STATUSES[(draw(seed, 0)[0] + index) % 3]
    cue = CUES[status][index % 2]
    fields = FIELD_CYCLE[index % 10]
    if not 0 <= fields <= 5:
        raise RuntimeError('fields')
    grades = GRADE_CYCLE[index % 10]
    if grades:
        grades += primary[1] % 4
    if index % 10 == 3:
        recorded = 0
        computed = 0
    else:
        if status == 'active':
            recorded = 155 + (primary[2] % 26)
        elif status == 'transferred':
            recorded = 40 + (primary[2] % 50)
        else:
            recorded = 20 + (primary[2] % 70)
        mode = index % 3
        if mode == 0:
            computed = recorded
        elif mode == 1:
            computed = recorded - (1 + primary[3] % 6)
        else:
            computed = recorded + (1 + primary[3] % 4)
    if recorded < 0 or computed < 0:
        raise RuntimeError('negative attendance')
    sid = 'STU-%d' % (3000 + index * 17 + (primary[4] % 17))
    parts = month_parts(computed, primary[5])
    if sum(parts) != computed:
        raise RuntimeError('bad sum')
    mapping = {
        'school': SCHOOLS[primary[6] % len(SCHOOLS)],
        'teacher': TEACHERS[primary[7] % len(TEACHERS)],
        'sid': sid,
        'membership': membership_sentence(cue),
        'fields': fields,
        'recorded': recorded,
        'computed': computed,
        'grades': grades,
        'days': ', '.join(str(part) for part in parts),
        'lines': line_list(index),
    }
    text = dedent(TEMPLATES[index % len(TEMPLATES)]).format(**mapping)
    facts = {
        'student_id': sid,
        'enrollment_status': status,
        'required_fields_present': fields,
        'attendance_recorded_total': recorded,
        'attendance_computed_total': computed,
        'grade_entries_valid': grades,
    }
    assert_stated(text, facts, cue)
    return {
        'id': 'v-t685-%02d' % index,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    rows = []
    folded = []
    wordings = []
    for index in range(args.per_task):
        row = build(args.seed, index)
        key = ' '.join(row['input'].lower().split())
        if key in folded:
            raise RuntimeError('duplicate input')
        folded.append(key)
        wordings.append(normalize_wording(row['input']))
        rows.append(row)
    if len(rows) >= 2:
        statuses = set(row['facts']['enrollment_status'] for row in rows)
        if len(statuses) < 2:
            raise RuntimeError('statuses')
        limit = len(rows) / 2.0
        for item in set(wordings):
            if wordings.count(item) > limit:
                raise RuntimeError('wording')
    for row in rows:
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main()
