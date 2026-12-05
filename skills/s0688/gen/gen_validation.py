import argparse
import hashlib
import json


# Blind validation cases for secondary CTE student-record maintenance.

SAMPLE_NO = 688

FIRST_NAMES = [
    'Mara', 'Caleb', 'Elena', 'Priya', 'Owen', 'Lila', 'Hugo', 'Nadia',
    'Felix', 'Rosa', 'Ivan', 'Tess', 'Noel', 'Adele', 'Marco', 'Willa',
    'Seth', 'Ingrid', 'Paolo', 'Freya', 'Nora', 'Simon', 'Clara', 'Edith',
    'Ruben', 'Leona', 'Oscar', 'Helen', 'Victor', 'Jonas',
]

LAST_NAMES = [
    'Lindqvist', 'Nguyen', 'Voss', 'Okonkwo', 'Brandt', 'Pell', 'Moreau',
    'Sato', 'Ibarra', 'Keller', 'Duarte', 'Holm', 'Petrov', 'Lang', 'Costa',
    'Berg', 'Quinn', 'Adler', 'Novak', 'Hale', 'Vogel', 'Singh', 'Park',
    'Brennan', 'Cho', 'Meyer', 'Walsh', 'Ortega', 'Dalton', 'Ferris',
]

PROGRAMS = [
    'Welding Technology',
    'Automotive Service',
    'Culinary Arts',
    'Health Sciences',
    'Carpentry',
    'Graphic Communications',
    'Agricultural Mechanics',
    'Early Childhood Care',
    'Electrical Trades',
    'Information Support',
    'Building Construction',
    'Diesel Mechanics',
]

SCHOOLS = [
    'North Harbor Secondary',
    'Cedar Plain High School',
    'Millford Career Center',
    'Oak Ridge Technical High',
    'Westfield Secondary School',
    'Pine County Career Academy',
    'Lakeview Technical High',
    'Red Clay High School',
    'Summit Career Center',
    'Brookside Secondary',
]

TEACHERS = [
    'Helen Cho',
    'Marco Pell',
    'Adele Novak',
    'Ruben Walsh',
    'Ingrid Sato',
    'Victor Lang',
    'Nora Berg',
    'Simon Ortega',
    'Clara Meyer',
    'Owen Brandt',
]

PREFIXES = ['STU-', 'CTE-', 'SID-', 'PUP-', 'ID-', 'S-']

TERMS = [
    '2024-08-19',
    '2024-08-26',
    '2024-09-03',
    '2025-01-13',
    '2025-01-21',
    '2025-08-18',
    '2025-08-25',
    '2025-09-02',
    '2026-01-12',
    '2026-01-20',
]

STATUSES = ['active', 'withdrawn', 'completed']

CUES = {
    'active': ['currently enrolled', 'active'],
    'withdrawn': ['withdrew', 'withdrawn'],
    'completed': ['completed', 'graduated'],
}

SESSIONS = ['morning shop', 'afternoon shop', 'split-day shop']
WINGS = ['north wing', 'south wing', 'east wing', 'west wing']
SEALS = [
    'amber', 'birch', 'cobalt', 'dune', 'ember', 'flint', 'grove', 'hazel',
    'ivory', 'jasper',
]


class Packet:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


def digest_for(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def cue_sentence(cue):
    if cue == 'currently enrolled':
        return 'The pupil is currently enrolled in the career program.'
    if cue == 'active':
        return 'The pupil is active in the career program.'
    if cue == 'withdrew':
        return 'The pupil withdrew from the career program.'
    if cue == 'withdrawn':
        return 'The pupil is withdrawn from the career program.'
    if cue == 'completed':
        return 'The pupil completed the career program.'
    return 'The pupil graduated from the career program.'


def choose_year(n, h):
    if n % 10 == 6:
        return 2011
    if n % 10 == 9:
        return 2007
    return 2008 + (h[8] % 3)


def choose_possible(n, h):
    if n % 10 == 2:
        return 90
    if n % 10 == 7:
        return 180
    return 100 + (h[9] % 71)


def choose_absent(n, possible, h):
    if n % 10 == 3:
        return 0
    if n % 10 == 1:
        return possible
    if n % 10 == 4:
        return 1
    return 2 + (h[10] % min(9, possible - 2))


def choose_term(n, h):
    if n % 10 == 5:
        return '2026-01-20'
    if n % 10 == 8:
        return '2024-08-26'
    return TERMS[h[7] % len(TERMS)]


def make_sid(n, h, year):
    prefix = PREFIXES[n % len(PREFIXES)]
    raw = (h[13] << 8) | h[14]
    num = 10000 + ((n * 7919 + raw) % 90000)
    sid = prefix + str(num)
    guard = 0
    while str(year) in sid and guard < 50:
        num = 10000 + ((num + 23) % 90000)
        sid = prefix + str(num)
        guard += 1
    return sid


def layout_jacket(p):
    return (
        f'{p.school}\n'
        f'Cumulative folder jacket\n'
        f'Career and Technical Education\n'
        f'Filed by {p.teacher}\n'
        f'\n'
        f'Maintain accurate and complete student records as required by law, '
        f'district policy, and administrative regulations. {p.teacher} is doing '
        f'that work with this jacket for the {p.session} in the {p.wing}. The shop '
        f'attendance book is clipped to the front. The program-office slip is '
        f'clipped behind it. Both were reconciled and then placed in the cumulative '
        f'cabinet when the jacket is signed. Clerk tag {p.seal}.\n'
        f'\n'
        f'Shop attendance book footing\n'
        f'The instructional calendar lists {p.possible} days.\n'
        f'Absences posted for this pupil: {p.absent}.\n'
        f'\n'
        f'Program-office slip\n'
        f'Program of study: {p.program}.\n'
        f'Term start: {p.term}.\n'
        f'{p.sentence}\n'
        f'\n'
        f'Identity taken from the slip\n'
        f'The slip names {p.name}.\n'
        f'District identifier on the slip: {p.sid}.\n'
        f'Year of birth on the slip: {p.year}.\n'
        f'\n'
        f'Jacket note\n'
        f'Safety card is on file. Emergency contact card is on file. '
        f'{p.teacher} signs the jacket and shelves it as the student record.\n'
    )


def layout_register(p):
    return (
        f'{p.school}\n'
        f'Daily shop register\n'
        f'Teacher of the shop: {p.teacher}\n'
        f'\n'
        f'This register is the source {p.teacher} uses to maintain student records '
        f'for the {p.session} in the {p.wing}. The register has to be accurate. '
        f'The register has to be complete. That duty sits in the attendance law, '
        f'in district policy, and in the administrative regulations for secondary '
        f'career programs. Clerk tag {p.seal}.\n'
        f'\n'
        f'Register line for the term that begins {p.term}\n'
        f'Pupil name on the line is {p.name} and the district identifier on the line is {p.sid}.\n'
        f'Year of birth written at the end of the line: {p.year}.\n'
        f'The program on the line is {p.program}.\n'
        f'{p.sentence}\n'
        f'Instructional days on the register calendar: {p.possible}.\n'
        f'Days the register marks absent: {p.absent}.\n'
        f'\n'
        f'{p.teacher} totals the line on Friday and files the register with the cumulative student records.\n'
    )


def layout_packet(p):
    return (
        f'PACKET COVER\n'
        f'{p.school}\n'
        f'From the desk of {p.teacher}\n'
        f'\n'
        f'Two papers are stapled under this cover so the office can maintain '
        f'accurate and complete student records for the {p.session} in the {p.wing}. '
        f'Law requires the file. District policy requires the file. Administrative '
        f'regulations require the file. {p.teacher} reconciled the papers before '
        f'stapling. Clerk tag {p.seal}.\n'
        f'\n'
        f'Paper one, identity and program\n'
        f'{p.name} / {p.sid}\n'
        f'Born {p.year}. Program {p.program}. Term start {p.term}.\n'
        f'{p.sentence}\n'
        f'\n'
        f'Paper two, attendance footing brought from the shop\n'
        f'{p.possible} instructional days stand on the shop calendar.\n'
        f'{p.absent} absences stand in the shop book.\n'
        f'\n'
        f'The stapled packet is the maintained student record. A clerk may not '
        f'separate the papers.\n'
    )


def layout_update(p):
    if p.status == 'active':
        title = 'Open-file continuation sheet'
        move = 'leaves the folder in the open cabinet'
    elif p.status == 'withdrawn':
        title = 'Separation shelf sheet'
        move = 'carries the folder to the separation shelf'
    else:
        title = 'Finished-program shelf sheet'
        move = 'carries the folder to the finished-program shelf'
    return (
        f'{p.school}\n'
        f'{title}\n'
        f'Prepared by {p.teacher}\n'
        f'\n'
        f'{p.teacher} {move} for the {p.session} in the {p.wing} after checking '
        f'the papers. The point of the sheet is to maintain accurate and complete '
        f'student records as required by law, district policy, and administrative '
        f'regulations. Clerk tag {p.seal}.\n'
        f'\n'
        f'Papers checked\n'
        f'Birth year {p.year} belongs to {p.name}, district identifier {p.sid}.\n'
        f'The program paper says {p.program} and the term start {p.term}.\n'
        f'{p.sentence}\n'
        f'The shop paper shows {p.absent} absences and {p.possible} instructional days.\n'
        f'\n'
        f'Emergency card: present. Safety acknowledgement: present. '
        f'{p.teacher} files the sheet with the folder.\n'
    )


def layout_memo(p):
    return (
        f'MEMORANDUM\n'
        f'{p.school}\n'
        f'To: Cumulative records clerk\n'
        f'From: {p.teacher}, career and technical education\n'
        f'Subject: Student records for the {p.session}\n'
        f'\n'
        f'Please maintain the official student records from the papers described '
        f'in this memo. They need to stay accurate and complete. I am sending this '
        f'because law, district policy, and administrative regulations do not let '
        f'a shop in the {p.wing} keep a private book that never reaches the '
        f'cumulative file. I reconciled the book to the class list before writing. '
        f'Clerk tag {p.seal}.\n'
        f'\n'
        f'My book shows {p.absent} absences. The calendar behind that book has '
        f'{p.possible} instructional days. The class list names the program '
        f'{p.program}. {p.sentence} The term start on the class list is {p.term}. '
        f'The pupil is {p.name}, the district identifier is {p.sid}, and the birth '
        f'year is {p.year}.\n'
        f'\n'
        f'Please file this memo, the class list, and the book footing together.\n'
        f'{p.teacher}\n'
    )


def layout_audit(p):
    return (
        f'{p.school}\n'
        f'Student-records audit bundle\n'
        f'Assembled for review by {p.teacher}\n'
        f'Wing: {p.wing}. Session: {p.session}. Clerk tag {p.seal}.\n'
        f'\n'
        f'Audit question. Did this teacher maintain accurate and complete student '
        f'records as required by law, district policy, and administrative regulations?\n'
        f'\n'
        f'The bundle answers with the folder itself, not with a summary grid.\n'
        f'\n'
        f'Inside the folder the auditor will find the program {p.program} and the '
        f'term start {p.term}. {p.sentence} The shop calendar in the folder lists '
        f'{p.possible} instructional days, and the absence marks total {p.absent}. '
        f'The vital line shows birth year {p.year} for {p.name}. The district '
        f'identifier on that line is {p.sid}.\n'
        f'\n'
        f'{p.teacher} certifies that the folder in this bundle is the folder the shop maintains.\n'
    )


def layout_conference(p):
    return (
        f'{p.school}\n'
        f'Notes from a records conference\n'
        f'Career teacher: {p.teacher}\n'
        f'The {p.session} meets in the {p.wing}. Clerk tag {p.seal}.\n'
        f'\n'
        f'We met so the teacher can maintain the student records, keeping them '
        f'accurate and keeping them complete. The conference is required by law. '
        f'It is also required by district policy and by administrative regulations. '
        f'I read the folder aloud and then filed these notes in front of the folder.\n'
        f'\n'
        f'Aloud, the folder gave district identifier {p.sid} for {p.name}. '
        f'It gave birth year {p.year}. It gave the program {p.program}. '
        f'{p.sentence} It gave the term start {p.term}. It gave {p.possible} '
        f'instructional days and {p.absent} absences.\n'
        f'\n'
        f'No one corrected a figure at the table. {p.teacher} returned the folder '
        f'to the cabinet the same afternoon.\n'
    )


def layout_roster(p):
    return (
        f'{p.school}\n'
        f'Opening-week roster oath\n'
        f'Shop teacher {p.teacher}\n'
        f'\n'
        f'I, {p.teacher}, maintain accurate and complete student records for my '
        f'{p.session} in the {p.wing}, as required by law, district policy, and '
        f'administrative regulations. I posted one roster line this week. The line '
        f'is the student record. Clerk tag {p.seal}.\n'
        f'\n'
        f'The line begins with absences {p.absent} and instructional days {p.possible}. '
        f'Next on the line is the term start {p.term}. Next is the program {p.program}. '
        f'{p.sentence} The line ends with {p.name}, district identifier {p.sid}, '
        f'birth year {p.year}.\n'
        f'\n'
        f'I signed the roster and put it in the cumulative drawer.\n'
    )


def layout_receipt(p):
    return (
        f'WINDOW RECEIPT\n'
        f'{p.school} student records window\n'
        f'Clerk tag {p.seal}. {p.session}, {p.wing}.\n'
        f'\n'
        f'Received from {p.teacher} a folder to maintain. The window will not shelve '
        f'a folder unless it is accurate and complete. Law, district policy, and '
        f'administrative regulations are posted on the wall above the window, and '
        f'the clerk checked this folder against them.\n'
        f'\n'
        f'First sheet in the stack: attendance. Absences {p.absent}. Instructional days {p.possible}.\n'
        f'Second sheet in the stack: program {p.program}, term start {p.term}. {p.sentence}\n'
        f'Third sheet in the stack: {p.name}, {p.sid}, birth year {p.year}.\n'
        f'\n'
        f'The clerk stamped the folder received and handed this receipt to {p.teacher}.\n'
    )


def layout_monthly(p):
    return (
        f'{p.school}\n'
        f'Month-end student records note\n'
        f'{p.teacher}, career and technical teacher\n'
        f'{p.session} in the {p.wing}. Clerk tag {p.seal}.\n'
        f'\n'
        f'This note is the act of record maintenance for the month. I maintain the '
        f'student records so they stay accurate and complete, because law, district '
        f'policy, and administrative regulations require a current folder and not a '
        f'stack of loose scratch paper.\n'
        f'\n'
        f'Scratch paper I folded into the folder this month names {p.program} as the '
        f'program and {p.term} as the term start. {p.sentence} The same paper lists '
        f'instructional days at {p.possible} and absences at {p.absent}. I copied the '
        f'vital line as {p.name}, {p.sid}, birth year {p.year}.\n'
        f'\n'
        f'The scratch paper is now behind the jacket flap. The note is in front of it.\n'
    )


def build_row(seed, n, seen):
    h = digest_for(seed, n)
    status = STATUSES[n % 3]
    cue = CUES[status][h[1] % 2]
    first = FIRST_NAMES[h[2] % len(FIRST_NAMES)]
    last = LAST_NAMES[h[3] % len(LAST_NAMES)]
    name = f'{first} {last}'
    teacher = TEACHERS[h[4] % len(TEACHERS)]
    if teacher == name:
        teacher = TEACHERS[(h[4] + 5) % len(TEACHERS)]
    program = PROGRAMS[h[5] % len(PROGRAMS)]
    school = SCHOOLS[h[6] % len(SCHOOLS)]
    term = choose_term(n, h)
    year = choose_year(n, h)
    possible = choose_possible(n, h)
    absent = choose_absent(n, possible, h)
    sid = make_sid(n, h, year)
    session = SESSIONS[h[15] % len(SESSIONS)]
    wing = WINGS[h[16] % len(WINGS)]
    seal = SEALS[n % len(SEALS)]
    if n >= len(SEALS):
        seal = seal + ' ' + SEALS[(n // len(SEALS)) % len(SEALS)]
    packet = Packet(
        school=school,
        teacher=teacher,
        session=session,
        wing=wing,
        seal=seal,
        possible=possible,
        absent=absent,
        program=program,
        term=term,
        sentence=cue_sentence(cue),
        name=name,
        sid=sid,
        year=year,
        status=status,
    )
    layouts = [
        layout_jacket,
        layout_register,
        layout_packet,
        layout_update,
        layout_memo,
        layout_audit,
        layout_conference,
        layout_roster,
        layout_receipt,
        layout_monthly,
    ]
    base = layouts[n % len(layouts)](packet)
    text = base
    squash = ' '.join(text.lower().split())
    extra = 0
    while squash in seen:
        extra += 1
        text = base + ('Filing mark ' * extra) + 'stays with the folder.\n'
        squash = ' '.join(text.lower().split())
    seen.add(squash)
    facts = {
        'student': {
            'name': name,
            'student_id': sid,
            'birth_year': year,
        },
        'enrollment': {
            'program': program,
            'status': status,
            'term_start': term,
        },
        'attendance': {
            'days_possible': possible,
            'days_absent': absent,
        },
    }
    return {
        'id': f'v-s688-{n:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    seen = set()
    for n in range(args.per_task):
        print(json.dumps(build_row(args.seed, n, seen)))


if __name__ == '__main__':
    main()
