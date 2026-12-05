import argparse
import hashlib
import json

NL = chr(10)
Q = chr(34)

KINDS = ['operating_rule', 'qualification_guideline', 'training_program', 'testing_program']
KCUES = {
    'operating_rule': ['operating rule', 'operating procedure'],
    'qualification_guideline': ['qualification guideline', 'qualification standard'],
    'training_program': ['training program', 'training curriculum'],
    'testing_program': ['testing program', 'proficiency test'],
}
ENDS = {
    'operating_rule': 'Operating Rules',
    'qualification_guideline': 'Qualification Guidelines',
    'training_program': 'Training Program',
    'testing_program': 'Testing Program',
}
CARRIERS = ['Ridgeline Freight', 'Harbor Valley Rail', 'Northgate Transit', 'Calloway Motor Lines',
            'Pinecrest Coach', 'Bluewater Barge', 'Summit Basin Railway', 'Edgemont Haulage',
            'Marlow Short Line', 'Tidewater Ferry', 'Copperfield Bus Lines', 'Larkspur Tank Lines']
SUBJECTS = ['Brake System', 'Yard Switching', 'Locomotive Engineer', 'Conductor', 'Hazmat Handling',
            'Motorcoach Driver', 'Tank Car', 'Track Maintenance', 'Dispatcher', 'Fatigue Management',
            'Signal Maintainer', 'Vessel Deck Crew', 'Control Room', 'Fleet Mechanic']
REVS = ['Rev 2', 'Rev. 4', 'Revision 3', 'Rev C', 'v2.1', 'Rev 7']

HOURS = [2, 4, 6, 8, 12, 16, 24, 32, 40]
FREQ = [3, 6, 12, 18, 24, 36, 48, 60]
TRIPS = [3, 5, 6, 10, 12, 20]
MILES = [1000, 1200, 1500, 2000]
QUESTIONS = [25, 40, 50, 60, 100, 1000, 1200]

TOPICS = {
    'operating_rule': [
        ('e', 'Crews must conduct a job briefing before each switching movement.',
         'Each crew lead holds a job briefing before every switching movement.', '', []),
        ('e', 'Personal electronic devices must be prohibited while a train is in motion.',
         'Crew members may not use personal electronic devices while equipment is moving.', '', []),
        ('h', 'Employees must receive at least {m} consecutive hours off duty after each tour of duty.',
         'Employees are given {c} consecutive hours off duty after each tour of duty.', '', HOURS),
        ('f', 'Handbrake and air brake inspections must be repeated every {f} months.',
         'Handbrake and air brake inspections are repeated every {g} months.',
         'Handbrake and air brake inspections are done at supervisor discretion.', []),
        ('hf', 'A fatigue management briefing of {m} hours must be delivered every {f} months.',
         'A fatigue management briefing of {c} hours is delivered every {g} months.',
         'A fatigue management briefing of {c} hours is delivered, with no repeat interval set.', HOURS),
        ('e', 'Rules must define the stop and protect procedure for a blocked crossing.',
         'Crews follow a stop and protect procedure when a crossing is blocked.', '', []),
        ('f', 'Radio communication checks must be repeated every {f} months.',
         'Radio communication checks are repeated every {g} months.',
         'Radio communication checks are run when a supervisor asks for them.', []),
    ],
    'qualification_guideline': [
        ('e', 'Guidelines must require a valid medical certificate for each candidate.',
         'Candidates must hold a valid medical certificate before assignment.', '', []),
        ('h', 'Candidates must complete at least {m} supervised trips before qualification.',
         'Candidates complete {c} supervised trips before qualification.', '', TRIPS),
        ('hf', 'Requalification of {m} hours must occur every {f} months.',
         'Requalification of {c} hours occurs every {g} months.',
         'Requalification of {c} hours is offered, with no repeat interval set.', HOURS),
        ('f', 'Driver vision and hearing screening must be repeated every {f} months.',
         'Driver vision and hearing screening is repeated every {g} months.',
         'Driver vision and hearing screening is arranged when a manager requests it.', []),
        ('e', 'Guidelines must set out a disqualification procedure for a failed drug or alcohol test.',
         'A failed drug or alcohol test removes the employee from safety duty under the disqualification procedure.', '', []),
        ('h', 'Candidates must log at least {m} hours of observed on-the-job performance.',
         'Candidates log {c} hours of observed on-the-job performance.', '', HOURS),
        ('h', 'Engineer candidates must operate at least {m} supervised track miles.',
         'Engineer candidates operate {c} supervised track miles.', '', MILES),
    ],
    'training_program': [
        ('hf', 'Engineers complete {m} hours of recertification training every {f} months.',
         'Engineers complete {c} hours of recertification training every {g} months.',
         'Engineers complete {c} hours of recertification training, with no repeat interval set.', HOURS),
        ('h', 'Initial classroom instruction must total at least {m} hours.',
         'Initial classroom instruction totals {c} hours.', '', HOURS),
        ('e', 'The curriculum must cover emergency evacuation procedures.',
         'Module 5 covers emergency evacuation procedures.', '', []),
        ('e', 'Trainees must be taught hazardous materials placarding rules.',
         'Trainees study placarding rules for hazardous materials in the cargo module.', '', []),
        ('f', 'Refresher courses must be offered every {f} months.',
         'Refresher courses are offered every {g} months.',
         'Refresher courses are offered when budget allows.', []),
        ('h', 'On-the-job training must include at least {m} hours of supervised practice.',
         'On-the-job training includes {c} hours of supervised practice.', '', HOURS),
        ('hf', 'Defensive operation drills of {m} hours must be repeated every {f} months.',
         'Defensive operation drills of {c} hours are repeated every {g} months.',
         'Defensive operation drills of {c} hours are held once, with no repeat interval set.', HOURS),
    ],
    'testing_program': [
        ('f', 'Brake systems must be tested at least every {f} months.',
         'Brake systems are tested every {g} months.',
         'Brake systems are tested as needed by the shop supervisor.', []),
        ('e', 'Test records must be retained and signed by the examiner.',
         'Each examiner signs and files the test record.', '', []),
        ('h', 'Written examinations must contain at least {m} questions.',
         'Written examinations contain {c} questions.', '', QUESTIONS),
        ('hf', 'Practical skills testing of {m} hours must be repeated every {f} months.',
         'Practical skills testing of {c} hours is repeated every {g} months.',
         'Practical skills testing of {c} hours is given once, with no repeat interval set.', HOURS),
        ('f', 'Operational proficiency checks must be repeated every {f} months.',
         'Operational proficiency checks are repeated every {g} months.',
         'Operational proficiency checks are given when an employee is promoted.', []),
        ('e', 'The program must define a retest procedure after a failed examination.',
         'A candidate who fails an examination is retested under section 9.', '', []),
        ('h', 'Field observation tests must last at least {m} hours.',
         'Field observation tests last {c} hours.', '', HOURS),
    ],
}

FILLERS = [
    'Reviewer to report each requirement as met or not met and list any gaps.',
    'Carrier asked for a written response within 30 days.',
    'Previous audit cycle closed with no open findings on this item.',
    'Scanned copy is legible; page footers match the revision shown.',
    'Field office copy to be filed with the carrier record.',
    'Carrier safety manager was available by phone during the review.',
]


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def int(self, a, b):
        h = hashlib.sha256(f'{self.seed}-{self.n}-{self.k}'.encode()).digest()
        self.k += 1
        return a + int.from_bytes(h[:8], 'big') % (b - a + 1)

    def choice(self, seq):
        return seq[self.int(0, len(seq) - 1)]

    def sample(self, seq, k):
        pool = list(seq)
        out = []
        for _ in range(k):
            out.append(pool.pop(self.int(0, len(pool) - 1)))
        return out


def fmt(x, comma):
    return '{:,}'.format(x) if comma and x >= 1000 else str(x)


def pick_outcome(r, needs, force):
    opts = ['met'] * 4 + ['missing'] * 2
    if 'h' in needs:
        opts += ['below'] * 2
    if 'f' in needs:
        opts += ['wrongfreq'] * 2 + ['nodoc'] * 2
    if force:
        opts = [o for o in opts if o != 'met']
    return r.choice(opts)


def make_req(r, topic, outcome, comma, rid):
    needs, reg, car, nodoc, mr = topic
    m = r.choice(mr) if 'h' in needs else 0
    f = r.choice(FREQ) if 'f' in needs else 0
    c = m
    g = f
    el = 'yes'
    ctext = car
    if outcome == 'met':
        if 'h' in needs and r.int(0, 1):
            c = m + (r.choice([100, 200, 500]) if m >= 1000 else r.choice([1, 2, 4]))
    elif outcome == 'missing':
        el = 'no'
        c = 0
        g = 0
        ctext = 'NONE'
    elif outcome == 'below':
        d = r.choice([100, 200, 300]) if m >= 1000 else r.choice([1, 2, 4])
        c = max(1, m - d)
    elif outcome == 'wrongfreq':
        g = f + r.choice([3, 6, 12])
    else:
        g = 0
        ctext = nodoc
    regt = reg.format(m=fmt(m, comma), f=f)
    if ctext == 'NONE':
        cart = 'NONE'
    else:
        cart = ctext.format(c=fmt(c, comma), g=g)
    if el == 'yes':
        cue = r.choice(['included', 'present', 'stated'])
    else:
        cue = r.choice(['not included', 'absent', 'omitted'])
    facts = {
        'id': rid,
        'regulation_text': regt,
        'carrier_text': cart,
        'element_present': el,
        'minimum_required': m,
        'carrier_value': c,
        'frequency_required': f,
        'frequency_carrier': g,
    }
    ref = 'Sec. ' + str(r.int(1, 9)) + '.' + str(r.int(1, 20)) + '(' + r.choice(['a', 'b', 'c', 'd']) + ')'
    disp = {'m': fmt(m, comma), 'f': str(f), 'c': fmt(c, comma), 'g': str(g), 'cue': cue, 'ref': ref}
    return facts, disp


def layout_a(r, ctx):
    title = ctx['title']
    kc = ctx['kc']
    head = r.choice(['CARRIER COMPLIANCE REVIEW WORKSHEET', 'DESK REVIEW FORM - CARRIER SAFETY DOCUMENTS',
                     'Compliance inspection worksheet'])
    lmin = r.choice(['Min hrs/count', 'Minimum required', 'Reg minimum (hrs or count)'])
    lint = r.choice(['Interval (months)', 'Repeat every (months)', 'Frequency, months'])
    lcv = r.choice(['Carrier hrs/count', 'Carrier specifies', 'Program value'])
    lci = r.choice(['Carrier interval (months)', 'Carrier repeat (months)', 'Program frequency, months'])
    lel = r.choice(['Element', 'Element status', 'Cross-ref check'])
    ltype = r.choice(['Document type', 'Item category', 'Program class'])
    lines = []
    if ctx['name_first']:
        lines.append(title + ' - ' + head)
    else:
        lines.append(head)
        lines.append('Document under review: ' + title)
    lines.append(ltype + ': ' + kc)
    lines.append('Inspector ID: INS-' + str(r.int(100, 999)) + ' | Review date: 2024-' +
                 '{:02d}'.format(r.int(1, 12)) + '-' + '{:02d}'.format(r.int(1, 28)) +
                 ' | Docket ' + str(r.int(10000, 99999)))
    lines.append('')
    lines.append('SECTION 1 - REGULATION SCHEDULE')
    h1 = ['ID', 'Reg ref', 'Requirement wording', lmin, lint]
    o1 = [0, 3, 4, 2, 1] if r.int(0, 1) else [0, 1, 2, 3, 4]
    lines.append(' | '.join(h1[i] for i in o1))
    for fa, d in ctx['reqs']:
        row = [fa['id'], d['ref'], fa['regulation_text'], d['m'], d['f']]
        lines.append(' | '.join(row[i] for i in o1))
    lines.append('')
    lines.append('SECTION 2 - CARRIER CLAUSES')
    h2 = ['ID', 'Carrier clause', lcv, lci, lel]
    o2 = [0, 4, 2, 3, 1] if r.int(0, 1) else [0, 1, 2, 3, 4]
    lines.append(' | '.join(h2[i] for i in o2))
    for fa, d in ctx['reqs']:
        row = [fa['id'], fa['carrier_text'], d['c'], d['g'], d['cue']]
        lines.append(' | '.join(row[i] for i in o2))
    lines.append('')
    lines.append('Note: 0 in a numeric column means no figure is required or none is documented.')
    lines.append('Reviewer remarks: ' + r.choice(FILLERS))
    return NL.join(lines)


def layout_b(r, ctx):
    title = ctx['title']
    kc = ctx['kc']
    if ctx['name_first']:
        intro = r.choice([
            title + ' was submitted by the carrier for a desk review. Item type: ' + kc +
            '. Each requirement below was read against the carrier wording.',
            title + ' came in with the carrier filing for docket ' + str(r.int(10000, 99999)) +
            '. It is filed as ' + kc + ' and has to be checked against the regulation.',
        ])
    else:
        intro = r.choice([
            'Desk review notes. The carrier filed ' + title + ' for review; item type: ' + kc +
            '. Each requirement below was read against the carrier wording.',
            'For docket ' + str(r.int(10000, 99999)) + ' the inspector pulled ' + title +
            ', which is filed as ' + kc + ', and compared it with the regulation.',
        ])
    paras = [intro]
    for fa, d in ctx['reqs']:
        v = r.int(0, 2)
        reg = Q + fa['regulation_text'] + Q
        car = Q + fa['carrier_text'] + Q
        if v == 0:
            p = ('Requirement ' + fa['id'] + '. The regulation reads ' + reg + ' Minimum required: ' + d['m'] +
                 '; repeat interval: ' + d['f'] + ' months (0 = no figure set). The carrier clause reads ' + car +
                 ' The carrier specifies ' + d['c'] + ' hrs/count and an interval of ' + d['g'] +
                 ' months. Element status: ' + d['cue'] + '.')
        elif v == 1:
            p = ('On ' + fa['id'] + ', the rule text is ' + reg + ' with a floor of ' + d['m'] +
                 ' hours or count and an interval of ' + d['f'] + ' months. Against that, the carrier wrote ' + car +
                 ', giving ' + d['c'] + ' hours or count and ' + d['g'] +
                 ' months between repetitions. In the carrier document the element is ' + d['cue'] + '.')
        else:
            p = (fa['id'] + ': carrier wording ' + car + ' (' + d['c'] + ' hrs/count, ' + d['g'] +
                 ' months) set against regulation wording ' + reg + ' (' + d['m'] + ' min, ' + d['f'] +
                 ' months). Element ' + d['cue'] + '.')
        paras.append(p)
    paras.append('A zero means no figure applies or none is documented. ' + r.choice(FILLERS))
    return (NL + NL).join(paras)


def layout_c(r, ctx):
    title = ctx['title']
    kc = ctx['kc']
    parts = []
    if ctx['name_first']:
        parts.append(title + ' - review packet')
    parts.append('=== DOCUMENT 1: Transmittal memo ===' + NL + 'To: Compliance review desk. Re: ' + title +
                 '. The carrier filed this ' + kc + ' for review against the schedule in Document 2. Memo ref ' +
                 str(r.int(1000, 9999)) + ', ' + str(r.int(2, 14)) + ' pages. ' + r.choice(FILLERS))
    lab1 = r.choice([('min', 'every', 'months'), ('floor', 'interval', 'mo')])
    d2 = ['=== DOCUMENT 2: Regulation schedule excerpt ===']
    for fa, d in ctx['reqs']:
        d2.append(fa['id'] + ' [' + lab1[0] + ' ' + d['m'] + '; ' + lab1[1] + ' ' + d['f'] + ' ' + lab1[2] +
                  '] ' + fa['regulation_text'] + ' (' + d['ref'] + ')')
    parts.append(NL.join(d2))
    lab2 = r.choice([('hrs/count', 'mo'), ('qty', 'months')])
    d3 = ['=== DOCUMENT 3: Carrier document extract ===']
    for fa, d in ctx['reqs']:
        d3.append(fa['id'] + ' [' + d['c'] + ' ' + lab2[0] + '; every ' + d['g'] + ' ' + lab2[1] + '] ' +
                  fa['carrier_text'])
    parts.append(NL.join(d3))
    d4 = ['=== DOCUMENT 4: Reviewer checklist ===']
    lab3 = r.choice(['element', 'clause check'])
    for fa, d in ctx['reqs']:
        d4.append(fa['id'] + ' ' + lab3 + ': ' + d['cue'])
    d4.append('Zero in a bracket means no figure applies or none is documented.')
    parts.append(NL.join(d4))
    return (NL + NL).join(parts)


def build(seed, n):
    r = Rng(seed, n)
    kind = KINDS[(n + seed) % 4]
    layout = (n + n // 4 + seed) % 3
    comma = r.int(0, 1) == 1
    name_first = r.int(0, 2) == 0
    nreq = r.int(2, 5)
    allmet = (n % 5 == 4)
    topics = r.sample(TOPICS[kind], nreq)
    nums = sorted(r.sample(list(range(1, 13)), nreq))
    prefix = r.choice(['R-', 'R-', 'REQ-'])
    forced = r.int(0, nreq - 1)
    reqs = []
    for i in range(nreq):
        outcome = 'met' if allmet else pick_outcome(r, topics[i][0], i == forced)
        reqs.append(make_req(r, topics[i], outcome, comma, prefix + str(nums[i])))
    name = r.choice(CARRIERS) + ' ' + r.choice(SUBJECTS) + ' ' + ENDS[kind]
    title = name + ' ' + r.choice(REVS)
    kc = r.choice(KCUES[kind])
    ctx = {'title': title, 'kc': kc, 'reqs': reqs, 'name_first': name_first}
    if layout == 0:
        text = layout_a(r, ctx)
    elif layout == 1:
        text = layout_b(r, ctx)
    else:
        text = layout_c(r, ctx)
    facts = {
        'carrier_item': {'name': name, 'kind': kind},
        'requirements': [fa for fa, d in reqs],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {'id': 'd-s' + str(a.seed) + '-t1485-' + '{:02d}'.format(n), 'sample_no': 1485,
               'input': text, 'facts': facts}
        print(json.dumps(row))


if __name__ == '__main__':
    main()
