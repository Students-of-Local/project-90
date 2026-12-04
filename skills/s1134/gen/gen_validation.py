# Blind validation cases for desktop publishing monitor logs.

import argparse
import datetime
import hashlib
import json

SAMPLE_NO = 1134
Q = '"'
NL = '\n'

STATES = ['revisions_requested', 'approved', 'awaiting_review']
CUES = {
    'awaiting_review': ['sent for review', 'awaiting review', 'pending review'],
    'revisions_requested': ['revisions requested', 'changes requested', 'returned for edits'],
    'approved': ['approved', 'sign-off received', 'cleared for print'],
}

JOBS = [
    'Spring Catalog Layout',
    'Fall Donor Mailer',
    'Winter Menu Spread',
    'Campus Viewbook Cover',
    'Trade Show Banner Set',
    'Member Directory Pages',
    'Product Sell Sheet',
    'Annual Report Divider',
    'Clinic Brochure Form',
    'Harvest Poster Series',
    'Donor Thank You Card',
    'Route Map Insert',
    'Follow-up Postcard',
    'Chapel Concert Program',
    'Summer Fair Booklet',
    'Locker Room Poster',
]
JOB_TAILS = ['Reprint', 'Night Form', 'Desk Copy', 'Spare Form', 'Second Sitting']

CLIENTS = [
    'Harbor Supply Co',
    'Northline Ltd',
    'Bright Mill Co',
    'Fielding Transit Co',
    'Lumen Parish Inc',
    'Cedar Gauge Ltd',
    'Marlow Foods Co',
    'Walker-Hume Ltd',
    'Quill Harbor Inc',
    'Sandoval Baking Co',
    'Eastmere Clinics Ltd',
    'Pell and Ward Inc',
    'Oak Street Books Ltd',
    'Red Lantern Music Co',
    'Hilltop Hardware Inc',
    'Ferry Lane Market Ltd',
]
CLIENT_TAILS = ['West Desk', 'North Account', 'Field Office', 'City Branch', 'Mill Account']

INSTRUCTIONS = [
    'Enlarge the product callouts on page 7.',
    'Tighten the leading in the cover headline.',
    'Move the barcode clear of the trim.',
    'Swap the sidebar rule for a hairline.',
    'Keep the photo credit under the image.',
    'Reduce the subhead so it stays on one line.',
    'Align the page numbers with the outer margin.',
    'Restore the missing caption on the map.',
    'Soften the drop shadow behind the price.',
    'Center the logo on the back panel.',
    'Raise the folio so it clears the bleed.',
    'Narrow the text column on page 3.',
    'Match the headline color to the spot ink.',
    'Pull the caption off the image edge.',
    'Leave a wider quiet zone around the logo.',
    'Straighten the photo so the horizon is level.',
]

SCREENS = [
    'The spread is on the calibrated monitor with guides and the trim box visible.',
    'Page thumbnails sit along the left of the screen and the links show in color.',
    'Overprint preview is on, and the operator is looking at the live type.',
    'The black plate is up in separations view on the display.',
    'The baseline grid is visible over the open layout.',
    'Zoom is fit to the screen so the full spread can be seen at once.',
    'The slug area and crop marks are visible around the page.',
    'Linked photos are in color on the monitor and none show as missing.',
]

STATIONS = [
    'North proof monitor',
    'East wing display',
    'Loft layout screen',
    'Annex soft-proof screen',
    'Window-side art monitor',
    'Mezzanine color display',
    'Night desk display',
    'Studio wall monitor',
    'Lobby conference screen',
    'Cage room display',
]
OPERATORS = [
    'R. Calder',
    'M. Ortiz',
    'S. Nguyen',
    'A. Brooks',
    'J. Patel',
    'L. Okonkwo',
    'C. Ibarra',
    'T. Walsh',
    'N. Adler',
    'P. Shah',
]
PAPERS = [
    'Mohawk Via Smooth',
    'Lynx uncoated cover',
    'Finch opaque text',
    'McCoy silk cover',
    'Neenah classic linen',
    'Chorus art gloss',
]
PAGES = [8, 12, 16, 20, 24, 32, 36, 48]

PROSE = [
    'Viewed the monitor for the live layout and for instructions and feedback, and modified the file where a note called for it.',
    'The desktop publisher kept the spread on screen, read each note as it arrived, and made a modification only when one was needed.',
    'Across the job the display showed the work in progress, the notes were read there, and the file was changed only as necessary.',
    'Each pass started on the monitor: look at the pages, read the latest note, then modify the open file if the note required it.',
    'The screen held the visual of the job while feedback came in, and modifications were typed into the file when required.',
    'From first open to last look, the monitor carried both the layout and the notes, and the operator modified the pages only as needed.',
    'Work in progress stayed on the display the whole shift, with instructions read from that screen and modifications made in place.',
    'The layout desk used the monitor to see the piece, to take feedback during the job, and to make each necessary modification.',
    'Pages on screen were the visual check, the log below holds the feedback, and the file shows the modifications that were actually made.',
    'A running look at the monitor covered the art, the incoming notes, and whether a modification was necessary.',
]

TALLY = [
    'Counted from the revision entries in the log, the tally is {n}.',
    'The revision entries in this log total {n}.',
    'Tally of revision entries: {n}.',
    'Revision entries on this jacket number {n}.',
    'Entries that ask for a revision total {n}.',
    'The log shows this many revision entries: {n}.',
    'Revision entries, counted one by one, come to {n}.',
    'A count of the revision entries gives {n}.',
    'Those revision entries total {n}.',
    'Put together, the revision entries equal {n}.',
]

MOD_NONE = 'No modification was necessary after this look at the monitor.'
MOD_SOME = 'Modifications were made on the open file as each note came in, and the screen was checked again after each pass.'


def sha(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def bits(self):
        digest = sha(self.seed, self.n)
        self.n += 1
        return int.from_bytes(digest, 'big')

    def below(self, span):
        if span <= 1:
            return 0
        return self.bits() % span

    def pick(self, items):
        return items[self.below(len(items))]

    def shuffle(self, items):
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.below(i + 1)
            out[i], out[j] = out[j], out[i]
        return out


def unique_names(bag, pool, n, tails):
    order = bag.shuffle(pool)
    tail_order = bag.shuffle(tails)
    out = []
    seen = set()
    k = 0
    while len(out) < n:
        base = order[k % len(order)]
        if k < len(order):
            name = base
        else:
            tail = tail_order[(k - len(order)) % len(tail_order)]
            name = f'{base} {tail}'
        k += 1
        if name in seen:
            continue
        seen.add(name)
        out.append(name)
    return out


def ensure_member(names, needle, slot):
    if slot >= len(names):
        return
    if needle in names:
        j = names.index(needle)
        names[slot], names[j] = names[j], names[slot]
    else:
        names[slot] = needle


def emit(style, kind, d, text, cue):
    q = Q
    if style == 0:
        if kind == 'screen':
            return f'{d} monitor view: {text}'
        if kind == 'brief':
            return f'{d} opening direction {q}{text}{q}'
        if kind == 'revision':
            return f'{d} {cue}: {q}{text}{q}'
        return f'{d} {cue}'
    if style == 1:
        if kind == 'screen':
            return f'Monitor view. {text} Recorded {d}.'
        if kind == 'brief':
            return f'Opening direction {q}{text}{q} Recorded {d}.'
        if kind == 'revision':
            return f'Mark {cue}. {q}{text}{q} Recorded {d}.'
        return f'Closing mark {cue}. Recorded {d}.'
    if style == 2:
        if kind == 'screen':
            return NL.join((f'Date {d}', 'Monitor view', text))
        if kind == 'brief':
            return NL.join((f'Date {d}', 'Opening direction', text))
        if kind == 'revision':
            return NL.join((f'Date {d}', cue, text))
        return NL.join((f'Date {d}', cue))
    if style == 3:
        if kind == 'screen':
            return f'On {d} the screen showed the following. {text}'
        if kind == 'brief':
            return f'On {d} the opening direction was {q}{text}{q}'
        if kind == 'revision':
            return f'On {d} the mark was {cue} and the words were {q}{text}{q}'
        return f'On {d} the closing mark was {cue}.'
    if style == 4:
        if kind == 'screen':
            return f'Seen on the monitor {d}: {text}'
        if kind == 'brief':
            return f'Heard as the opening direction on {d}: {q}{text}{q}'
        if kind == 'revision':
            return f'Heard on {d} under the mark {cue}: {q}{text}{q}'
        return f'Closing mark on {d}: {cue}'
    if style == 5:
        if kind == 'screen':
            return f'- {d} screen note: {text}'
        if kind == 'brief':
            return f'- {d} opening direction {q}{text}{q}'
        if kind == 'revision':
            return f'- {d} {cue} {q}{text}{q}'
        return f'- {d} {cue}'
    if style == 6:
        if kind == 'screen':
            return f'Sidebar {d} screen {text}'
        if kind == 'brief':
            return f'Sidebar {d} opening {q}{text}{q}'
        if kind == 'revision':
            return f'Sidebar {d} {cue} {q}{text}{q}'
        return f'Sidebar {d} {cue}'
    if style == 7:
        if kind == 'screen':
            return f'Diary {d}. The monitor showed this. {text}'
        if kind == 'brief':
            return f'Diary {d}. Opening direction captured as {q}{text}{q}'
        if kind == 'revision':
            return f'Diary {d}. Marked {cue}. Words captured as {q}{text}{q}'
        return f'Diary {d}. Closing mark {cue}.'
    if style == 8:
        if kind == 'screen':
            return f'{d}, monitor view, {text}'
        if kind == 'brief':
            return f'{d}, opening direction, {q}{text}{q}'
        if kind == 'revision':
            return f'{d}, {cue}, {q}{text}{q}'
        return f'{d}, {cue}'
    if kind == 'screen':
        return f'{d} // screen // {text}'
    if kind == 'brief':
        return f'{d} // opening direction // {q}{text}{q}'
    if kind == 'revision':
        return f'{d} // {cue} // {q}{text}{q}'
    return f'{d} // {cue}'


def log_text(style, lines):
    blocks = []
    for line in lines:
        blocks.append(emit(style, line['kind'], line['date'], line.get('text', ''), line.get('cue', '')))
    gap = NL if style % 2 == 0 else NL + NL
    return gap.join(blocks)


def dated_lines(latest, count, brief, rev_instrs, rev_cues, status_cue, screens, state):
    n_status = 0 if state == 'revisions_requested' else 1
    total = 3 + count + n_status
    dates = []
    cursor = latest
    for i in range(total):
        dates.append(cursor)
        cursor = cursor - datetime.timedelta(days=1 + (i % 3))
    dates.reverse()
    lines = [
        {'date': dates[0].isoformat(), 'kind': 'screen', 'text': screens[0]},
        {'date': dates[1].isoformat(), 'kind': 'screen', 'text': screens[1]},
        {'date': dates[2].isoformat(), 'kind': 'brief', 'text': brief},
    ]
    for i in range(count):
        lines.append({
            'date': dates[3 + i].isoformat(),
            'kind': 'revision',
            'cue': rev_cues[i],
            'text': rev_instrs[i],
        })
    if n_status:
        lines.append({'date': dates[-1].isoformat(), 'kind': 'status', 'cue': status_cue})
    return lines


def assemble(style, p):
    job_no = str(p['job_no'])
    pages = str(p['pages'])
    tally = TALLY[style].format(n=p['count'])
    prose = PROSE[style]
    log = p['log']
    title = p['job']
    client = p['client']
    visual = p['visual']
    mod = p['mod']
    station = p['station']
    operator = p['operator']
    paper = p['paper']
    if style == 0:
        parts = [
            'PREPRESS SCREEN DUMP',
            f'Station {station}',
            f'Operator {operator}',
            prose,
            visual,
            'Jacket number',
            job_no,
            'Work title',
            title,
            'Client',
            client,
            f'Paper stock {paper}',
            f'Live pages on the monitor: {pages}',
            'Print run 2,500 copies, one-eighth inch bleed.',
            mod,
            'Instructions and feedback from the whole job are in the monitor log.',
            tally,
            'Monitor log, oldest first',
            log,
            'The second monitor in the room is off and is not this jacket.',
        ]
    elif style == 1:
        parts = [
            'SOFT PROOF COMMENT SHEET',
            f'{operator} exported this from {station}.',
            'Comment log, oldest first',
            log,
            tally,
            mod,
            prose,
            'Client field',
            client,
            'Jacket number',
            job_no,
            'Jacket title',
            title,
            visual,
            f'Sheet stock {paper}. Page count on screen {pages}.',
            'A coffee stain on the sheet corner is not a note.',
        ]
    elif style == 2:
        parts = [
            'SHIFT HANDOFF AT THE LAYOUT DESK',
            f'Leaving operator {operator}. Incoming shift uses {station}.',
            prose,
            'Client',
            client,
            'Work title',
            title,
            'Jacket number',
            job_no,
            visual,
            f'Stock called out on the jacket: {paper}.',
            f'Pages open on screen: {pages}.',
            mod,
            tally,
            'Handoff log',
            log,
        ]
    elif style == 3:
        parts = [
            'PRODUCTION MEETING NOTES',
            f'Desk {station}. Speaker {operator}.',
            'One jacket was on the room display during the meeting.',
            prose,
            log,
            'After the log was read aloud',
            tally,
            mod,
            visual,
            'Ticket title',
            title,
            'Client field',
            client,
            'Jacket number',
            job_no,
            f'Paper {paper}, {pages} pages.',
        ]
    elif style == 4:
        parts = [
            'FILE SERVER JACKET README',
            'This text sits beside the live file the monitor is showing.',
            f'Opened by {operator} on {station}.',
            'Jacket number',
            job_no,
            'Client',
            client,
            'Ticket title',
            title,
            f'Spec stock {paper}.',
            f'Document length {pages} pages.',
            visual,
            prose,
            mod,
            tally,
            'Dated notes from the screen',
            log,
        ]
    elif style == 5:
        parts = [
            'PRESS CHECK TRAVELER',
            f'Travels with the form. Monitor used: {station}.',
            f'Initialed by {operator} when the packet was clipped.',
            'Work title',
            title,
            'Client',
            client,
            'Jacket number',
            job_no,
            f'Form stock {paper}. Imposition length {pages} pages.',
            visual,
            'Traveler log',
            log,
            mod,
            prose,
            tally,
            'Gripper side note: the pencil tick in the margin is from the bindery.',
        ]
    elif style == 6:
        parts = [
            'ANNOTATION SIDEBAR EXPORT',
            f'Captured while {operator} watched {station}.',
            prose,
            visual,
            'Sidebar entries',
            log,
            tally,
            mod,
            'Job title on this monitor',
            title,
            'Client field',
            client,
            'Jacket number',
            job_no,
            f'Placed on {paper}, {pages} pages, crop marks on.',
        ]
    elif style == 7:
        parts = [
            'STUDIO WHITEBOARD COPY',
            f'Copied from the board under {station}. Writer {operator}.',
            'Client',
            client,
            'Jacket number',
            job_no,
            visual,
            'Jacket title',
            title,
            f'Board also lists stock {paper} and {pages} pages.',
            prose,
            'Whiteboard log',
            log,
            mod,
            tally,
            'The smudged arrow at the board edge points at nothing.',
        ]
    elif style == 8:
        parts = [
            'BINDERY PACKET FACE SHEET',
            f'Packet built from what was on {station}.',
            f'Packed by {operator}.',
            log,
            'Face sheet fields, filled after the log',
            'Client field',
            client,
            'Work title',
            title,
            'Jacket number',
            job_no,
            visual,
            f'Text stock {paper}. Signature length {pages} pages.',
            mod,
            prose,
            tally,
        ]
    else:
        parts = [
            'COLOR BAY DIARY PAGE',
            f'Bay display {station}. Diarist {operator}.',
            visual,
            prose,
            'Diary entries',
            log,
            'Client',
            client,
            'Ticket title',
            title,
            'Jacket number',
            job_no,
            f'Proofing stock {paper}. Folio count {pages}.',
            mod,
            tally,
            'The swatch taped to the diary is a color chip, not a note.',
        ]
    return NL.join(parts)


def row_id(seed, index):
    token = sha(str(seed), index).hex()[:6]
    return f'v-{token}-{index:02d}'


def build_rows(seed, per_task):
    bag = Bag(str(seed))
    jobs = unique_names(bag, JOBS, per_task, JOB_TAILS)
    clients = unique_names(bag, CLIENTS, per_task, CLIENT_TAILS)
    ensure_member(jobs, 'Follow-up Postcard', 2)
    ensure_member(clients, 'Walker-Hume Ltd', 3)
    ensure_member(clients, 'Pell and Ward Inc', 4)
    rot = bag.below(3)
    seen = {name: 0 for name in STATES}
    rows = []
    for index in range(per_task):
        state = STATES[(index + rot) % 3]
        occ = seen[state]
        seen[state] += 1
        style = index % 10
        if state == 'awaiting_review':
            count = 0
        elif state == 'revisions_requested':
            count = (1, 4, 2, 3)[occ % 4]
        else:
            count = (0, 3, 2, 1)[occ % 4]
        status_cue = CUES[state][occ % 3]
        rev_cues = [CUES['revisions_requested'][(occ + i) % 3] for i in range(count)]
        instrs = bag.shuffle(INSTRUCTIONS)
        if index % 7 == 0 and not any(ch.isdigit() for ch in instrs[count]):
            for j, item in enumerate(instrs):
                if any(ch.isdigit() for ch in item):
                    instrs[count], instrs[j] = instrs[j], instrs[count]
                    break
        brief = instrs[0]
        rev_instrs = instrs[1:1 + count]
        latest_instruction = rev_instrs[-1] if count else brief
        picked_screens = bag.shuffle(SCREENS)
        offset = bag.below(600)
        if index % 10 == 0:
            latest = datetime.date(2026, 1, 1)
        elif index % 10 == 1:
            latest = datetime.date(2025, 12, 28)
        elif index % 10 == 2:
            latest = datetime.date(2024, 2, 29)
        else:
            latest = datetime.date(2024, 1, 15) + datetime.timedelta(days=30 + offset)
        lines = dated_lines(
            latest, count, brief, rev_instrs, rev_cues, status_cue, picked_screens[:2], state
        )
        latest_date = lines[-1]['date']
        payload = {
            'job': jobs[index],
            'client': clients[index],
            'job_no': 10000 + bag.below(90000),
            'pages': PAGES[bag.below(len(PAGES))],
            'paper': bag.pick(PAPERS),
            'station': bag.pick(STATIONS),
            'operator': bag.pick(OPERATORS),
            'count': count,
            'visual': picked_screens[2],
            'mod': MOD_NONE if count == 0 else MOD_SOME,
            'log': log_text(style, lines),
        }
        text = assemble(style, payload)
        facts = {
            'job_name': jobs[index],
            'client': clients[index],
            'review_state': state,
            'revision_count': count,
            'latest_instruction': latest_instruction,
            'latest_date': latest_date,
        }
        rows.append({
            'id': row_id(seed, index),
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
