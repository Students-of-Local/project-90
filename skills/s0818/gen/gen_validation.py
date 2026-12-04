import argparse
import hashlib
import json
import sys

SAMPLE = 818

CLINICS = [
    'Cedar Ridge Veterinary',
    'Lantern Pet Hospital',
    'Quarry Road Animal Care',
    'Willow Bend Clinic',
    'Northfield Animal Office',
    'Brookside Pet Practice',
    'Pine Hollow Hospital',
    'Stonebridge Animal Clinic',
    'Lowland Veterinary Office',
    'Fairmeadow Pet Hospital',
    'Red Maple Veterinary',
    'Silverpoint Animal Office',
]
STAFF = [
    'Priya Shah',
    'Owen Briggs',
    'Lydia Voss',
    'Marco Trent',
    'Elise Navarro',
    'John Abebe',
    'Carla Mendes',
    'Peter Okada',
    'Sophie Lind',
    'Aaron Weiss',
    'Diana Crowe',
    'Malik Ferris',
]
CLIENTS = [
    'Mara Ellison',
    'Cole Brennan',
    'Helen Cho',
    'Ruth Pell',
    'Andre Solomon',
    'Claire Duval',
    'Jonah Peck',
    'Nina Feldman',
    'Esther Lang',
    'Victor Almanza',
    'Hugh Daley',
    'Lena Ortiz',
    'Grant Iverson',
    'Naomi Brooks',
    'Felix Adler',
    'Paige Moreau',
    'Simon Kerr',
    'Adele Fontana',
    'Rowan Blake',
    'Teresa Nguyen',
    'Miles Cantrell',
    'Joelle Harper',
    'Calvin Driscoll',
    'Willa Santoro',
    'Derek Holm',
    'Iris Bellamy',
    'Nolan Greer',
    'Sasha Petrov',
    'Harriet Boone',
    'Edwin Yarrow',
]
PATIENTS = [
    'Moth', 'Pebble', 'Cinder', 'Bramble', 'Noodle', 'Tansy', 'Hopper', 'Quill',
    'Marlow', 'Sable', 'Pippin', 'Dusty', 'Otter', 'Lumen', 'Thistle', 'Pocket',
    'Haze', 'Fable', 'Cricket', 'Walnut', 'Sorrel', 'Badger', 'Poppy', 'Glimmer',
    'Nimbus', 'Plover', 'Barley', 'Cosmo', 'Tilda', 'Rufus',
]
STATUSES = ['booked', 'completed', 'cancelled']
METHODS = ['card', 'cash', 'check', 'invoice']
STATUS_CUES = {
    'booked': ['booked', 'scheduled'],
    'completed': ['completed', 'seen'],
    'cancelled': ['cancelled', 'canceled'],
}
METHOD_CUES = {
    'card': ['card', 'visa', 'mastercard'],
    'cash': ['cash'],
    'check': ['check', 'cheque'],
    'invoice': ['invoice', 'billed'],
}
ALL_CUES = set()
for _group in (STATUS_CUES, METHOD_CUES):
    for _opts in _group.values():
        ALL_CUES.update(_opts)

OPENERS = [
    '{clinic}\nFront desk daybook\nThe counter spent the opening hour scheduling appointments for animals already expected today.\nDuty lead {staff} kept the pencil on the paper copy.',
    '{clinic}\nReceipt batch\nThis packet is the record of accepting payments from clients at discharge.\n{staff} counted the drawer before writing these lines.',
    '{clinic}\nMonthly budgeting worksheet\n{staff} prepared this page so budgeting for supplies and wages stays in one place.',
    '{clinic}\nChart room note\n{staff} spent the afternoon maintaining business records for the active client folders.',
    '{clinic}\nEnd of day packet\n{staff} pulled this together so the office can perform administrative or business management tasks without a second pass.\nVisit lines put the margin word first, then the owner, then the animal, then the day.\nDrawer lines put the tender word first, then the sum, then the payer.',
    '{clinic}\nNote to the bookkeeper\n{staff} wrote this so the back office can post the day without guessing.\nScheduling of visits and intake of money are both on this page.',
    '{clinic}\nBoard packet excerpt\nThe practice meeting needs the month money picture before the visit list.\nPrepared by {staff}.',
    '{clinic}\nTranscribed desk slips\n{staff} copied the loose slips into the permanent book after lunch.\nVisit register columns are the day, the animal, the owner, and the margin word.\nDrawer register columns are the payer, the sum, and the tender word.',
    '{clinic}\nClient folder update\n{staff} updated the folders and left this summary on the spike.',
    '{clinic}\nSaturday coverage log\n{staff} covered the desk alone and wrote everything in one log.',
]
CLOSERS = [
    'The daybook goes back on the nail by the exam hallway.',
    'The batch stays in the locked drawer until the deposit run.',
    'The worksheet returns to the finance folder after review.',
    'Folders return to the chart room shelf in owner order.',
    'The clip hangs on the office door for the morning crew.',
    'The bookkeeper can post from this note without a second call.',
    'The excerpt is the page the meeting will actually use.',
    'The loose slips can be tossed once this copy is read for names.',
    'The spike note stays with the folder until the next visit.',
    'The log stays on the desk for the weekday crew.',
]
PARAS = [
    'Rooms were set before opening. The east exam holds wellness visits and the quiet room stays free for a drop-off. Towels, gauze, and saline sit on the counter cart. Early arrivals wait in the side run until the doctor is free.',
    'The deposit bag is open on the counter until the bank run. Each slip is initialed in the corner and then clipped to the bag. Loose coins go in the cup, not the bag. The bag leaves with the afternoon closer.',
    'Read the reserve first and the consumed figure second when the sheet is reviewed. Do not recopy the figures into the margin. The sheet lives in the finance folder between reviews.',
    'Folders are filed by the owner surname. The chart note stays on the left and the ledger note stays on the right. Return each folder to the shelf before the next pull.',
    'Leave the clip on the office door so the morning crew can start from it. Lights in the treatment area stay off overnight. The side gate is latched.',
    'Post the visit lines and the drawer lines as written. Do not merge two owners onto one line. Ask the desk if a surname is hard to read, rather than guessing.',
    'The meeting will walk the money picture, then the visit list, then any open question. Print nothing extra. The excerpt itself is the handout.',
    'The loose slips were hard to read, so this book page replaces them. Keep the wording of each line. After the copy is read, the loose slips go into the recycle bin.',
    'The spike holds only the newest folder note. Older notes stay inside the folder. Use a blue tab for a current animal and a plain tab for one who has left the active shelf.',
    'The weekday crew should read this log before opening the book. Food bowls in the holding run were washed at midday. The alarm is set at close.',
]
APPT_FRAMES = [
    'The daybook shows {date} for {patient}, whose owner is {client}, and the margin says {cue}.',
    '{client} is down for {patient} on {date} with the visit marked {cue}.',
    'Animal {patient} comes ahead of the date {date}, then the owner {client}, and the flag {cue}.',
    'Margin {cue} sits beside the date {date}, the animal {patient}, and the owner {client}.',
    '{cue}    {client}    {patient}    {date}',
    '{patient} belongs to {client}; the day is {date}; the book says {cue}.',
    'Wrote the owner {client} under the animal {patient}, dated the line {date}, and added {cue}.',
    '{date}    {patient}    {client}    {cue}',
    'The mark on file is {cue} for {client} regarding {patient} dated {date}.',
    'Line order is the date {date}, then {cue}, then {patient}, then {client}.',
]
PAY_FRAMES = [
    'Drawer entry {money} from {client}, tender word {cue}.',
    '{client} entry {money}, recorded as {cue}.',
    'Posted {money} to {client} under the tender {cue}.',
    'Tender {cue} applies to {client} for {money}.',
    '{cue}    {money}    {client}',
    'Payer {client} entry {money} with tender {cue}.',
    'Accepted {money} from {client} using {cue}.',
    '{client}    {money}    {cue}',
    'The slip shows {cue} first and {money} next for {client}.',
    '{client} entry {money}, tender column {cue}.',
]
BUDGET_FRAMES = [
    'The appropriation for the month is {alloc} and the amount already consumed is {spent}.',
    'They set aside {alloc} for the period, and the books show {spent} used.',
    'Budget control total reserved {alloc}, while outlays have reached {spent}.',
    'The green line reads {alloc} and the consumed line reads {spent}.',
    'Operations were given {alloc} to work with, and {spent} has gone out the door.',
    'Reserved pool {alloc}. Running outlay {spent}.',
    'The figure the board reserved is {alloc}. The figure already drawn is {spent}.',
    'Allotment on the control sheet is {alloc}, with {spent} posted against it.',
    'This month reserve is {alloc} and movement against it is {spent}.',
    'Finance wrote {alloc} as the reserve and {spent} as what is already gone.',
]
ORDERS = [
    ['open', 'appts', 'note', 'pays', 'budget', 'close'],
    ['open', 'note', 'pays', 'appts', 'budget', 'close'],
    ['open', 'budget', 'note', 'pays', 'appts', 'close'],
    ['open', 'note', 'budget', 'appts', 'pays', 'close'],
    ['note', 'budget', 'open', 'pays', 'appts', 'close'],
    ['pays', 'open', 'note', 'budget', 'appts', 'close'],
    ['open', 'appts', 'pays', 'budget', 'note', 'close'],
    ['appts', 'note', 'open', 'budget', 'pays', 'close'],
    ['pays', 'budget', 'note', 'open', 'appts', 'close'],
    ['budget', 'note', 'pays', 'appts', 'close', 'open'],
]
PLAN = [
    (2, 2, 'plain'),
    (3, 1, 'plain'),
    (2, 2, 'over'),
    (2, 2, 'refund'),
    (3, 2, 'plain'),
    (2, 1, 'same_owner'),
    (3, 3, 'tight'),
    (2, 2, 'outside'),
    (2, 1, 'light'),
    (3, 3, 'large'),
]
COVERAGE = (
    'scheduling appointments',
    'accepting payments from clients',
    'budgeting',
    'maintaining business records',
    'perform administrative or business management tasks',
)


def digest_int(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest(), 'big')


def digest_hex(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()


class Picker:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def take(self):
        value = digest_int(self.seed, self.n)
        self.n += 1
        return value

    def integer(self, lo, hi):
        return lo + self.take() % (hi - lo + 1)

    def pick(self, options):
        return options[self.take() % len(options)]

    def shuffle(self, options):
        items = list(options)
        for i in range(len(items) - 1, 0, -1):
            j = self.take() % (i + 1)
            items[i], items[j] = items[j], items[i]
        return items


def format_money(cents):
    sign = '-' if cents < 0 else ''
    whole, frac = divmod(abs(int(cents)), 100)
    return '${0}{1:,}.{2:02d}'.format(sign, whole, frac)


def cents_to_number(cents):
    sign = '-' if cents < 0 else ''
    whole, frac = divmod(abs(int(cents)), 100)
    if frac == 0:
        return int('{0}{1}'.format(sign, whole))
    text = '{0}{1}.{2:02d}'.format(sign, whole, frac)
    if text.endswith('0'):
        text = text[:-1]
    return json.loads(text)


def phrase_in(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ''
        after_i = i + len(phrase)
        after = text[after_i] if after_i < len(text) else ''
        if not before.isalpha() and not after.isalpha():
            return True
        start = i + 1


def alpha_tokens(text):
    words = []
    buf = []
    for ch in text:
        if ch.isalpha():
            buf.append(ch)
        elif buf:
            words.append(''.join(buf))
            buf = []
    if buf:
        words.append(''.join(buf))
    return words


def fold_wording(text):
    out = []
    prev_space = False
    in_digit = False
    for ch in text:
        if ch.isdigit():
            if not in_digit:
                out.append('0')
                in_digit = True
            prev_space = False
            continue
        in_digit = False
        if ch.isspace():
            if not prev_space:
                out.append(' ')
                prev_space = True
            continue
        prev_space = False
        out.append(ch)
    return ''.join(out).strip()


def fold_input(text):
    return ' '.join(text.lower().split())


def id_ok(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    return all(ch.isalnum() or ch == '-' for ch in rest)


def reserve_fresh(rng, lo, hi, used):
    for _ in range(120):
        value = rng.integer(lo, hi)
        if value != 0 and value not in used and -value not in used:
            used.add(value)
            return value
    raise RuntimeError('fresh cents')


def reserve_bump(value, used, step):
    while value == 0 or value in used or -value in used:
        value += step
    used.add(value)
    return value


def pick_names(rng, pool, count, blocked):
    chosen = []
    tries = 0
    while len(chosen) < count:
        tries += 1
        if tries > 800:
            raise RuntimeError('names')
        name = rng.pick(pool)
        if name in chosen:
            continue
        words = set(name.split())
        if words & blocked:
            continue
        chosen.append(name)
        blocked |= words
    return chosen


def render(kind, clinic, staff, appts, pays, alloc_s, spent_s):
    chunks = {
        'open': OPENERS[kind].format(clinic=clinic, staff=staff),
        'close': CLOSERS[kind],
        'note': PARAS[kind],
        'appts': '\n'.join(APPT_FRAMES[kind].format(**item) for item in appts),
        'pays': '\n'.join(PAY_FRAMES[kind].format(**item) for item in pays),
        'budget': BUDGET_FRAMES[kind].format(alloc=alloc_s, spent=spent_s),
    }
    return '\n'.join(chunks[name] for name in ORDERS[kind]) + '\n'


def validate_facts(facts):
    if list(facts) != ['clinic_name', 'appointments', 'payments', 'budget']:
        raise RuntimeError('fact keys')
    clinic = facts['clinic_name']
    if not isinstance(clinic, str) or clinic.strip() == '':
        raise RuntimeError('clinic')
    appointments = facts['appointments']
    payments = facts['payments']
    if not isinstance(appointments, list) or not appointments:
        raise RuntimeError('appts')
    if not isinstance(payments, list) or not payments:
        raise RuntimeError('pays')
    for appt in appointments:
        if list(appt) != ['client', 'patient', 'date', 'status']:
            raise RuntimeError('appt keys')
        for key in ('client', 'patient', 'date'):
            if not isinstance(appt[key], str) or appt[key].strip() == '':
                raise RuntimeError('appt str')
        if appt['status'] not in STATUSES:
            raise RuntimeError('status')
        parts = appt['date'].split('-')
        if len(parts) != 3 or not all(part.isdigit() for part in parts):
            raise RuntimeError('date')
        if len(parts[0]) != 4 or len(parts[1]) != 2 or len(parts[2]) != 2:
            raise RuntimeError('date width')
    for pay in payments:
        if list(pay) != ['client', 'amount', 'method']:
            raise RuntimeError('pay keys')
        if not isinstance(pay['client'], str) or pay['client'].strip() == '':
            raise RuntimeError('payer')
        amount = pay['amount']
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            raise RuntimeError('amount')
        if pay['method'] not in METHODS:
            raise RuntimeError('method')
    budget = facts['budget']
    if list(budget) != ['allocated', 'spent']:
        raise RuntimeError('budget keys')
    for key in ('allocated', 'spent'):
        value = budget[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise RuntimeError('budget num')


def check_row(text, facts, appt_view, pay_view, alloc_s, spent_s, cue_order):
    validate_facts(facts)
    if not phrase_in(text, facts['clinic_name']):
        raise RuntimeError('clinic missing')
    for appt in appt_view:
        for key in ('client', 'patient', 'date', 'cue'):
            if not phrase_in(text, appt[key]):
                raise RuntimeError('appt missing')
    for pay in pay_view:
        if not phrase_in(text, pay['client']) or not phrase_in(text, pay['cue']):
            raise RuntimeError('pay missing')
        if text.count(pay['money']) != 1:
            raise RuntimeError('money count')
    if text.count(alloc_s) != 1 or text.count(spent_s) != 1:
        raise RuntimeError('budget count')
    residual = text
    tokens = [alloc_s, spent_s] + [pay['money'] for pay in pay_view]
    tokens.extend(appt['date'] for appt in appt_view)
    for token in sorted(tokens, key=len, reverse=True):
        residual = residual.replace(token, ' ')
    if any(ch.isdigit() for ch in residual):
        raise RuntimeError('extra digits')
    found = [tok for tok in alpha_tokens(text) if tok in ALL_CUES]
    if found != cue_order:
        raise RuntimeError('cues')


def build_row(seed, index, clinic, staff, kind, status_offset, method_offset):
    rng = Picker(seed, 1000 + index * 80)
    n_appt, n_pay, feature = PLAN[index % 10]
    if feature == 'same_owner' and n_appt != 2:
        raise RuntimeError('plan')
    blocked = set(clinic.split()) | set(staff.split())
    owner_count = 1 if feature == 'same_owner' else n_appt
    outside_count = 1 if feature == 'outside' else 0
    owners = pick_names(rng, CLIENTS, owner_count, blocked)
    outsiders = pick_names(rng, CLIENTS, outside_count, blocked)
    patients = pick_names(rng, PATIENTS, n_appt, blocked)
    dates = []
    used_dates = set()
    shared_date = None
    if feature == 'same_owner':
        month = rng.integer(1, 12)
        day = rng.integer(1, 28)
        shared_date = '2026-{0:02d}-{1:02d}'.format(month, day)
        used_dates.add(shared_date)
    for j in range(n_appt):
        if feature == 'same_owner' and j < 2:
            dates.append(shared_date)
            continue
        placed = False
        for _ in range(60):
            month = rng.integer(1, 12)
            day = rng.integer(1, 28)
            iso = '2026-{0:02d}-{1:02d}'.format(month, day)
            if iso not in used_dates:
                used_dates.add(iso)
                dates.append(iso)
                placed = True
                break
        if not placed:
            raise RuntimeError('date')
    appt_facts = []
    appt_view = []
    for j in range(n_appt):
        status = STATUSES[(status_offset + index + j) % 3]
        cue = rng.pick(STATUS_CUES[status])
        client = owners[0] if feature == 'same_owner' else owners[j]
        appt_facts.append({
            'client': client,
            'patient': patients[j],
            'date': dates[j],
            'status': status,
        })
        appt_view.append({
            'client': client,
            'patient': patients[j],
            'date': dates[j],
            'cue': cue,
        })
    used_cents = set()
    pay_cents = []
    for j in range(n_pay):
        if feature == 'refund' and j == 0:
            cents = -rng.integer(800, 7500)
            step = -137
        elif feature == 'large':
            cents = rng.integer(125000, 480000)
            step = 137
        elif feature == 'light':
            cents = rng.integer(500, 1999)
            step = 137
        else:
            cents = rng.integer(2000, 85000)
            step = 137
        pay_cents.append(reserve_bump(cents, used_cents, step))
    allocated = reserve_fresh(rng, 800000, 5000000, used_cents)
    if feature == 'over':
        spent = reserve_bump(allocated + rng.integer(5000, 250000), used_cents, 137)
    elif feature == 'tight':
        spent = None
        for _ in range(50):
            cand = allocated - rng.integer(100, 950)
            if cand > 0 and cand not in used_cents and -cand not in used_cents:
                used_cents.add(cand)
                spent = cand
                break
        if spent is None:
            raise RuntimeError('tight')
    elif feature == 'light':
        spent = reserve_bump(max(2500, allocated // 15), used_cents, 137)
        if spent >= allocated:
            raise RuntimeError('light')
    else:
        spent = None
        for _ in range(60):
            cand = allocated * rng.integer(25, 80) // 100
            if 0 < cand < allocated and cand not in used_cents and -cand not in used_cents:
                used_cents.add(cand)
                spent = cand
                break
        if spent is None:
            raise RuntimeError('spent')
    pay_facts = []
    pay_view = []
    for j in range(n_pay):
        method = METHODS[(method_offset + index + j) % 4]
        cue = rng.pick(METHOD_CUES[method])
        if feature == 'outside' and j == 0:
            client = outsiders[0]
        else:
            client = owners[j % len(owners)]
        money = format_money(pay_cents[j])
        pay_facts.append({
            'client': client,
            'amount': cents_to_number(pay_cents[j]),
            'method': method,
        })
        pay_view.append({'client': client, 'money': money, 'cue': cue})
    alloc_s = format_money(allocated)
    spent_s = format_money(spent)
    facts = {
        'clinic_name': clinic,
        'appointments': appt_facts,
        'payments': pay_facts,
        'budget': {
            'allocated': cents_to_number(allocated),
            'spent': cents_to_number(spent),
        },
    }
    text = render(kind, clinic, staff, appt_view, pay_view, alloc_s, spent_s)
    cue_order = []
    for part in ORDERS[kind]:
        if part == 'appts':
            cue_order.extend(item['cue'] for item in appt_view)
        elif part == 'pays':
            cue_order.extend(item['cue'] for item in pay_view)
    check_row(text, facts, appt_view, pay_view, alloc_s, spent_s, cue_order)
    ident = 'v-s818-{0:02d}-{1}'.format(index, digest_hex(seed, 8000 + index)[:6])
    return {
        'id': ident,
        'sample_no': SAMPLE,
        'input': text,
        'facts': facts,
    }


def generate(seed, per_task):
    status_offset = Picker(seed, 0).integer(0, 2)
    method_offset = Picker(seed, 1).integer(0, 3)
    top = Picker(seed, 10)
    clinics = top.shuffle(CLINICS)
    staff = top.shuffle(STAFF)
    kinds = top.shuffle(list(range(10)))
    rows = []
    for i in range(per_task):
        rows.append(build_row(
            seed,
            i,
            clinics[i % len(clinics)],
            staff[i % len(staff)],
            kinds[i % 10],
            status_offset,
            method_offset,
        ))
    if len(rows) != per_task:
        raise RuntimeError('count')
    ids = [row['id'] for row in rows]
    if len(set(ids)) != len(ids) or not all(id_ok(item) for item in ids):
        raise RuntimeError('ids')
    if any(row['sample_no'] != SAMPLE for row in rows):
        raise RuntimeError('sample')
    folded = [fold_input(row['input']) for row in rows]
    if len(set(folded)) != len(rows):
        raise RuntimeError('dup input')
    wording = {}
    for row in rows:
        key = fold_wording(row['input'])
        wording[key] = wording.get(key, 0) + 1
    if wording and max(wording.values()) > per_task / 2:
        raise RuntimeError('wording')
    if per_task >= 2:
        statuses = {appt['status'] for row in rows for appt in row['facts']['appointments']}
        methods = {pay['method'] for row in rows for pay in row['facts']['payments']}
        if len(statuses) < min(2, per_task) or len(methods) < min(2, per_task):
            raise RuntimeError('enums')
    if per_task >= 10:
        statuses = {appt['status'] for row in rows for appt in row['facts']['appointments']}
        methods = {pay['method'] for row in rows for pay in row['facts']['payments']}
        if statuses != set(STATUSES) or methods != set(METHODS):
            raise RuntimeError('full enums')
        blob = '\n'.join(row['input'] for row in rows)
        for phrase in COVERAGE:
            if phrase not in blob:
                raise RuntimeError('coverage')
        if not any(row['facts']['budget']['spent'] > row['facts']['budget']['allocated'] for row in rows):
            raise RuntimeError('over')
        if not any(pay['amount'] < 0 for row in rows for pay in row['facts']['payments']):
            raise RuntimeError('neg')
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + '\n')


if __name__ == '__main__':
    main()
