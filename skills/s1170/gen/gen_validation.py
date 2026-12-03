import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1170
NL = chr(10)

FIRST = [
    'Mara', 'Owen', 'Priya', 'Lewis', 'Helen', 'Marco', 'Edith', 'Jonas',
    'Clara', 'Felix', 'Naomi', 'Hugo', 'Petra', 'Simon', 'Adele', 'Colin',
    'Ruth', 'Greta', 'Nolan', 'Willa', 'Oscar', 'Dana', 'June', 'Karl',
    'Lena', 'Miles', 'Nora', 'Paul', 'Thea', 'Wesley',
]
LAST = [
    'Keene', 'Brandt', 'Solis', 'Hart', 'Vogel', 'Quinn', 'Adler', 'Brooks',
    'Lang', 'Meyer', 'Costa', 'Walsh', 'Berg', 'Shaw', 'Doyle', 'Frost',
    'Hale', 'Pike', 'Crowe', 'Dunn', 'Voss', 'Kerr', 'Holm', 'Pratt',
    'Yates', 'Bower', 'Lind', 'Cho', 'Ibarra', 'Sato',
]
TITLES = [
    'Vendor Ledger Tie-out',
    'Archive Box Labeling',
    'Visitor Badge Audit',
    'Supply Cabinet Count',
    'Conference Room Reset',
    'Invoice Coding Batch',
    'Mailroom Sort and Log',
    'Records Retention Sweep',
    'Travel Voucher Check',
    'Front Desk Handoff Notes',
    'Purchase Order Follow-up',
    'Minutes Packet Distribution',
    'Key Card Access Review',
    'Copier Meter Reading',
    'New Hire Packet Assembly',
    'Lobby Signage Update',
    'Expense Coding Batch',
    'Calendar Conflict Sweep',
    'Scanner Jam Follow-up',
    'Binder Index Rebuild',
    'Reception Log Tie-out',
    'Shred Bin Rotation',
    'Badge Photo Filing',
    'Supply Order Receiving',
    'Fax Queue Clearance',
    'Policy Binder Update',
    'Appointment Card Prep',
    'Storage Cage Count',
    'Hold Shelf Cleanup',
    'Routing Slip Audit',
]
OFFICES = [
    'North Annex Records Office',
    'Linden Municipal Clerk Pool',
    'Harbor Civic File Unit',
    'Cedar Registry Desk',
    'Westbridge Benefits Office',
    'Maple County File Room',
    'Ironwood Licensing Counter',
    'Sable Point Mail Unit',
    'Redcliff Payroll Office',
    'Quarry Street Records Desk',
    'Elm Street Administrative Pool',
    'Brightwater License Desk',
]
SEATS = ['front counter', 'file bay', 'mail table', 'records cage', 'supply alcove']
WORDS = [
    'alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel',
    'india', 'juliet', 'kilo', 'lima', 'mike', 'november', 'oscar', 'papa',
    'quebec', 'romeo', 'sierra', 'tango', 'uniform', 'victor', 'whiskey',
    'xray', 'yankee', 'zulu',
]
CUES = {
    'high': ['high priority', 'urgent', 'priority: high'],
    'normal': ['normal priority', 'priority: normal', 'standard'],
    'low': ['low priority', 'priority: low', 'when time allows'],
}
PRI = ('high', 'normal', 'low')
HOURS = [0.5, 1.0, 1.5, 2.0]
STAFF_N = [3, 2, 4, 3, 5, 2, 4, 3, 2, 4]
TASK_N = [3, 3, 2, 4, 3, 2, 3, 3, 4, 2]
FORCED = {
    0: ('06:15', '14:45'),
    2: ('08:00', '12:00'),
    5: ('12:30', '21:00'),
    7: ('09:45', '18:15'),
}
HEADS = [
    ('{office}', 'TIMECLOCK TAPE AND JOB JACKETS', 'Floor packet, not a posting'),
    ('From: Administrative Operations', 'To: Floor Supervisor', 'Subject: Unissued desk work for {office}'),
    ('{office}', 'MONDAY HUDDLE NOTES', 'Transcribed for the floor supervisor'),
    ('{office}', 'FINISH-BY REGISTER', 'Columns run finish-by, labor, flag, duty, remark'),
    ('{office}', 'DESK SHEET'),
    ('{office}', 'SHARED MAILBOX PRINT', 'Thread trimmed by the mail clerk'),
    ('{office}', 'BINDER CARD', 'Typed from the clerk index tabs'),
    ('{office}', 'HAND LOG TRANSCRIPT', 'Smudged lines skipped'),
    ('{office}', 'DISPATCH SHEET', 'Records desk, radio check ok'),
    ('{office}', 'TWO-SLIP PACKET', 'Slip A is open work. Slip B is who is in.'),
]
COVERS = [
    'Use the tape and the jackets at {office} to prepare and issue work schedules, deadlines, and duty assignments for the office staff. No clerk is pinned to a jacket yet.',
    'The administrative staff at {office} still need work schedules, deadlines, and duty assignments prepared and then issued. Jobs are copied before the coverage windows.',
    'These huddle notes from {office} are the source. Prepare work schedules for the office staff, then issue the deadlines and the duty assignments. The group did not hand duties to anyone.',
    'From this register at {office}, prepare and issue the work schedules, the deadlines, and the duty assignments for administrative staff. Rows below are source cells, not a finished posting.',
    'Prepare and issue work schedules, deadlines, and duty assignments for the office and administrative staff at {office}. The sheet is still a draft source.',
    'Mailbox print for the supervisor at {office}: prepare and issue work schedules, deadlines, and duty assignments for the administrative staff. Messages below are the source, not the posting.',
    'Binder page typed at {office} for issuance. Prepare the work schedules and issue the deadlines and duty assignments for the office staff. Read each card as a source cell.',
    'Use the hand log at {office} to prepare duty assignments, work schedules, and deadlines, and issue those duty assignments, work schedules, and deadlines to the administrative staff. Entries are unposted source lines.',
    'Dispatch sheet for {office}: prepare and issue work schedules, deadlines, and duty assignments for the office staff. Watches and tickets have not been posted.',
    'Two slips for {office}. Prepare and issue the duty assignments, the work schedules, and the deadlines for the administrative staff. Neither slip has been posted.',
]
NOTES = [
    'The copier on the second floor is down, so tape the paper posting to the board once it is issued.',
    'Ignore the spring fair flyer that was clipped to this print.',
    'The kettle in the break corner was left on. That is not desk work.',
    'A blank remark means the row is still open. Do not invent extra work.',
    'The board checkbox is still empty because nothing has been issued.',
    'The mail clerk trimmed the greeting and left the work notes.',
    'Index tabs were bent. The words below are the ones that were readable.',
    'One smudged word was skipped. The names and days below were clear.',
    'Radio check was fine. No extra ticket was called in.',
    'The staple on the packet was loose. Both slips are still together.',
]
JOB_LABEL = [
    'Job jackets on the spike:',
    'Open work, still unassigned:',
    'Duties the huddle left unassigned:',
    'Register of open duties:',
    'Unissued pile:',
    'Printed messages:',
    'Duty cards:',
    'Hand-log duties:',
    'Tickets waiting:',
    'Slip A, open work:',
]
STAFF_LABEL = [
    'Timeclock tape:',
    'Coverage windows copied off the tape:',
    'Who sat in the room:',
    'Who can be scheduled:',
    'Coverage cells:',
    'People on the floor this week:',
    'Clerk cards:',
    'Hand-log coverage:',
    'Desk watches:',
    'Slip B, who is in:',
]
STAFF_HEAD = {
    0: 'on clock    off clock    seat    clerk',
    3: 'off clock | on clock | seat | clerk',
    7: 'clerk / on / off / seat',
}
TASK_HEAD = {
    3: 'finish-by | labor | flag | duty | remark',
}
BANNED = (
    'Ilse Marrow',
    'Tomas Abel',
    'Quarterly Vendor Reconciliation',
    'Filing Backlog Cleanup',
)


class Bag:
    def __init__(self, seed, n):
        self.state = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
        self.buf = b''
        self.pos = 0

    def _byte(self):
        if self.pos >= len(self.buf):
            self.state = hashlib.sha256(self.state).digest()
            self.buf = self.state
            self.pos = 0
        value = self.buf[self.pos]
        self.pos += 1
        return value

    def randint(self, lo, hi):
        span = hi - lo + 1
        number = 0
        for _ in range(4):
            number = (number << 8) | self._byte()
        return lo + number % span

    def pick(self, seq):
        return seq[self.randint(0, len(seq) - 1)]

    def shuffle(self, seq):
        items = list(seq)
        for k in range(len(items) - 1, 0, -1):
            j = self.randint(0, k)
            items[k], items[j] = items[j], items[k]
        return items


def fmt_hours(value):
    quarters = int(round(value * 4))
    whole, rem = divmod(quarters, 4)
    if rem == 0:
        return str(whole)
    if rem == 2:
        return f'{whole}.5' if whole else '0.5'
    frac = '25' if rem == 1 else '75'
    return f'{whole}.{frac}' if whole else f'0.{frac}'


def hhmm(minutes):
    return f'{minutes // 60:02d}:{minutes % 60:02d}'


def boundary(ch):
    return not (ch.isascii() and ch.isalnum())


def has_phrase(text, phrase):
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ' '
        after_at = found + len(phrase)
        after = text[after_at] if after_at < len(text) else ' '
        if boundary(before) and boundary(after):
            return True
        start = found + 1


def route_word(index):
    return WORDS[index % 26] + ' ' + WORDS[(index // 26) % 26]


def pick_names(rng, count):
    first = rng.shuffle(FIRST)
    last = rng.shuffle(LAST)
    names = []
    seen = set()
    for left, right in zip(first, last):
        name = left + ' ' + right
        if name not in seen:
            seen.add(name)
            names.append(name)
    return names[:count]


def unique_date(rng, used):
    for _ in range(40):
        year = 2026 + rng.randint(0, 1)
        month = rng.randint(1, 12)
        day = rng.randint(1, 28)
        text = f'{year:04d}-{month:02d}-{day:02d}'
        if text not in used:
            used.add(text)
            return text
    for year in (2026, 2027):
        for month in range(1, 13):
            for day in range(1, 29):
                text = f'{year:04d}-{month:02d}-{day:02d}'
                if text not in used:
                    used.add(text)
                    return text
    raise RuntimeError('dates')


def task_line(slot, title, date, hours, cue):
    if slot == 0:
        return (
            f'Open jacket {title} closes on {date} and the pad says to plan on {hours} hours '
            f'of clerical time, and the jacket note reads {cue}.'
        )
    if slot == 1:
        return (
            f'Jacket note for {title} reads {cue}. The deadline to issue is {date}, '
            f'and the clerk circled {hours} hours of staff time for that duty.'
        )
    if slot == 2:
        return (
            f'Finish day {date} belongs to {title}, with {hours} hours of desk work circled, '
            f'and the jacket note reads {cue}.'
        )
    if slot == 3:
        return f'{date} | {hours} | {cue} | {title} | unassigned jacket still on the spike'
    if slot == 4:
        return (
            f'{title} stays on the unissued pile, needing {hours} hours of clerical time, '
            f'with a jacket note that reads {cue}, and the finish-by stamp reads {date}.'
        )
    if slot == 5:
        return (
            f'Subject line on the printout: {title}. Block {hours} hours for it. '
            f'The deadline we will issue is {date}. Sender note reads {cue}.'
        )
    if slot == 6:
        return (
            f'Set aside {hours} hours for the duty titled {title}, finish on {date}, '
            f'and the card note reads {cue}.'
        )
    if slot == 7:
        return (
            f'Hand log entry for {title} finishes on {date}. The log note reads {cue}. '
            f'Labor is {hours} hours of desk work before the posting goes up.'
        )
    if slot == 8:
        return (
            f'Ticket {title} closes {date}. Watch bill is {hours} hours. '
            f'The ticket note reads {cue}.'
        )
    return (
        f'Duty source {title} carries deadline {date}, clerical time {hours} hours, '
        f'and the note reads {cue}, and it is still unassigned.'
    )


def staff_line(slot, name, start, end, seat):
    if slot == 0:
        return f'{start}    {end}    {seat}    {name}'
    if slot == 1:
        return f'{name} leaves at {end} after coming in at {start}, seated at the {seat}.'
    if slot == 2:
        return f'{name} sat from {start} through {end} at the {seat}.'
    if slot == 3:
        return f'{end} off clock | {start} on clock | {seat} | {name}'
    if slot == 4:
        return f'Coverage cell {seat}: {name} is in from {start} to {end}.'
    if slot == 5:
        return f'Until {end} (came on at {start}) the {seat} is {name}.'
    if slot == 6:
        return f'Off at {end}, on at {start}, seat {seat}, clerk {name}.'
    if slot == 7:
        return f'{name} / {start} / {end} / {seat}'
    if slot == 8:
        return f'Watch {seat} held by {name} from {start} until {end}.'
    return f'{name} comes in at {start} and leaves at {end} ({seat})'


def staff_block(slot, staff):
    rows = []
    if slot in STAFF_HEAD:
        rows.append(STAFF_HEAD[slot])
    if slot == 9:
        bits = [
            staff_line(slot, person['name'], person['shift_start'], person['shift_end'], SEATS[index])
            for index, person in enumerate(staff)
        ]
        rows.append('On the floor together: ' + '; '.join(bits) + '.')
        return NL.join(rows)
    for index, person in enumerate(staff):
        rows.append(staff_line(slot, person['name'], person['shift_start'], person['shift_end'], SEATS[index]))
    return NL.join(rows)


def task_block(slot, tasks, cues):
    rows = []
    if slot in TASK_HEAD:
        rows.append(TASK_HEAD[slot])
    for task, cue in zip(tasks, cues):
        rows.append(task_line(slot, task['title'], task['due_date'], fmt_hours(task['hours_needed']), cue))
    return NL.join(rows)


def document(slot, office, staff, tasks, cues, token):
    if slot == 4:
        parts = [tasks[0]['title'] + ' leads the unissued pile at ' + office + '.']
    else:
        parts = [NL.join(HEADS[slot]).format(office=office)]
    parts.append(COVERS[slot].format(office=office))
    jobs = JOB_LABEL[slot] + NL + task_block(slot, tasks, cues)
    people = STAFF_LABEL[slot] + NL + staff_block(slot, staff)
    if slot in (1, 3, 4, 9):
        parts.extend([jobs, people])
    else:
        parts.extend([people, jobs])
    parts.append(NOTES[slot])
    parts.append('Routing token: ' + token + '.')
    return (NL + NL).join(parts)


def assert_row(text, facts, cues):
    for banned in BANNED:
        if banned in text:
            sys.stderr.write('banned example\n')
            sys.exit(1)
    for person in facts['staff']:
        for key in ('name', 'shift_start', 'shift_end'):
            if not has_phrase(text, person[key]):
                sys.stderr.write('missing staff fact\n')
                sys.exit(1)
    for task, cue in zip(facts['tasks'], cues):
        if not has_phrase(text, task['title']) or not has_phrase(text, task['due_date']):
            sys.stderr.write('missing task fact\n')
            sys.exit(1)
        if not has_phrase(text, fmt_hours(task['hours_needed'])) or not has_phrase(text, cue):
            sys.stderr.write('missing number or cue\n')
            sys.exit(1)
    allowed = set(cues)
    lowered = text.lower()
    for group in CUES.values():
        for phrase in group:
            if phrase not in allowed and has_phrase(lowered, phrase):
                sys.stderr.write('extra cue\n')
                sys.exit(1)


def squash(text):
    chars = []
    in_digit = False
    for ch in text:
        if ch.isdigit():
            if not in_digit:
                chars.append('0')
                in_digit = True
        else:
            in_digit = False
            chars.append(ch)
    return ' '.join(''.join(chars).split())


def build_row(seed, index):
    rng = Bag(seed, index)
    slot = index % 10
    office = rng.pick(OFFICES)
    names = pick_names(rng, STAFF_N[slot])
    titles = rng.shuffle(TITLES)[:TASK_N[slot]]
    staff = []
    for name in names:
        start_q = rng.randint(24, 48)
        dur_q = rng.randint(16, 34)
        start = start_q * 15
        end = start + dur_q * 15
        staff.append({'name': name, 'shift_start': hhmm(start), 'shift_end': hhmm(end)})
    if slot in FORCED:
        staff[0]['shift_start'], staff[0]['shift_end'] = FORCED[slot]
    used = set()
    tasks = []
    cues = []
    for job, title in enumerate(titles):
        priority = PRI[(index + job) % 3]
        tasks.append({
            'title': title,
            'due_date': unique_date(rng, used),
            'hours_needed': float(rng.pick(HOURS)),
            'priority': priority,
        })
        cues.append(CUES[priority][(index + 2 * job) % 3])
    if slot == 0:
        tasks[0]['hours_needed'] = 0.25
        tasks[1]['hours_needed'] = 4.0
    elif slot == 1:
        tasks[1]['due_date'] = tasks[0]['due_date']
    elif slot == 2:
        tasks[0]['hours_needed'] = 4.0
    elif slot == 4:
        tasks[0]['hours_needed'] = 0.75
    elif slot == 6:
        rev = list(reversed([task['due_date'] for task in tasks]))
        for task, date in zip(tasks, rev):
            task['due_date'] = date
    elif slot == 8:
        tasks[1]['hours_needed'] = tasks[0]['hours_needed']
    text = document(slot, office, staff, tasks, cues, route_word(index))
    facts = {'staff': staff, 'tasks': tasks}
    assert_row(text, facts, cues)
    return {
        'id': f'v-t1170-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    rows = [build_row(args.seed, index) for index in range(args.per_task)]
    folded = [' '.join(row['input'].lower().split()) for row in rows]
    if len(set(folded)) != len(rows) or len({row['id'] for row in rows}) != len(rows):
        sys.stderr.write('duplicate row\n')
        sys.exit(1)
    if len(rows) >= 2:
        counts = {}
        priorities = set()
        for row in rows:
            key = squash(row['input'])
            counts[key] = counts.get(key, 0) + 1
            for task in row['facts']['tasks']:
                priorities.add(task['priority'])
        if max(counts.values()) > len(rows) // 2:
            sys.stderr.write('template variety\n')
            sys.exit(1)
        if len(priorities) < 2:
            sys.stderr.write('priority variety\n')
            sys.exit(1)
    for row in rows:
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main()
