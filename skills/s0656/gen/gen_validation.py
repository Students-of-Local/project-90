import argparse
import hashlib
import json
import sys

TOPICS = [
    'learning_theory',
    'assessment',
    'curriculum_design',
    'instructional_technology',
    'classroom_management',
]

TOPIC_CUE = {
    'learning_theory': 'learning theory',
    'assessment': 'assessment',
    'curriculum_design': 'curriculum design',
    'instructional_technology': 'instructional technology',
    'classroom_management': 'classroom management',
}

TYPE_CUES = {
    'journal_article': ['peer-reviewed journal', 'journal article'],
    'book_chapter': ['chapter in edited volume'],
    'book': ['monograph'],
    'government_report': ['agency report', 'government report'],
    'magazine_or_blog': ['magazine article', 'blog post'],
}

DEPTS = ['EDU', 'HIED', 'CIED', 'EDPS', 'TCHL', 'CURR', 'ADED', 'EDFD', 'SPED', 'EDTE']

SURNAMES = [
    'Okafor', 'Lindqvist', 'Brightwell', 'Haddad', 'Abara', 'Nguyen', 'Okoye', 'Petrov',
    'Sato', 'Ibarra', 'Cho', 'Bergstrom', 'Almeida', 'Nwosu', 'Keller', 'Moreau', 'Singh',
    'Duval', 'Hansen', 'Patel', 'Rossi', 'Kimura', 'Walsh', 'Quinn', 'Navarro', 'Ostergaard',
    'Adeyemi', 'Feldman', 'Brooks', 'Kato', 'Mensah', 'Vogt', 'Rahman', 'Costa', 'Elbaz',
]

PREFIXES = ['Van Der Meer', 'de la Cruz', 'Van Der Berg', 'De Vries', 'Al Rashid']

TITLES = [
    'Rubrics That Work',
    'Grading Without Bias',
    'Flipped Lectures',
    'Motivation in Lecture Halls',
    'Scaffolding Seminar Talk',
    'Field Notes from Practicum Sites',
    'Questioning Routines in Seminars',
    'Feedback Cycles for Large Sections',
    'Attendance Patterns and Participation',
    'Studio Critique in Teacher Prep',
    'Wait Time in Discussion Sections',
    'Office Hours That Students Use',
    'Narrative Comments versus Scores',
    'Group Projects in Gateway Courses',
    'Reading Load across a Term',
    'Socratic Prompts for Novices',
    'Lab Writeups and Revision',
    'Peer Commentary on Drafts',
    'Sequencing Topics for Majors',
    'Capstone Mentoring Notes',
    'Transfer Students in First Lectures',
    'Evening Sections and Fatigue',
    'Honor Codes and Take-Home Tasks',
    'Annotated Exemplars for New Faculty',
    'Discussion Boards after Midnight',
    'Cold Calling in Recitations',
    'Muddiest Point Cards',
    'Mastery Checks before Midterms',
    'Revision Windows for Essays',
    'Study Partners in Gateway Labs',
    'Whiteboard Snapshots after Class',
    'Minute Papers at the Door',
    'Practice Problems with Worked Steps',
    'Credit for Reflective Logs',
    'Poster Sessions in Senior Year',
]

COLONS = [
    'Adult Students and Memory: A Review',
    'Clickers and Conceptual Change: A Survey',
    'Audio Lectures for Commuters: Notes',
    'Sequencing for Gateway Majors: A Field Guide',
]

PLANS = [
    (
        ['journal_article', 'book', 'magazine_or_blog', 'book_chapter', 'government_report'],
        ['new', 'edge', 'new', 'old', 'new'],
        [True, True, False, True, False],
        -1, 'end', False, False,
    ),
    (
        ['journal_article', 'book_chapter', 'book', 'government_report'],
        ['new', 'edge', 'old', 'new'],
        [True, True, False, True],
        0, 'next', True, False,
    ),
    (
        ['magazine_or_blog', 'journal_article', 'book', 'government_report', 'book_chapter', 'journal_article'],
        ['old', 'new', 'new', 'old', 'edge', 'new'],
        [False, True, True, False, True, False],
        -1, 'end', False, True,
    ),
    (
        ['book_chapter', 'magazine_or_blog', 'book', 'journal_article', 'government_report', 'magazine_or_blog', 'journal_article'],
        ['new', 'old', 'edge', 'new', 'old', 'new', 'new'],
        [True, False, True, True, False, True, False],
        1, 'end', False, False,
    ),
    (
        ['government_report', 'magazine_or_blog', 'book_chapter', 'journal_article', 'book'],
        ['old', 'old', 'old', 'new', 'edge'],
        [False, False, True, True, False],
        -1, 'end', False, True,
    ),
    (
        ['book', 'journal_article', 'magazine_or_blog', 'book_chapter'],
        ['edge', 'new', 'old', 'new'],
        [True, False, True, True],
        2, 'end', True, False,
    ),
    (
        ['government_report', 'book', 'journal_article', 'book_chapter', 'magazine_or_blog', 'book'],
        ['new', 'old', 'edge', 'new', 'new', 'old'],
        [True, True, False, True, False, False],
        -1, 'end', False, True,
    ),
    (
        ['journal_article', 'book_chapter', 'magazine_or_blog', 'book', 'government_report', 'journal_article', 'book_chapter', 'magazine_or_blog'],
        ['new', 'old', 'new', 'edge', 'old', 'new', 'new', 'old'],
        [True, True, False, True, False, False, True, True],
        0, 'next', False, False,
    ),
    (
        ['magazine_or_blog', 'government_report', 'book', 'journal_article', 'book_chapter'],
        ['new', 'new', 'old', 'edge', 'new'],
        [False, True, True, True, False],
        -1, 'end', True, True,
    ),
    (
        ['journal_article', 'book', 'book_chapter', 'government_report', 'magazine_or_blog', 'journal_article'],
        ['old', 'new', 'edge', 'new', 'old', 'new'],
        [True, False, True, True, False, True],
        2, 'next', False, False,
    ),
]

HEADS = [
    [
        'Northfield campus library, faculty request slip.',
        'Duty on this slip: compile bibliographies of specialized materials for outside reading assignments.',
        'Office copy for the instructor of record. This packet is the unsorted request, not a finished bibliography.',
        'Banner course {course}.',
        'The outside reading assignment on this slip is limited to {unit}.',
        'Works published before {year} stay off the list, while a work from that same year still qualifies.',
        'Campus index export below, hits kept in the order returned, not yet screened.',
    ],
    [
        'Email transcript from the education liaison desk at the river campus library.',
        'Desk duty for this term: compile bibliographies of specialized materials for outside reading assignments.',
        'This message is the request itself. Nobody has compiled the bibliography yet.',
        'This message covers the request for {course}.',
        'Build that bibliography from the export only, and keep the subject limited to {unit}.',
        'The acceptance line names {year} as the earliest publication year, and that year is still allowed.',
        'Catalog export follows in the original order, with no screening marks.',
    ],
    [
        'Reserves log, west annex reading room.',
        'Posted duty at the desk: compile bibliographies of specialized materials for outside reading assignments.',
        'The log is the work order. Selection has not been done.',
        'The log entry is the request for {course}.',
        'Scope written on the slip: {unit}.',
        'Leave off anything issued earlier than {year}; the floor year itself is acceptable.',
        'Unscreened candidates from the search printout follow.',
    ],
    [
        'Liaison worksheet for a graduate seminar.',
        'Charge written on the worksheet: compile bibliographies of specialized materials for outside reading assignments.',
        'The worksheet gathers the request and the raw vendor rows. It is not the bibliography.',
        'This worksheet is the outside reading assignment about {unit}.',
        'Header course: {course}.',
        'First acceptable publication year, that year included: {year}.',
        'Rows below are the vendor search, still unsorted.',
    ],
    [
        'Minutes of the program committee, with a library attachment.',
        'Motion recorded in the minutes: compile bibliographies of specialized materials for outside reading assignments.',
        'The attachment is the search the library still has to turn into a bibliography.',
        'The instructor needs that bibliography for {course}.',
        'Subject scope in the minutes: {unit}.',
        'The minutes record {year} as the earliest publication year the instructor will accept, with that year included.',
        'Attachment, search hits transcribed in export order.',
    ],
    [
        'Syllabus packet from the college office.',
        'Library note on the syllabus: compile bibliographies of specialized materials for outside reading assignments.',
        'The packet pairs the assignment note with an untouched database dump.',
        'Packet course: {course}.',
        'Subject for this outside reading assignment: {unit}.',
        'Margin note sets the earliest publication year at {year}, and a source from that year still counts.',
        'Database dump attached, order unchanged.',
    ],
    [
        'Routing slip from academic affairs to the library.',
        'Purpose line: compile bibliographies of specialized materials for outside reading assignments.',
        'The slip routes a request. It does not mark which hits belong on the bibliography.',
        'Course on the slip: {course}.',
        'Focus: {unit}.',
        'Do not use publications from before {year}. Publications in the floor year remain in play.',
        'Search rows as exported, without a finished selection.',
    ],
    [
        'Commission letter from a department chair to the library liaison.',
        'The letter asks the liaison to compile bibliographies of specialized materials for outside reading assignments.',
        'What follows is the commission plus the hits the chair enclosed, still unedited.',
        'Coverage named in the letter: {unit}.',
        'Course in the letterhead: {course}.',
        'Nothing before {year} is wanted, yet that same year may be used.',
        'Enclosures are the search hits in listed order.',
    ],
    [
        'Catalog search transcript from a reference interview.',
        'Goal stated in the interview: compile bibliographies of specialized materials for outside reading assignments.',
        'The transcript records the request and the hits. Winnowing is later work.',
        'Patron course: {course}.',
        'Concern recorded by the patron: {unit}.',
        'Floor year stated aloud: {year}. Titles from the floor year qualify.',
        'Transcript of hits, not yet winnowed.',
    ],
    [
        'Holdings packet from the overnight desk.',
        'Task written on the packet: compile bibliographies of specialized materials for outside reading assignments.',
        'Overnight staff received the request and the holdings list, not a completed bibliography.',
        'The request names {unit} as the subject of the outside reading assignment.',
        'Request header shows {course}.',
        'Earliest publication year on the request: {year}. That year is acceptable.',
        'Holdings follow in listed order.',
    ],
]

BODY_LINES = [
    ['Hit {n}. Author {author_surname}. Title {title}. Issued {year}. Form {type_cue}. Subject {topic_cue}.'],
    ['Record {n}: year {year}; subject {topic_cue}; form {type_cue}; title {title}; author {author_surname}.'],
    ['Candidate {n} is the {type_cue} titled {title}, written by {author_surname}, published in {year}, and filed under {topic_cue}.'],
    ['Item {n} | subject {topic_cue} | author {author_surname} | year {year} | title {title} | form {type_cue}'],
    [
        'Entry {n}',
        'Publication year: {year}',
        'Author family name: {author_surname}',
        'Subject heading: {topic_cue}',
        'Title of work: {title}',
        'Publication kind: {type_cue}',
    ],
    ['{title} ({year}) by {author_surname}. Kind of publication: {type_cue}. Filed under {topic_cue}.'],
    ['[{n}] form={type_cue}; year={year}; subject={topic_cue}; author={author_surname}; title={title}'],
    ['Enclosure {n}. {author_surname} published {title} in {year}. Recorded form: {type_cue}. Heading: {topic_cue}.'],
    ['Search result {n}. Subject file {topic_cue}. {author_surname}, {year}, {title}. Catalog label: {type_cue}.'],
    [
        '{n}) Title first: {title}',
        'Then the year {year}, then {type_cue}, then subject {topic_cue}, surname {author_surname}.',
    ],
]

TAILS = [
    'End of export. Screening has not started.',
    'End of transcript. No marks were added by the liaison.',
    'Log closed. The selection is still open.',
    'End of worksheet.',
    'End of attachment.',
    'End of dump. The office has not chosen among these hits.',
    'End of routing attachment.',
    'End of enclosures.',
    'End of transcript. Winnowing comes after this capture.',
    'End of holdings packet.',
]

BANNED = [
    'learning_theory',
    'curriculum_design',
    'instructional_technology',
    'classroom_management',
    'journal_article',
    'book_chapter',
    'government_report',
    'magazine_or_blog',
    'course_code',
    'unit_topic_area',
    'earliest_year',
    'author_surname',
    'source_type',
    'topic_area',
    'sample_no',
]


def word_char(ch):
    return ch.isalnum() or ch == '_'


def count_phrase(text, phrase):
    if phrase is None or phrase.strip() == '':
        return 0
    found = 0
    start = 0
    while start <= len(text):
        i = text.find(phrase, start)
        if i < 0:
            return found
        end = i + len(phrase)
        before_ok = i == 0 or not word_char(text[i - 1])
        after_ok = end == len(text) or not word_char(text[end])
        if before_ok and after_ok:
            found += 1
            start = end
        else:
            start = i + 1
    return found


def join_lines(parts):
    text = ''
    for i, line in enumerate(parts):
        if i > 0:
            text = text + '\n'
        text = text + line
    return text


def cue_list():
    cues = []
    for topic in TOPICS:
        cues.append(TOPIC_CUE[topic])
    for typ in TYPE_CUES:
        for cue in TYPE_CUES[typ]:
            cues.append(cue)
    cues.append('book')
    cues.append('book chapter')
    return cues


def phrases_conflict(a, b):
    return count_phrase(a, b) > 0 or count_phrase(b, a) > 0


def audit():
    assert len(HEADS) == len(BODY_LINES) == len(TAILS) == len(PLANS) == len(DEPTS) == 10
    names = SURNAMES + PREFIXES
    works = TITLES + COLONS
    assert len(set(names)) == len(names)
    assert len(set(works)) == len(works)
    cues = cue_list()
    for title in works:
        assert title.strip() == title and title != ''
        assert not title.endswith('.')
        assert '"' not in title and "'" not in title
        assert not any(ch.isdigit() for ch in title)
        for cue in cues:
            assert count_phrase(title, cue) == 0
    for i, left in enumerate(works):
        for right in works[i + 1:]:
            assert not phrases_conflict(left, right)
    for name in names:
        assert name.strip() == name and name != ''
        assert ',' not in name and "'" not in name
        assert not any(ch.isdigit() for ch in name)
        for cue in cues:
            assert count_phrase(name, cue) == 0
        for title in works:
            assert count_phrase(title, name) == 0
    for i, left in enumerate(names):
        for right in names[i + 1:]:
            assert not phrases_conflict(left, right)
    for plan in PLANS:
        types, kinds, ons, dup, mode, use_prefix, use_colon = plan
        assert len(types) == len(kinds) == len(ons) >= 4
        assert mode in ('end', 'next')
        assert dup == -1 or 0 <= dup < len(types)
        assert any(ons) and (False in ons)
        assert type(use_prefix) is bool and type(use_colon) is bool
        for typ in types:
            assert typ in TYPE_CUES
        for kind in kinds:
            assert kind in ('new', 'old', 'edge')
    for kind in range(10):
        head = join_lines([
            line.format(course='ZZ 345', unit='assessment', year=1988)
            for line in HEADS[kind]
        ])
        assert count_phrase(head, 'ZZ 345') == 1
        assert count_phrase(head, 'assessment') == 1
        assert count_phrase(head, '1988') == 1
        assert 'compile bibliographies of specialized materials for outside reading assignments' in head
        for cue in cues:
            if cue != 'assessment':
                assert count_phrase(head, cue) == 0
        body = join_lines([
            line.format(
                n=1,
                year=1975,
                author_surname='Zzname',
                title='Zz Title Token',
                type_cue='monograph',
                topic_cue='learning theory',
            )
            for line in BODY_LINES[kind]
        ])
        assert count_phrase(body, 'Zzname') == 1
        assert count_phrase(body, 'Zz Title Token') == 1
        assert count_phrase(body, '1975') == 1
        assert count_phrase(body, 'monograph') == 1
        assert count_phrase(body, 'learning theory') == 1
        assert count_phrase(body.lower(), 'book') == 0
        assert count_phrase(TAILS[kind].lower(), 'book') == 0


class Stream:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def randint(self, lo, hi):
        n = self.n
        seed = self.seed
        digest = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
        self.n = n + 1
        span = hi - lo + 1
        return lo + int.from_bytes(digest[:4], 'big') % span


def shuffled(seq, pool):
    arr = []
    for item in pool:
        arr.append(item)
    i = len(arr) - 1
    while i > 0:
        j = seq.randint(0, i)
        arr[i], arr[j] = arr[j], arr[i]
        i -= 1
    return arr


def choose_earliest(seq, idx):
    slot = idx % 10
    if slot == 4:
        return seq.randint(2018, 2021)
    if slot == 7:
        return seq.randint(2001, 2004)
    return seq.randint(2008, 2015)


def other_topic(unit, j):
    others = []
    for topic in TOPICS:
        if topic != unit:
            others.append(topic)
    return others[j % len(others)]


def copy_fact(src):
    return {
        'author_surname': src['author_surname'],
        'title': src['title'],
        'year': src['year'],
        'source_type': src['source_type'],
        'topic_area': src['topic_area'],
    }


def copy_view(src):
    return {
        'author_surname': src['author_surname'],
        'title': src['title'],
        'year': src['year'],
        'type_cue': src['type_cue'],
        'topic_cue': src['topic_cue'],
    }


def place_dup(facts_sources, views, dup, mode):
    fact_copy = copy_fact(facts_sources[dup])
    view_copy = copy_view(views[dup])
    if mode == 'next':
        facts_sources.insert(dup + 1, fact_copy)
        views.insert(dup + 1, view_copy)
    else:
        facts_sources.append(fact_copy)
        views.append(view_copy)
    return facts_sources, views


def render(kind, course, unit_cue, earliest, views):
    head_lines = []
    for line in HEADS[kind]:
        head_lines.append(line.format(course=course, unit=unit_cue, year=earliest))
    body_lines = []
    for n, view in enumerate(views, 1):
        for line in BODY_LINES[kind]:
            body_lines.append(line.format(
                n=n,
                year=view['year'],
                author_surname=view['author_surname'],
                title=view['title'],
                type_cue=view['type_cue'],
                topic_cue=view['topic_cue'],
            ))
    return join_lines(head_lines + body_lines + [TAILS[kind]])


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


def add_count(counter, key):
    counter[key] = counter.get(key, 0) + 1


def check_row(row, views):
    assert valid_id(row['id'])
    assert row['sample_no'] == 656
    assert 'expected' not in row
    facts = row['facts']
    text = row['input']
    assert set(facts.keys()) == {'course_code', 'unit_topic_area', 'earliest_year', 'sources'}
    course = facts['course_code']
    unit = facts['unit_topic_area']
    earliest = facts['earliest_year']
    sources = facts['sources']
    assert unit in TOPIC_CUE
    assert type(earliest) is int and 1996 <= earliest <= 2025
    parts = course.split(' ')
    assert len(parts) == 2 and parts[0].isalpha() and parts[0].isupper()
    assert parts[1].isdigit() and len(parts[1]) == 3
    assert len(sources) == len(views) and len(sources) >= 4
    year_counts = {}
    author_counts = {}
    title_counts = {}
    type_counts = {}
    topic_counts = {}
    add_count(year_counts, str(earliest))
    add_count(topic_counts, TOPIC_CUE[unit])
    for src, view in zip(sources, views):
        assert set(src.keys()) == {'author_surname', 'title', 'year', 'source_type', 'topic_area'}
        author = src['author_surname']
        title = src['title']
        year = src['year']
        typ = src['source_type']
        topic = src['topic_area']
        assert type(author) is str and author.strip() == author and author.strip() != ''
        assert type(title) is str and title.strip() == title and title.strip() != ''
        assert ',' not in author and not title.endswith('.')
        assert '"' not in title and "'" not in title
        assert type(year) is int and 1996 <= year <= 2025
        assert typ in TYPE_CUES and topic in TOPIC_CUE
        assert view['author_surname'] == author
        assert view['title'] == title
        assert view['year'] == year
        assert view['topic_cue'] == TOPIC_CUE[topic]
        assert view['type_cue'] in TYPE_CUES[typ]
        add_count(year_counts, str(year))
        add_count(author_counts, author)
        add_count(title_counts, title)
        add_count(type_counts, view['type_cue'])
        add_count(topic_counts, view['topic_cue'])
    assert count_phrase(text, course) == 1
    for year, needed in year_counts.items():
        assert count_phrase(text, year) == needed
    for author, needed in author_counts.items():
        assert count_phrase(text, author) == needed
    for title, needed in title_counts.items():
        assert count_phrase(text, title) == needed
    for cue, needed in type_counts.items():
        assert count_phrase(text, cue) == needed
    for cue, needed in topic_counts.items():
        assert count_phrase(text, cue) == needed
    lowered = text.lower()
    assert count_phrase(lowered, 'book') == 0
    for banned in BANNED:
        assert banned not in text
    assert 'compile bibliographies of specialized materials for outside reading assignments' in text


def fold_ws(text):
    return ' '.join(text.lower().split())


def fold_digits(text):
    chars = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            while i < len(text) and text[i].isdigit():
                i += 1
            chars.append('0')
        elif text[i].isspace():
            while i < len(text) and text[i].isspace():
                i += 1
            chars.append(' ')
        else:
            chars.append(text[i])
            i += 1
    return ''.join(chars).strip()


def check_set(rows):
    ids = []
    folded = []
    wordings = []
    units = []
    types = []
    topics = []
    for row in rows:
        ids.append(row['id'])
        folded.append(fold_ws(row['input']))
        wordings.append(fold_digits(row['input'].lower()))
        units.append(row['facts']['unit_topic_area'])
        for src in row['facts']['sources']:
            types.append(src['source_type'])
            topics.append(src['topic_area'])
    assert len(set(ids)) == len(ids)
    assert len(set(folded)) == len(folded)
    if len(rows) >= 2:
        counts = {}
        for wording in wordings:
            counts[wording] = counts.get(wording, 0) + 1
        assert max(counts.values()) * 2 <= len(rows)
        assert len(set(units)) >= 2
        assert len(set(types)) >= 2
        assert len(set(topics)) >= 2


def build_row(seq, idx):
    types, kinds, ons, dup, mode, use_prefix, use_colon = PLANS[idx % len(PLANS)]
    unit = TOPICS[idx % len(TOPICS)]
    earliest = choose_earliest(seq, idx)
    number = seq.randint(300, 799)
    course = DEPTS[idx % len(DEPTS)] + ' ' + str(number)
    authors = shuffled(seq, SURNAMES)[:len(types)]
    titles = shuffled(seq, TITLES)[:len(types)]
    if use_prefix:
        authors[0] = PREFIXES[idx % len(PREFIXES)]
    if use_colon:
        titles[0] = COLONS[idx % len(COLONS)]
    facts_sources = []
    views = []
    seen = {}
    for j, typ in enumerate(types):
        kind = kinds[j]
        if kind == 'edge':
            year = earliest
        elif kind == 'old':
            year = seq.randint(1996, earliest - 1)
        else:
            year = seq.randint(earliest, 2025)
        topic = unit if ons[j] else other_topic(unit, j)
        seen[typ] = seen.get(typ, 0) + 1
        cue = TYPE_CUES[typ][(seen[typ] - 1) % len(TYPE_CUES[typ])]
        facts_sources.append({
            'author_surname': authors[j],
            'title': titles[j],
            'year': year,
            'source_type': typ,
            'topic_area': topic,
        })
        views.append({
            'author_surname': authors[j],
            'title': titles[j],
            'year': year,
            'type_cue': cue,
            'topic_cue': TOPIC_CUE[topic],
        })
    if dup >= 0:
        facts_sources, views = place_dup(facts_sources, views, dup, mode)
    facts = {
        'course_code': course,
        'unit_topic_area': unit,
        'earliest_year': earliest,
        'sources': facts_sources,
    }
    text = render(idx % len(HEADS), course, TOPIC_CUE[unit], earliest, views)
    row = {
        'id': 'v-t656-' + f'{idx:02d}',
        'sample_no': 656,
        'input': text,
        'facts': facts,
    }
    check_row(row, views)
    return row


def generate(seed, per_task):
    audit()
    seq = Stream(str(seed))
    rows = []
    for idx in range(per_task):
        rows.append(build_row(seq, idx))
    check_set(rows)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    rows = generate(args.seed, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True))
        sys.stdout.write('\n')


if __name__ == '__main__':
    main()
