#!/usr/bin/env python3
'''Blind validation cases for outside-reading bibliographies.'''

import argparse
import hashlib
import json

SAMPLE_NO = 678
NL = chr(10)

TOPICS = (
    'nutrition_science',
    'textile_science',
    'child_development',
    'family_finance',
    'housing_design',
    'food_safety',
)

TOPIC_CUES = {
    'nutrition_science': ('nutrition science', 'nutrition'),
    'textile_science': ('textile science', 'textiles'),
    'child_development': ('child development', 'early childhood'),
    'family_finance': ('family finance', 'household budgeting'),
    'housing_design': ('housing design', 'housing and interior design'),
    'food_safety': ('food safety', 'sanitation'),
}

TYPE_CUES = {
    'journal_article': ('journal article', 'peer-reviewed journal'),
    'monograph': ('monograph', 'scholarly book'),
    'government_report': ('government report', 'agency report'),
    'magazine': ('magazine', 'trade magazine'),
    'website': ('website', 'web page'),
}

TITLES = {
    'nutrition_science': (
        'Protein Quality in Campus Meal Plans',
        'Iron Status Among First-Year Students',
        'Sodium Load in Residence Hall Menus',
        'Folate Intake: A Midlife Cohort',
        'Plate Waste in Dining Commons',
        'Calcium Fortification of Breakfast Dishes',
        'Menu Cycles for Anemia Risk',
        'Thiamin Loss in Boiled Greens',
    ),
    'textile_science': (
        'Fiber Finish Durability',
        'Wrinkle Recovery After Home Laundering',
        'Blend Ratio and Colorfastness',
        'Stain Release on Workwear Cloth',
        'Seam Slippage in Stretch Knits',
        'Moisture Wicking in Athletic Cloth',
        'Pilling of Recycled Polyester',
        'Yarn Twist: Tear Strength After Wash',
        'Mercerization and Dye Yield',
        'Abrasion of Upholstery Weaves',
    ),
    'child_development': (
        'Toddler Nap Schedules in Group Care',
        'Shared Reading With Preschoolers',
        'Attachment in Kinship Care',
        'Playground Conflict, Turn Taking, and Repair',
        'Language Growth in Two-Year-Olds',
        'Screen Time and Bedtime Routines',
        'Sibling Rivalry After a New Baby',
        'Crib Spacing in a Campus Lab',
    ),
    'family_finance': (
        'Emergency Funds for New Households',
        'Credit Use Among Young Couples',
        'Rent Burden and Grocery Tradeoffs',
        'Insurance Choices for Growing Families',
        'Saving for a First Home',
        'Debt Paydown After a Layoff',
        'Allowance Systems That Young People Understand',
        'Budget Calendars for Shift Workers',
    ),
    'housing_design': (
        'Kitchen Clearance for Wheelchair Use',
        'Daylight and Study Nooks',
        'Storage Needs in Small Apartments',
        'Entryway Flooring Wear Patterns',
        'Ventilation in Basement Apartments',
        'Closet Lighting for Aging Residents',
        'Ramp Slope at a Garden Entry',
        'Threshold Height and Walker Access',
    ),
    'food_safety': (
        'Cooling Leftovers on a Sheet Pan',
        'Thermometer Use at a Church Supper',
        'Cross Contact in Shared Fryers',
        'Handwashing Breaks on a Serving Line',
        'Date Marking for Opened Dairy',
        'Allergen Labels on Bakery Trays',
        'Hot Holding at a Community Supper',
        'Grease Trap Care in Teaching Kitchens',
    ),
}

PEOPLE = (
    'Hale, C.',
    'Okoye, N.',
    'Petrov, I.',
    'Nguyen, L.',
    'Alvarez, M.',
    'Bergstrom, K.',
    'Iqbal, S.',
    'Moreau, R.',
    'Jensen, A.',
    'Okonkwo, E.',
    'Duarte, F.',
    'Keller, B.',
    'Singh, P.',
    'Novak, H.',
    'Rossi, G.',
    'Bennett, J.',
    'Fischer, D.',
    'Kawamura, S.',
    'Olsen, T.',
    'Wright, C.',
    'Abbas, R.',
    'Doyle, M.',
    'Park, E.',
    'Silva, J.',
    'Haddad, L.',
    'Bauer, G.',
    'Cho, Y.',
    'Erickson, V.',
    'Malik, Z.',
    'Trent, S.',
)

ORGS = (
    'Cedar Range Extension Office',
    'North Basin Dwelling Board',
    'Lake County Health Unit',
    'Harbor Cloth Standards Group',
    'Millwork Commission',
    'Prairie Resource Center',
    'Metro Kitchen Training Board',
    'Summit Fiber Institute',
    'Blue Mesa Laboratory Cooperative',
    'Orchard Street Workshop Guild',
)

PAGE_CHOICES = (12, 15, 18, 22, 27, 33, 36, 40, 48, 55)

MONTHS = (
    'March',
    'April',
    'August',
    'September',
    'October',
    'November',
    'January',
    'February',
    'June',
    'July',
)

TOPIC_SENTENCE = (
    'This outside reading assignment is on @@TOPIC@@.',
    'Students will do outside reading on @@TOPIC@@.',
    'The off-site assignment stays with @@TOPIC@@.',
    'Limit the reading list to @@TOPIC@@.',
    'The motion names @@TOPIC@@ as the assignment subject.',
    'The outside reading subject for this shift is @@TOPIC@@.',
    'The outside reading subject is @@TOPIC@@.',
    'The saved search supports an outside reading assignment on @@TOPIC@@.',
    'This worksheet covers outside reading on @@TOPIC@@.',
    'The batch is for an outside reading assignment on @@TOPIC@@.',
)

YEAR_SENTENCE = (
    'Admit sources published @@YEAR@@ or later.',
    'Accept a source dated @@YEAR@@ or after.',
    'Use an imprint of @@YEAR@@ or newer.',
    'Verify the imprint is no earlier than @@YEAR@@.',
    'Sources must be from @@YEAR@@ onward.',
    'The oldest acceptable imprint year is @@YEAR@@.',
    'Keep @@YEAR@@ and every later imprint.',
    'Years before @@YEAR@@ are out, and @@YEAR@@ itself stays in.',
    'Starting with @@YEAR@@, that year and later imprints count.',
    '@@YEAR@@ is the earliest imprint year allowed.',
)

PAGE_SENTENCE = (
    'Keep each source no longer than @@PAGES@@ pages.',
    'Accept at most @@PAGES@@ pages.',
    'A candidate must run @@PAGES@@ pages or fewer.',
    'Length may not exceed @@PAGES@@ pages.',
    'Anything over @@PAGES@@ pages is out.',
    'The longest piece may run @@PAGES@@ pages.',
    'Cap the length at @@PAGES@@ pages.',
    '@@PAGES@@ pages is the maximum.',
    'Keep the length to @@PAGES@@ pages or less.',
    'Nothing above @@PAGES@@ pages, and @@PAGES@@ pages still counts.',
)

TEMPLATES = (
    '''RED CEDAR COLLEGE
Department of Family and Consumer Sciences
Office memorandum
To: graduate assistants who cover the reading desk
From: Mara Ellison, instructor of record
Date: @@MONTH@@ of the current school year
Room: B

Compile a bibliography of specialized materials for this outside reading assignment. The list is for students to take up on their own time, away from the lecture hour.

@@TOPIC_SENTENCE@@
@@YEAR_SENTENCE@@
@@PAGE_SENTENCE@@

The night supervisor pulled the rows below from the campus catalog and left them in the order the catalog printed. Read each row across. Byline, imprint, length, material, heading, and piece sit in that order. This note is not itself a candidate. The lamp in room B was replaced, and the supply closet key still hangs by the door.

Shelflist pull
@@CATALOG@@

When the bibliography is compiled, put it in the unit folder for the off-site section. Office hours remain on Tuesday morning in room B. A student who already owns a personal copy still needs the citation on the compiled list.
''',
    '''From: Inez Calder <icalder@millford.edu>
To: reading-desk assistants
Date: @@MONTH@@ of the current school year
Subject: outside reading bibliography

Please compile a bibliography of specialized materials for the outside reading assignment. Students will use it away from class while the unit is open.

@@YEAR_SENTENCE@@
@@PAGE_SENTENCE@@
@@TOPIC_SENTENCE@@

I pasted the candidates underneath in catalog order. Each candidate is one block: imprint, then material, length, piece, heading, and byline. The signature under this note is not a candidate. The upstairs copier is down, so also leave a paper copy in the tray.

Candidates pasted from the catalog
@@CATALOG@@

Thank you. Leave the compiled bibliography in the faculty box. The evening section meets after the lab demonstration, and room B stays open for that section.
Inez Calder
''',
    '''HARROW COUNTY CAMPUS
Syllabus extract
College laboratory, spring term
Instructor: Dean Holt
Issued: @@MONTH@@ of the current school year

Compile a bibliography of specialized materials for the outside reading assignment from the candidates below. The bibliography is what students read outside the meeting, not a handout for the class hour.

********
Off-site limits
@@PAGE_SENTENCE@@
@@TOPIC_SENTENCE@@
@@YEAR_SENTENCE@@
********

Each reserve-desk line runs subject heading, work, extent, writer, form, and then the issued year. The header above the lines is not a candidate. Class still meets in room B.

Reserve-desk candidates
@@CATALOG@@

Put the compiled bibliography on the syllabus page for the week the unit opens. Bring the list to the teaching room before the first demonstration. The supply closet key hangs in room B.
''',
    '''ORCHARD STREET LIBRARY
Bibliographic verification sheet
Liaison desk
Prepared for: Ruth Pell
Stamp date: @@MONTH@@ of the current school year

Requested work: compile a bibliography of specialized materials for the outside reading assignment. Faculty will hand the finished bibliography to students as their outside reading.

@@YEAR_SENTENCE@@
@@TOPIC_SENTENCE@@
@@PAGE_SENTENCE@@

Verification rows are printed as extent, work, issued year, writer, subject heading, and then form. The column description is not a candidate. Faculty pickup is Tuesday morning. Room B holds the spare copies of the unit plan.

Verification rows
@@CATALOG@@

Return this sheet to the liaison tray after the bibliography is compiled. The evening window closes when the building lights go off. Do not add a source that is not printed in the rows above.
''',
    '''PRAIRIE STATE COLLEGE
Curriculum committee minutes
Recorder: Omar Voss
Meeting month: @@MONTH@@ of the current school year

Members present: Mara Ellison, Dean Holt, Ruth Pell, and the liaison from the teaching library.
Members absent: none.

Old business was a request for new stools in the teaching room. The committee deferred that request and did not discuss readings under old business.

New business. The instructor will compile a bibliography of specialized materials for the outside reading assignment.
@@TOPIC_SENTENCE@@
@@PAGE_SENTENCE@@
@@YEAR_SENTENCE@@

The attachment states each source as its own short paragraph. The form is named first, then the writer, the work, the length, the issue year, and the subject heading. Paragraphs stay in catalog order.

Sources named in the attachment
@@CATALOG@@

The motion carried. The compiled bibliography will be attached to the unit plan and given to students for reading away from class. The next meeting is on Tuesday morning in room B.
''',
    '''BLUE MESA LABORATORY
Evening shift brief
From: Helen Brice
Date: @@MONTH@@ of the current school year

The cart already holds the catalog rows. They are copied below so the bibliography can be compiled without logging into the catalog again. On each row the extent comes first, then the issue year, the subject heading, the work, the form, and the writer. Leave the rows in the order they appear.

Rows left on the cart
@@CATALOG@@

On this shift, compile a bibliography of specialized materials for the outside reading assignment. Students read that bibliography outside the lab meeting.
@@PAGE_SENTENCE@@
@@YEAR_SENTENCE@@
@@TOPIC_SENTENCE@@

Leave the compiled bibliography on the cart. The instructor collects it on Tuesday morning. Room B is unlocked for the evening section, and the lamp over the desk stays on.
''',
    '''SUMMIT HALL
Reserve desk, night shift
Clerk: Patrick Ngo
Date: @@MONTH@@ of the current school year

The drawer was copied onto cards. Each card lists the subject heading, the form, the work, the writer, the issue year, and the extent, in that order. Keep the cards in drawer order while the bibliography is compiled. A card is a candidate. This header is not.

Cards in drawer order
@@CATALOG@@

Use the cards and this note to compile a bibliography of specialized materials for the outside reading assignment.
@@YEAR_SENTENCE@@
@@TOPIC_SENTENCE@@
@@PAGE_SENTENCE@@

The compiled bibliography belongs in the reserve folder for students to use away from class. Pickup is Tuesday morning in room B. Do not reshelve the cards until the list is compiled.
''',
    '''LAKE COUNTY TEACHING LIBRARY
Station cover note
To: Celia Ward
From: the evening search desk
Date: @@MONTH@@ of the current school year

From this pull, compile a bibliography of specialized materials for the outside reading assignment. The finished list is what students read on their own during the unit.

@@PAGE_SENTENCE@@
@@YEAR_SENTENCE@@
@@TOPIC_SENTENCE@@

The station printed each hit with the imprint first and the work last. Between those, the hit shows the length, the form, the subject heading, and the writer. Lengths are page counts. A hit is a candidate, not a finished citation, and the cover note is not a hit.

Hits from the station
@@CATALOG@@

Put the compiled bibliography in the faculty box for Tuesday morning. Room B is the meeting room. The station log can stay at the desk.
''',
    '''METRO EVENING SECTION
Reading-list worksheet
Faculty: Jonah Peck
Sheet date: @@MONTH@@ of the current school year

Purpose of the sheet: compile a bibliography of specialized materials for the outside reading assignment. The bibliography goes to students for work away from the evening meeting.

@@TOPIC_SENTENCE@@
@@YEAR_SENTENCE@@
@@PAGE_SENTENCE@@

The lines below came off a vendor bibliography proof and are still only candidates. Each line names the subject heading, the form, the work, the length, the issue year, and the writer. Keep the printed order.

Lines on the worksheet
@@CATALOG@@

Turn the compiled bibliography in with the unit packet. Tuesday morning office hours are in room B. The evening section meets after the demonstration, and the packet should be ready before then.
''',
    '''NORTHLINE COLLEGE
Interlibrary office
Batch for the postsecondary methods course
Clerk: Vera Lang
Date: @@MONTH@@ of the current school year

Faculty asked the office to gather candidates so they can compile a bibliography of specialized materials for outside reading. The entries below are the whole pull. Each entry starts with the writer, then the work, the issue year, the extent, the form, and the subject heading.

Entries in the batch
@@CATALOG@@

Prepare the batch under these limits so faculty can compile that bibliography for the outside reading assignment.
@@YEAR_SENTENCE@@
@@PAGE_SENTENCE@@
@@TOPIC_SENTENCE@@

Send the compiled bibliography back with the batch slip. The faculty mailbox is cleared on Tuesday morning. Room B receives the course deliveries. Do not insert a source that was never in the pull.
''',
)

SPECS = (
    (
        {'op': 'new', 'rel': 'same', 'year_off': 3, 'pages': 'under', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 0, 'pages': 'eq', 'stype': 'monograph', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': -1, 'pages': 'under', 'stype': 'government_report', 'who': 'org'},
        {'op': 'new', 'rel': 'same', 'year_off': 2, 'pages': 'over', 'stype': 'monograph', 'who': 'org'},
        {'op': 'new', 'rel': 'other', 'year_off': 2, 'pages': 'under', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 1, 'pages': 'short', 'stype': 'magazine', 'who': 'person'},
        {'op': 'dup', 'of': 0},
    ),
    (
        {'op': 'new', 'rel': 'same', 'year_off': 0, 'pages': 'eq', 'stype': 'government_report', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': -1, 'pages': 'eq', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 0, 'pages': 'over', 'stype': 'monograph', 'who': 'org'},
        {'op': 'new', 'rel': 'same', 'year_off': 4, 'pages': 'one', 'stype': 'website', 'who': 'person'},
        {'op': 'new', 'rel': 'other', 'year_off': 0, 'pages': 'eq', 'stype': 'magazine', 'who': 'person'},
    ),
    (
        {'op': 'new', 'rel': 'other', 'year_off': 2, 'pages': 'under', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'other', 'year_off': 0, 'pages': 'eq', 'stype': 'monograph', 'who': 'org'},
        {'op': 'new', 'rel': 'same', 'year_off': -2, 'pages': 'under', 'stype': 'government_report', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 1, 'pages': 'over', 'stype': 'magazine', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': -1, 'pages': 'over', 'stype': 'website', 'who': 'org'},
    ),
    (
        {'op': 'new', 'rel': 'same', 'year_off': 6, 'pages': 'under', 'stype': 'website', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 0, 'pages': 'one', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 2, 'pages': 'eq', 'stype': 'monograph', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 1, 'pages': 'short', 'stype': 'government_report', 'who': 'org'},
        {'op': 'new', 'rel': 'other', 'year_off': 3, 'pages': 'under', 'stype': 'magazine', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 4, 'pages': 'under', 'stype': 'journal_article', 'who': 'org'},
    ),
    (
        {'op': 'new', 'rel': 'same', 'year_off': 1, 'pages': 'under', 'stype': 'monograph', 'who': 'person'},
        {'op': 'dup', 'of': 0},
        {'op': 'near', 'of': 0, 'year_off': -1, 'pages': 'over'},
        {'op': 'new', 'rel': 'other', 'year_off': 2, 'pages': 'one', 'stype': 'magazine', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 0, 'pages': 'over', 'stype': 'government_report', 'who': 'org'},
    ),
    (
        {'op': 'new', 'rel': 'other', 'year_off': 3, 'pages': 'under', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': -4, 'pages': 'eq', 'stype': 'monograph', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 1, 'pages': 'over', 'stype': 'government_report', 'who': 'person'},
        {'op': 'new', 'rel': 'other', 'year_off': 0, 'pages': 'one', 'stype': 'website', 'who': 'org'},
        {'op': 'new', 'rel': 'same', 'year_off': -1, 'pages': 'short', 'stype': 'magazine', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 2, 'pages': 'under', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 0, 'pages': 'eq', 'stype': 'monograph', 'who': 'org'},
    ),
    (
        {'op': 'new', 'rel': 'same', 'year_off': 1, 'pages': 'eq', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 1, 'pages': 'over', 'stype': 'monograph', 'who': 'org'},
        {'op': 'new', 'rel': 'other', 'year_abs': 2024, 'pages': 'one', 'stype': 'magazine', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_abs': 1999, 'pages': 'short', 'stype': 'website', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_abs': 2024, 'pages': 'under', 'stype': 'government_report', 'who': 'person'},
    ),
    (
        {'op': 'new', 'rel': 'same', 'year_off': -1, 'pages': 'under', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 0, 'pages': 'under', 'stype': 'monograph', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': -5, 'pages': 'one', 'stype': 'government_report', 'who': 'org'},
        {'op': 'new', 'rel': 'other', 'year_off': 4, 'pages': 'eq', 'stype': 'website', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': -2, 'pages': 'short', 'stype': 'magazine', 'who': 'org'},
    ),
    (
        {'op': 'new', 'rel': 'same', 'year_off': 1, 'pages': 'under', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 0, 'pages': 'eq', 'stype': 'monograph', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 2, 'pages': 'short', 'stype': 'government_report', 'who': 'org'},
        {'op': 'new', 'rel': 'same', 'year_off': -1, 'pages': 'under', 'stype': 'magazine', 'who': 'person'},
        {'op': 'new', 'rel': 'other', 'year_off': 1, 'pages': 'one', 'stype': 'website', 'who': 'org'},
    ),
    (
        {'op': 'new', 'rel': 'same', 'year_off': 2, 'pages': 'under', 'stype': 'government_report', 'who': 'org'},
        {'op': 'new', 'rel': 'same', 'year_off': 0, 'pages': 'eq', 'stype': 'government_report', 'who': 'person'},
        {'op': 'new', 'rel': 'same', 'year_off': 1, 'pages': 'over', 'stype': 'journal_article', 'who': 'person'},
        {'op': 'new', 'rel': 'other', 'year_off': 3, 'pages': 'short', 'stype': 'monograph', 'who': 'org'},
        {'op': 'new', 'rel': 'same', 'year_off': -1, 'pages': 'one', 'stype': 'magazine', 'who': 'person'},
        {'op': 'dup', 'of': 0},
    ),
)


def token(seed, n, tag):
    root = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    mixed = hashlib.sha256(root + tag.encode('ascii')).digest()
    return int.from_bytes(mixed, 'big')


def end_dot(author):
    if author.endswith('.'):
        return author
    return author + '.'


def length_phrase(pages):
    if pages == 1:
        return '1 page'
    return str(pages) + ' pages'


def render_item(style, item, kind, heading):
    title = item['title']
    author = item['author']
    year = str(item['year'])
    length = length_phrase(item['pages'])
    if style == 0:
        return 'Byline ' + author + ' | Imprint ' + year + ' | Length ' + length + ' | Material ' + kind + ' | Heading ' + heading + ' | Piece ' + title
    if style == 1:
        return 'Imprint ' + year + '. Material ' + kind + '. Length ' + length + '. Piece ' + title + '. Heading ' + heading + '. Byline ' + end_dot(author)
    if style == 2:
        return 'Subject heading ' + heading + '; Work ' + title + '; Extent ' + length + '; Writer ' + author + '; Form ' + kind + '; Issued ' + year
    if style == 3:
        return 'Extent ' + length + ' / Work ' + title + ' / Issued ' + year + ' / Writer ' + author + ' / Subject heading ' + heading + ' / Form ' + kind
    if style == 4:
        return 'The form listed is ' + kind + '. ' + author + ' is the writer of ' + title + ', which runs ' + length + ' and was issued in ' + year + ' under the subject heading ' + heading + '.'
    if style == 5:
        return 'Extent ' + length + '. Issued in ' + year + ', subject heading ' + heading + ', work ' + title + '. Form ' + kind + '. Writer ' + end_dot(author)
    if style == 6:
        return NL.join((
            'CARD',
            'Subject heading ' + heading,
            'Form ' + kind,
            'Work ' + title,
            'Writer ' + author,
            'Issued ' + year,
            'Extent ' + length,
        ))
    if style == 7:
        return NL.join((
            'HIT',
            'PY ' + year,
            'PG ' + length,
            'TY ' + kind,
            'KW ' + heading,
            'AU ' + author,
            'TI ' + title,
        ))
    if style == 8:
        return 'Under subject heading ' + heading + ', the form is ' + kind + ', the work is ' + title + ' (' + length + ', issued ' + year + '), and the writer is ' + end_dot(author)
    if style == 9:
        return author + ' wrote ' + title + ' in ' + year + '. Extent ' + length + '. Form ' + kind + '. Subject heading ' + heading + '.'
    raise RuntimeError('style')


def page_value(mode, max_pages):
    if mode == 'eq':
        return max_pages
    if mode == 'over':
        return max_pages + 1
    if mode == 'under':
        return max(6, max_pages // 2)
    if mode == 'short':
        return 4
    if mode == 'one':
        return 1
    raise RuntimeError('pages')


def year_value(earliest, spec):
    if 'year_abs' in spec:
        return spec['year_abs']
    year = earliest + spec['year_off']
    if year > 2024:
        return 2024
    if year < 1998:
        return 1998
    return year


def cue_for_item(n, j):
    if n % 10 == 8:
        return 1
    return (n + j) % 2


def assignment_cue_index(n):
    return (n % 2) ^ ((n // 6) % 2)


def build_items(seed, n, topic, earliest, max_pages):
    specs = SPECS[n % 10]
    title_at = {}
    author_at = token(seed, n, 'ai')
    org_at = token(seed, n, 'oi')
    items = []
    cue_idx = []
    for j, spec in enumerate(specs):
        if spec['op'] == 'dup':
            src = spec['of']
            items.append(dict(items[src]))
            cue_idx.append(cue_idx[src])
            continue
        if spec['op'] == 'near':
            src = items[spec['of']]
            items.append({
                'title': src['title'],
                'author': src['author'],
                'year': year_value(earliest, spec),
                'source_type': src['source_type'],
                'topic': src['topic'],
                'pages': page_value(spec['pages'], max_pages),
            })
            cue_idx.append(cue_for_item(n, j))
            continue
        use_topic = topic
        if spec['rel'] == 'other':
            others = [name for name in TOPICS if name != topic]
            use_topic = others[token(seed, n, 'oth%d' % j) % len(others)]
        pool = TITLES[use_topic]
        cursor = title_at.get(use_topic)
        if cursor is None:
            cursor = token(seed, n, 'ti' + use_topic)
        title = pool[cursor % len(pool)]
        title_at[use_topic] = cursor + 1
        if spec['who'] == 'org':
            author = ORGS[org_at % len(ORGS)]
            org_at += 1
        else:
            author = PEOPLE[author_at % len(PEOPLE)]
            author_at += 1
        items.append({
            'title': title,
            'author': author,
            'year': year_value(earliest, spec),
            'source_type': spec['stype'],
            'topic': use_topic,
            'pages': page_value(spec['pages'], max_pages),
        })
        cue_idx.append(cue_for_item(n, j))
    return items, cue_idx


def render_document(style, topic_phrase, earliest, max_pages, blocks):
    topic_sentence = TOPIC_SENTENCE[style].replace('@@TOPIC@@', topic_phrase)
    year_sentence = YEAR_SENTENCE[style].replace('@@YEAR@@', str(earliest))
    page_sentence = PAGE_SENTENCE[style].replace('@@PAGES@@', str(max_pages))
    catalog = (NL + NL).join(blocks)
    text = TEMPLATES[style]
    text = text.replace('@@MONTH@@', MONTHS[style])
    text = text.replace('@@TOPIC_SENTENCE@@', topic_sentence)
    text = text.replace('@@YEAR_SENTENCE@@', year_sentence)
    text = text.replace('@@PAGE_SENTENCE@@', page_sentence)
    text = text.replace('@@CATALOG@@', catalog)
    return text


def build_row(seed, n):
    style = n % 10
    bias = token(seed, 0, 'bias') % len(TOPICS)
    topic = TOPICS[(bias + n) % len(TOPICS)]
    earliest = 2006 + token(seed, n, 'ey') % 14
    max_pages = PAGE_CHOICES[token(seed, n, 'mp') % len(PAGE_CHOICES)]
    items, cue_idx = build_items(seed, n, topic, earliest, max_pages)
    topic_phrase = TOPIC_CUES[topic][assignment_cue_index(n)]
    blocks = []
    for j, item in enumerate(items):
        kind = TYPE_CUES[item['source_type']][cue_idx[j]]
        heading = TOPIC_CUES[item['topic']][cue_idx[j]]
        blocks.append(render_item(style, item, kind, heading))
    text = render_document(style, topic_phrase, earliest, max_pages, blocks)
    facts = {
        'assignment_topic': topic,
        'earliest_year': earliest,
        'max_pages': max_pages,
        'items': items,
    }
    return {
        'id': 'v-t678-%02d' % n,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build_row(args.seed, n), ensure_ascii=True))


if __name__ == '__main__':
    main()
