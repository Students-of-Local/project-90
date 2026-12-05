# Blind validation cases for geography faculty records, family s0644.

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 644

FIRST = [
    'Mara', 'Jonas', 'Priya', 'Owen', 'Helena', 'Samuel', 'Ruth', 'Theo',
    'Naomi', 'Grace', 'Peter', 'Claire', 'Martin', 'Elena', 'Hugh', 'Sofia',
    'Walter', 'Beatrice', 'Isaac', 'Freya', 'Lydia', 'Nolan', 'Adele', 'Victor',
    'Celia', 'Roman', 'Ingrid', 'Malik', 'Tessa', 'Julian',
]
LAST = [
    'Ellison', 'Hale', 'Nandakumar', 'Briggs', 'Costa', 'Okonkwo', 'Adelman',
    'Marchetti', 'Feld', 'Okada', 'Langston', 'Dubois', 'Shaw', 'Petrov',
    'Brennan', 'Almeida', 'Holm', 'Navarro', 'Lindstrom', 'Cho', 'Ibarra',
    'Novak', 'Keller', 'Sato', 'Moreau', 'Dalton', 'Berg', 'Quiroz', 'Ashford',
    'Pell',
]
MIDDLES = ['Jean', 'Lee', 'Ann', 'Jose', 'Ray', 'Sue']
POOL = [
    'Physical geography lab',
    'Regional map practical',
    'Climate systems essay',
    'GIS exercise',
    'Midterm examination',
    'Field notebook',
    'Hazard brief',
    'Population seminar',
    'Cartography project',
    'Final examination',
    'Reading response',
    'Landform quiz',
    'Urban geography paper',
    'Soils practicum',
    'Ocean circulation quiz',
    'Political geography essay',
    'Remote sensing lab',
    'Capstone presentation',
    'Biome sketch',
    'Watershed report',
]
COURSES = [
    'World Regional Geography',
    'Physical Geography',
    'Climatology',
    'Urban Geography',
    'Cartography and Visualization',
    'Geography of Hazards',
    'Biogeography',
    'Political Geography',
    'Remote Sensing',
    'Geomorphology',
]
TERMS = ['Autumn term', 'Spring term', 'Winter term', 'Summer term']
HALLS = [
    'East Hall', 'Maple Hall', 'River Hall', 'Quarry Hall', 'Cedar Hall',
    'Lakeside Hall', 'Orchard Hall', 'Bridge Hall', 'Meadow Hall', 'Station Hall',
]
INSTRUCTORS = [
    'Prof. Helen Ward',
    'Prof. Chris Phelps',
    'Dr. Nadia Brooks',
    'Dr. Leon Hart',
    'Prof. Maya Singh',
    'Dr. Eric Vogel',
    'Prof. Paul Estevez',
    'Dr. Nina Calder',
    'Prof. Seth Harlow',
    'Dr. Amy Tolland',
]
MAINTAIN = [
    'Use this geography faculty packet to maintain student attendance records, grades, and other required records.',
    'The registrar asked the instructor to maintain student attendance records, grades, and other required records for the course.',
    'Bind these sheets and maintain student attendance records, grades, and other required records from them.',
    'This certification is the working copy used to maintain student attendance records, grades, and other required records.',
    'Start from the blank checklist and maintain student attendance records, grades, and other required records.',
    'The extra-credit mark is already in the grades; maintain student attendance records, grades, and other required records as printed.',
    'The short meeting calendar is the attendance source; maintain student attendance records, grades, and other required records.',
    'The laboratory grade sheet is filed here; maintain student attendance records, grades, and other required records.',
    'Excused meetings count as attendance on this roster; maintain student attendance records, grades, and other required records.',
    'Excused meetings are absences on this roster; maintain student attendance records, grades, and other required records.',
]
COUNTS = [3, 1, 4, 2, 3, 2, 5, 2, 3, 2]


def rng(seed, n, k):
    material = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    mixed = hashlib.sha256(material + k.to_bytes(2, 'big')).digest()
    return int.from_bytes(mixed[:8], 'big')


def token(n):
    if isinstance(n, float) and not n.is_integer():
        return f'{n:.1f}'
    return str(int(n))


def show(n):
    return token(n)


def as_num(n):
    if isinstance(n, float) and not n.is_integer():
        return float(n)
    return int(n)


def pct(n, as_word):
    t = token(n)
    if as_word:
        return f'{t} percent'
    return f'{t}%'


def tokens_of(s):
    cleaned = []
    for ch in s:
        if ch.isalnum() or ch == ' ':
            cleaned.append(ch)
        else:
            cleaned.append(' ')
    return set(''.join(cleaned).split())


def doc(paragraphs):
    return '\n\n'.join(paragraphs) + '\n'


def lined(lines):
    return '\n'.join(lines)


def fail(msg):
    sys.stderr.write(msg + '\n')
    sys.exit(1)


def choose_student(seed, n, role, used):
    for bump in range(80):
        fi = (rng(seed, n, 1) + n + bump) % len(FIRST)
        li = (rng(seed, n, 2) + 3 * n + bump) % len(LAST)
        first = FIRST[fi]
        last = LAST[li]
        if role == 4:
            mid = MIDDLES[(rng(seed, n, 3) + bump) % len(MIDDLES)]
            name = f'{first} {mid} {last}'
        elif role == 5:
            li2 = (li + 5 + bump) % len(LAST)
            if LAST[li2] == last:
                li2 = (li2 + 1) % len(LAST)
            name = f'{first} {last}-{LAST[li2]}'
        else:
            name = f'{first} {last}'
        if name not in used and name.strip() == name and '  ' not in name:
            return name
    fail('name pool exhausted')


def choose_instructor(seed, n, student):
    banned = tokens_of(student)
    for bump in range(len(INSTRUCTORS)):
        name = INSTRUCTORS[(rng(seed, n, 4) + bump) % len(INSTRUCTORS)]
        if tokens_of(name).isdisjoint(banned):
            return name
    return 'the course instructor'


def choose_course(seed, n, names):
    low = [nm.lower() for nm in names]
    for bump in range(len(COURSES)):
        course = COURSES[(rng(seed, n, 5) + bump) % len(COURSES)]
        cl = course.lower()
        if any(cl in nm or nm in cl for nm in low):
            continue
        return course
    return 'Seminar in Geography'


def pick_names(seed, n, count):
    order = sorted(range(len(POOL)), key=lambda j: rng(seed, n, 100 + j))
    return [POOL[j] for j in order[:count]]


def session_block(seed, n, role):
    if role == 0:
        total = 24 + rng(seed, n, 10) % 13
        attended = total
        req = 8
        pres = 1 + rng(seed, n, 11) % 7
    elif role == 1:
        total = 12 + rng(seed, n, 10) % 10
        attended = 0
        req = 5 + rng(seed, n, 11) % 6
        pres = req
    elif role == 2:
        total = 20 + rng(seed, n, 10) % 11
        attended = 1 + rng(seed, n, 11) % 3
        req = 9
        pres = 4
    elif role == 3:
        total = 16 + rng(seed, n, 10) % 9
        attended = total // 2
        req = 5 + rng(seed, n, 11) % 4
        pres = req
    elif role == 4:
        total = 28 + rng(seed, n, 10) % 10
        attended = total - (2 + rng(seed, n, 11) % 6)
        req = 6 + rng(seed, n, 12) % 5
        pres = 0
    elif role == 5:
        total = 18 + rng(seed, n, 10) % 8
        attended = min(total, 8 + rng(seed, n, 11) % 8)
        req = 10
        pres = 6
    elif role == 6:
        total = 8 + rng(seed, n, 10) % 5
        attended = total - 1
        req = 4 + rng(seed, n, 11) % 3
        pres = req - 1
    elif role == 7:
        total = 40 + rng(seed, n, 10) % 6
        attended = total - (1 + rng(seed, n, 11) % 5)
        req = 12
        pres = 11
    elif role == 8:
        total = 15 + rng(seed, n, 10) % 8
        attended = min(total, 3 + rng(seed, n, 11) % 7)
        req = 8
        pres = 2
    else:
        total = 26 + rng(seed, n, 10) % 8
        attended = min(total, 9 + rng(seed, n, 11) % 10)
        req = 11
        pres = 5
    if attended > total or pres > req or total < 1 or req < 1 or attended < 0 or pres < 0:
        fail('range error')
    return total, attended, req, pres


def build_assessments(seed, n, role):
    count = COUNTS[role]
    names = pick_names(seed, n, count)
    as_word = role % 2 == 1
    if role == 0:
        maxes = [20, 50, 100]
        weights = [20, 30, 50]
    elif role == 1:
        maxes = [20 + 10 * (rng(seed, n, 21) % 3)]
        weights = [100]
    elif role == 2:
        maxes = [10, 25, 40, 50]
        weights = [10, 15, 25, 40]
    elif role == 3:
        maxes = [30, 80]
        weights = [0, 100]
    elif role == 4:
        maxes = [40, 16, 100]
        weights = [12.5, 37.5, 50]
    elif role == 5:
        maxes = [50, 40]
        weights = [35, 65]
    elif role == 6:
        maxes = [10, 20, 15, 30, 50]
        weights = [10, 10, 20, 20, 40]
    elif role == 7:
        maxes = [1000, 100]
        weights = [45, 55]
    elif role == 8:
        maxes = [24, 50, 80]
        weights = [5, 15, 80]
    else:
        maxes = [60, 45]
        weights = [25, 75]
    if not (len(names) == len(maxes) == len(weights) == count):
        fail('len')
    scores = []
    for j, mx in enumerate(maxes):
        r = rng(seed, n, 30 + j)
        if role == 1:
            odds = list(range(1, mx * 2, 2))
            scores.append(odds[r % len(odds)] / 2.0)
        elif role == 2 and j == 0:
            scores.append(0)
        elif role == 3:
            scores.append(mx)
        elif role == 5 and j == 0:
            scores.append(mx + 1 + (r % 8))
        elif role == 7 and j == 0:
            scores.append(700 + (r % 250))
        elif role == 8 and j == 1:
            scores.append(mx / 2.0 + 0.5)
        else:
            scores.append(r % (mx + 1))
    items = []
    fact_items = []
    for name, score, mx, weight in zip(names, scores, maxes, weights):
        score_n = as_num(score)
        max_n = as_num(mx)
        weight_n = as_num(weight)
        items.append({
            'name': name,
            'score': show(score_n),
            'max': show(max_n),
            'pct': pct(weight_n, as_word),
        })
        fact_items.append({
            'name': name,
            'score': score_n,
            'max_score': max_n,
            'weight_percent': weight_n,
        })
    return items, fact_items


def item_bits(it):
    return it['name'], it['score'], it['max'], it['pct']


def grade_packet(items):
    parts = []
    for it in items:
        name, score, mx, p = item_bits(it)
        parts.append(
            f'{name} shows points earned {score} with points possible {mx} and a weight of {p}.'
        )
    return ' '.join(parts)


def grade_posting(items):
    parts = []
    for it in items:
        name, score, mx, p = item_bits(it)
        parts.append(
            f'The weight is {p} on {name}, with points earned {score} and points possible {mx}.'
        )
    return ' '.join(parts)


def grade_cert(items):
    parts = []
    for it in items:
        name, score, mx, p = item_bits(it)
        parts.append(
            f'Points possible {mx}, points earned {score}, weight {p}, assessment {name}.'
        )
    return ' '.join(parts)


def grade_folder(items):
    parts = []
    for it in items:
        name, score, mx, p = item_bits(it)
        parts.append(
            f'Assessment {name} carries weight {p}; points earned are {score} and points possible are {mx}.'
        )
    return ' '.join(parts)


def grade_extra(items):
    parts = []
    for i, it in enumerate(items):
        name, score, mx, p = item_bits(it)
        if i == 0:
            parts.append(
                f'On {name}, points earned {score} include extra credit above the points possible {mx}, and the weight is {p}.'
            )
        else:
            parts.append(
                f'On {name}, points earned {score} and points possible {mx}, and the weight is {p}.'
            )
    return ' '.join(parts)


def grade_lab(items):
    parts = []
    for it in items:
        name, score, mx, p = item_bits(it)
        parts.append(
            f'{name} has points possible {mx} and points earned {score}, with weight {p}.'
        )
    return ' '.join(parts)


def grade_policy(items):
    parts = []
    for it in items:
        name, score, mx, p = item_bits(it)
        parts.append(
            f'Earned {score} out of {mx} possible on {name}, weight {p}.'
        )
    return ' '.join(parts)


def grade_ledger(items):
    parts = []
    for it in items:
        name, score, mx, p = item_bits(it)
        parts.append(
            f'{name} carries weight {p}, points earned {score}, points possible {mx}.'
        )
    return ' '.join(parts)


def grade_binder_table(items):
    rows = [
        'Grades stay in roster order. Columns are weight, assessment, points possible, and points earned.',
        'Weight | Assessment | Points possible | Points earned',
    ]
    for it in items:
        name, score, mx, p = item_bits(it)
        rows.append(f'{p} | {name} | {mx} | {score}')
    return lined(rows)


def grade_roll_table(items):
    rows = [
        'Grades stay in roster order, copied from the mark book.',
        'Assessment | Weight | Points earned | Points possible',
    ]
    for it in items:
        name, score, mx, p = item_bits(it)
        rows.append(f'{name} | {p} | {score} | {mx}')
    return lined(rows)


def render(c, role):
    student = c['student']
    course = c['course']
    term = c['term']
    hall = c['hall']
    instructor = c['instructor']
    maintain = c['maintain']
    total = c['total']
    attended = c['attended']
    req = c['req']
    pres = c['pres']
    items = c['items']
    place = f'Geography department file for {course} during the {term}. Class meets in {hall}. Instructor: {instructor}.'
    if role == 0:
        return doc([
            'Department of Geography',
            f'Faculty packet kept in {hall}',
            place,
            maintain,
            f'The student name on the roster is {student}.',
            f'The attendance record shows there were {total} sessions held. The sessions attended for {student} come to {attended}.',
            f'The grades, in roster order, read as follows. {grade_packet(items)}',
            f'The other required records for this student list {req} required record fields, and {pres} are filled in.',
            f'Keep the packet in {hall}.',
        ])
    if role == 1:
        return doc([
            'Registrar posting request',
            place,
            f'Please post the file for the student {student}. The paper original stays in the geography office after posting.',
            f'Grades come first on this request and stay in roster order. {grade_posting(items)}',
            f'The attendance record is filed behind the grades. This class had {total} sessions held, and sessions attended is {attended}.',
            f'For the other required records, the form has {req} required record fields and {pres} filled in.',
            f'Return the posted copy to {hall}.',
            maintain,
        ])
    if role == 2:
        return doc([
            'Accreditation binder',
            'Geography program',
            place,
            maintain,
            f'The student folder is for {student}. Other required records are placed before the grades. Required record fields: {req}. Filled in: {pres}.',
            grade_binder_table(items),
            f'Attendance record: the number of sessions held is {total}, and the number of sessions attended is {attended}.',
            f'The binder tab stays with the geography faculty file in {hall}.',
        ])
    if role == 3:
        return doc([
            'Faculty certification',
            place,
            f'This certifies the record of {student}.',
            f'On the grades, each assessment is at the top of its point scale. In roster order: {grade_cert(items)}',
            f'The attendance record is posted beside the grades. Sessions held: {total}. Sessions this student attended: {attended}.',
            f'The other required records are fully filled. Required record fields number {req}, and the count filled in is {pres}.',
            f'Signed for the faculty file, {instructor}.',
            maintain,
        ])
    if role == 4:
        return doc([
            'Geography advising folder',
            place,
            maintain,
            f'Other required records have not been started. The folder calls for {req} required record fields, and the number filled in is {pres}.',
            f'The roster name is {student}. Class sessions held: {total}. Sessions attended: {attended}.',
            f'Grades in roster order follow, fractional weights included. {grade_folder(items)}',
            f'The advising folder is stored in {hall}.',
        ])
    if role == 5:
        return doc([
            'Geography grade addendum',
            place,
            f'The roster line reads {student}. Sessions held during the term: {total}. Sessions attended: {attended}.',
            f'Grades, in roster order. {grade_extra(items)}',
            f'On the other required records, filled in stands at {pres} and required record fields stand at {req}.',
            f'File this addendum beside the original grade sheet in {hall}.',
            maintain,
        ])
    if role == 6:
        return doc([
            'Geography roll book transcription',
            place,
            maintain,
            f'The meeting calendar for {student} is short. Sessions held: {total}. Sessions attended: {attended}.',
            grade_roll_table(items),
            f'Other required records from the back page of the roll book: {req} required record fields, {pres} filled in.',
            'The transcription follows roster order and leaves the assessments in that order.',
        ])
    if role == 7:
        return doc([
            'Geography laboratory grade sheet',
            place,
            f'One laboratory assessment uses a large point scale. Grades in roster order: {grade_lab(items)}',
            f'The student on the sheet is {student}.',
            f'The sessions held figure is {total}. The sessions attended figure is {attended}.',
            f'The other required records section shows required record fields {req} and filled in {pres}.',
            f'Store the laboratory sheet with the lecture file in {hall}.',
            maintain,
        ])
    if role == 8:
        return doc([
            'Geography attendance policy note',
            place,
            maintain,
            f'Roster rule: a session counts as attended when the mark is present or excused. Under that rule the attendance record for {student} is {attended} sessions attended and {total} sessions held.',
            f'Grades in roster order. {grade_policy(items)}',
            f'Other required records: required record fields ({req}) and filled in ({pres}).',
            'The policy line above is the roster rule for this class.',
        ])
    return doc([
        'Geography registrar ledger',
        place,
        f'Ledger entry for {student}. Roster rule: a session counts as attended only for a present mark, and an excused absence is not attendance. Under that rule, sessions attended is {attended} and sessions held is {total}.',
        f'The grades were posted in roster order. {grade_ledger(items)}',
        f'Count the other required records as {req} required record fields, of which {pres} are filled in.',
        f'The ledger is the file the geography office will keep.',
        maintain,
    ])


def strip_thousands(s):
    out = []
    i = 0
    n = len(s)
    while i < n:
        if s[i].isdigit():
            j = i
            while j < n and (s[j].isdigit() or s[j] == ','):
                j += 1
            raw = s[i:j]
            parts = raw.split(',')
            if (
                len(parts) > 1
                and all(p.isdigit() and p != '' for p in parts)
                and all(len(p) == 3 for p in parts[1:])
                and 1 <= len(parts[0]) <= 3
            ):
                out.append(''.join(parts))
            else:
                out.append(raw)
            i = j
        else:
            out.append(s[i])
            i += 1
    return ''.join(out)


def has_phrase(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ' '
        end = i + len(phrase)
        after = text[end] if end < len(text) else ' '
        if not (before.isalnum() or before == '_') and not (after.isalnum() or after == '_'):
            return True
        start = i + 1


def has_number(text, n):
    t = token(n)
    start = 0
    while True:
        i = text.find(t, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ' '
        end = i + len(t)
        after = text[end] if end < len(text) else ' '
        after2 = text[end + 1] if end + 1 < len(text) else ' '
        if before.isdigit() or before == '.':
            start = i + 1
            continue
        if after.isdigit() or (after == '.' and after2.isdigit()):
            start = i + 1
            continue
        return True


def has_percent(text, n):
    t = token(n)
    for suffix in ('%', ' percent'):
        needle = t + suffix
        start = 0
        while True:
            i = text.find(needle, start)
            if i < 0:
                break
            before = text[i - 1] if i else ' '
            end = i + len(needle)
            after = text[end] if end < len(text) else ' '
            if not before.isdigit() and before != '.':
                if suffix == '%' and not after.isdigit():
                    return True
                if suffix != '%' and not (after.isalnum() or after == '_'):
                    return True
            start = i + 1
    return False


def facts_stated(text, facts):
    norm = strip_thousands(text)
    if not has_phrase(text, facts['student']):
        return 'student'
    for key in ('sessions_total', 'sessions_attended', 'record_fields_required', 'record_fields_present'):
        if not has_number(norm, facts[key]):
            return key
    if not facts['assessments']:
        return 'assessments'
    for a in facts['assessments']:
        if not a['name'].strip() or not has_phrase(text, a['name']):
            return 'name'
        if not has_number(norm, a['score']):
            return 'score'
        if not has_number(norm, a['max_score']):
            return 'max'
        if not has_percent(norm, a['weight_percent']):
            return 'weight'
    return ''


def valid_id(s):
    if not s.startswith('v-'):
        return False
    rest = s[2:]
    if not 1 <= len(rest) <= 40:
        return False
    return all(ch.isalnum() or ch == '-' for ch in rest)


def check_edges(role, facts, student):
    items = facts['assessments']
    if role == 0:
        return (
            facts['sessions_attended'] == facts['sessions_total']
            and facts['record_fields_present'] < facts['record_fields_required']
            and len(items) == 3
        )
    if role == 1:
        score = items[0]['score']
        return (
            facts['sessions_attended'] == 0
            and facts['record_fields_present'] == facts['record_fields_required']
            and len(items) == 1
            and isinstance(score, float)
            and not score.is_integer()
        )
    if role == 2:
        weights = [a['weight_percent'] for a in items]
        return items[0]['score'] == 0 and sum(weights) != 100 and len(items) == 4
    if role == 3:
        return (
            all(a['score'] == a['max_score'] for a in items)
            and any(a['weight_percent'] == 0 for a in items)
            and facts['record_fields_present'] == facts['record_fields_required']
        )
    if role == 4:
        return (
            facts['record_fields_present'] == 0
            and any(isinstance(a['weight_percent'], float) for a in items)
            and len(student.split()) == 3
        )
    if role == 5:
        return items[0]['score'] > items[0]['max_score'] and '-' in student and len(items) == 2
    if role == 6:
        return len(items) == 5 and facts['sessions_attended'] == facts['sessions_total'] - 1
    if role == 7:
        return items[0]['max_score'] == 1000 and 700 <= items[0]['score'] < 1000
    if role == 8:
        return (
            any(isinstance(a['score'], float) and not a['score'].is_integer() for a in items)
            and len(items) == 3
        )
    return facts['record_fields_present'] < facts['record_fields_required'] and len(items) == 2


def wording_key(text):
    out = []
    prev = False
    for ch in text:
        if ch.isdigit():
            if not prev:
                out.append('0')
            prev = True
        else:
            prev = False
            out.append(ch)
    return ' '.join(''.join(out).split())


def build_case(seed, n, used):
    role = n % 10
    total, attended, req, pres = session_block(seed, n, role)
    items, fact_items = build_assessments(seed, n, role)
    student = choose_student(seed, n, role, used)
    used.add(student)
    instructor = choose_instructor(seed, n, student)
    course = choose_course(seed, n, [a['name'] for a in fact_items])
    term = TERMS[rng(seed, n, 6) % len(TERMS)]
    hall = HALLS[rng(seed, n, 7) % len(HALLS)]
    ctx = {
        'student': student,
        'course': course,
        'term': term,
        'hall': hall,
        'instructor': instructor,
        'maintain': MAINTAIN[role],
        'total': show(total),
        'attended': show(attended),
        'req': show(req),
        'pres': show(pres),
        'items': items,
    }
    text = render(ctx, role)
    facts = {
        'student': student,
        'sessions_total': total,
        'sessions_attended': attended,
        'assessments': fact_items,
        'record_fields_required': req,
        'record_fields_present': pres,
    }
    if not check_edges(role, facts, student):
        fail('edge fail')
    return {
        'id': f'v-t644-{n:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        fail('bad per-task')
    used = set()
    rows = []
    seen_fold = set()
    seen_id = set()
    fact_keys = [
        'student',
        'sessions_total',
        'sessions_attended',
        'assessments',
        'record_fields_required',
        'record_fields_present',
    ]
    assess_keys = ['name', 'score', 'max_score', 'weight_percent']
    for n in range(args.per_task):
        row = build_case(args.seed, n, used)
        missing = facts_stated(row['input'], row['facts'])
        if missing:
            fail('unstated ' + row['id'] + ' ' + missing)
        if set(row) != {'id', 'sample_no', 'input', 'facts'} or 'expected' in row:
            fail('bad keys')
        if row['sample_no'] != SAMPLE_NO or not valid_id(row['id']) or row['id'] in seen_id:
            fail('bad id')
        folded = ' '.join(row['input'].lower().split())
        if folded in seen_fold:
            fail('duplicate input')
        if list(row['facts']) != fact_keys:
            fail('fact keys')
        student = row['facts']['student']
        if type(student) is not str or student.strip() == '':
            fail('bad student')
        for key in ('sessions_total', 'sessions_attended', 'record_fields_required', 'record_fields_present'):
            if type(row['facts'][key]) is not int:
                fail('bad int')
        if 'maintain student attendance records, grades, and other required records' not in row['input']:
            fail('coverage')
        for a in row['facts']['assessments']:
            if list(a) != assess_keys:
                fail('assess keys')
            if type(a['name']) is not str or a['name'].strip() == '':
                fail('bad name')
            if type(a['score']) not in (int, float) or type(a['max_score']) not in (int, float):
                fail('bad score type')
            if type(a['weight_percent']) not in (int, float):
                fail('bad weight type')
        seen_id.add(row['id'])
        seen_fold.add(folded)
        rows.append(row)
    if len(rows) >= 2:
        counts = {}
        for row in rows:
            key = wording_key(row['input'])
            counts[key] = counts.get(key, 0) + 1
        if max(counts.values()) > len(rows) // 2:
            fail('wording')
    for row in rows:
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
