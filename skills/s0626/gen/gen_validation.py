#!/usr/bin/env python3
'''Blind validation cases for compiling an architecture outside-reading bibliography.'''

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 626
NL = chr(10)
GAP = NL + NL

COURSES = [
    'Night Rooms in Dense Housing',
    'Daylight for Gallery Walls',
    'Cold Climate Masonry',
    'Campus Quads after the War',
    'Wet Site Timber Frames',
    'Stair Halls and Landings',
    'Site Work for Glass Rooms',
    'Structure of Market Halls',
    'Shade Structures in Hot Courts',
    'Footings on Filled Land',
    'Measure of the City Block',
    'Low Roofs under Snow',
    'Smoke Control in Office Atria',
    'Bearing Bond in Brickwork',
    'Sheds on Working Harbors',
    'Lot Line Light Courts',
    'Kit Rooms for Small Schools',
    'Public Ways in Cut Stone',
]

COMMA_COURSES = [
    'Vaults, Domes, and Curved Roofs',
    'Steel, Glass, and Wide Spans',
    'Courts, Ramps, and Entry Sequences',
    'Brick, Stone, and Load Paths',
]

AUTHORS = [
    'Ellison, P.',
    'Nadir, S.',
    'Crowe, H.',
    'Vasiliev, A. L.',
    'Okada, R.',
    'Iversen, K.',
    'Okoye, P. N.',
    'Dalca, M.',
    'Ferrer, L.',
    'Duval, J. M.',
    'Kranz, G.',
    'Adeyemi, B.',
    'Cho, E.',
    'Pellegrini, D.',
    'Nguyen, H. T.',
    'Bergstrom, S.',
    'Almeida, R.',
    'Weiss, G. A.',
    'Farrow, N.',
    'Mukherjee, A.',
    'Solberg, K.',
    'Ibarra, L. M.',
    'Petrov, I.',
    'Lang, C. J.',
    'Osei, W.',
    'Marchetti, F.',
    'Holm, B. R.',
    'Quintero, A.',
    'Basu, T.',
    'Keller, J.',
    'Amini, R.',
    'Doyle, C.',
    'Nwosu, E.',
    'Hartmann, L.',
]

TWO_INITIAL = [
    'Vasiliev, A. L.',
    'Okoye, P. N.',
    'Duval, J. M.',
    'Nguyen, H. T.',
    'Weiss, G. A.',
    'Ibarra, L. M.',
    'Lang, C. J.',
    'Holm, B. R.',
]

TITLES = [
    'Windowless Rooms and Borrowed Light',
    'Concrete Frames of the Port Cities',
    'Exposed Joints in Mild Steel',
    'Clerestories for Workshop Bays',
    'Fire Breaks at Party Walls',
    'Canvas Canopies for Food Markets',
    'Rammed Earth Floors in Dry Rooms',
    'Bay Spacing in Mill Sheds',
    'Civic Halls under Thin Shells',
    'Side Yards Counted as Rooms',
    'Iron Trusses for Long Rooms',
    'Vaults Laid without Centering',
    'Joinery Where Rain Stands',
    'One Room School Kits in Timber',
    'Loading Bays on Working Water',
    'Shafts That Vent an Atrium',
    'Tread and Riser for Public Steps',
    'Light Wells behind Party Walls',
    'Manual of Iron Roof Trusses',
    'Measured Drawings of City Blocks',
    'Bond Patterns That Carry Load',
    'Glazing the Garden Room',
    'Snow on Roofs of Low Pitch',
    'Shallow Footings over Fill',
    'Shade Cloth for Hot Courts',
    'Timber Roofs over Market Halls',
    'Connections for Exposed Steel',
    'Daylight Factors in Galleries',
    'Bearing Walls after the Codes',
    'Paving the Service Yard',
]

COMMA_TITLES = [
    'Steps, Landings, and Public Stairs',
    'Railings, Handrails, and Guard Heights',
    'Courts, Alleys, and Service Yards',
    'Lintels, Sills, and Opening Sizes',
    'Piers, Buttresses, and Thick Walls',
    'Eaves, Gutters, and Roof Edges',
]

PRESS = [
    'Ellworth Architectural Press',
    'Northline Studio Press',
    'Harbor City Architectural Press',
    'Sable Atelier Press',
    'Orchard Span Press',
    'Civic Measure Press',
    'Ashlar and Beam Press',
    'Lowland Drawing Press',
    'Southcourt Architectural Press',
    'Vellum Stair Press',
    'Open Court Plan Press',
    'Westspan Educational Press',
]

LTD = [
    'Kelwick and Holm Ltd',
    'Quay and Lintel Books Ltd',
    'Redcourse Technical Ltd',
    'Brightwater Texts Ltd',
    'Ironbridge Pamphlets Ltd',
    'Greywharf Books Ltd',
    'Heddle and Purlin Ltd',
    'Glasscourt Drawings Ltd',
    'Mortarline Studies Ltd',
    'Pinfold Survey Books Ltd',
]

PLAIN = [
    'Fieldnote Editions',
    'Moss and Rafter Books',
    'Paperbay Monographs',
    'Coppice Room Books',
    'Lantern Yard Editions',
    'Undercroft Pamphlets',
]

ALL_PUB = PRESS + LTD + PLAIN
LOW_YEARS = [1890, 1893, 1896, 1899, 1901]
HIGH_YEARS = [2019, 2020, 2022, 2023, 2024]
YEAR_POOL = list(range(1928, 2016))
COUNTS = [2, 5, 4, 3, 6, 3, 4, 2, 5, 3]

CUES = {
    'yes': ('assigned for outside reading', 'outside reading: yes'),
    'no': ('reference only', 'outside reading: no'),
}


class Stream:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.counter = 0

    def _next(self):
        seed = self.seed
        n = self.n
        base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        block = hashlib.sha256(base + self.counter.to_bytes(4, 'big')).digest()
        self.counter += 1
        return block

    def draw(self, lo, hi):
        span = hi - lo + 1
        value = int.from_bytes(self._next()[:8], 'big')
        return lo + (value % span)

    def pick(self, options):
        return options[self.draw(0, len(options) - 1)]

    def pick_k(self, options, k):
        pool = list(options)
        chosen = []
        for _ in range(k):
            index = self.draw(0, len(pool) - 1)
            chosen.append(pool.pop(index))
        return chosen

    def shuffle(self, items):
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.draw(0, i)
            out[i], out[j] = out[j], out[i]
        return out


def cue_for(assigned, style):
    return CUES[assigned][style]


def choose_publishers(st, k, index):
    chosen = [st.pick(PRESS), st.pick(LTD)]
    if index % 10 in (2, 5):
        plain_choices = [item for item in PLAIN if item not in chosen]
        chosen.append(st.pick(plain_choices))
    remaining = [item for item in ALL_PUB if item not in chosen]
    need = k - len(chosen)
    if need > 0:
        chosen.extend(st.pick_k(remaining, need))
    return st.shuffle(chosen)


def make_flags(st, k, index):
    if index % 10 == 0:
        return ['no', 'yes']
    if index % 10 == 1:
        return ['no'] * (k - 1) + ['yes']
    if index % 10 == 2:
        flags = ['yes'] * k
        flags[0] = 'no'
        return flags
    flags = ['yes', 'no']
    for _ in range(k - 2):
        flags.append('yes' if st.draw(0, 1) else 'no')
    return st.shuffle(flags)


def dedupe_field(entries, field, pool):
    used = set()
    for entry in entries:
        if entry[field] in used:
            for cand in pool:
                if cand not in used:
                    entry[field] = cand
                    break
        used.add(entry[field])


def dedupe_years(entries):
    used = set()
    for entry in entries:
        year = entry['year']
        while year in used:
            year += 1
        entry['year'] = year
        used.add(year)


def _present(text, fragment, numeric=False):
    start = 0
    while True:
        found = text.find(fragment, start)
        if found < 0:
            return False
        end = found + len(fragment)
        before = text[found - 1] if found else ''
        after = text[end] if end < len(text) else ''
        if numeric:
            ok = (not before.isdigit()) and (not after.isdigit())
        else:
            ok = (not before.isalnum()) and (not after.isalnum())
        if ok:
            return True
        start = found + 1


def _count_present(text, fragment):
    start = 0
    count = 0
    while True:
        found = text.find(fragment, start)
        if found < 0:
            return count
        end = found + len(fragment)
        before = text[found - 1] if found else ''
        after = text[end] if end < len(text) else ''
        if (not before.isalnum()) and (not after.isalnum()):
            count += 1
        start = found + 1


def require_stated(text, facts, cues):
    if not _present(text, facts['course']):
        raise RuntimeError('course missing from input')
    seen = {}
    for entry, cue in zip(facts['entries'], cues):
        for key in ('author', 'title', 'publisher'):
            value = entry[key]
            if value.strip() == '':
                raise RuntimeError('empty string fact')
            if not _present(text, value):
                raise RuntimeError('string fact missing')
        if not _present(text, str(entry['year']), numeric=True):
            raise RuntimeError('year missing')
        if not _present(text, cue):
            raise RuntimeError('cue missing')
        seen[cue] = seen.get(cue, 0) + 1
    for phrase, count in seen.items():
        if _count_present(text, phrase) < count:
            raise RuntimeError('cue count short')


def pack(*lines):
    return NL.join(lines) + NL


def layout_slips(course, entries, cues):
    letters = 'ABCDEF'
    notes = [
        'plates in a pocket, kept on the reserve cart',
        'paperbound desk copy with pencil checks',
        'library binding, map folded at the back',
        'thin pamphlet in the vertical file',
        'oversized plates, ask at the reading room',
        'studio copy with a cloth spine',
    ]
    blocks = []
    for i, entry in enumerate(entries):
        publisher = entry['publisher']
        year = entry['year']
        title = entry['title']
        author = entry['author']
        cue = cues[i]
        letter = letters[i]
        note = notes[i]
        blocks.append(
            f'Slip {letter}. {publisher} released the {year} printing of {title}. '
            f'The slip names {author} and the margin says {cue}. '
            f'Holding note: {note}.'
        )
    return pack(
        'NORTHBRIDGE POLYTECHNIC',
        'School of Architecture, reserve desk',
        'ARCH 214',
        'Folder header',
        course,
        'Folder of specialized monographs pulled for the seminar.',
        'The student bibliography has not been typed from these slips.',
        'Shelf D, tube 3. Return the slips after the outside-reading list is compiled.',
        '',
        GAP.join(blocks),
        '',
        'End of reserve pull. Model photos in the same drawer are not on this list.',
    )


def layout_grid(course, entries, cues):
    weeks = [2, 4, 6, 8, 10, 12]
    lines = [
        'REDCEDAR COLLEGE OF BUILDING ARTS',
        'Architecture reading room',
        'Weekly grid pasted into the front of the course packet',
        'ARCH 318',
        'Grid header',
        course,
        'The grid lists specialized technical studies still under review.',
        'A bibliography for students has to be compiled from the mark column.',
        'Week | House and printing year | Study | Name on the card | Mark',
    ]
    for i, entry in enumerate(entries):
        publisher = entry['publisher']
        year = entry['year']
        title = entry['title']
        author = entry['author']
        cue = cues[i]
        week = weeks[i]
        lines.append(f'{week} | {publisher}, {year} | {title} | {author} | {cue}')
    lines.append('Grid filed with the department copy. Slide drawers are separate and are not part of this list.')
    lines.append('Room 4C. Copier count 11.')
    return pack(*lines)


def layout_email(course, entries, cues):
    chunks = []
    for i, entry in enumerate(entries):
        publisher = entry['publisher']
        year = entry['year']
        title = entry['title']
        author = entry['author']
        cue = cues[i]
        if i % 3 == 0:
            chunks.append(
                f'Printout credits {author} for {title}. '
                f'It was issued by {publisher} in {year}. '
                f'The stamp reads {cue}.'
            )
        elif i % 3 == 1:
            chunks.append(
                f'In {year} the house {publisher} issued {title}. '
                f'The credit names {author} on that printout. '
                f'Marked on the sheet as {cue}.'
            )
        else:
            chunks.append(
                f'Under the name {author}, the sheet lists {title}. '
                f'Printing of {year} from {publisher}. '
                f'Sheet mark {cue}.'
            )
    return pack(
        'From: reading-room@harrowgate.example',
        'To: faculty-architecture@harrowgate.example',
        'Subject: Source list for the seminar folder',
        '',
        'HARROWGATE SCHOOL OF ARCHITECTURE',
        'ARCH 507',
        'Seminar folder',
        course,
        'The lines below are specialized building studies from the seminar folder.',
        'This message is not the bibliography students will receive.',
        'Please compile that bibliography from the stamps.',
        '',
        GAP.join(chunks),
        '',
        'The model collection is not in this message. Desk box 6.',
    )


def layout_order(course, entries, cues):
    lines = [
        'MILLFORD INSTITUTE',
        'Campus bookstore, special order desk',
        'Order sheet for the architecture faculty',
        'ARCH 128',
        'Request header',
        course,
        'The buyer needs specialized construction texts for a seminar.',
        'This order sheet is not a bibliography.',
        'Staff will compile the bibliography later from the faculty tick on each line.',
        '',
    ]
    for i, entry in enumerate(entries):
        publisher = entry['publisher']
        year = entry['year']
        title = entry['title']
        author = entry['author']
        cue = cues[i]
        number = i + 1
        lines.append(
            f'Line {number}. {year} printing from {publisher} of {title}, under the name {author}, with tick {cue}.'
        )
    lines.append('')
    lines.append('Rush copies 8. Do not order the slide sets under a separate account.')
    return pack(*lines)


def layout_minutes(course, entries, cues):
    paragraphs = []
    for entry, cue in zip(entries, cues):
        publisher = entry['publisher']
        year = entry['year']
        title = entry['title']
        author = entry['author']
        paragraphs.append(
            f'Members discussed {title}, and named {author} as the credit. '
            f'Copies in the room were from {publisher}, printing of {year}. '
            f'The minute book records {cue}.'
        )
    return pack(
        'CALDER SCHOOL OF BUILDING',
        'Department of Architecture',
        'Notes from the Tuesday reading meeting',
        'ARCH 263',
        'Meeting packet',
        course,
        'A bibliography was not adopted at the meeting. The notes only record specialized architectural studies put on the table.',
        'The outside-reading list still has to be compiled from these minutes.',
        '',
        GAP.join(paragraphs),
        '',
        'Adjourned after the last study. Display models stay in the studio and are not listed here.',
    )


def layout_cards(course, entries, cues):
    marks = ['NA 240 C', 'NA 310 D', 'NA 450 F', 'NA 520 H', 'NA 610 K', 'NA 640 M']
    pages = [48, 64, 96, 112, 144, 176]
    cards = []
    for i, entry in enumerate(entries):
        publisher = entry['publisher']
        year = entry['year']
        title = entry['title']
        author = entry['author']
        cue = cues[i]
        mark = marks[i]
        page = pages[i]
        number = i + 1
        tube = i + 2
        cards.append(
            f'Card {number}, call mark {mark}, shelf tube {tube}. '
            f'Printing year {year} from {publisher}: {title}. '
            f'Named on the card as {author}, pages {page}, illustrated. '
            f'The drawer stamp says {cue}.'
        )
    return pack(
        'PINION STUDIO COLLEGE',
        'Catalog drawer transcription',
        'ARCH 390',
        'Drawer header',
        course,
        'Cards copied for specialized measured-drawing studies.',
        'The cards are the source for a later bibliography, which is not typed on these cards.',
        '',
        GAP.join(cards),
        '',
        'End of drawer. Periodical racks were not transcribed.',
    )


def layout_ill(course, entries, cues):
    notes = ['desk copy', 'studio loan', 'reading room', 'faculty hold', 'overnight', 'carrel 2']
    lines = [
        'WESTMERE TECHNICAL COLLEGE',
        'Architecture reading room, interlibrary loan log',
        'ARCH 154',
        'Loan batch',
        course,
        'Patrons asked for specialized structure manuals.',
        'The log is the source material for the bibliography. It is not the bibliography.',
        'Column order: mark, desk note, printing year, house, study, credit.',
        'Mark | Desk note | Printing year | House | Study | Credit',
    ]
    for i, entry in enumerate(entries):
        publisher = entry['publisher']
        year = entry['year']
        title = entry['title']
        author = entry['author']
        cue = cues[i]
        note = notes[i]
        lines.append(f'{cue} | {note} | {year} | {publisher} | {title} | {author}')
    lines.append('Log closed for the week. Maps in the flat file are a different request.')
    return pack(*lines)


def layout_reprint(course, entries, cues):
    parts = []
    for entry, cue in zip(entries, cues):
        publisher = entry['publisher']
        year = entry['year']
        title = entry['title']
        author = entry['author']
        parts.append(
            f'Clearance covers {title} from {publisher} for the {year} printing. '
            f'The credit line names {author} on the form. '
            f'Course use on the form: {cue}.'
        )
    return pack(
        'BRAMLEY DESIGN ACADEMY',
        'Reprint clearance bundle',
        'Clipped to the front of the course packet',
        'ARCH 482',
        'Bundle cover',
        course,
        'The clearances cover specialized design studies only.',
        'They still have to be turned into the bibliography for the assignment sheet.',
        '',
        GAP.join(parts),
        '',
        'Fee waiver requested for studio copies, count 9. Photographs of the site model are not in this bundle.',
    )


def layout_schedule(course, entries, cues):
    lines = [
        'GREYHOLT SCHOOL OF DESIGN',
        'Office of the architecture faculty',
        'Working schedule, earlier than any student bibliography',
        'ARCH 276',
        'Draft header',
        course,
        'Specialized planning texts gathered for the course packet.',
        'Compile the bibliography only after the marks on this draft are checked.',
        'Line order: study, credit, house, printing year, mark.',
        '',
    ]
    for entry, cue in zip(entries, cues):
        publisher = entry['publisher']
        year = entry['year']
        title = entry['title']
        author = entry['author']
        lines.append(f'{title} / {author} / {publisher} / {year} / {cue}')
    lines.append('')
    lines.append('Distribution: studio faculty, reading room, program file.')
    lines.append('Do not hand this draft to students. Room 2F. Copier count 14.')
    return pack(*lines)


def layout_split(course, entries, cues):
    cover = []
    appendix = []
    for i, entry in enumerate(entries):
        publisher = entry['publisher']
        year = entry['year']
        title = entry['title']
        author = entry['author']
        cue = cues[i]
        block = f'{publisher} ({year}) {title}, {author}, folder notation {cue}.'
        if i % 2 == 0:
            cover.append(block)
        else:
            appendix.append(block)
    return pack(
        'RAFTERS END COLLEGE',
        'Department cover sheet',
        'ARCH 441',
        'Cover header',
        course,
        'Specialized material studies are split across this cover and the appendix.',
        'One bibliography has to be compiled from both places. This sheet is not that bibliography.',
        '',
        'Cover lines',
        NL.join(cover),
        '',
        'Appendix',
        NL.join(appendix),
        '',
        'Site photos stay in the tube and are not listed. Packet weight 2 lb.',
    )


LAYOUTS = [
    layout_slips,
    layout_grid,
    layout_email,
    layout_order,
    layout_minutes,
    layout_cards,
    layout_ill,
    layout_reprint,
    layout_schedule,
    layout_split,
]


def build_row(seed, index):
    n = SAMPLE_NO * 100 + index
    st = Stream(seed, n)
    k = COUNTS[index % 10]
    course = st.pick(COURSES)
    if index % 10 == 7:
        course = st.pick(COMMA_COURSES)
    publishers = choose_publishers(st, k, index)
    authors = st.pick_k(AUTHORS, k)
    titles = st.pick_k(TITLES, k)
    years = st.pick_k(YEAR_POOL, k)
    flags = make_flags(st, k, index)
    entries = []
    for i in range(k):
        entries.append({
            'author': authors[i],
            'title': titles[i],
            'year': int(years[i]),
            'publisher': publishers[i],
            'assigned': flags[i],
        })
    if index % 10 in (3, 8):
        entries[0]['author'] = st.pick(TWO_INITIAL)
    if index % 10 in (4, 9):
        entries[0]['title'] = st.pick(COMMA_TITLES)
    if index % 10 == 6:
        entries[0]['year'] = int(st.pick(LOW_YEARS))
        entries[1]['year'] = int(st.pick(HIGH_YEARS))
    dedupe_field(entries, 'author', AUTHORS)
    dedupe_field(entries, 'title', TITLES + COMMA_TITLES)
    dedupe_field(entries, 'publisher', ALL_PUB)
    dedupe_years(entries)
    if index % 10 == 8:
        entries = sorted(entries, key=lambda entry: (entry['year'], entry['title']))
    if index % 10 == 9:
        entries = list(reversed(entries))
    cues = []
    facts_entries = []
    for i, entry in enumerate(entries):
        style = (i % 2) if index % 10 == 4 else (index % 2)
        cues.append(cue_for(entry['assigned'], style))
        facts_entries.append({
            'author': entry['author'],
            'title': entry['title'],
            'year': entry['year'],
            'publisher': entry['publisher'],
            'assigned': entry['assigned'],
        })
    text = LAYOUTS[index % 10](course, facts_entries, cues)
    facts = {'course': course, 'entries': facts_entries}
    require_stated(text, facts, cues)
    return {
        'id': f'v-t626-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='Validation cases for architecture bibliography compilation.')
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = parser.parse_args(argv)
    rows = [build_row(args.seed, i) for i in range(args.per_task)]
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
