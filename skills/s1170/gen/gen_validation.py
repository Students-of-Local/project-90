import argparse
import datetime
import hashlib
import json

SAMPLE = 1170
SKILLS = ['data_entry', 'records', 'customer_desk', 'billing']
CUES = {
    'data_entry': ['data entry', 'keying'],
    'records': ['records', 'filing'],
    'customer_desk': ['front desk', 'customer calls'],
    'billing': ['billing', 'invoicing'],
}
DAY = {
    'none': 'no day off',
    'mon': 'off Mon',
    'tue': 'off Tue',
    'wed': 'off Wed',
    'thu': 'off Thu',
    'fri': 'off Fri',
}
OFFS = ['none', 'mon', 'tue', 'wed', 'thu', 'fri']
WD = ['mon', 'tue', 'wed', 'thu', 'fri']
FIRST = ['Helen', 'Marcus', 'Ruth', 'Samir', 'Ingrid', 'Caleb', 'Rosa', 'Felix', 'Amina', 'Jonah', 'Clara', 'Luis', 'Owen', 'Petra', 'Quinn', 'Sable', 'Theo', 'Una', 'Victor', 'Willa', 'Yusuf', 'Zara', 'Elena', 'Hugo', 'June', 'Kenji', 'Leah', 'Miles', 'Nora', 'Pavel', 'Rita', 'Seth', 'Tara', 'Ulric', 'Vera', 'Wes']
LAST = ['Cho', 'Adeyemi', 'Keller', 'Patel', 'Solberg', 'Nguyen', 'Delgado', 'Hartmann', 'Peck', 'Ostrowski', 'Romero', 'Blake', 'Kovacs', 'Harlow', 'Ortega', 'Marsh', 'Feldman', 'Lang', 'Brooks', 'Demir', 'Holt', 'Voss', 'Ibarra', 'Callahan', 'Mori', 'Fontana', 'Okonkwo', 'Duval', 'Shah', 'Berg', 'Ito', 'Costa', 'Nwosu', 'Paredes', 'Ellison', 'Krantz']
TEAMS = ['West Annex Correspondence', 'Permit Window', 'Member File Room', 'Tuition Counter', 'Switchboard Crew', 'Vendor Payables Desk', 'Transcript Window', 'Donation Desk', 'Badge Office', 'Policy Mail Desk', 'Hearing Schedule Desk', 'Supply Requisition Desk']
TITLES = {
    'data_entry': ['Address correction stack', 'Coupon pile', 'Enrollment cards', 'Survey responses', 'Warranty cards', 'Timesheet images', 'Applicant forms', 'Change-of-address forms'],
    'records': ['Closed-file move', 'Cabinet index', 'Retention list', 'Personnel folders', 'Archive labels', 'Case jacket purge', 'Intake log tidy', 'Audit folder check'],
    'customer_desk': ['Lobby greeter block', 'Callback round', 'Complaint line cover', 'Appointment confirmations', 'Voicemail pile', 'Counter cover', 'Service inbox watch', 'Walk-up queue'],
    'billing': ['Overdue letter run', 'Refund match', 'Statement print', 'Credit memo check', 'Payment match', 'Late-fee review', 'Deposit coding', 'Renewal notices'],
}
REASONS = ['staff training', 'building maintenance', 'the public holiday', 'a fire-safety shutdown', 'an all-hands offsite', 'a power cutoff', 'carpet replacement', 'a paint crew on the floor']
DUE_OPTS = [0, 1, 2, 3, 4, 7, 8, 9, 10, 11]
NL = chr(10)


def digest_for(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed, row):
        self.seed = str(seed)
        self.row = row
        self.k = 0

    def n(self, m):
        digest = digest_for(self.seed, self.row * 100000 + self.k)
        self.k += 1
        return int.from_bytes(digest[:8], 'big') % m


def skills_for(i, n_staff, n_tasks):
    start = i % 4
    if i % 10 == 4:
        main = SKILLS[start]
        other = SKILLS[(start + 1) % 4]
        staff_sk = [main if s % 2 == 0 else other for s in range(n_staff)]
        staff_sk[0] = main
        return staff_sk, [main] * n_tasks
    k = 4 if i % 10 in (1, 6) else 2 + (i % 3)
    if k > n_staff:
        k = n_staff
    chosen = [SKILLS[(start + j) % 4] for j in range(k)]
    return [chosen[s % k] for s in range(n_staff)], [chosen[t % k] for t in range(n_tasks)]


def pick_name(b, used):
    for _ in range(60):
        name = FIRST[b.n(len(FIRST))] + ' ' + LAST[b.n(len(LAST))]
        if name not in used:
            used.add(name)
            return name
    raise RuntimeError('names')


def pick_title(b, skill, used):
    pool = TITLES[skill]
    for _ in range(24):
        title = pool[b.n(len(pool))]
        if title not in used:
            used.add(title)
            return title
    raise RuntimeError('titles')


def due_offset(i, t, closed_off, b):
    if i % 10 == 2 and t == 0:
        return closed_off
    if i % 10 == 3 and t in (0, 1):
        return 0
    if i % 10 == 5 and t in (0, 1):
        return 4
    if i % 10 == 8:
        return [7, 8, 9, 10, 11][t % 5]
    return DUE_OPTS[(i * 3 + t + b.n(10)) % 10]


def assemble(b, i):
    ws = datetime.date(2026, 1, 5) + datetime.timedelta(days=7 * b.n(48))
    closed_off = [0, 4, 2, 1, 3, 0, 4, 2, 1, 3][i % 10]
    closed = ws + datetime.timedelta(days=closed_off)
    n_staff = [3, 6, 4, 5, 3, 4, 6, 4, 5, 3][i % 10]
    n_tasks = [4, 8, 5, 6, 4, 7, 4, 8, 5, 6][i % 10]
    staff_sk, task_sk = skills_for(i, n_staff, n_tasks)
    team = TEAMS[(i + b.n(len(TEAMS))) % len(TEAMS)]
    used = set()
    staff = []
    for s in range(n_staff):
        off = 'none' if i % 10 == 6 else OFFS[(i * 2 + s) % 6]
        staff.append({
            'name': pick_name(b, used),
            'skill': staff_sk[s],
            'hours_per_day': 2 + b.n(7),
            'day_off': off,
        })
    if i % 10 == 2:
        staff[0]['day_off'] = WD[closed_off]
    if i % 10 == 0:
        staff[0]['hours_per_day'] = 8
    if i % 10 == 1:
        staff[2]['hours_per_day'] = 2
    used_titles = set()
    tasks = []
    forced = False
    solo = staff[2]['skill'] if i % 10 == 1 else None
    for t in range(n_tasks):
        sk = task_sk[t]
        if i % 10 == 7:
            hours = 18 + b.n(13)
        elif i % 10 == 0 and t == 0:
            hours = 1
        elif solo is not None and sk == solo and not forced:
            hours = 30
            forced = True
        else:
            hours = 2 + b.n(14)
        due = ws + datetime.timedelta(days=due_offset(i, t, closed_off, b))
        tasks.append({
            'task_name': pick_title(b, sk, used_titles),
            'skill': sk,
            'hours': hours,
            'due_date': due.isoformat(),
        })
    return {
        'team_name': team,
        'week_start': ws.isoformat(),
        'closed_date': closed.isoformat(),
        'staff': staff,
        'tasks': tasks,
    }


def verbalize(b, facts):
    staff = []
    for s in facts['staff']:
        staff.append({
            'name': s['name'],
            'cue': CUES[s['skill']][b.n(2)],
            'hours_per_day': s['hours_per_day'],
            'off': DAY[s['day_off']],
        })
    tasks = []
    for t in facts['tasks']:
        tasks.append({
            'task_name': t['task_name'],
            'cue': CUES[t['skill']][b.n(2)],
            'hours': t['hours'],
            'due_date': t['due_date'],
        })
    return staff, tasks, REASONS[b.n(len(REASONS))]


def lay_email(f, staff, tasks, reason, b):
    lines = [
        'Mailbox clip for the supervisor of ' + f['team_name'],
        'Packet id ' + str(7000 + b.n(2000)),
        'The weekly grid has not been drawn, and no duty assignments have been issued.',
        'Prepare and issue the work schedules, the deadlines, and the duty assignments for office or administrative staff.',
        '',
        'Facilities note',
        'The Monday that opens the schedule week is ' + f['week_start'] + '.',
        'The whole office is shut on ' + f['closed_date'] + ' because of ' + reason + '. That closure is only for this week.',
        '',
        'Timekeeping note, names in roster order. The first person is roster number 1.',
    ]
    for i, s in enumerate(staff, 1):
        lines.append(
            'Roster number ' + str(i) + ' is ' + s['name'] + ', who covers ' + s['cue']
            + ' and is booked ' + str(s['hours_per_day']) + ' hours on each working day. Pattern: ' + s['off'] + '.'
        )
    lines.append('')
    lines.append('Queue from the departments, in the order the slips were logged. Slip 1 is queue number 1.')
    for i, t in enumerate(tasks, 1):
        lines.append(
            'Queue number ' + str(i) + ' is ' + t['task_name'] + '. It needs ' + t['cue']
            + ' and the slip lists ' + str(t['hours']) + ' hours. The requester date printed on the slip is ' + t['due_date'] + '.'
        )
    lines.append('Send the issued schedule to the office staff before that Monday. Requester dates are not the deadlines you still have to set.')
    return NL.join(lines)


def lay_fax(f, staff, tasks, reason, b):
    lines = [
        'INCOMING FAX, work orders ahead of the staffing sheet',
        'Cover desk: ' + f['team_name'],
        'Transmission ' + str(7100 + b.n(2000)),
        'Do not file this as an issued schedule. Duty assignments are still open.',
        'Using the orders and the sheet, prepare work schedules and issue the deadlines and the duty assignments for office or administrative staff.',
        '',
        'Orders, keep the printed order',
    ]
    for i, t in enumerate(tasks, 1):
        lines.append('Order ' + str(i) + ' of the queue')
        lines.append('Job title on the form: ' + t['task_name'])
        lines.append('Kind of work checked: ' + t['cue'])
        lines.append('Effort box shows ' + str(t['hours']) + ' hours')
        lines.append('Date the requester wrote: ' + t['due_date'])
        lines.append('')
    lines.append('Sticker from the building office')
    lines.append(f['team_name'] + ' starts the week on Monday ' + f['week_start'] + '.')
    lines.append('Closed stamp ' + f['closed_date'] + ' for ' + reason + '. The floor is dark that day.')
    lines.append('')
    lines.append('Staffing sheet clipped behind the orders. Top row is roster number 1.')
    for i, s in enumerate(staff, 1):
        lines.append('Sheet row ' + str(i))
        lines.append('Employee: ' + s['name'])
        lines.append('Works in: ' + s['cue'])
        lines.append('Each working day runs ' + str(s['hours_per_day']) + ' hours')
        lines.append('Repeating absence: ' + s['off'])
        lines.append('')
    lines.append('Return the issued packet to the administrative staff. Nothing on this fax assigns a person to a job.')
    return NL.join(lines)


def lay_minutes(f, staff, tasks, reason, b):
    lines = [
        'Minutes, supervisors huddle, ' + f['team_name'],
        'File mark ' + str(7200 + b.n(2000)),
        'The coffee urn was empty and the printer on the second floor is still down.',
        'No work schedule was adopted in the room. Deadlines and duty assignments were left for the supervisor to prepare and issue.',
        '',
        'The Monday of the schedule week, read aloud, is ' + f['week_start'] + '.',
        'Facilities said the office is closed ' + f['closed_date'] + ' for ' + reason + '. The closure does not repeat next week.',
        '',
        'Roster read into the minutes in listed order. First name called is roster number 1.',
    ]
    for i, s in enumerate(staff, 1):
        lines.append(
            'Called as roster number ' + str(i) + ': ' + s['name']
            + ' covers ' + s['cue'] + ', works ' + str(s['hours_per_day'])
            + ' hours each working day, and has ' + s['off'] + '.'
        )
    lines.append('')
    lines.append('Work still sitting in the inbox, read in queue order.')
    for i, t in enumerate(tasks, 1):
        lines.append(
            'Heard as queue number ' + str(i) + ': ' + t['task_name']
            + ', which is ' + t['cue'] + ' work taking ' + str(t['hours'])
            + ' hours, requester date ' + t['due_date'] + '.'
        )
    lines.append('Motion carried: the supervisor will prepare and issue the work schedules, the deadlines, and the duty assignments for office or administrative staff after the huddle.')
    lines.append('The requester dates stay in the notes. Finish dates were not voted.')
    return NL.join(lines)


def lay_export(f, staff, tasks, reason, b):
    lines = [
        'Timekeeping export plus open-request export',
        'Unit header: ' + f['team_name'],
        'Extract ' + str(7300 + b.n(2000)),
        'Codebook. A semicolon separates fields. The skill phrase is the words the person or the job actually uses.',
        'Staff columns: roster number; name; skill phrase; daily hours; absence phrase.',
        'Request columns: queue number; job title; skill phrase; hours of effort; requester date.',
        'This extract is source material. It is not an issued work schedule.',
        'Prepare and issue work schedules, deadlines, and duty assignments for office or administrative staff from these two extracts.',
        '',
        'Week anchor. The Monday in the payroll calendar is ' + f['week_start'] + '.',
        'Building column says the office is closed ' + f['closed_date'] + ' for ' + reason + '.',
        '',
        'STAFF_EXTRACT',
    ]
    for i, s in enumerate(staff, 1):
        lines.append(
            str(i) + '; ' + s['name'] + '; ' + s['cue'] + '; ' + str(s['hours_per_day']) + ' hours; ' + s['off']
        )
    lines.append('')
    lines.append('REQUEST_EXTRACT')
    for i, t in enumerate(tasks, 1):
        lines.append(
            str(i) + '; ' + t['task_name'] + '; ' + t['cue'] + '; ' + str(t['hours']) + ' hours; ' + t['due_date']
        )
    lines.append('')
    lines.append('Row 1 of STAFF_EXTRACT is roster number 1. Row 1 of REQUEST_EXTRACT is queue number 1.')
    lines.append('Hand the issued copy to the administrative staff. A blank cell is not an assignment.')
    return NL.join(lines)


def lay_binder(f, staff, tasks, reason, b):
    lines = [
        'Binder transmittal for ' + f['team_name'],
        'Tab set ' + str(7400 + b.n(2000)),
        'Tabs are loose. The duty board insert is a blank card.',
        'Please prepare the work schedules and then issue the deadlines and the duty assignments for office or administrative staff.',
        '',
        'Tab C, closure',
        'Week begins Monday ' + f['week_start'] + ' for ' + f['team_name'] + '.',
        'Single closed weekday this week: ' + f['closed_date'] + ', reason ' + reason + '.',
        '',
        'Tab Q, work queue, top slip is queue number 1',
    ]
    for i, t in enumerate(tasks, 1):
        lines.append(
            'Queue number ' + str(i) + '. Title ' + t['task_name']
            + '. Skill phrase on the slip is ' + t['cue']
            + '. Logged as ' + str(t['hours']) + ' hours. Requester wrote ' + t['due_date'] + '.'
        )
    lines.append('')
    lines.append('Tab R, roster, top card is roster number 1')
    for i, s in enumerate(staff, 1):
        lines.append(
            'Roster number ' + str(i) + '. ' + s['name']
            + ' - phrase ' + s['cue']
            + ' - ' + str(s['hours_per_day']) + ' hours in a working day - ' + s['off'] + '.'
        )
    lines.append('Issue the result to the administrative staff. Tab C is the only closure.')
    return NL.join(lines)


def lay_board(f, staff, tasks, reason, b):
    lines = [
        'Whiteboard photo, ' + f['team_name'] + ', before anyone is assigned',
        'Photo ' + str(7500 + b.n(2000)),
        'The grid across the top is empty: Mon blank, Tue blank, Wed blank, Thu blank, Fri blank.',
        'Someone wrote underneath: prepare and issue the work schedules, deadlines, and duty assignments for office or administrative staff.',
        '',
        'Corner box: Monday of this board is ' + f['week_start'] + '.',
        'Crossed circle on ' + f['closed_date'] + ' (' + reason + '). The office does not staff that date.',
        '',
        'Left column, people, read top to bottom. Top is roster number 1.',
    ]
    for i, s in enumerate(staff, 1):
        lines.append(
            'Roster number ' + str(i) + ' / ' + s['name'] + ' / ' + s['cue'] + ' / '
            + str(s['hours_per_day']) + ' hours / ' + s['off']
        )
    lines.append('')
    lines.append('Right column, jobs not yet handed out. Top is queue number 1.')
    for i, t in enumerate(tasks, 1):
        lines.append(
            'Queue number ' + str(i) + ' / ' + t['task_name'] + ' / ' + t['cue'] + ' / '
            + str(t['hours']) + ' hours / requester ' + t['due_date']
        )
    lines.append('Erase nothing. Copy this into the issued schedule for the office staff after you assign the work.')
    return NL.join(lines)


def lay_orders(f, staff, tasks, reason, b):
    lines = [
        'Routing slip',
        'To the supervisor, ' + f['team_name'],
        'Slip batch ' + str(7600 + b.n(2000)),
        'Action requested: prepare and issue work schedules, deadlines, and duty assignments for office or administrative staff.',
        'The jobs below are unassigned. The staffing cards do not name a job.',
        '',
        'Week card: Monday ' + f['week_start'] + '.',
        'Closure card: ' + f['closed_date'] + ' / ' + reason + ' / whole office.',
        '',
        'Job tickets in queue order',
    ]
    for i, t in enumerate(tasks, 1):
        lines.append('Ticket, queue number ' + str(i))
        lines.append('What it is called: ' + t['task_name'])
        lines.append('Who can do it, by phrase: ' + t['cue'])
        lines.append('Quoted length ' + str(t['hours']) + ' hours')
        lines.append('Requester date on the ticket: ' + t['due_date'])
        lines.append('Assigned to: (blank)')
        lines.append('')
    lines.append('Staffing cards in roster order. First card is roster number 1.')
    for i, s in enumerate(staff, 1):
        lines.append('Card, roster number ' + str(i))
        lines.append('Name printed: ' + s['name'])
        lines.append('Phrase printed: ' + s['cue'])
        lines.append('Daily length ' + str(s['hours_per_day']) + ' hours')
        lines.append('Absence printed: ' + s['off'])
        lines.append('')
    lines.append('Send the issued set back to the administrative staff.')
    return NL.join(lines)


def lay_inbox(f, staff, tasks, reason, b):
    lines = [
        'Shared inbox digest, ' + f['team_name'],
        'Digest ' + str(7700 + b.n(2000)),
        'Messages are in the order you should read the roster and then the queue.',
        'None of the senders assigned a duty. Prepare the work schedules and issue the deadlines and the duty assignments for office or administrative staff.',
        '',
        'From facilities',
        'Monday ' + f['week_start'] + ' opens the week at ' + f['team_name'] + '.',
        'We are closed ' + f['closed_date'] + ' for ' + reason + '. Please do not book that date.',
        '',
    ]
    for i, s in enumerate(staff, 1):
        lines.append('From timekeeping, roster number ' + str(i))
        lines.append(
            s['name'] + ' is roster number ' + str(i) + '. Coverage phrase: ' + s['cue']
            + '. Daily booking ' + str(s['hours_per_day']) + ' hours. Absence phrase: ' + s['off'] + '.'
        )
        lines.append('')
    for i, t in enumerate(tasks, 1):
        lines.append('From a requester, queue number ' + str(i))
        lines.append(
            'Please log ' + t['task_name'] + ' as queue number ' + str(i)
            + '. The work phrase is ' + t['cue'] + '. We estimate ' + str(t['hours'])
            + ' hours. Our date is ' + t['due_date'] + '.'
        )
        lines.append('')
    lines.append('End of digest. Issue one schedule to the office staff when the assignments are ready.')
    return NL.join(lines)


def lay_bulletin(f, staff, tasks, reason, b):
    lines = [
        'DRAFT BULLETIN, do not post',
        f['team_name'],
        'Draft ' + str(7800 + b.n(2000)),
        'The duty board on this page is blank so nobody treats it as issued.',
        'Mon: ____  Tue: ____  Wed: ____  Thu: ____  Fri: ____',
        'After you prepare the work schedules, issue them with the deadlines and the duty assignments for office or administrative staff.',
        '',
        'Source, week. Monday ' + f['week_start'] + ' is week start for ' + f['team_name'] + '.',
        'Source, closure. Closed ' + f['closed_date'] + ' on account of ' + reason + '.',
        '',
        'Source, people, roster order',
    ]
    for i, s in enumerate(staff, 1):
        lines.append(
            'Person at roster number ' + str(i) + ' - ' + s['name']
            + ' - covers ' + s['cue']
            + ' - ' + str(s['hours_per_day']) + ' hours a working day - ' + s['off'] + '.'
        )
    lines.append('')
    lines.append('Source, jobs, queue order')
    for i, t in enumerate(tasks, 1):
        lines.append(
            'Job at queue number ' + str(i) + ' - ' + t['task_name']
            + ' - phrase ' + t['cue']
            + ' - ' + str(t['hours']) + ' hours - requester date ' + t['due_date'] + '.'
        )
    lines.append('Post the issued bulletin for the administrative staff only after the blanks are filled from the sources.')
    return NL.join(lines)


def lay_invite(f, staff, tasks, reason, b):
    lines = [
        'Calendar draft, not sent',
        'Title: issue the week for ' + f['team_name'],
        'Hold id ' + str(7900 + b.n(2000)),
        'When: the Friday before Monday ' + f['week_start'] + ', so the work schedules go out before the week starts.',
        'The invite has no assignments on it.',
        'Purpose of the hold: prepare and issue the work schedules, the deadlines, and the duty assignments for office or administrative staff.',
        '',
        'Building constraint pasted into the invite: closed ' + f['closed_date'] + ' (' + reason + '). ' + f['team_name'] + ' is dark that day.',
        '',
        'Required people, in roster order. The first is roster number 1. Constraints are not assignments.',
    ]
    for i, s in enumerate(staff, 1):
        lines.append(
            'Roster number ' + str(i) + ': ' + s['name']
            + '; skill words ' + s['cue']
            + '; ' + str(s['hours_per_day']) + ' hours on a working day; ' + s['off'] + '.'
        )
    lines.append('')
    lines.append('Agenda items are the queue, in order. Item 1 is queue number 1. No owner is proposed.')
    for i, t in enumerate(tasks, 1):
        lines.append(
            'Queue number ' + str(i) + ': ' + t['task_name']
            + '; skill words ' + t['cue']
            + '; ' + str(t['hours']) + ' hours; requester date ' + t['due_date'] + '.'
        )
    lines.append('Decline the draft if you only needed a headcount. The administrative staff still need the issued schedule.')
    return NL.join(lines)


LAYOUTS = [lay_email, lay_fax, lay_minutes, lay_export, lay_binder, lay_board, lay_orders, lay_inbox, lay_bulletin, lay_invite]


def word_at(text, phrase):
    if not phrase or not phrase.strip():
        return False
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ''
        after_at = at + len(phrase)
        after = text[after_at] if after_at < len(text) else ''
        if not (before.isalnum() or before == '_') and not (after.isalnum() or after == '_'):
            return True
        start = at + 1


def num_at(text, value):
    token = str(value)
    start = 0
    while True:
        at = text.find(token, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ''
        after_at = at + len(token)
        after = text[after_at] if after_at < len(text) else ''
        if not before.isdigit() and not after.isdigit():
            return True
        start = at + 1


def covers(text, facts, staff, tasks):
    if not word_at(text, facts['team_name']):
        return False
    if not word_at(text, facts['week_start']) or not word_at(text, facts['closed_date']):
        return False
    for s in staff:
        if not (word_at(text, s['name']) and word_at(text, s['cue']) and word_at(text, s['off']) and num_at(text, s['hours_per_day'])):
            return False
    for t in tasks:
        if not (word_at(text, t['task_name']) and word_at(text, t['cue']) and word_at(text, t['due_date']) and num_at(text, t['hours'])):
            return False
    return True


def build_row(seed, i):
    b = Bag(seed, i)
    facts = assemble(b, i)
    staff, tasks, reason = verbalize(b, facts)
    text = LAYOUTS[i % 10](facts, staff, tasks, reason, b)
    if not covers(text, facts, staff, tasks):
        raise RuntimeError('row dropped a fact')
    return {
        'id': 'v-1170-' + f'{i:02d}',
        'sample_no': SAMPLE,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    seen = set()
    for i in range(args.per_task):
        row = build_row(args.seed, i)
        key = ' '.join(row['input'].lower().split())
        if key in seen:
            raise RuntimeError('duplicate input')
        seen.add(key)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
