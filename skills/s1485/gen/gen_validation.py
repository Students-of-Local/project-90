import argparse
import hashlib
import json


def _edge(ch):
    return ch == '' or not (ch.isalnum() or ch == '_')


def has_phrase(text, phrase):
    start = 0
    plen = len(phrase)
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ''
        after = text[i + plen] if i + plen < len(text) else ''
        if _edge(before) and _edge(after):
            return True
        start = i + 1


def cap(text):
    if not text:
        return text
    return text[0].upper() + text[1:]


class Seq:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def draw(self):
        seed = self.seed
        n = self.n
        self.n += 1
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        return int.from_bytes(digest, 'big')

    def pick(self, items):
        return items[self.draw() % len(items)]

    def randint(self, lo, hi):
        return lo + self.draw() % (hi - lo + 1)


def shuffled(seq, items):
    pool = list(items)
    i = len(pool) - 1
    while i > 0:
        j = seq.draw() % (i + 1)
        pool[i], pool[j] = pool[j], pool[i]
        i -= 1
    return pool


def fill(template, mapping):
    out = []
    i = 0
    while i < len(template):
        if template[i] == '{':
            j = template.find('}', i)
            if j < 0:
                raise SystemExit('bad template')
            key = template[i + 1:j]
            out.append(mapping[key])
            i = j + 1
        else:
            out.append(template[i])
            i += 1
    return ''.join(out)


def join_blocks(blocks):
    return (chr(10) + chr(10)).join(blocks)


CARRIERS = (
    'Northline Rail',
    'Cedar Switch Transit',
    'Red Mesa Coach Lines',
    'Harbor County Ferry',
    'Pike Street Trolley',
    'Westfork Freight',
    'Lumen Valley Transit',
    'Copper Bend Motor Coach',
    'Ash Wharf Railway',
    'Sable Ridge Bus',
)

PROGRAMS = (
    'Harbor Freight Rail Operating Rules',
    'Employee Qualification Manual',
    'Roadway Worker Training Book',
    'Conductor Knowledge Guide',
    'System Safety Operating Rules',
    'Engineer Qualification Guidelines',
    'Yard Operations Book',
    'Signal Practice Manual',
    'Crew Resource Binder',
    'District Movement Manual',
)

PLACES = (
    'Maple Junction',
    'Kiln Street Barn',
    'Oak Platform',
    'Mill Spur',
    'Quarry Loop',
    'Elm Terminal',
    'North Slip',
    'Glass Bend',
    'Iron Siding',
    'Willow Dock',
)

REVIEWERS = (
    'Morgan Hale',
    'Casey Ortiz',
    'Riley Cho',
    'Avery Shah',
    'Quinn Adler',
    'Blake Mensah',
    'Drew Patel',
    'Skyler Brooks',
    'Jordan Pell',
    'Reese Kamara',
)

SALTS = (
    'able', 'brisk', 'clear', 'dusky', 'flint', 'hasty',
    'ivory', 'jade', 'keen', 'lunar', 'moss', 'opal',
)

MONTHS = (
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
)

TOPIC_CUES = {
    'qualification': ('qualification', 'qualify', 'qualified'),
    'operating_rule': ('operating rule', 'rule'),
    'training': ('training', 'trained', 'course'),
    'testing': ('testing', 'test', 'examination'),
}

COVERAGE_CUES = {
    'present': ('addressed', 'present', 'covered'),
    'absent': ('not covered', 'missing', 'absent'),
    'partial': ('partially', 'partial', 'limited to'),
}

MEETS_CUES = {
    'yes': ('meets', 'conforms'),
    'no': ('does not meet', 'falls short'),
}

ELEMENT_CUES = {
    'operating_rules': 'operating rules',
    'qualification_guidelines': 'qualification guidelines',
    'training_program': 'training program',
    'testing_program': 'testing program',
    'absent': 'absent',
}

PURPOSE = {
    'operating': 'Examine the carrier operating rules for compliance with the applicable regulation and the safety standard. This file records that work.',
    'qualification': 'Examine the employee qualification guidelines for compliance with the applicable regulation and the safety standard. This file records that work.',
    'training': 'Examine the carrier training program for compliance with the applicable regulation and the safety standard. This file records that work.',
    'testing': 'Examine the carrier testing program for compliance with the applicable regulation and the safety standard. This file records that work.',
    'training_testing': 'Examine the carrier training and testing programs for compliance with the applicable regulation and the safety standard. The carrier training program and the carrier testing program are both in the volume. This file records that work.',
    'mixed': 'Examine the carrier operating rules, the employee qualification guidelines, and the carrier training and testing programs for compliance with regulations and safety standards. The carrier training program and the carrier testing program are part of the same read. This file records that work.',
}

OPENERS = (
    'I read the citation twice before marking it.',
    'The binder tab for this citation was easy to find.',
    'I had to flip back to the spine to confirm the volume.',
    'This citation took the longest part of the sitting.',
    'I compared the wording line by line.',
    'A paper clip held the pages I needed.',
    'I read the citation aloud and then the issued page.',
    'Nothing in the margin changed the words on the page.',
)

QUOTES = (
    'Crews hold clear of the track until the foreman releases the block.',
    'A new hire rides with a mentor during the first solo week.',
    'Sound the horn at the crossing when the aspect requires it.',
    'The dispatcher logs the handoff before the crew leaves the yard.',
    'Brake shoes are checked at the pit and the result is written on the card.',
    'A mentor signs the ride sheet at the end of the week.',
    'The yardmaster posts the shift roster on the board by dawn.',
    'Radio calls use the district channel named on the job brief.',
    'The pit crew writes the brake reading on the card before departure.',
    'The night shift leaves the yard only after the handoff is logged.',
)

REG_EXCERPTS = (
    'Regulation excerpt beside {rid}: keep this instruction in the issued volume and apply it on duty.',
    'Regulation text pulled for {rid}: the company has to follow this instruction whenever the job is performed.',
    'Regulation passage for {rid}: retain the instruction at the home yard and use it during the shift.',
)

SS_EXCERPTS = (
    'Safety standard excerpt beside {rid}: keep this instruction in the issued volume and apply it on duty.',
    'Safety standard text pulled for {rid}: the company has to follow this instruction whenever the job is performed.',
    'Safety standard passage for {rid}: retain the instruction at the home yard and use it during the shift.',
)

LEADS = (
    'Program sentence reviewed:',
    'Issued sentence on the page:',
    'Line copied from the volume:',
    'Volume sentence I read:',
    'Sentence taken from the issued pages:',
    'Page line from the volume:',
)

PATTERNS = (
    {
        'focus': 'operating',
        'reqs': (
            ('operating_rule', 'present', 'operating_rules', 'yes'),
            ('operating_rule', 'absent', 'absent', 'no'),
        ),
    },
    {
        'focus': 'qualification',
        'reqs': (
            ('qualification', 'present', 'qualification_guidelines', 'yes'),
            ('qualification', 'partial', 'qualification_guidelines', 'no'),
        ),
    },
    {
        'focus': 'training',
        'reqs': (
            ('training', 'present', 'training_program', 'no'),
            ('training', 'partial', 'training_program', 'yes'),
        ),
    },
    {
        'focus': 'testing',
        'reqs': (
            ('testing', 'absent', 'testing_program', 'no'),
            ('testing', 'present', 'testing_program', 'yes'),
        ),
    },
    {
        'focus': 'operating',
        'reqs': (
            ('operating_rule', 'partial', 'operating_rules', 'no'),
        ),
    },
    {
        'focus': 'qualification',
        'reqs': (
            ('qualification', 'absent', 'absent', 'no'),
            ('qualification', 'present', 'qualification_guidelines', 'no'),
        ),
    },
    {
        'focus': 'training_testing',
        'reqs': (
            ('training', 'present', 'training_program', 'yes'),
            ('testing', 'partial', 'testing_program', 'no'),
        ),
    },
    {
        'focus': 'mixed',
        'reqs': (
            ('operating_rule', 'partial', 'operating_rules', 'yes'),
            ('qualification', 'present', 'qualification_guidelines', 'yes'),
            ('training', 'absent', 'training_program', 'no'),
        ),
    },
    {
        'focus': 'testing',
        'reqs': (
            ('testing', 'partial', 'testing_program', 'yes'),
            ('testing', 'absent', 'absent', 'no'),
        ),
    },
    {
        'focus': 'mixed',
        'reqs': (
            ('qualification', 'partial', 'qualification_guidelines', 'no'),
            ('operating_rule', 'absent', 'operating_rules', 'no'),
            ('training', 'present', 'training_program', 'yes'),
            ('testing', 'present', 'testing_program', 'no'),
        ),
    },
)

TEMPLATES = (
'''MEMORANDUM
To: the safety-director file at {place}
From: {reviewer}, systems reviewer
Date: {day} {month} {year}
Internal tag: {salt}
Subject: page read of the issued volume

Carrier on the account: {carrier}.
Document title: {program}.

{purpose}

I set the cited passages beside the issued volume at {place} and wrote one note per citation.

{findings}

Memorandum ends. The volume was put back on the shelf for the account.
''',
'''FIELD WORKSHEET
Station: {place}
Reviewer on duty: {reviewer}
Activity day: {day} {month} {year}
Internal tag: {salt}
Binder spine title: {program}
Account name: {carrier}

{purpose}

Method used at the station: left stack is the cited passage, right stack is the issued volume, and I write the result under each citation.

{findings}

Worksheet stays in the station folder. No sheet was pulled from the volume.
''',
'''LETTER
{place} regional desk
{day} {month} {year}
Internal tag: {salt}

Safety office,

I finished a page-by-page read of the volume titled {program}.

{purpose}

Notes from that read follow.

{findings}

The account named on the volume cover is {carrier}.
I can be reached at the {place} desk.
{reviewer}
Regional reviewer
''',
'''SIDE-BY-SIDE LOG
Prepared at {place} on {day} {month} {year} by {reviewer}.
Internal tag: {salt}
Left stack: cited passages from the regulation file and the safety-standard file.
Right stack: {program}.
Account whose volume was logged: {carrier}.

{purpose}

Each entry records the citation I paired and what the issued pages showed.

{findings}

Log closed. Right stack returned to the account cabinet at {place}.
''',
'''NOTEBOOK TRANSCRIPT
Copied from the field book of {reviewer}.
Place of the sitting: {place}.
Day of the sitting: {day} {month} {year}.
Internal tag: {salt}

{purpose}

The field book names the volume {program}.

Transcript of the sitting notes:

{findings}

End of transcript. Wording was cleaned up and the substance was left as entered.
The account in the field book is {carrier}.
''',
'''REGISTER EXPORT
Internal tag: {salt}
Codebook: company is the account legal name copied from the file jacket; volume is the document title copied from the spine; each entry is one citation comparison written by the reviewer.

jacket fields
company: {carrier}
volume: {program}
place: {place}
reviewer: {reviewer}
day: {day} {month} {year}

{purpose}

Entries in jacket order:

{findings}

Export closed after the last entry. Jacket filed at {place}.
''',
'''DOCKET NARRATIVE
Opened at {place} by {reviewer} on {day} {month} {year}.
Internal tag: {salt}
This docket is about the volume {program}.

{purpose}

Narrative of the read, citation by citation:

{findings}

Narrative ends. Supporting sheets stay in the {place} folder.
The docket names the account {carrier}.
''',
'''SKILL DESK MINUTES
Desk: {place}
Day: {day} {month} {year}
Internal tag: {salt}
Chair: {reviewer}
Volume on the table: {program}

{purpose}

Minutes of the page read:

{findings}

Chair closed the minutes the same day. No handout was added.
Account on the agenda: {carrier}.
''',
'''CRAFT BOARD PACKET
Sitting place: {place}
Sitting day: {day} {month} {year}
Internal tag: {salt}
Clerk: {reviewer}

{purpose}

The clerk entered the comparisons below into the packet for the volume {program}.

{findings}

The board sent the packet to the {place} cabinet the same afternoon.
Employer named on the packet: {carrier}.
''',
'''DESK AUDIT SHEET
Auditor: {reviewer}
Desk: {place}
Day: {day} {month} {year}
Internal tag: {salt}

{purpose}

The audited volume title is {program}. Notes follow, one citation at a time.

{findings}

Sheet finished and the volume was reshelved.
Audited account: {carrier}.
''',
)


def topic_clause(rid, topic, cue):
    lead = '(' + rid + ')'
    table = {
        ('qualification', 'qualification'): lead + ' fixes a qualification bar for the employee',
        ('qualification', 'qualify'): lead + ' names which employee can qualify for the craft',
        ('qualification', 'qualified'): lead + ' names which employee is qualified for the craft',
        ('operating_rule', 'operating rule'): lead + ' is an operating rule for movement on the line',
        ('operating_rule', 'rule'): lead + ' is the rule for movement on the line',
        ('training', 'training'): lead + ' requires training before a solo shift',
        ('training', 'trained'): lead + ' requires that the employee be trained before a solo shift',
        ('training', 'course'): lead + ' requires a course before a solo shift',
        ('testing', 'testing'): lead + ' requires testing before a solo shift',
        ('testing', 'test'): lead + ' requires a test before a solo shift',
        ('testing', 'examination'): lead + ' requires an examination before a solo shift',
    }
    return table[(topic, cue)]


def element_clause(element):
    table = {
        'operating_rules': 'the operating rules given to the crew',
        'qualification_guidelines': 'the qualification guidelines given to the crew',
        'training_program': 'the training program given to the crew',
        'testing_program': 'the testing program given to the crew',
        'absent': 'a gap where the needed section is absent',
    }
    return table[element]


def coverage_clause(coverage, cue):
    table = {
        ('present', 'addressed'): 'the current issue addressed the citation',
        ('present', 'present'): 'the citation is present in the current issue',
        ('present', 'covered'): 'the current issue covered the citation',
        ('absent', 'not covered'): 'the citation is not covered in the current issue',
        ('absent', 'missing'): 'the citation is missing from the current issue',
        ('absent', 'absent'): 'the citation is absent from the current issue',
        ('partial', 'partially'): 'the current issue only partially deals with the citation',
        ('partial', 'partial'): 'the current issue holds only a partial note on the citation',
        ('partial', 'limited to'): 'the current issue is limited to a few lines on the citation',
    }
    return table[(coverage, cue)]


def meets_clause(meets, cue, kind):
    table = {
        ('yes', 'meets'): 'the language meets the ' + kind,
        ('yes', 'conforms'): 'the language conforms to the ' + kind,
        ('no', 'does not meet'): 'the language does not meet the ' + kind,
        ('no', 'falls short'): 'the language falls short of the ' + kind,
    }
    return table[(meets, cue)]


def stitch_lines(style, place, t, e, c, m):
    if style == 0:
        return (
            f'While sitting at {place}, I read this twice: {cap(t)}. '
            f'I held those words beside {e}. '
            f'In that part of the volume, {c}. '
            f'I marked the item because {m}.'
        )
    if style == 1:
        return (
            f'My mark on this item is that {m}. '
            f'I got there from the citation, since {t}. '
            f'The pages in front of me were {e}. '
            f'Regarding how far the volume goes, {c}.'
        )
    if style == 2:
        return (
            f'I used {e}. {cap(c)}. '
            f'I say that after reading the citation, because {t}. '
            f'The mark I entered is that {m}.'
        )
    if style == 3:
        return (
            f'At {place} I closed this item by marking that {m}. '
            f'The citation basis is that {t}. '
            f'I was looking at {e}, and {c}.'
        )
    if style == 4:
        return (
            f'Line comparison at {place}. {cap(t)}. '
            f'Beside it, {e}. On those pages, {c}. '
            f'Therefore {m}.'
        )
    return (
        f'{cap(t)}, which I checked at {place} using {e}. '
        f'{cap(c)}. After that check, {m}.'
    )


def make_id(seq):
    kind = seq.draw() % 4
    if kind == 0:
        return f'R-{seq.randint(1, 9)}.{seq.randint(1, 9)}'
    if kind == 1:
        return f'OR-{seq.randint(1, 9)}.{seq.randint(1, 9)}'
    if kind == 2:
        return f'SS-{seq.randint(1, 9)}.{seq.randint(10, 99)}'
    return f'49 CFR {seq.randint(217, 396)}.{seq.randint(10, 420)}'


def new_id(seq, used):
    for _ in range(12):
        rid = make_id(seq)
        if rid not in used:
            used.add(rid)
            return rid
    rid = 'R-9.' + str(seq.randint(1, 9)) + 'B'
    used.add(rid)
    return rid


def render_finding(seq, index, rid, topic, t_cue, element, coverage, c_cue, meets, m_cue, kind, place):
    t = topic_clause(rid, topic, t_cue)
    e = element_clause(element)
    c = coverage_clause(coverage, c_cue)
    m = meets_clause(meets, m_cue, kind)
    body = stitch_lines(seq.draw() % 6, place, t, e, c, m)
    opener = seq.pick(OPENERS)
    if kind == 'regulation':
        excerpt = seq.pick(REG_EXCERPTS).replace('{rid}', rid)
    else:
        excerpt = seq.pick(SS_EXCERPTS).replace('{rid}', rid)
    quote = seq.pick(QUOTES)
    lead = seq.pick(LEADS)
    labels = ('First item', 'Second item', 'Third item', 'Fourth item')
    if seq.draw() % 2 == 0:
        mid = body + ' ' + excerpt
    else:
        mid = excerpt + ' ' + body
    return f'{labels[index]}. {opener} {mid} {lead} {quote}'


def make_row(seq, i, carriers, programs, places, reviewers, genre_ids, patterns):
    pattern = patterns[i % len(patterns)]
    carrier = carriers[i % len(carriers)]
    program = programs[i % len(programs)]
    place = places[i % len(places)]
    reviewer = reviewers[i % len(reviewers)]
    salt = SALTS[i % len(SALTS)]
    if i >= len(SALTS):
        salt = salt + ' ' + SALTS[(i // len(SALTS)) % len(SALTS)]
    month = seq.pick(MONTHS)
    day = seq.randint(2, 27)
    year = seq.randint(2014, 2025)
    requirements = []
    blocks = []
    phrases = [carrier, program]
    used = set()
    index = 0
    reqs = pattern['reqs']
    for topic, coverage, element, meets in reqs:
        t_cue = seq.pick(TOPIC_CUES[topic])
        c_cue = seq.pick(COVERAGE_CUES[coverage])
        m_cue = seq.pick(MEETS_CUES[meets])
        rid = new_id(seq, used)
        if len(reqs) == 1:
            if seq.draw() % 2 == 0:
                kind = 'regulation'
            else:
                kind = 'safety standard'
        elif index % 2 == 0:
            kind = 'regulation'
        else:
            kind = 'safety standard'
        blocks.append(render_finding(
            seq, index, rid, topic, t_cue, element, coverage, c_cue, meets, m_cue, kind, place
        ))
        requirements.append({
            'requirement_id': rid,
            'topic': topic,
            'program_coverage': coverage,
            'program_element': element,
            'meets_standard': meets,
        })
        phrases.extend((rid, t_cue, ELEMENT_CUES[element], c_cue, m_cue))
        index += 1
    mapping = {
        'carrier': carrier,
        'program': program,
        'purpose': PURPOSE[pattern['focus']],
        'findings': join_blocks(blocks),
        'place': place,
        'reviewer': reviewer,
        'salt': salt,
        'day': str(day),
        'month': month,
        'year': str(year),
    }
    text = fill(TEMPLATES[genre_ids[i % len(genre_ids)]], mapping)
    for phrase in phrases:
        if not has_phrase(text, phrase):
            raise SystemExit('unstated ' + phrase)
    return {
        'id': f'v-t14577-{i:02d}',
        'sample_no': 1485,
        'input': text,
        'facts': {
            'program': {'name': program, 'carrier': carrier},
            'requirements': requirements,
        },
    }


def build(seed, n):
    seq = Seq(seed)
    carriers = shuffled(seq, CARRIERS)
    programs = shuffled(seq, PROGRAMS)
    places = shuffled(seq, PLACES)
    reviewers = shuffled(seq, REVIEWERS)
    genre_ids = shuffled(seq, range(len(TEMPLATES)))
    patterns = shuffled(seq, PATTERNS)
    rows = []
    i = 0
    while i < n:
        rows.append(make_row(
            seq, i, carriers, programs, places, reviewers, genre_ids, patterns
        ))
        i += 1
    return rows


def fold_ws_lower(text):
    out = []
    pending = False
    for ch in text.lower():
        if ch.isspace():
            pending = True
            continue
        if pending and out:
            out.append(' ')
        pending = False
        out.append(ch)
    return ''.join(out)


def wording_key(text):
    out = []
    pending_space = False
    pending_digit = False
    for ch in text:
        if ch.isdigit():
            if not pending_digit:
                if pending_space and out:
                    out.append(' ')
                pending_space = False
                out.append('0')
                pending_digit = True
            continue
        pending_digit = False
        if ch.isspace():
            pending_space = True
            continue
        if pending_space and out:
            out.append(' ')
        pending_space = False
        out.append(ch)
    return ''.join(out)


def valid_id(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (('a' <= ch <= 'z') or ('A' <= ch <= 'Z') or ('0' <= ch <= '9') or ch == '-'):
            return False
    return True


def check_rows(rows, n):
    if len(rows) != n:
        raise SystemExit('count')
    seen_input = {}
    seen_id = {}
    wordings = {}
    topics = set()
    covers = set()
    elements = set()
    meets = set()
    req_keys = {'requirement_id', 'topic', 'program_coverage', 'program_element', 'meets_standard'}
    row_keys = {'id', 'sample_no', 'input', 'facts'}
    for row in rows:
        if set(row.keys()) != row_keys:
            raise SystemExit('row keys')
        if not valid_id(row['id']) or row['id'] in seen_id:
            raise SystemExit('id')
        seen_id[row['id']] = True
        if type(row['sample_no']) is not int or row['sample_no'] != 1485:
            raise SystemExit('sample')
        folded = fold_ws_lower(row['input'])
        if folded in seen_input:
            raise SystemExit('duplicate input')
        seen_input[folded] = True
        word = wording_key(row['input'])
        wordings[word] = wordings.get(word, 0) + 1
        facts = row['facts']
        if set(facts.keys()) != {'program', 'requirements'}:
            raise SystemExit('facts keys')
        program = facts['program']
        if set(program.keys()) != {'name', 'carrier'}:
            raise SystemExit('program keys')
        if not isinstance(program['name'], str) or not program['name'].strip():
            raise SystemExit('name')
        if not isinstance(program['carrier'], str) or not program['carrier'].strip():
            raise SystemExit('carrier')
        if not facts['requirements']:
            raise SystemExit('empty requirements')
        for req in facts['requirements']:
            if set(req.keys()) != req_keys:
                raise SystemExit('req keys')
            if req['topic'] not in TOPIC_CUES:
                raise SystemExit('topic')
            if req['program_coverage'] not in COVERAGE_CUES:
                raise SystemExit('coverage')
            if req['program_element'] not in ELEMENT_CUES:
                raise SystemExit('element')
            if req['meets_standard'] not in MEETS_CUES:
                raise SystemExit('meets')
            if not isinstance(req['requirement_id'], str) or not req['requirement_id'].strip():
                raise SystemExit('requirement id')
            topics.add(req['topic'])
            covers.add(req['program_coverage'])
            elements.add(req['program_element'])
            meets.add(req['meets_standard'])
    for count in wordings.values():
        if count * 2 > n:
            raise SystemExit('wording variety')
    if n >= 10:
        if len(topics) < 2 or len(covers) < 2 or len(elements) < 2 or len(meets) < 2:
            raise SystemExit('enum variety')
        blob = fold_ws_lower(chr(10).join(row['input'] for row in rows))
        for phrase in (
            'examine',
            'operating rules',
            'qualification guidelines',
            'training program',
            'testing program',
            'training and testing programs',
            'compliance',
            'regulation',
            'safety standard',
        ):
            if phrase not in blob:
                raise SystemExit('task coverage')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 1:
        raise SystemExit('per-task must be positive')
    rows = build(args.seed, args.per_task)
    check_rows(rows, args.per_task)
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
