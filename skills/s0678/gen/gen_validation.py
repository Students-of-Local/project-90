# Blind validation generator for family s0678, sample 678.
# Same seed and per-task count always print the same JSON lines.

import argparse
import hashlib
import json

SAMPLE = 678

TOPICS = [
    'nutrition',
    'textiles',
    'child_development',
    'family_finance',
    'housing',
]

TOPIC_CUE = {
    'nutrition': 'nutrition',
    'textiles': 'textiles',
    'child_development': 'child development',
    'family_finance': 'family finance',
    'housing': 'housing',
}

TYPE_CUE = {
    'journal_article': 'journal article',
    'book': 'monograph',
    'textbook': 'course textbook',
    'report': 'agency report',
}

TITLES = {
    'nutrition': [
        'Iron Status in College Adults',
        'Meal Patterns and Energy Balance',
        'Morning Proteins and Fullness',
        'Sodium in Campus Dining',
        'Fermented Dairy and Tolerance',
        'Folate Sources in Mixed Diets',
        'Kitchen Skills and Food Safety',
        'Portion Size and Weight Change',
    ],
    'textiles': [
        'Dye Lots and Colorfastness',
        'Wool Blends under Wear',
        'Seam Strength in Woven Cloth',
        'Natural Dyes on Cotton',
        'Fabric Hand and Drape',
        'Mending Woven Household Linens',
        'Shrinkage in Washed Knits',
        'Fiber Identification in Apparel',
    ],
    'child_development': [
        'Play Routines in Early Years',
        'Language Growth before School',
        'Sleep Schedules for Preschoolers',
        'Caregiver Responses to Distress',
        'Motor Skills in Toddler Groups',
        'Story Time and Attention',
        'Peer Play in Small Groups',
        'Temperament and Daily Routines',
    ],
    'family_finance': [
        'Emergency Funds for New Households',
        'Credit Use among Young Adults',
        'Rent Burden and Grocery Spending',
        'Insurance Choices for Couples',
        'Saving for Community College',
        'Debt Payments and Monthly Budgets',
        'Shared Accounts in New Marriages',
        'Comparing Payday Loan Costs',
    ],
    'housing': [
        'Rental Inspections and Repairs',
        'Indoor Moisture and Ventilation',
        'Kitchen Layout for Small Units',
        'Lease Clauses for Student Renters',
        'Lighting and Study Space',
        'Shared Rooms and Privacy',
        'Weatherization of Older Rentals',
        'Storage Needs in Apartment Units',
    ],
}

PEOPLE = [
    'Alden, P.',
    'Breslin, C.',
    'Cho, H.',
    'Duarte, S.',
    'Elbaz, R.',
    'Fremont, J.',
    'Gupta, A.',
    'Havel, M.',
    'Ibarra, T.',
    'Jensen, E.',
    'Kline, W.',
    'Moreau, L.',
    'Nash, D.',
    'Okada, Y.',
    'Pereira, F.',
    'Quill, B.',
    'Sato, R.',
    'Tremblay, G.',
    'Ueda, K.',
    'Voss, H.',
    'Walden, C.',
    'Yilmaz, S.',
    'Zhou, Q.',
    'Abebe, T.',
    'Carr, N.',
    'Dalton, E.',
    'Esposito, M.',
    'Farrell, J.',
    'Nguyen, L.',
    'Park, S.',
]

ORGS = [
    'Cedar Bend Extension Service',
    'North Prairie Cooperative Extension',
    'Lakeshore County Extension Office',
    'Red Oak County Extension Service',
    'Millwork Regional Extension Service',
    'Clearwater Basin Extension Service',
    'High Street Extension Office',
    'Westfield County Extension Service',
]

PLACES = [
    'Ellison Hall',
    'Marlow Annex',
    'Quarry Building',
    'Sycamore Hall',
    'Bridger Wing',
    'Lang Hall',
    'Porter Annex',
    'Ives Building',
    'Calder Hall',
    'Rowan Wing',
]

LEADS = [
    'Prof. Ellison',
    'Prof. Marlow',
    'Prof. Okada',
    'Prof. Voss',
    'Prof. Ibarra',
    'Prof. Moreau',
    'Prof. Sato',
    'Prof. Tremblay',
    'Prof. Havel',
    'Prof. Duarte',
]

STAMPS = [
    'Clerk copy for the morning section.',
    'File room copy for the afternoon section.',
    'Instructor copy held at the front desk.',
    'Spare copy for the honors section.',
    'Working copy for the evening section.',
    'Archive copy for the seminar section.',
    'Desk copy for the laboratory section.',
    'Review copy for the colloquium section.',
    'Office copy for the workshop section.',
    'Chair copy for the capstone section.',
]

MARKS = [
    'Alpha',
    'Bravo',
    'Copper',
    'Delta',
    'Echo',
    'Flint',
    'Granite',
    'Indigo',
]

CHARGE = 'Compile bibliographies of specialized materials for outside reading assignments.'

CONSTRAINTS = [
    'Outside reading this term is on {cue}. Use specialized materials from {min_year} onward. The page limit is {max_pages}.',
    'The page limit is {max_pages}. Students will read on {cue}. Leave out anything published before {min_year}.',
    'Earliest acceptable imprint: {min_year}. Assignment subject: {cue}. A reading longer than {max_pages} is out.',
    'Keep the assignment on {cue}, require publication in {min_year} or a later year, and stop at {max_pages} for length.',
    'Single-reading length must not exceed {max_pages}. The outside reading subject is {cue}, and {min_year} is the earliest imprint we can assign.',
    'For {cue}, the faculty set {min_year} as the earliest imprint and {max_pages} as the length cap.',
    'Length cap {max_pages} applies to every source on this list. Subject for the assignment: {cue}. Imprints earlier than {min_year} stay off the list.',
    'The class is reading on {cue}. Cap length at {max_pages}. Accept an imprint only when it is {min_year} or newer.',
    'Put {cue} on the assignment. Reject an imprint older than {min_year}. Reject a length above {max_pages}.',
    'Assignment subject {cue} comes with a length cap of {max_pages} and an earliest imprint of {min_year}.',
]

FRAMES = [
'''Department of Family and Consumer Sciences
{place}

Faculty charge: Compile bibliographies of specialized materials for outside reading assignments.

{lead} asked the course team to carry out that charge before the new term. The campus library delivered a catalog export of candidate sources. Read the export from top to bottom; that is the order in which the holdings were pulled.

Assignment note
{constraint}

Catalog export
{catalog}

Return the finished bibliography to the department office at {place}.
{stamp}
''',
'''Campus mail
From: {lead}
To: Faculty library liaison
Office: {place}

Request: Compile bibliographies of specialized materials for outside reading assignments.

The holdings below were pulled for that request. Keep the listed order when you review them.

{constraint}

Holdings
{catalog}

Send the finished bibliography back to {place}.
{stamp}
''',
'''Faculty meeting notes
Room location: {place}
Chair: {lead}

The vote was to take up this duty: Compile bibliographies of specialized materials for outside reading assignments.

The catalog extract below was accepted as the working list, in the order printed.

Decision
{constraint}

Catalog extract
{catalog}

The compiled bibliography will be filed at {place}.
{stamp}
''',
'''Undergraduate program bulletin
Family and Consumer Sciences
Office copy for {place}
Prepared by {lead}

Bulletin charge: Compile bibliographies of specialized materials for outside reading assignments.

Instructors are to use only the candidate sources printed here. Do not reorder them.

Limits
{constraint}

Candidate sources
{catalog}

Questions go to the office at {place}.
{stamp}
''',
'''Library pull request
Requester: {lead}
Deliver to: {place}

Pull purpose: Compile bibliographies of specialized materials for outside reading assignments.

The pull below is the full candidate set, already sorted for review.

Request limits
{constraint}

Pull list
{catalog}

The liaison at {place} will hold this printout with the finished bibliography.
{stamp}
''',
'''Reading assignment cover sheet
{place}
Lead instructor: {lead}

Cover sheet charge: Compile bibliographies of specialized materials for outside reading assignments.

This sheet accompanies the sources in pull order.

{constraint}

Sources in pull order
{catalog}

File the cover sheet with the bibliography at {place}.
{stamp}
''',
'''Syllabus supplement
Course documents office
{place}
Contact: {lead}

Supplement charge: Compile bibliographies of specialized materials for outside reading assignments.

Candidate sources follow in catalog order.

Supplement limits
{constraint}

Candidate sources
{catalog}

Post the bibliography at the office in {place}.
{stamp}
''',
'''Work order
Assigned to: {lead}
Station: {place}

Work order charge: Compile bibliographies of specialized materials for outside reading assignments.

Use the cards in the order they are printed. The cards are the catalog, not a finished bibliography.

Limits on the work order
{constraint}

Cards
{catalog}

Close the work order by leaving the bibliography at {place}.
{stamp}
''',
'''Collection review for the teaching faculty
Reviewer: {lead}
Collection room: {place}

Review charge: Compile bibliographies of specialized materials for outside reading assignments.

The printout order is the catalog order.

Review standard
{constraint}

Holdings printout
{catalog}

Leave the review copy and the bibliography in {place}.
{stamp}
''',
'''Chair memo
To: {lead}
From: Department chair
Location: {place}

Memo charge: Compile bibliographies of specialized materials for outside reading assignments.

The register enclosed with this memo is the catalog export. Preserve its order during review.

Memo limits
{constraint}

Enclosed register
{catalog}

Reply at {place} when the bibliography is ready.
{stamp}
''',
]

NL = chr(10)


def phrase_stated(text, phrase):
    if phrase is None:
        return False
    if str(phrase).strip() == '':
        return False
    phrase = str(phrase)
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before_ok = i == 0 or (not text[i - 1].isalnum())
        end = i + len(phrase)
        after_ok = end == len(text) or (not text[end].isalnum())
        if before_ok and after_ok:
            return True
        start = i + 1


def fill(template, mapping):
    text = template
    for key, value in mapping.items():
        text = text.replace('{' + key + '}', str(value))
    return text


def fields(it):
    return {
        'author': it['author'],
        'title': it['title'],
        'year': str(it['year']),
        'type': TYPE_CUE[it['type']],
        'topic': TOPIC_CUE[it['topic']],
        'pages': str(it['pages']),
    }


def join_lines(lines):
    return NL.join(lines)


def mark_for(i):
    if i < 0 or i >= len(MARKS):
        raise SystemExit('marks')
    return MARKS[i]


def pipe_table(header, order, items, sep):
    lines = [header]
    for it in items:
        data = fields(it)
        cells = []
        for key in order:
            cells.append(data[key])
        lines.append(sep.join(cells))
    return join_lines(lines)


def labeled_blocks(prefix, labels, order, items):
    if len(labels) != len(order):
        raise SystemExit('labels')
    chunks = []
    i = 0
    for it in items:
        data = fields(it)
        lines = [prefix + ' ' + mark_for(i)]
        for label, key in zip(labels, order):
            lines.append(label + ' ' + data[key])
        chunks.append(join_lines(lines))
        i += 1
    return (NL + NL).join(chunks)


def prose_sources(items):
    chunks = []
    i = 0
    for it in items:
        data = fields(it)
        lines = [
            'Source ' + mark_for(i),
            'Written by ' + data['author'],
            'The work is ' + data['title'],
            'Publication year ' + data['year'],
            'Length ' + data['pages'],
            'Filed under ' + data['topic'],
            'Described as ' + data['type'],
        ]
        chunks.append(join_lines(lines))
        i += 1
    return (NL + NL).join(chunks)


def card_sources(items):
    lines = ['Card layout is length, then form, imprint, subject, author, and title.']
    order = ['pages', 'type', 'year', 'topic', 'author', 'title']
    i = 0
    for it in items:
        data = fields(it)
        lines.append('Card ' + mark_for(i))
        for key in order:
            lines.append(data[key])
        i += 1
    return join_lines(lines)


def render_catalog(style, items):
    if style == 0:
        return pipe_table(
            'Author | Title | Imprint | Form | Subject | Length',
            ['author', 'title', 'year', 'type', 'topic', 'pages'],
            items,
            ' | ',
        )
    if style == 1:
        return labeled_blocks(
            'Entry',
            ['Work:', 'Out:', 'Span:', 'Heading:', 'Class:', 'By:'],
            ['title', 'year', 'pages', 'topic', 'type', 'author'],
            items,
        )
    if style == 2:
        return pipe_table(
            'Field order in each row is imprint, length, subject, form, title, author.',
            ['year', 'pages', 'topic', 'type', 'title', 'author'],
            items,
            ' ^ ',
        )
    if style == 3:
        return labeled_blocks(
            'Record',
            [
                'Issued by:',
                'Extent:',
                'Work title:',
                'Kind of material:',
                'Date of publication:',
                'Subject heading:',
            ],
            ['author', 'pages', 'title', 'type', 'year', 'topic'],
            items,
        )
    if style == 4:
        return pipe_table(
            'Columns run form, subject, length, imprint, title, then author.',
            ['type', 'topic', 'pages', 'year', 'title', 'author'],
            items,
            ' // ',
        )
    if style == 5:
        return prose_sources(items)
    if style == 6:
        return pipe_table(
            'Each source line is title, imprint, author, length, subject, form.',
            ['title', 'year', 'author', 'pages', 'topic', 'type'],
            items,
            ' / ',
        )
    if style == 7:
        return card_sources(items)
    if style == 8:
        return pipe_table(
            'Length | Subject | Form | Imprint | Author | Title',
            ['pages', 'topic', 'type', 'year', 'author', 'title'],
            items,
            ' | ',
        )
    if style == 9:
        return labeled_blocks(
            'Register',
            ['Subject', 'Author', 'Title', 'Form', 'Length', 'Imprint'],
            ['topic', 'author', 'title', 'type', 'pages', 'year'],
            items,
        )
    raise SystemExit('style')


def build_input(style, index, topic, min_year, max_pages, items):
    constraint = fill(CONSTRAINTS[style], {
        'cue': TOPIC_CUE[topic],
        'min_year': min_year,
        'max_pages': max_pages,
    })
    catalog = render_catalog(style, items)
    text = fill(FRAMES[style], {
        'lead': LEADS[index % len(LEADS)],
        'place': PLACES[index % len(PLACES)],
        'constraint': constraint,
        'catalog': catalog,
        'stamp': STAMPS[index % len(STAMPS)],
    })
    if '{' in text or '}' in text:
        raise SystemExit('placeholder')
    return text


class Bag:
    def __init__(self, seed, prefix):
        self.seed = seed
        self.prefix = prefix
        self.k = 0

    def draw(self):
        token = self.prefix + '-' + str(self.k)
        self.k += 1
        digest = hashlib.sha256((self.seed + '-' + token).encode()).digest()
        return int.from_bytes(digest, 'big')

    def randint(self, lo, hi):
        if hi < lo:
            raise SystemExit('bad range')
        span = hi - lo + 1
        return lo + (self.draw() % span)


def shuffled(bag, seq):
    items = []
    for value in seq:
        items.append(value)
    i = len(items) - 1
    while i > 0:
        j = bag.draw() % (i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def take_unique(bag, pool, used):
    n = len(pool)
    start = bag.draw() % n
    i = 0
    while i < n:
        cand = pool[(start + i) % n]
        if cand not in used:
            used.add(cand)
            return cand
        i += 1
    raise SystemExit('pool exhausted')


def make_item(author, title, year, kind, topic, pages):
    return {
        'author': author,
        'title': title,
        'year': year,
        'type': kind,
        'topic': topic,
        'pages': pages,
    }


def build_items(bag, topic, min_year, max_pages, pattern):
    used_authors = set()
    used_titles = set()
    others = []
    for name in TOPICS:
        if name != topic:
            others.append(name)
    others = shuffled(bag, others)
    off_a = others[0]
    off_b = others[1]

    new_years = []
    for _ in range(8):
        new_years.append(bag.randint(min_year, 2024))
    old_years = []
    for _ in range(4):
        old_years.append(bag.randint(2004, min_year - 1))
    ok_pages = []
    for _ in range(8):
        ok_pages.append(bag.randint(8, max_pages))
    long_page_vals = []
    for _ in range(4):
        long_page_vals.append(bag.randint(max_pages + 1, max_pages + 80))
    tb_pages = bag.randint(320, 460)

    def person():
        return take_unique(bag, PEOPLE, used_authors)

    def org():
        return take_unique(bag, ORGS, used_authors)

    def titled(tp):
        return take_unique(bag, TITLES[tp], used_titles)

    a_journal = person()
    a_book = person()
    a_tb = person()
    a_report = org()
    a_report_off = org()
    a_journal_off = person()
    a_old = person()
    a_long = person()

    t_journal = titled(topic)
    t_book = titled(topic)
    t_tb = titled(topic)
    t_report = titled(topic)
    t_report_off = titled(off_a)
    t_journal_off = titled(off_b)
    t_old = titled(topic)
    t_long = titled(topic)

    # 0 boundary imprint and length on the article
    # 1 monograph is one page over the cap
    # 2 only very recent imprints are in range
    # 3 distractors listed before usable sources
    # 4 required course text is short enough to pass a length screen
    # 5 article, monograph, and agency piece sit on both caps
    # 6 short catalog, one usable article
    # 7 usable article is last
    # 8 nothing in the pull fits the assignment
    # 9 agency piece on the cap, one year early, one page over
    journal_year = new_years[0]
    if pattern in (0, 5, 7):
        journal_year = min_year
    if pattern == 8:
        journal_year = min_year - 1
    journal_pages = ok_pages[0]
    if pattern in (0, 5):
        journal_pages = max_pages

    book_year = new_years[1]
    if pattern == 5:
        book_year = min_year
    book_pages = ok_pages[1]
    if pattern == 5:
        book_pages = max_pages
    if pattern == 1:
        book_pages = max_pages + 1
    if pattern == 8:
        book_pages = long_page_vals[0]

    tb_year = new_years[2]
    tb_page = tb_pages
    if pattern == 4:
        tb_page = ok_pages[2]

    report_year = new_years[3]
    if pattern in (5, 9):
        report_year = min_year
    if pattern == 8:
        report_year = min_year - 1
    report_pages = ok_pages[3]
    if pattern in (5, 9):
        report_pages = max_pages

    old_year = old_years[2]
    old_pages = ok_pages[6]
    if pattern == 9:
        old_year = min_year - 1
        old_pages = max_pages

    long_year = new_years[6]
    long_pages_val = long_page_vals[2]
    if pattern == 9:
        long_pages_val = max_pages + 1

    journal = make_item(a_journal, t_journal, journal_year, 'journal_article', topic, journal_pages)
    book = make_item(a_book, t_book, book_year, 'book', topic, book_pages)
    textbook = make_item(a_tb, t_tb, tb_year, 'textbook', topic, tb_page)
    report_on = make_item(a_report, t_report, report_year, 'report', topic, report_pages)
    report_off = make_item(a_report_off, t_report_off, new_years[4], 'report', off_a, ok_pages[4])
    journal_off = make_item(a_journal_off, t_journal_off, new_years[5], 'journal_article', off_b, ok_pages[5])
    old_book = make_item(a_old, t_old, old_year, 'book', topic, old_pages)
    long_book = make_item(a_long, t_long, long_year, 'book', topic, long_pages_val)

    if pattern == 6:
        return [journal, old_book, textbook, report_off]
    if pattern == 7:
        return [report_off, journal_off, textbook, old_book, long_book, book, report_on, journal]
    if pattern == 3:
        return [long_book, report_off, old_book, journal, book, textbook, journal_off, report_on]
    return shuffled(bag, [journal, book, textbook, report_on, report_off, journal_off, old_book, long_book])


def number_tokens(text):
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            j = i + 1
            while j < n and text[j].isdigit():
                j += 1
            tokens.append(text[i:j])
            i = j
            continue
        i += 1
    return tokens


def fact_numbers(facts):
    values = [str(facts['min_year']), str(facts['max_pages'])]
    for it in facts['items']:
        values.append(str(it['year']))
        values.append(str(it['pages']))
    return values


def sorted_values(values):
    out = []
    for value in values:
        out.append(value)
    out.sort()
    return out


def wording_key(text):
    chars = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isdigit():
            while i < n and text[i].isdigit():
                i += 1
            chars.append('0')
            continue
        if ch.isspace():
            if not chars or chars[-1] != ' ':
                chars.append(' ')
            i += 1
            continue
        chars.append(ch)
        i += 1
    return ''.join(chars).strip()


def folded(text):
    chars = []
    i = 0
    n = len(text)
    lowered = text.lower()
    while i < n:
        if lowered[i].isspace():
            if chars and chars[-1] != ' ':
                chars.append(' ')
            i += 1
            continue
        chars.append(lowered[i])
        i += 1
    return ''.join(chars).strip()


def valid_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def validate_facts(facts):
    if list(facts.keys()) != ['course_topic', 'min_year', 'max_pages', 'items']:
        raise SystemExit('fact keys')
    if facts['course_topic'] not in TOPIC_CUE:
        raise SystemExit('course topic')
    if type(facts['min_year']) is not int or type(facts['max_pages']) is not int:
        raise SystemExit('limit type')
    if type(facts['items']) is not list or len(facts['items']) == 0:
        raise SystemExit('items')
    topic_set = set()
    type_set = set()
    for it in facts['items']:
        if list(it.keys()) != ['author', 'title', 'year', 'type', 'topic', 'pages']:
            raise SystemExit('item keys')
        if type(it['author']) is not str or it['author'].strip() == '' or it['author'] != it['author'].strip():
            raise SystemExit('author')
        if type(it['title']) is not str or it['title'].strip() == '' or it['title'] != it['title'].strip():
            raise SystemExit('title')
        if type(it['year']) is not int or type(it['pages']) is not int:
            raise SystemExit('item number')
        if it['type'] not in TYPE_CUE or it['topic'] not in TOPIC_CUE:
            raise SystemExit('item enum')
        topic_set.add(it['topic'])
        type_set.add(it['type'])
    if len(topic_set) < 2 or len(type_set) < 2:
        raise SystemExit('row variety')


def validate_row(row):
    if list(row.keys()) != ['id', 'sample_no', 'input', 'facts']:
        raise SystemExit('row keys')
    if not valid_id(row['id']):
        raise SystemExit('id')
    if type(row['sample_no']) is not int or row['sample_no'] != SAMPLE:
        raise SystemExit('sample')
    if type(row['input']) is not str or row['input'].strip() == '':
        raise SystemExit('input')
    facts = row['facts']
    validate_facts(facts)
    text = row['input']
    if not phrase_stated(text, CHARGE):
        raise SystemExit('charge')
    if not phrase_stated(text, TOPIC_CUE[facts['course_topic']]):
        raise SystemExit('course cue')
    if not phrase_stated(text, str(facts['min_year'])):
        raise SystemExit('min year')
    if not phrase_stated(text, str(facts['max_pages'])):
        raise SystemExit('max pages')
    for it in facts['items']:
        if not phrase_stated(text, it['author']):
            raise SystemExit('author missing')
        if not phrase_stated(text, it['title']):
            raise SystemExit('title missing')
        if not phrase_stated(text, str(it['year'])):
            raise SystemExit('year missing')
        if not phrase_stated(text, str(it['pages'])):
            raise SystemExit('pages missing')
        if not phrase_stated(text, TYPE_CUE[it['type']]):
            raise SystemExit('type cue')
        if not phrase_stated(text, TOPIC_CUE[it['topic']]):
            raise SystemExit('topic cue')
    if sorted_values(number_tokens(text)) != sorted_values(fact_numbers(facts)):
        raise SystemExit('number tokens')


def validate_set(rows):
    seen_id = set()
    seen_input = set()
    wording = {}
    topics_used = set()
    types_used = set()
    item_topics = set()
    for row in rows:
        validate_row(row)
        if row['id'] in seen_id:
            raise SystemExit('duplicate id')
        seen_id.add(row['id'])
        key = folded(row['input'])
        if key in seen_input:
            raise SystemExit('duplicate input')
        seen_input.add(key)
        stamp = wording_key(row['input'])
        wording[stamp] = wording.get(stamp, 0) + 1
        topics_used.add(row['facts']['course_topic'])
        for it in row['facts']['items']:
            types_used.add(it['type'])
            item_topics.add(it['topic'])
    if len(rows) > 1:
        for freq in wording.values():
            if freq * 2 > len(rows):
                raise SystemExit('wording collapse')
        if len(topics_used) < 2 or len(types_used) < 2 or len(item_topics) < 2:
            raise SystemExit('enum variety')


def cue_phrases():
    phrases = []
    for value in TOPIC_CUE.values():
        phrases.append(value)
    for value in TYPE_CUE.values():
        phrases.append(value)
    return phrases


def assert_unique(pool):
    seen = set()
    for value in pool:
        if value in seen or value.strip() == '':
            raise SystemExit('duplicate pool')
        seen.add(value)


def assert_no_overlap(pool):
    i = 0
    while i < len(pool):
        j = i + 1
        while j < len(pool):
            if pool[i] in pool[j] or pool[j] in pool[i]:
                raise SystemExit('overlap')
            j += 1
        i += 1


def check_static():
    if len(FRAMES) != 10 or len(CONSTRAINTS) != 10:
        raise SystemExit('templates')
    if len(PLACES) != 10 or len(LEADS) != 10 or len(STAMPS) != 10:
        raise SystemExit('names')
    if len(MARKS) < 8 or len(PEOPLE) < 8 or len(ORGS) < 2:
        raise SystemExit('pools')
    names = []
    for person in PEOPLE:
        names.append(person)
    for org in ORGS:
        names.append(org)
    for topic in TOPICS:
        if topic not in TITLES or len(TITLES[topic]) < 8:
            raise SystemExit('titles')
        for title in TITLES[topic]:
            names.append(title)
    assert_unique(names)
    assert_no_overlap(names)
    phrases = cue_phrases()
    for value in names:
        for phrase in phrases:
            if phrase_stated(value, phrase):
                raise SystemExit('cue in pool')
    static_bits = []
    for template in FRAMES:
        static_bits.append(template)
    for template in CONSTRAINTS:
        static_bits.append(template)
    for value in PLACES + LEADS + STAMPS + MARKS:
        static_bits.append(value)
    for bit in static_bits:
        for ch in bit:
            if ch.isdigit():
                raise SystemExit('static digit')
        for phrase in phrases:
            if phrase_stated(bit, phrase):
                raise SystemExit('cue in static')
        if CHARGE not in bit and bit in FRAMES and CHARGE not in bit:
            pass
    for template in FRAMES:
        if CHARGE not in template:
            raise SystemExit('charge missing')


def build_row(seed, index, topic):
    pattern = index % 10
    style = index % 10
    bag = Bag(seed, str(SAMPLE) + '-' + str(index))
    if pattern == 2:
        min_year = bag.randint(2021, 2023)
    else:
        min_year = bag.randint(2011, 2018)
    if pattern == 1:
        max_pages = bag.randint(12, 20)
    elif pattern == 4:
        max_pages = bag.randint(36, 55)
    else:
        max_pages = bag.randint(28, 64)
    items = build_items(bag, topic, min_year, max_pages, pattern)
    facts = {
        'course_topic': topic,
        'min_year': min_year,
        'max_pages': max_pages,
        'items': items,
    }
    text = build_input(style, index, topic, min_year, max_pages, items)
    return {
        'id': 'v-s0678-%02d' % index,
        'sample_no': SAMPLE,
        'input': text,
        'facts': facts,
    }


def generate(seed, count):
    check_static()
    order_bag = Bag(seed, 'topics')
    topic_order = shuffled(order_bag, TOPICS)
    rows = []
    i = 0
    while i < count:
        topic = topic_order[i % len(topic_order)]
        rows.append(build_row(seed, i, topic))
        i += 1
    validate_set(rows)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        raise SystemExit('per-task must be >= 0')
    rows = generate(str(args.seed), args.per_task)
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
