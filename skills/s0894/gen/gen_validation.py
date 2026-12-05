import argparse
import hashlib
import json

SAMPLE_NO = 894

CUES = {
    'validated': ['confirmed by', 'corroborated by', 'matches'],
    'contradicted': ['contradicted by', 'refuted by', 'conflicts with'],
    'unconfirmed': ['no mention', 'not addressed', 'unconfirmed'],
}

NOTE_FORMS = {
    ('confirmed by', 0): 'The known point {cid}, that {assertion}, is confirmed by {sid}.',
    ('confirmed by', 1): 'Review of {sid} left known point {cid} confirmed by that holding: {assertion}.',
    ('corroborated by', 0): 'The known point {cid}, that {assertion}, is corroborated by {sid}.',
    ('corroborated by', 1): 'Review of {sid} left known point {cid} corroborated by that holding: {assertion}.',
    ('matches', 0): 'The known point {cid} matches {sid} on this wording: {assertion}.',
    ('matches', 1): 'On the wording that {assertion}, known point {cid} matches {sid}.',
    ('contradicted by', 0): 'The known point {cid}, that {assertion}, is contradicted by {sid}.',
    ('contradicted by', 1): 'On the wording that {assertion}, known point {cid} is contradicted by {sid}.',
    ('refuted by', 0): 'The known point {cid}, that {assertion}, is refuted by {sid}.',
    ('refuted by', 1): 'On the wording that {assertion}, known point {cid} is refuted by {sid}.',
    ('conflicts with', 0): 'The known point {cid} conflicts with {sid} on this wording: {assertion}.',
    ('conflicts with', 1): 'On the wording that {assertion}, known point {cid} conflicts with {sid}.',
    ('no mention', 0): '{sid} has no mention of the known point {cid}, that {assertion}.',
    ('no mention', 1): 'From {sid}, there is no mention of known point {cid} ({assertion}).',
    ('not addressed', 0): 'The known point {cid}, that {assertion}, is not addressed in {sid}.',
    ('not addressed', 1): 'In {sid}, known point {cid} ({assertion}) is not addressed.',
    ('unconfirmed', 0): 'The known point {cid}, that {assertion}, is unconfirmed in {sid}.',
    ('unconfirmed', 1): 'In {sid}, known point {cid} ({assertion}) is unconfirmed.',
}

EXCERPT_LEADS = [
    'Excerpt from {sid}: {body}.',
    '{sid} reads in part, {body}.',
    'Quotation, {sid}. {body}.',
    'Holding {sid} -- {body}.',
    'Attached text of {sid}: {body}.',
    'Paste from {sid}. {body}.',
    'Source body {sid}: {body}.',
    'Quoted material ({sid}): {body}.',
    'Copy of {sid}: {body}.',
    'What {sid} actually says: {body}.',
]

PLAN = [
    {'verdicts': ['validated'], 'count': 1, 'cids': ['P1'], 'kind': 'num', 'prefix': 'LN', 'rprefix': 'KN'},
    {'verdicts': ['contradicted'], 'count': 3, 'cids': ['M-4'], 'kind': 'num', 'prefix': 'FB', 'rprefix': 'FILE'},
    {'verdicts': ['unconfirmed'], 'count': 2, 'cids': ['CLM8'], 'kind': 'num', 'prefix': 'TAPE', 'rprefix': 'BRIEF'},
    {'verdicts': ['validated', 'validated', 'validated'], 'count': 3, 'cids': ['B2', 'B3', 'B4'], 'kind': 'num', 'prefix': 'WD', 'rprefix': 'DOSS'},
    {'verdicts': ['contradicted', 'contradicted', 'contradicted'], 'count': 4, 'cids': ['PT-7', 'PT-8', 'PT-9'], 'kind': 'num', 'prefix': 'CBL', 'rprefix': 'LEAD'},
    {'verdicts': ['unconfirmed', 'unconfirmed', 'unconfirmed'], 'count': 3, 'cids': ['X1', 'X2', 'X3'], 'kind': 'num', 'prefix': 'NOTE', 'rprefix': 'MEMO'},
    {'verdicts': ['validated', 'contradicted', 'unconfirmed', 'validated'], 'count': 4, 'cids': ['Q1', 'Q2', 'Q3', 'Q4'], 'kind': 'num', 'prefix': 'HUM', 'rprefix': 'PACK'},
    {'verdicts': ['validated', 'contradicted'], 'count': 2, 'cids': ['H6', 'H7'], 'kind': 'num', 'prefix': 'YRD', 'rprefix': 'ROLL', 'same': True},
    {'verdicts': ['unconfirmed', 'validated'], 'count': 5, 'cids': ['ITEM-2', 'ITEM-3'], 'kind': 'paper', 'rprefix': 'SLIP'},
    {'verdicts': ['contradicted', 'unconfirmed', 'validated'], 'count': 6, 'cids': ['K1', 'K2', 'K3'], 'kind': 'unit', 'rprefix': 'CARD'},
]

ORDERS = [
    ['ask', 'ref', 'known', 'reg', 'excerpt', 'count', 'notes', 'extra', 'box'],
    ['ref', 'count', 'excerpt', 'notes', 'known', 'reg', 'ask', 'box', 'extra'],
    ['known', 'notes', 'excerpt', 'reg', 'count', 'extra', 'ask', 'ref', 'box'],
    ['ask', 'count', 'ref', 'known', 'notes', 'excerpt', 'reg', 'box', 'extra'],
    ['extra', 'ref', 'known', 'excerpt', 'notes', 'reg', 'count', 'ask', 'box'],
    ['ask', 'reg', 'known', 'count', 'excerpt', 'notes', 'box', 'extra', 'ref'],
    ['ref', 'known', 'count', 'reg', 'notes', 'excerpt', 'extra', 'box', 'ask'],
    ['reg', 'excerpt', 'count', 'notes', 'known', 'ask', 'extra', 'box', 'ref'],
    ['excerpt', 'reg', 'notes', 'count', 'extra', 'box', 'known', 'ref', 'ask'],
    ['ask', 'known', 'excerpt', 'notes', 'count', 'reg', 'extra', 'ref', 'box'],
]

ASKS = [
    'Please validate known report {report_id} with the outside holdings in this folder.',
    'Check known report {report_id} against the other sources quoted in this cable and record the comparison.',
    'I used the pasted holdings to validate known report {report_id}.',
    'Purpose of the card: validate known intelligence {report_id} using the other-source excerpts.',
    'Action on this packet: validate each known point in {report_id} with the outside material.',
    'Outgoing lead validates known report {report_id} against the other sources listed here.',
    'Use the rows below to validate known report {report_id} with the other sources in the working set.',
    'Read the other sources first, then validate known report {report_id}.',
    'The log entries validate known report {report_id} from the other sources named beside them.',
    'This transcript shows the analyst validating known report {report_id} with the other sources in the folder.',
]

REFS = [
    'File reference {report_id}.',
    'Originating product {report_id} is the known intelligence in this folder.',
    'The known intelligence carries the identifier {report_id}.',
    'Under review: {report_id}.',
    'Tab cover names {report_id} as the known report.',
    'Prior reporting identifier {report_id}.',
    'Sheet header product {report_id}.',
    'Read second, the known product {report_id}.',
    'Original slip identifier {report_id}.',
    'Filed claims belong to {report_id}.',
]

SITUATIONS = [
    'Night movement near {place} was written up by the originating desk, and this note checks that writeup against holdings from elsewhere.',
    'A cable about {place} carried the known product; quotations from other desks follow so the comparison can be made.',
    'The {place} notebook holds a known writeup plus pasted holdings from other offices.',
    'Morning brief for {place}: the known writeup is checked against holdings collected by other desks.',
    'Records packet for a {place} lead. Tab A is the known writeup. Later tabs are other-source material.',
    'Shift lead at {place} compared a known writeup with holdings gathered by other units.',
    'Collation sheet for the {place} lead. The known writeup and the other-source working set are both on the sheet.',
    'Reading order for {place}: other-source material first, known writeup after, comparison last.',
    'Watch log at {place}. Quoted holdings and the known slip are entered in the order the officer read them.',
    'Interview at {place}. The analyst walks through the known writeup and the other-source folder.',
]

EXTRAS = [
    'The front-desk copy was faint and the parking roster is unchanged.',
    'Transmission check: the cable was retyped once from a faint original.',
    'Ink from the previous page bled through the notebook.',
    'The card was printed single-sided for the morning brief.',
    'A routing slip was clipped to the packet upside down.',
    'The outgoing lead left the radio on the charger.',
    'One row on the sheet was crossed out in pencil before these entries.',
    'The reader marked the outside pages with a paper clip.',
    'The watch supervisor initialed the margin in blue.',
    'The recorder kept the names as spoken and did not clean the grammar.',
]

KNOWN_TITLES = [
    'Points already on the desk',
    'Assertions in the originating product',
    'What the notebook already had',
    'Intelligence under review',
    'Tab A, known points',
    'Prior reporting lines',
    'Report rows',
    'Known product text',
    'Original slip lines',
    'Claims as the witness filed them',
]

REG_TITLES = [
    'Outside source register',
    'Holdings opened for the cable',
    'Other sources pasted in the notebook',
    'Register of holdings on the card',
    'Tab B register',
    'Sources the night lead actually read',
    'Working-set register',
    'Other sources, read first',
    'Log of holdings',
    'Folder inventory',
]

EXCERPT_TITLES = [
    'Quoted outside data',
    'Cable quotations',
    'Pasted data',
    'Card quotations',
    'Attached outside text',
    'Data the lead quoted',
    'Quoted rows',
    'Outside data before the known product',
    'Quoted log data',
    'What the folder actually contained',
]

NOTE_TITLES = [
    'Comparison written after the reading',
    'Cable comparison paragraphs',
    'Margin notes',
    'Judgment lines',
    'Tab C comparison',
    'Lead comparison',
    'Collation judgments',
    'Comparison after the outside reading',
    'Watch comparison',
    'Answers on the comparison',
]

DIGIT_WORDS = ['alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel', 'india', 'juliet']
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
OFFICERS = ['N. Pell', 'R. Okon', 'S. Varga', 'T. Holm', 'L. Moreau', 'A. Costa', 'J. Berg', 'M. Adeyemi']
OFFICES = ['River Watch', 'Yard Intelligence', 'Transit Cell', 'Harbor Liaison', 'Civic Threat Desk', 'Depot Collation', 'Bridge Desk', 'Market Cell']
PLACES = ['Velmark', 'Brantham', 'Cindermere', 'Dorrin', 'Elkwick', 'Farrier Rest', 'North Gavel', 'Harrowick', 'Ivyton', 'Juniper Bend']
ASSERTIONS = [
    'two box trucks used the north lane after midnight',
    'the side gate opened twice before dawn',
    'a grey van left with the sealed crate',
    'the gathering moved from the park to the civic depot',
    'the courier took the ferry rather than the bridge',
    'sacks of fertilizer were stored beside the paint lockers',
    'the radio set was handed off at the depot office',
    'a second boat waited east of the pier',
    'the night clerk copied the visitor log',
    'the panel van idled near the fuel pumps',
    'the meeting shifted to the second weekday',
    'the crate left on the early tide',
]
BLURBS = [
    'camera roll from the night shift',
    'badge export for the side gate',
    'liaison scratch pad',
    'shipping bulletin for the evening tide',
    'toll plaza photograph log',
    'yard radio log',
    'parking roster slip',
    'crane schedule extract',
]
PAPER_BLURBS = [
    'morning edition, city page',
    'weekend edition, harbor page',
    'evening edition, market page',
    'special sheet, depot page',
    'noon edition, bridge page',
    'late edition, yard page',
]
UNIT_BLURBS = [
    'duty roster extract',
    'visitor book extract',
    'radio check extract',
    'key log extract',
    'fuel log extract',
    'gate sheet extract',
]
GAZETTES = [
    'Redcedar Gazette',
    'Lowfield Ledger',
    'Millwick Notice',
    'Orchard Bulletin',
    'Dockward Log',
    'Kestrel Circular',
    'Sable Ridge Dispatch',
    'Ivo Street Flyer',
]
UNITS = [
    'Alden Watch Office',
    'Bramble Liaison Cell',
    'Cinder Records Desk',
    'Dorrin Night Desk',
    'Elkwick Field Team',
    'Farrier Intake',
    'Gavel Review Cell',
    'Harrowick Morning Book',
]


def u32(seed, token):
    digest = hashlib.sha256(f'{seed}-{token}'.encode()).digest()
    return int.from_bytes(digest[:4], 'big')


def shuffled(seed, token, seq):
    ranked = sorted(range(len(seq)), key=lambda j: (u32(seed, '%s-%d' % (token, j)), j))
    return [seq[j] for j in ranked]


def phonetic(i):
    return ' '.join(DIGIT_WORDS[int(ch)] for ch in str(i))


def pool_for(seed, i, plan):
    count = plan['count']
    if plan['kind'] == 'num':
        found = []
        j = 0
        while len(found) < count:
            n = 1000 + (u32(seed, '%s-sid-%d' % (i, j)) + j) % 9000
            sid = '%s-%d' % (plan['prefix'], n)
            if sid not in found:
                found.append(sid)
            j += 1
        return found
    names = GAZETTES if plan['kind'] == 'paper' else UNITS
    return shuffled(seed, '%s-names' % i, names)[:count]


def blurbs_for(kind):
    if kind == 'paper':
        return PAPER_BLURBS
    if kind == 'unit':
        return UNIT_BLURBS
    return BLURBS


def excerpt_for(layout, verdict, sid, assertion):
    if verdict == 'validated':
        body = 'the same account appears there, namely that %s' % assertion
    elif verdict == 'contradicted':
        body = 'the account there is the opposite of the claim that %s' % assertion
    else:
        body = 'the pages there discuss equipment status and shift staffing only'
    return EXCERPT_LEADS[layout].format(sid=sid, body=body)


def count_sentence(layout, n):
    phrase = '1 other source' if n == 1 else '%d other sources' % n
    options = [
        'The pull list for this check holds %s.',
        'Before the comparison, the desk opened %s.',
        'The notebook records %s read for this check.',
        'The briefing drew on %s.',
        'Tab B contains %s.',
        'The night lead read %s against the known report.',
        'The working set brings in %s.',
        'The reader consulted %s before judging the known product.',
        'Entries above come from %s.',
        'The transcript folder holds %s.',
    ]
    return options[layout] % phrase


def invoice_line(layout, money, ext):
    options = [
        'Stapled invoice %s. Reach the desk at ext. %s.',
        'Courier bill %s is still in the envelope. Callback ext. %s.',
        'A receipt for %s was stuck in the notebook. Callback ext. %s.',
        'Briefing copy shows a side bill of %s. Line ext. %s.',
        'Packet includes an unrelated bill %s. Desk ext. %s.',
        'Handoff envelope had a bill for %s. Call ext. %s.',
        'Margin of the sheet shows a bill of %s. Ring ext. %s.',
        'A bill for %s was clipped to the outside pages. Ring ext. %s.',
        'Log header bill %s is leftover. Ring ext. %s.',
        'Intake bill %s was read into the recording by mistake. Ring ext. %s.',
    ]
    return options[layout] % (money, ext)


def shelf_line(layout):
    options = [
        'Shelf folders from the prior week: 9.',
        'Last week cable stack was 9 deep.',
        'The spare notebook on the ledge was numbered 9.',
        'Card box from the prior brief held 9 cards.',
        'The records cage still has 9 empty jackets.',
        'Prior shift left 9 folders on the ledge.',
        'Scratch tally in the corner says 9.',
        'The reading pile from yesterday had 9 pages flagged.',
        'An earlier log closed out 9 open items.',
        'Spare tapes on the shelf: 9.',
    ]
    return options[layout]


def roster_line(layout):
    if layout == 2:
        return 'Old roster lane counts were 12, 9, and 14.'
    if layout == 5:
        return 'Gate tallies from last month were 12, 9, and 14.'
    if layout == 8:
        return 'Prior headcount slips showed 12, 9, and 14.'
    return ''


def header(layout, meta):
    officer = meta['officer']
    office = meta['office']
    place = meta['place']
    date = meta['date']
    if layout == 0:
        lines = [
            'FUSION NOTE',
            'From: %s, %s' % (officer, office),
            'Town of interest: %s' % place,
            'Date of packet: %s' % date,
        ]
    elif layout == 1:
        lines = [
            'CABLE DRAFT',
            'ORIGINATOR %s' % officer,
            'OFFICE %s' % office,
            'PLACE %s' % place,
            'WHEN %s' % date,
        ]
    elif layout == 2:
        lines = [
            'POCKET NOTEBOOK',
            'Writer %s (%s)' % (officer, office),
            'Place %s' % place,
            'Noted %s' % date,
        ]
    elif layout == 3:
        lines = [
            'BRIEFING CARD',
            'Briefer %s' % officer,
            'Cell %s' % office,
            'Town %s' % place,
            'Brief date %s' % date,
        ]
    elif layout == 4:
        lines = [
            'RECORDS PACKET',
            'Prepared by %s' % officer,
            'Unit %s' % office,
            'Locale %s' % place,
            'Packet date %s' % date,
        ]
    elif layout == 5:
        lines = [
            'SHIFT HANDOFF',
            'Outgoing %s' % officer,
            'Desk %s' % office,
            'Area %s' % place,
            'Handoff date %s' % date,
        ]
    elif layout == 6:
        lines = [
            'COLLATION SHEET',
            'Collator %s' % officer,
            'Section %s' % office,
            'Map label %s' % place,
            'Sheet date %s' % date,
        ]
    elif layout == 7:
        lines = [
            'READING PACKET',
            'Reader %s' % officer,
            'Home desk %s' % office,
            'Subject town %s' % place,
            'Read on %s' % date,
        ]
    elif layout == 8:
        lines = [
            'WATCH LOG',
            'Watch officer %s' % officer,
            'Post %s' % office,
            'Sector %s' % place,
            'Log date %s' % date,
        ]
    else:
        lines = [
            'INTERVIEW TRANSCRIPT',
            'Analyst %s' % officer,
            'Shop %s' % office,
            'Setting %s' % place,
            'Session date %s' % date,
        ]
    lines.append('Binder code %s.' % meta['phonetic'])
    lines.append(invoice_line(layout, meta['money'], meta['ext']))
    lines.append(shelf_line(layout))
    roster = roster_line(layout)
    if roster:
        lines.append(roster)
    return lines


def box_line(layout, n):
    options = [
        'Archive box %d.',
        'Cable stored in bin %d.',
        'Notebook slot %d.',
        'Briefing drawer %d.',
        'Records box %d.',
        'Handoff cubby %d.',
        'Sheet filed in drawer %d.',
        'Reading copy box %d.',
        'Log book %d.',
        'Transcript binder %d.',
    ]
    return options[layout] % n


def build_row(seed, i):
    layout = i % 10
    plan = PLAN[layout]
    report_id = '%s-%d' % (plan['rprefix'], 2000 + u32(seed, '%s-rpt' % i) % 7000)
    pool = pool_for(seed, i, plan)
    if plan.get('same'):
        sids = [pool[0] for _ in plan['cids']]
    else:
        sids = [pool[j] for j in range(len(plan['cids']))]
    assertions = shuffled(seed, '%s-as' % i, ASSERTIONS)[:len(plan['cids'])]
    frame = layout % 2
    cue_base = u32(seed, '%s-cue' % i)
    claims = []
    seen = {}
    for cid, sid, verdict, assertion in zip(plan['cids'], sids, plan['verdicts'], assertions):
        k = seen.get(verdict, 0)
        seen[verdict] = k + 1
        cue = CUES[verdict][(cue_base + k) % 3]
        note = NOTE_FORMS[(cue, frame)].format(cid=cid, sid=sid, assertion=assertion)
        excerpt = excerpt_for(layout, verdict, sid, assertion)
        claims.append({
            'cid': cid,
            'sid': sid,
            'verdict': verdict,
            'assertion': assertion,
            'note': note,
            'excerpt': excerpt,
        })
    blurb_list = blurbs_for(plan['kind'])
    register = [(pool[j], blurb_list[j % len(blurb_list)]) for j in range(plan['count'])]
    meta = {
        'officer': OFFICERS[u32(seed, '%s-officer' % i) % len(OFFICERS)],
        'office': OFFICES[u32(seed, '%s-office' % i) % len(OFFICES)],
        'place': PLACES[layout],
        'date': '%d %s %d' % (
            11 + u32(seed, '%s-day' % i) % 17,
            MONTHS[u32(seed, '%s-month' % i) % 12],
            2016 + u32(seed, '%s-year' % i) % 8,
        ),
        'money': '$%s' % format(1200 + u32(seed, '%s-money' % i) % 8000, ','),
        'ext': str(300 + u32(seed, '%s-ext' % i) % 600),
        'phonetic': phonetic(i),
    }
    known = [KNOWN_TITLES[layout]]
    for claim in claims:
        known.append('%s. %s.' % (claim['cid'], claim['assertion']))
    reg = [REG_TITLES[layout]]
    for sid, blurb in register:
        reg.append('%s -- %s.' % (sid, blurb))
    excerpts = [EXCERPT_TITLES[layout]] + [claim['excerpt'] for claim in claims]
    notes = [NOTE_TITLES[layout]] + [claim['note'] for claim in claims]
    parts = {
        'ask': ASKS[layout].format(report_id=report_id),
        'ref': REFS[layout].format(report_id=report_id),
        'known': known,
        'reg': reg,
        'excerpt': excerpts,
        'count': count_sentence(layout, plan['count']),
        'notes': notes,
        'extra': EXTRAS[layout],
        'box': box_line(layout, 15 + u32(seed, '%s-box' % i) % 20),
    }
    chunks = ['\n'.join(header(layout, meta)), SITUATIONS[layout].format(place=meta['place'])]
    for name in ORDERS[layout]:
        block = parts[name]
        chunks.append('\n'.join(block) if isinstance(block, list) else block)
    text = '\n\n'.join(chunks)
    facts = {
        'report_id': report_id,
        'claims': [
            {'claim_id': claim['cid'], 'source_id': claim['sid'], 'verdict': claim['verdict']}
            for claim in claims
        ],
        'corroborating_sources': plan['count'],
    }
    row_id = 'v-t894-%02d' % i if i < 100 else 'v-t894-%d' % i
    return {'id': row_id, 'sample_no': SAMPLE_NO, 'input': text, 'facts': facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(build_row(args.seed, i), ensure_ascii=True))


if __name__ == '__main__':
    main()
