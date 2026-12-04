import argparse
import hashlib
import json
import sys

NL = chr(10)
GAP = NL + NL
SAMPLE_NO = 648

TOPIC_CUES = {
    'comparative_politics': ('comparative politics', 'comparative government'),
    'international_relations': ('international relations', 'world politics'),
    'political_theory': ('political theory', 'political philosophy'),
    'american_politics': ('American politics', 'U.S. government'),
    'public_policy': ('public policy', 'policy analysis'),
}
KIND_CUES = {
    'journal_article': ('journal article', 'peer-reviewed article'),
    'book': ('scholarly book', 'monograph'),
    'book_chapter': ('book chapter', 'chapter in edited volume'),
    'news_article': ('newspaper article', 'news article', 'op-ed'),
    'blog_post': ('blog post', 'blog entry'),
}
TOPICS = (
    'comparative_politics',
    'international_relations',
    'political_theory',
    'american_politics',
    'public_policy',
)
ADJS = (
    'Northern', 'Silent', 'Civic', 'Federal', 'Rural', 'Urban', 'Coastal', 'Inland',
    'Judicial', 'Electoral', 'Fiscal', 'Local', 'National', 'Regional', 'Colonial',
    'Modern', 'Early', 'Late', 'Inner', 'Outer',
)
NOUNS = (
    'Cabinet', 'Charter', 'Levy', 'Census', 'Veto', 'Treaty', 'Harbor', 'Ballot',
    'Statute', 'Agency', 'Court', 'Border', 'Pact', 'Surplus', 'Militia', 'Parish',
    'Senate', 'Budget', 'Map', 'Speech',
)
AUTHORS = (
    'Okada', 'Brennan', 'Petrov', 'Hale', 'Ibarra', 'Novak', 'Cho', 'Bergstrom',
    'Fontaine', 'Kruger', 'Sato', 'Mendes', 'Walsh', 'Eriksson', 'Duarte', 'Rahman',
    'Vogel', 'Nwosu', 'Pell', 'Hartman', 'Costa', 'Lindholm', 'Abebe', 'Moreau',
    'Iqbal', 'Svensson', 'Ortega', 'Kaplan', 'Adebayo', 'Schmidt', 'Nakamura',
    'Rossi', 'Diallo', 'Kowalski', 'Nilsen', 'Cortez', 'Yamamoto', 'Ellsworth',
    'Paredes', 'Macrae',
)
WHO = (
    'Professor Ellison', 'Dr. Marlow', 'Chair Benett', 'Dean Okoye', 'Dr. Feldman',
    'Professor Quill', 'Dr. Yuen', 'Chair Dorsey', 'Professor Lang', 'Dean Prieto',
)
PLACES = (
    'Millward Library', 'Cedar Collegiate Library', 'Harbor Reading Room',
    'North Quadrant College Library', 'Lantern University Library',
    'Bayside College Library', 'Redcliff Seminar Library', 'Oakmere College Library',
    'Westfield Honors Library', 'Pine Avenue Library',
)
SPECIAL = {
    (3, 0): 'van Alten',
    (4, 1): 'de Groot',
    (4, 2): 'Okoro-Nash',
    (6, 0): 'al-Hassan',
    (8, 2): 'Adeyemi-Cole',
}
PATTERNS = (
    (
        ('mid', 'journal_article', 0),
        ('old', 'book', 0),
        ('boundary', 'book', 0),
        ('mid', 'blog_post', 0),
        ('dup', 0),
        ('mid', 'news_article', 1),
    ),
    (
        ('boundary', 'book_chapter', 0),
        ('mid', 'journal_article', 1),
    ),
    (
        ('old', 'book', 0),
        ('long_edge', 'journal_article', 0),
        ('old', 'news_article', 0),
        ('mid', 'blog_post', 1),
        ('mid', 'book_chapter', 2),
    ),
    (
        ('mid', 'book', 0),
        ('boundary', 'journal_article', 0),
        ('mid', 'book_chapter', 0),
        ('mid', 'book', 1),
        ('mid', 'news_article', 0),
    ),
    (
        ('mid', 'journal_article', 0),
        ('share', 0, 'journal_article', 0),
        ('mid', 'book_chapter', 0),
        ('mid', 'news_article', 0),
        ('long_book', 'book', 0),
    ),
    (
        ('mid', 'blog_post', 0),
        ('boundary', 'book', 0),
        ('old', 'book', 0),
        ('mid', 'journal_article', 1),
    ),
    (
        ('mid', 'book_chapter', 0),
        ('mid', 'book_chapter', 1),
        ('old', 'journal_article', 0),
        ('long_edge', 'book', 0),
    ),
    (
        ('mid', 'journal_article', 0),
    ),
    (
        ('mid', 'book', 1),
        ('mid', 'book_chapter', 2),
        ('mid', 'journal_article', 0),
        ('mid', 'news_article', 1),
        ('mid', 'book', 2),
    ),
    (
        ('mid', 'journal_article', 0),
        ('boundary', 'book_chapter', 0),
        ('mid', 'blog_post', 0),
        ('mid', 'news_article', 0),
        ('long_book', 'book', 0),
        ('old', 'journal_article', 1),
    ),
)


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def digest(self):
        raw = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        self.n += 1
        return raw

    def randint(self, lo, hi):
        if hi < lo:
            raise RuntimeError('bad range')
        span = hi - lo + 1
        value = int.from_bytes(self.digest(), 'big')
        return lo + value % span

    def shuffle(self, seq):
        items = list(seq)
        for i in range(len(items) - 1, 0, -1):
            j = self.randint(0, i)
            items[i], items[j] = items[j], items[i]
        return items


def has_phrase(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        end = i + len(phrase)
        before = text[i - 1] if i else ''
        after = text[end] if end < len(text) else ''
        if (i == 0 or not before.isalnum()) and (end == len(text) or not after.isalnum()):
            return True
        start = i + 1


def has_int(text, number):
    token = str(number)
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        end = i + len(token)
        before = text[i - 1] if i else ''
        after = text[end] if end < len(text) else ''
        if before.isdigit() or after.isdigit():
            start = i + 1
            continue
        if number >= 0 and before == '-':
            start = i + 1
            continue
        return True


def proper_contain(outer, inner):
    return outer != inner and has_phrase(outer, inner)


def fold_wording(text):
    chars = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            chars.append('0')
            while i < n and text[i].isdigit():
                i += 1
            continue
        if text[i].isspace():
            chars.append(' ')
            while i < n and text[i].isspace():
                i += 1
            continue
        chars.append(text[i])
        i += 1
    return ''.join(chars).strip()


def assert_number_shape(text):
    for i in range(len(text) - 1):
        if text[i] == '-' and text[i + 1].isdigit():
            raise RuntimeError('signed number')
    for i in range(len(text) - 2):
        if text[i].isdigit() and text[i + 1] == ',' and text[i + 2].isdigit():
            raise RuntimeError('glued comma')
        if text[i].isdigit() and text[i + 1] == '-' and text[i + 2].isdigit():
            raise RuntimeError('digit range')


def with_article(phrase):
    if phrase[:1].lower() in 'aeiou':
        return 'an ' + phrase
    return 'a ' + phrase


def render_entry(style, item):
    author = item['author_surname']
    title = item['title']
    year = item['year']
    pages = item['pages']
    kind_cue = with_article(item['kind_cue'])
    topic_cue = item['topic_cue']
    if style == 0:
        return (
            f'{author} published {title} in {year}. '
            f'The catalog record is {kind_cue} and it is classed under {topic_cue}. '
            f'The length is {pages} pages.'
        )
    if style == 1:
        return (
            f'In {year}, {author} is named as first author of {title}. '
            f'Readers have {pages} pages. '
            f'The holding is {kind_cue}, classed under {topic_cue}.'
        )
    if style == 2:
        return (
            f'{title} is classed under {topic_cue}. '
            f'The holding is {kind_cue}. '
            f'First author {author}. Publication year {year}. Length {pages} pages.'
        )
    if style == 3:
        return (
            f'The subject heading is {topic_cue}, and the holding is {kind_cue}. '
            f'The length is {pages} pages, the publication year is {year}, '
            f'and the first author is {author}. The work is {title}.'
        )
    if style == 4:
        return (
            f'A length of {pages} pages is on the card for {title}. '
            f'{author} is the first author, the publication year is {year}, '
            f'the holding is {kind_cue}, and the subject heading is {topic_cue}.'
        )
    if style == 5:
        return (
            f'Staff marked the holding as {kind_cue} in the {topic_cue} section. '
            f'The first author is {author}, the publication year is {year}, '
            f'and the length is {pages} pages. The work is {title}.'
        )
    if style == 6:
        return (
            f'The work {title} lists {author} as first author. '
            f'The publication year is {year} and the length is {pages} pages. '
            f'It is {kind_cue} and it is classed under {topic_cue}.'
        )
    if style == 7:
        return (
            f'{author}, {title}, {year}. '
            f'The holding is {kind_cue}. '
            f'It is classed under {topic_cue}. The length is {pages} pages.'
        )
    if style == 8:
        return (
            f'The length is {pages} pages and the publication year is {year}. '
            f'It is classed under {topic_cue} and the holding is {kind_cue}. '
            f'The first author is {author}. The work is {title}.'
        )
    if style == 9:
        return (
            f'Classed under {topic_cue}, {author} wrote {title}. '
            f'The length is {pages} pages. The publication year is {year}. '
            f'The holding is {kind_cue}.'
        )
    raise RuntimeError('style')


def frame(pattern_i, place, who, cue, min_year, max_pages, body):
    if pattern_i == 0:
        head = GAP.join((
            NL.join((
                'To: Catalog desk, ' + place,
                'From: ' + who + ', political science faculty',
                'Subject: Outside reading bibliography to compile',
            )),
            (
                f'{who} teaches an upper-division political science seminar this term. '
                f'The seminar still needs a bibliography of specialized materials compiled '
                f'for the outside reading assignment on {cue}. Students will do that reading '
                f'outside class. The assignment accepts a publication year of {min_year} or later. '
                f'The assignment accepts a length of {max_pages} pages or fewer.'
            ),
            (
                'A subject search was saved from the catalog but was not screened. '
                'The notes below stay in catalog order. Compile the bibliography from these notes.'
            ),
            'Catalog notes:',
        ))
        return head + GAP + body + GAP + 'End of catalog extract.'
    if pattern_i == 1:
        head = GAP.join((
            place + NL + 'Faculty meeting notes, political science',
            (
                'The search notes below were read aloud and left unscreened. '
                'They remain in catalog order. ' + who + ' will compile a bibliography of '
                'specialized materials after the meeting. The notes are not the bibliography.'
            ),
            'Search notes:',
        ))
        tail = GAP.join((
            (
                f'Assignment decided at the meeting: an outside reading assignment on {cue}. '
                f'Years before {min_year} are out, and {min_year} is in. '
                f'Lengths above {max_pages} pages are out, and {max_pages} pages is in. '
                'Students read the finished bibliography outside class.'
            ),
            'End of meeting notes.',
        ))
        return head + GAP + body + GAP + tail
    if pattern_i == 2:
        head = GAP.join((
            NL.join(('Course file memorandum', place, 'Political science seminar')),
            (
                f'Please compile a bibliography of specialized materials for the outside reading '
                f'assignment on {cue}. {who} set the earliest acceptable publication year at {min_year}. '
                f'{who} set the longest acceptable length at {max_pages} pages. '
                f'A work from {min_year} qualifies on date. A work of {max_pages} pages qualifies on length.'
            ),
            (
                'The memorandum includes the raw subject-search notes, still in catalog order, '
                'so the bibliography can be compiled from them.'
            ),
            'Subject-search notes:',
        ))
        return head + GAP + body + GAP + 'Filed with the course file.'
    if pattern_i == 3:
        head = GAP.join((
            NL.join(('Routing slip for ' + who, 'Desk copy, ' + place)),
            (
                'The slips below came back from a political science subject search. '
                'They are in catalog order and have not been compiled into a bibliography.'
            ),
            'Slips:',
        ))
        tail = GAP.join((
            (
                f'Routing instruction: compile a bibliography of specialized materials for the '
                f'outside reading assignment on {cue}. Use {min_year} as the earliest acceptable year, '
                f'with {min_year} itself allowed. Use {max_pages} pages as the longest acceptable length, '
                f'with {max_pages} pages itself allowed. The list is for student reading outside class.'
            ),
            'End of routing slip.',
        ))
        return head + GAP + body + GAP + tail
    if pattern_i == 4:
        head = GAP.join((
            NL.join(('Desk worksheet', who, place + ', political science')),
            (
                f'Worksheet purpose: compile a bibliography of specialized materials for an outside '
                f'reading assignment on {cue}. Keep a work if its publication year is {min_year} or later. '
                f'Keep a work if its length is {max_pages} pages or fewer. The worksheet is for the '
                'seminar outside reading, which students do on their own time.'
            ),
            'Unscreened rows from the catalog follow in catalog order.',
        ))
        return head + GAP + body + GAP + 'Worksheet stops here.'
    if pattern_i == 5:
        head = GAP.join((
            NL.join((place, 'Reference printout for ' + who)),
            (
                'Printout rows are in catalog order. No bibliography has been compiled yet. '
                'The rows describe whatever the subject search returned for a political science course.'
            ),
            'Printout rows:',
        ))
        tail = GAP.join((
            (
                f'Cover instruction written on the printout: compile a bibliography of specialized '
                f'materials for the outside reading assignment on {cue}. Reject a publication year '
                f'earlier than {min_year}. Reject a length greater than {max_pages} pages. '
                'The bibliography is what students will read outside class.'
            ),
            'End of reference printout.',
        ))
        return head + GAP + body + GAP + tail
    if pattern_i == 6:
        head = GAP.join((
            NL.join(('Seminar packet cover', 'Political science', place)),
            (
                f'{who} prepared this packet so a bibliography of specialized materials can be compiled '
                f'for the outside reading assignment on {cue}. The packet allows the year {min_year} and '
                f'any later year. The packet allows {max_pages} pages and any shorter length. '
                'Students are assigned the compiled bibliography as outside reading.'
            ),
            'Catalog cards inside the packet, in catalog order, not yet screened:',
        ))
        return head + GAP + body + GAP + 'End of seminar packet.'
    if pattern_i == 7:
        head = GAP.join((
            NL.join(('Saved search', place, 'Requested for ' + who)),
            (
                'The save contains catalog rows in catalog order. Screening and bibliography '
                'compilation are not done yet. The course is an upper-division political science seminar.'
            ),
            'Saved rows:',
        ))
        tail = GAP.join((
            (
                f'Note stored with the save: compile a bibliography of specialized materials for the '
                f'outside reading assignment on {cue}. The earliest year the assignment will accept is '
                f'{min_year}. The longest length the assignment will accept is {max_pages} pages. '
                'Learners read those specialized materials outside the seminar meeting.'
            ),
            'End of saved search.',
        ))
        return head + GAP + body + GAP + tail
    if pattern_i == 8:
        head = GAP.join((
            NL.join(('Holdings review before office hours', who, place)),
            (
                f'Review goal: compile a bibliography of specialized materials for the outside reading '
                f'assignment on {cue}. During office hours, students ask what to read outside class, '
                f'and this bibliography is the list they still need. Accept imprints from {min_year} onward. '
                f'Accept lengths up to {max_pages} pages.'
            ),
            'The review list is the catalog order of an unscreened subject search.',
        ))
        return head + GAP + body + GAP + 'End of holdings review.'
    if pattern_i == 9:
        head = GAP.join((
            NL.join(('Database export note', place, 'Prepared for ' + who)),
            (
                'Export rows below are in catalog order. They come from a political science subject '
                'search and are not yet a bibliography.'
            ),
            'Export rows:',
        ))
        tail = GAP.join((
            (
                f'Export instruction: compile a bibliography of specialized materials for the outside '
                f'reading assignment on {cue}. Leave out a year earlier than {min_year}, and leave in '
                f'the year {min_year}. Leave out a length greater than {max_pages} pages, and leave in '
                f'a length of {max_pages} pages. The compiled bibliography is the outside reading for the seminar.'
            ),
            'End of database export.',
        ))
        return head + GAP + body + GAP + tail
    raise RuntimeError('frame')


def title_pool():
    titles = []
    for adj in ADJS:
        for noun in NOUNS:
            titles.append(adj + ' ' + noun)
    for noun in NOUNS:
        for adj in ADJS:
            titles.append(noun + ' after ' + adj)
    return titles


def take_next(pool, cursor, used):
    while cursor[0] < len(pool):
        value = pool[cursor[0]]
        cursor[0] += 1
        if value not in used:
            used.add(value)
            return value
    raise RuntimeError('pool exhausted')


def short_kind(kind):
    return kind == 'blog_post' or kind == 'news_article'


def choose_year_pages(draw, rel, kind, min_year, max_pages):
    short = short_kind(kind)
    if rel == 'boundary':
        return min_year, max_pages
    if rel == 'old':
        if short:
            pages = draw.randint(2, min(8, max_pages))
        else:
            pages = draw.randint(8, max_pages)
        return min_year - 1, pages
    if rel == 'long_edge':
        year = min_year + draw.randint(0, 5)
        return year, max_pages + 1
    if rel == 'long_book':
        year = min_year + draw.randint(0, 5)
        pages = max_pages + 80 + draw.randint(0, 40)
        return year, pages
    if rel == 'mid':
        year = min_year + draw.randint(0, 6)
        if short:
            pages = draw.randint(2, min(8, max_pages))
        else:
            pages = draw.randint(8, max_pages)
        return year, pages
    raise RuntimeError('rel')


def pick_cues(kind, topic, flip):
    kind_list = KIND_CUES[kind]
    topic_list = TOPIC_CUES[topic]
    kind_cue = kind_list[flip % len(kind_list)]
    topic_cue = topic_list[(flip // 3) % len(topic_list)]
    return kind_cue, topic_cue


def topic_for(base, slot):
    return TOPICS[(base + slot) % 5]


def build_items(draw, pattern, pattern_i, base, min_year, max_pages, titles, title_at, authors, author_at, flip_at):
    item_facts = []
    displays = []
    row_authors = set()
    for spec in pattern:
        rel = spec[0]
        if rel == 'dup':
            src = spec[1]
            item_facts.append(dict(item_facts[src]))
            displays.append(dict(displays[src]))
            continue
        if rel == 'share':
            src = spec[1]
            kind = spec[2]
            slot = spec[3]
            title = item_facts[src]['title']
        else:
            kind = spec[1]
            slot = spec[2]
            title = take_next(titles, title_at, title_at[1])
        topic = topic_for(base, slot)
        out_index = len(item_facts)
        author = SPECIAL.get((pattern_i, out_index))
        if author is None:
            author = take_next(authors, author_at, row_authors)
        else:
            row_authors.add(author)
        year, pages = choose_year_pages(
            draw,
            'mid' if rel == 'share' else rel,
            kind,
            min_year,
            max_pages,
        )
        if rel == 'share':
            src_item = item_facts[src]
            if year == src_item['year'] and pages == src_item['pages']:
                year = min_year + 1 if year == min_year else min_year
        kind_cue, topic_cue = pick_cues(kind, topic, flip_at[0])
        flip_at[0] += 1
        item_facts.append({
            'title': title,
            'author_surname': author,
            'year': year,
            'kind': kind,
            'topic': topic,
            'pages': pages,
        })
        displays.append({
            'title': title,
            'author_surname': author,
            'year': year,
            'pages': pages,
            'kind_cue': kind_cue,
            'topic_cue': topic_cue,
        })
    return item_facts, displays


def generate(seed, count):
    draw = Draw(seed)
    titles = draw.shuffle(title_pool())
    authors = draw.shuffle(AUTHORS)
    title_at = [0, set()]
    author_at = [0]
    flip_at = [0]
    rows = []
    for i in range(count):
        pattern_i = i % 10
        base = i % 5
        topic = TOPICS[base]
        if pattern_i == 9:
            min_year = draw.randint(2008, 2016)
            max_pages = draw.randint(12, 16)
        else:
            min_year = draw.randint(1998, 2012)
            max_pages = draw.randint(40, 70)
        item_facts, displays = build_items(
            draw,
            PATTERNS[pattern_i],
            pattern_i,
            base,
            min_year,
            max_pages,
            titles,
            title_at,
            authors,
            author_at,
            flip_at,
        )
        body = GAP.join(render_entry(pattern_i, item) for item in displays)
        text = frame(
            pattern_i,
            PLACES[pattern_i],
            WHO[pattern_i],
            TOPIC_CUES[topic][(i + 1) % 2],
            min_year,
            max_pages,
            body,
        )
        rows.append({
            'id': f'v-s0648-{i:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': {
                'assignment_topic': topic,
                'min_year': min_year,
                'max_pages': max_pages,
                'items': item_facts,
            },
        })
    return rows


def valid_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if len(rest) < 1 or len(rest) > 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def validate(rows):
    if not rows:
        raise RuntimeError('no rows')
    n = len(rows)
    seen_input = set()
    seen_id = set()
    wording = {}
    topics = set()
    kinds = set()
    item_topics = set()
    authors = set()
    saw_dup = False
    saw_share = False
    saw_boundary = False
    saw_old = False
    saw_edge = False
    saw_long = False
    for row in rows:
        if tuple(row.keys()) != ('id', 'sample_no', 'input', 'facts'):
            raise RuntimeError('row keys')
        if not valid_id(row['id']) or row['id'] in seen_id:
            raise RuntimeError('id')
        seen_id.add(row['id'])
        if type(row['sample_no']) is not int or row['sample_no'] != SAMPLE_NO:
            raise RuntimeError('sample')
        text = row['input']
        if type(text) is not str or not text.strip() or '_' in text:
            raise RuntimeError('input')
        folded = ' '.join(text.lower().split())
        if folded in seen_input:
            raise RuntimeError('dup input')
        seen_input.add(folded)
        key = fold_wording(text)
        wording[key] = wording.get(key, 0) + 1
        assert_number_shape(text)
        facts = row['facts']
        if tuple(facts.keys()) != ('assignment_topic', 'min_year', 'max_pages', 'items'):
            raise RuntimeError('fact keys')
        topic = facts['assignment_topic']
        min_year = facts['min_year']
        max_pages = facts['max_pages']
        items = facts['items']
        if topic not in TOPIC_CUES or type(min_year) is not int or type(max_pages) is not int:
            raise RuntimeError('limits')
        if type(items) is not list or not items:
            raise RuntimeError('items')
        if not has_int(text, min_year) or not has_int(text, max_pages):
            raise RuntimeError('limits missing')
        if not any(has_phrase(text, cue) for cue in TOPIC_CUES[topic]):
            raise RuntimeError('assignment cue')
        topics.add(topic)
        titles = []
        author_names = []
        for item in items:
            if tuple(item.keys()) != ('title', 'author_surname', 'year', 'kind', 'topic', 'pages'):
                raise RuntimeError('item keys')
            title = item['title']
            author = item['author_surname']
            year = item['year']
            kind = item['kind']
            itopic = item['topic']
            pages = item['pages']
            if type(title) is not str or title.strip() != title or not title.strip():
                raise RuntimeError('title')
            if type(author) is not str or author.strip() != author or not author.strip():
                raise RuntimeError('author')
            if type(year) is not int or type(pages) is not int:
                raise RuntimeError('item num')
            if kind not in KIND_CUES or itopic not in TOPIC_CUES:
                raise RuntimeError('enum')
            if not has_phrase(text, title) or not has_phrase(text, author):
                raise RuntimeError('string missing')
            if not any(has_phrase(text, cue) for cue in KIND_CUES[kind]):
                raise RuntimeError('kind cue')
            if not any(has_phrase(text, cue) for cue in TOPIC_CUES[itopic]):
                raise RuntimeError('item topic cue')
            if not has_int(text, year) or not has_int(text, pages):
                raise RuntimeError('item number')
            kinds.add(kind)
            item_topics.add(itopic)
            authors.add(author)
            titles.append(title)
            author_names.append(author)
            if year == min_year and pages == max_pages:
                saw_boundary = True
            if year == min_year - 1:
                saw_old = True
            if pages == max_pages + 1:
                saw_edge = True
            if pages > max_pages + 1:
                saw_long = True
        for a in range(len(items)):
            for b in range(a + 1, len(items)):
                if items[a] == items[b]:
                    saw_dup = True
                if items[a]['title'] == items[b]['title'] and items[a]['author_surname'] != items[b]['author_surname']:
                    saw_share = True
                if proper_contain(titles[a], titles[b]):
                    raise RuntimeError('title nest')
        for author in author_names:
            for title in titles:
                if proper_contain(title, author) or proper_contain(author, title):
                    raise RuntimeError('author in title')
    if n >= 2:
        for count in wording.values():
            if count * 2 > n:
                raise RuntimeError('wording')
        if len(topics) < 2 or len(kinds) < 2 or len(item_topics) < 2:
            raise RuntimeError('enums')
    if n >= 10:
        if len(topics) < 5 or len(kinds) < 5 or len(item_topics) < 5:
            raise RuntimeError('enum coverage')
        if not (saw_dup and saw_share and saw_boundary and saw_old and saw_edge and saw_long):
            raise RuntimeError('edges')
        for special in ('van Alten', 'de Groot', 'Okoro-Nash', 'al-Hassan', 'Adeyemi-Cole'):
            if special not in authors:
                raise RuntimeError('special')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 1:
        raise SystemExit(2)
    rows = generate(args.seed, args.per_task)
    validate(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
