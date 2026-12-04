#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

NL = chr(10)

ORGS = [
    'Northline Civic Works',
    'Harbor and Grain Cooperative',
    'Redcedar Regional Clinic',
    'Lakeshore Transit Authority',
    'Elm Street Credit Union',
    'Brightwater School District',
    'Copper Mill Public Library',
    'Westbend Housing Authority',
    'Pine County Road Crew',
    'Marigold Foods Plant',
]

POOLS = {
    'ops': [
        'Recovery Drill Completion',
        'Backup Restore Successes',
        'Alternate Site Seats Ready',
        'Call Tree Contacts Reached',
        'Generator Test Passes',
        'Crisis Message Drills',
    ],
    'fin': [
        'Hot Site Lease Cost',
        'Spare Parts Purchases',
        'Vendor Retainer Spend',
        'Exercise Overtime Cost',
        'Insurance Premium Outlay',
        'Radio Cache Purchases',
    ],
    'goal': [
        'Plan Update Milestones Closed',
        'Tabletop Sessions Finished',
        'Policy Review Actions Done',
        'Training Hours Delivered',
        'Gap Items Closed',
        'Dependency Map Refresh',
    ],
}

CUES = {
    'at_least': ['minimum', 'at least', 'target floor'],
    'at_most': ['maximum', 'at most', 'not to exceed'],
}

ALL_CUES = [
    'minimum',
    'at least',
    'target floor',
    'maximum',
    'at most',
    'not to exceed',
]

PERIOD_TMPL = [
    'FY{y} First Quarter',
    'FY{y} Second Quarter',
    'FY{y} Third Quarter',
    'FY{y} Fourth Quarter',
    'Fiscal Year {y}',
    'Plan Year {y}',
    'Budget Year {y}',
    'Continuity Cycle {y}',
    'Program Year {y}',
    'Closeout Year {y}',
]

TASK = (
    'Prepare reports summarizing operational results, financial performance, '
    'or accomplishments of specified objectives, goals, or plans.'
)

BLURB = [
    'This source packet covers operational results from the duty log. The operations desk kept the log for the continuity exercise window. Shift leads wrote the counts in ink, and the planner collected the sheets after the last shift. Sign in sheets stay in the cabinet and are not restated here.',
    'This source packet covers financial performance from the purchasing register and the appropriation. Finance placed the appropriation schedule and the purchasing register in the same folder. Each register row is one continuity line. Invoice images sit behind the register and are not retyped here. The export prints a currency sign directly before a positive dollar amount.',
    'This source packet covers accomplishments of specified objectives from the workshop notes. Workshop clerks typed the notes from the continuity planning session. Each note records one specified objective from the adopted list. Flip charts were left in the room and are not copied here.',
    'This source packet covers accomplishments of specified goals from the closeout slip. The program clerk filled out the slip at the end of the cycle. Only one specified goal is on the slip. The scratch worksheet was kept back and was not copied onto the slip.',
    'This source packet covers accomplishments of specified plans from the plan appendix. The appendix travels with the continuity plan. Each clause is one item the plan owner promised to finish. Margin drafts were ignored when this clean copy was made.',
    'This source packet covers financial performance from the vendor invoice stubs. Accounts payable clipped vendor invoices to the appropriation lines. Each stub shows the invoice amount beside the matching appropriation line. A currency sign marks a positive dollar amount. A minus sign directly before the digits marks a negative amount.',
    'This source packet covers operational results from the exception log. The operations center printed the log after the overnight run. A minus sign directly before a figure means the logged figure is negative. Alarm screenshots were not pasted into the log.',
    'This source packet covers accomplishments of specified objectives, goals, or plans. The steering packet collects the sheets the continuity office is tracking. Clerks filed the sheets in different layouts, and each sheet should be read as it was filed. Oral comments from the meeting were not added.',
    'This source packet covers operational results from the delivery log. The exercise marshal kept the log as crews finished each handoff. Columns run from the measured result toward the objective name. Radio traffic was not transcribed.',
    'This source packet covers financial performance from the appropriation and the ledger. The controller attached the budget appropriation to a short ledger memo. Each paragraph is one continuity line, dictated in the order the controller uses. A currency sign marks a positive dollar amount. A minus sign directly before the digits marks a negative amount. Oral estimates were left out.',
]

CLOSE = [
    'End of duty log. No other measured line belongs in the operational results write up.',
    'End of register. Use the rows above for the financial performance report.',
    'Facilitator role: Business Continuity Planner. Notes end here.',
    'The slip has no further goal.',
    'Appendix ends. Use only these plan items for the accomplishments report.',
    'Remittance pages stay in the bank file and are not transcribed here.',
    'End of exception log.',
    'Steering packet ends.',
    'Log certified by the Business Continuity Planner.',
    'Memo ends. No supporting line was omitted.',
]

SPECS = [
    {
        'money': False,
        'pool': 'ops',
        'slots': [
            ('small', 'at_least', 'miss'),
            ('small', 'at_most', 'meet'),
            ('small', 'at_least', 'tie'),
        ],
    },
    {
        'money': True,
        'pool': 'fin',
        'slots': [
            ('large', 'at_most', 'miss'),
            ('large', 'at_least', 'meet'),
        ],
    },
    {
        'money': False,
        'pool': 'goal',
        'slots': [
            ('small', 'at_least', 'miss'),
            ('small', 'at_most', 'meet'),
            ('small', 'at_least', 'tie'),
            ('small', 'at_most', 'miss'),
        ],
    },
    {
        'money': False,
        'pool': 'goal',
        'slots': [
            ('zero', 'at_least', 'miss'),
        ],
    },
    {
        'money': False,
        'pool': 'goal',
        'slots': [
            ('equal', 'at_least', 'tie'),
            ('small', 'at_most', 'meet'),
        ],
    },
    {
        'money': True,
        'pool': 'fin',
        'slots': [
            ('large', 'at_most', 'meet'),
            ('large', 'at_least', 'miss'),
            ('neg_large', 'at_most', 'meet'),
        ],
    },
    {
        'money': False,
        'pool': 'ops',
        'slots': [
            ('small', 'at_least', 'meet'),
            ('neg', 'at_least', 'miss'),
            ('small', 'at_most', 'tie'),
        ],
    },
    {
        'money': False,
        'pool': 'goal',
        'slots': [
            ('small', 'at_least', 'miss'),
            ('small', 'at_most', 'meet'),
            ('small', 'at_least', 'tie'),
            ('small', 'at_most', 'miss'),
            ('small', 'at_least', 'meet'),
        ],
    },
    {
        'money': False,
        'pool': 'ops',
        'slots': [
            ('small', 'at_most', 'miss'),
            ('small', 'at_least', 'meet'),
        ],
    },
    {
        'money': True,
        'pool': 'fin',
        'slots': [
            ('large', 'at_least', 'tie'),
            ('neg_large', 'at_least', 'miss'),
        ],
    },
]


def die(msg):
    sys.stderr.write(msg + NL)
    sys.exit(1)


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def randint(self, lo, hi):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        span = hi - lo + 1
        return lo + (int.from_bytes(digest, 'big') % span)


def digit_runs(text):
    found = []
    i = 0
    length = len(text)
    while i < length:
        if text[i].isdigit():
            j = i + 1
            while j < length and text[j].isdigit():
                j += 1
            sign = -1 if i > 0 and text[i - 1] == '-' else 1
            found.append(sign * int(text[i:j]))
            i = j
        else:
            i += 1
    return found


def count_phrase(text, phrase):
    count = 0
    start = 0
    plen = len(phrase)
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return count
        before = i == 0 or not text[i - 1].isalnum()
        end = i + plen
        after = end == len(text) or not text[end].isalnum()
        if before and after:
            count += 1
        start = i + 1


def normalize_wording(text):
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
    out = []
    in_ws = False
    for ch in chars:
        if ch.isspace():
            if not in_ws:
                out.append(' ')
                in_ws = True
        else:
            in_ws = False
            out.append(ch)
    return ''.join(out).strip()


def fold(text):
    chars = []
    in_ws = False
    for ch in text.lower():
        if ch.isspace():
            if not in_ws:
                chars.append(' ')
                in_ws = True
        else:
            in_ws = False
            chars.append(ch)
    return ''.join(chars).strip()


def format_number(n, money):
    if n < 0:
        return '-' + str(abs(n))
    if money and n > 0:
        return '$' + str(n)
    return str(n)


def conflicts(a, b):
    if a == b or a == 0 or b == 0:
        return False
    da = str(abs(a))
    db = str(abs(b))
    return da in db or db in da


def usable(n, year, used):
    if n == year or abs(n) == year:
        return False
    if conflicts(n, year):
        return False
    for other in used:
        if conflicts(n, other):
            return False
    return True


def wants_higher(direction, outcome):
    if direction == 'at_least' and outcome == 'meet':
        return True
    if direction == 'at_most' and outcome == 'miss':
        return True
    return False


def pair_ok(kind, outcome, higher, t, a, year, used):
    if not usable(t, year, used):
        return False
    if not usable(a, year, used + [t]):
        return False
    if kind == 'zero':
        return a == 0 and 40 <= t <= 90
    if kind == 'neg':
        return -39 <= a <= -31 and 40 <= t <= 90
    if kind == 'neg_large':
        return -99999 <= a <= -10000 and 10000 <= t <= 99999
    if kind == 'large':
        if not (10000 <= t <= 99999 and 10000 <= a <= 99999):
            return False
        if outcome == 'tie':
            return a == t
        if higher:
            return a > t
        return a < t
    if not (30 <= t <= 99 and 30 <= abs(a) <= 99):
        return False
    if kind == 'equal' or outcome == 'tie':
        return a == t
    if higher:
        return a > t
    return a < t


def fallback(kind, direction, outcome, year, used):
    higher = wants_higher(direction, outcome)
    if kind == 'zero':
        t = 40
        while t < 90:
            if usable(t, year, used) and usable(0, year, used + [t]):
                return t, 0
            t += 1
    elif kind == 'neg':
        t = 40
        while t < 90:
            mag = 31
            while mag < 40:
                a = -mag
                if usable(t, year, used) and usable(a, year, used + [t]):
                    return t, a
                mag += 1
            t += 1
    elif kind == 'large' or kind == 'neg_large':
        base = 31
        while base < 90:
            t = base * 1000 + 137
            if kind == 'neg_large':
                a = -((base + 3) * 1000 + 251)
            elif outcome == 'tie':
                a = t
            elif higher:
                a = t + 1500
            else:
                a = t - 1500
            if pair_ok(kind, outcome, higher, t, a, year, used):
                return t, a
            base += 1
    else:
        t = 45
        while t < 85:
            if kind == 'equal' or outcome == 'tie':
                a = t
            elif higher:
                a = t + 6
            else:
                a = t - 6
            if pair_ok(kind, outcome, higher, t, a, year, used):
                return t, a
            t += 1
    die('number search failed')


def gen_pair(draw, kind, direction, outcome, year, used):
    higher = wants_higher(direction, outcome)
    attempt = 0
    while attempt < 60:
        attempt += 1
        if kind == 'zero':
            t = draw.randint(40, 80)
            a = 0
        elif kind == 'neg':
            t = draw.randint(40, 80)
            a = -draw.randint(31, 39)
        elif kind == 'large':
            t = draw.randint(31, 80) * 1000 + draw.randint(101, 899)
            step = draw.randint(1100, 2200)
            if outcome == 'tie':
                a = t
            elif higher:
                a = t + step
            else:
                a = t - step
        elif kind == 'neg_large':
            t = draw.randint(31, 80) * 1000 + draw.randint(101, 899)
            a = -(draw.randint(31, 80) * 1000 + draw.randint(101, 899))
        else:
            t = draw.randint(40, 80)
            gap = draw.randint(4, 12)
            if kind == 'equal' or outcome == 'tie':
                a = t
            elif higher:
                a = t + gap
            else:
                a = t - gap
        if pair_ok(kind, outcome, higher, t, a, year, used):
            return t, a
    return fallback(kind, direction, outcome, year, used)


def shuffled(items, draw):
    pool = list(items)
    i = len(pool) - 1
    while i > 0:
        j = draw.randint(0, i)
        temp = pool[i]
        pool[i] = pool[j]
        pool[j] = temp
        i -= 1
    return pool


def choose_name(kind, money, pool, cursor):
    if kind == 'neg' or kind == 'neg_large':
        if money:
            return 'Recorded Net Position', cursor
        return 'Schedule Slack Days', cursor
    return pool[cursor], cursor + 1


def cue_for(index, j, direction):
    return CUES[direction][(index + j) % 3]


def filing_words(index):
    words = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']
    parts = []
    for ch in str(index):
        parts.append(words[int(ch)])
    return 'Internal filing word ' + ' '.join(parts) + '.'


def push_header(lines, template, org, period):
    if template == 0:
        lines.append('OPERATIONS DUTY LOG')
        lines.append('Agency: ' + org)
        lines.append('Packet header')
        lines.append(period)
    elif template == 1:
        lines.append('PURCHASING REGISTER AND APPROPRIATION')
        lines.append('Header line')
        lines.append(period)
        lines.append('Agency: ' + org)
    elif template == 2:
        lines.append('OBJECTIVE WORKSHOP NOTES')
        lines.append('Agency: ' + org)
        lines.append('Notes header')
        lines.append(period)
    elif template == 3:
        lines.append('GOAL CLOSEOUT SLIP')
        lines.append('Slip header')
        lines.append(period)
        lines.append('Agency: ' + org)
    elif template == 4:
        lines.append('CONTINUITY PLAN APPENDIX')
        lines.append('Appendix header')
        lines.append(period)
        lines.append('Prepared at: ' + org)
    elif template == 5:
        lines.append('VENDOR INVOICE STUBS')
        lines.append('Agency: ' + org)
        lines.append('Stub header')
        lines.append(period)
    elif template == 6:
        lines.append('OPERATIONS EXCEPTION LOG')
        lines.append('Log header')
        lines.append(period)
        lines.append('Agency: ' + org)
    elif template == 7:
        lines.append('STEERING PACKET')
        lines.append('Agency: ' + org)
        lines.append('Packet header')
        lines.append(period)
    elif template == 8:
        lines.append('Delivery header')
        lines.append(period)
        lines.append('EXERCISE DELIVERY LOG')
        lines.append('Agency: ' + org)
    else:
        lines.append('BUDGET APPROPRIATION AND LEDGER MEMO')
        lines.append('Memo header')
        lines.append(period)
        lines.append('Agency: ' + org)


def push_one(lines, template, item, j):
    name = item['name']
    cue = item['cue']
    target_s = item['target_s']
    actual_s = item['actual_s']
    letter = item['letter']
    if template == 0:
        lines.append('Section ' + letter)
        lines.append('Objective on the sheet: ' + name)
        lines.append('Wording of the standard: ' + cue)
        lines.append('Count written on the objective sheet: ' + target_s)
        lines.append('Count entered by the shift lead: ' + actual_s)
    elif template == 1:
        lines.append('Register row ' + letter)
        lines.append('Line title: ' + name)
        lines.append('Sum of posted invoices: ' + actual_s)
        lines.append('Appropriation control phrase: ' + cue)
        lines.append('Appropriation schedule cell: ' + target_s)
    elif template == 2:
        lines.append('Note ' + letter)
        lines.append('Standard phrase copied from the plan: ' + cue)
        lines.append('Objective title: ' + name)
        lines.append('Workshop tally: ' + actual_s)
        lines.append('Level written in the plan: ' + target_s)
    elif template == 3:
        lines.append('Bound stated on the goal card: ' + cue)
        lines.append('Result the clerk posted: ' + actual_s)
        lines.append('Goal name: ' + name)
        lines.append('Level printed on the goal card: ' + target_s)
    elif template == 4:
        lines.append('Plan item ' + letter)
        lines.append('Charter figure: ' + target_s)
        lines.append('Item name: ' + name)
        lines.append('Completion log entry: ' + actual_s)
        lines.append('Charter bound: ' + cue)
    elif template == 5:
        lines.append('Invoice stub ' + letter)
        lines.append('Amount on the invoice: ' + actual_s)
        lines.append('Appropriation line amount: ' + target_s)
        lines.append('Appropriation line name: ' + name)
        lines.append('Control language: ' + cue)
    elif template == 6:
        lines.append('Log entry ' + letter)
        lines.append('Entry name: ' + name)
        lines.append('Sheet figure: ' + target_s)
        lines.append('Bound on the sheet: ' + cue)
        lines.append('Logged figure: ' + actual_s)
    elif template == 7:
        if j % 3 == 0:
            lines.append('Objective line ' + letter)
            lines.append('Name: ' + name)
            lines.append('Plan phrase: ' + cue)
            lines.append('Plan figure: ' + target_s)
            lines.append('Recorded figure: ' + actual_s)
        elif j % 3 == 1:
            lines.append('Goal card ' + letter)
            lines.append('Recorded figure: ' + actual_s)
            lines.append('Card name: ' + name)
            lines.append('Bound the card quotes: ' + cue)
            lines.append('Adopted figure: ' + target_s)
        else:
            lines.append('Plan clause ' + letter)
            lines.append('Phrase on the clause: ' + cue)
            lines.append('Adopted figure: ' + target_s)
            lines.append('Clause name: ' + name)
            lines.append('Clerk recorded figure: ' + actual_s)
    elif template == 9:
        lines.append('Ledger line ' + letter)
        lines.append('Bound on the line: ' + cue)
        lines.append('Appropriation amount box: ' + target_s)
        lines.append('General ledger amount box: ' + actual_s)
        lines.append('Line name: ' + name)
    else:
        die('unknown template')


def push_blocks(lines, template, items):
    if template == 8:
        lines.append('Result | Sheet level | Bound | Objective')
        i = 0
        while i < len(items):
            item = items[i]
            lines.append(item['actual_s'] + ' | ' + item['target_s'] + ' | ' + item['cue'] + ' | ' + item['name'])
            i += 1
        return
    i = 0
    while i < len(items):
        if i:
            lines.append('')
        push_one(lines, template, items[i], i)
        i += 1


def render(template, org, period, items, extra):
    lines = []
    push_header(lines, template, org, period)
    lines.append('')
    lines.append('Work order: ' + TASK)
    lines.append('')
    lines.append(BLURB[template])
    lines.append('')
    push_blocks(lines, template, items)
    lines.append('')
    lines.append(CLOSE[template])
    if extra:
        lines.append('')
        lines.append(extra)
    return NL.join(lines) + NL


def build_row(draw, index):
    spec = SPECS[index % len(SPECS)]
    template = index % len(SPECS)
    year = 2018 + draw.randint(0, 11)
    org = ORGS[draw.randint(0, len(ORGS) - 1)]
    pool = shuffled(POOLS[spec['pool']], draw)
    cursor = 0
    used = []
    items = []
    objectives = []
    j = 0
    slots = spec['slots']
    while j < len(slots):
        kind, direction, outcome = slots[j]
        name, cursor = choose_name(kind, spec['money'], pool, cursor)
        t, a = gen_pair(draw, kind, direction, outcome, year, used)
        used.append(t)
        used.append(a)
        items.append({
            'name': name,
            'cue': cue_for(index, j, direction),
            'target_s': format_number(t, spec['money']),
            'actual_s': format_number(a, spec['money']),
            'letter': 'ABCDEFGHJK'[j],
        })
        objectives.append({
            'name': name,
            'target': t,
            'actual': a,
            'direction': direction,
        })
        j += 1
    if cursor > len(pool):
        die('name cursor')
    period = PERIOD_TMPL[template].replace('{y}', str(year))
    extra = ''
    if index >= 10:
        extra = filing_words(index)
    text = render(template, org, period, items, extra)
    return {
        'id': f'v-170-{index:02d}',
        'sample_no': 170,
        'input': text,
        'facts': {
            'period': period,
            'objectives': objectives,
        },
    }


def build(seed, count):
    draw = Draw(seed)
    rows = []
    index = 0
    while index < count:
        rows.append(build_row(draw, index))
        index += 1
    return rows


def check_id(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (('a' <= ch <= 'z') or ('A' <= ch <= 'Z') or ('0' <= ch <= '9') or ch == '-'):
            return False
    return True


def check_schema(facts):
    if set(facts) != {'period', 'objectives'}:
        return False
    period = facts['period']
    if not isinstance(period, str) or period.strip() == '' or period != period.strip():
        return False
    objectives = facts['objectives']
    if not isinstance(objectives, list) or not objectives:
        return False
    for obj in objectives:
        if set(obj) != {'name', 'target', 'actual', 'direction'}:
            return False
        if obj['direction'] not in ('at_least', 'at_most'):
            return False
        name = obj['name']
        if not isinstance(name, str) or name.strip() == '' or name != name.strip():
            return False
        for key in ('target', 'actual'):
            val = obj[key]
            if isinstance(val, bool) or not isinstance(val, int):
                return False
    return True


def self_check():
    if digit_runs('FY2026 First Quarter') != [2026]:
        die('runs fy')
    if digit_runs('balance -5') != [-5]:
        die('runs neg')
    if digit_runs('posted 0') != [0]:
        die('runs zero')
    if digit_runs('$41000 and $39000') != [41000, 39000]:
        die('runs money')
    if digit_runs('40 | 55 | minimum | Name') != [40, 55]:
        die('runs table')
    if digit_runs('Sign in sheets') != []:
        die('runs words')
    if digit_runs('count -31 today') != [-31]:
        die('runs neg2')
    if count_phrase('Bound: at least.', 'at least') != 1:
        die('phrase least')
    if count_phrase('at the end', 'at least') != 0:
        die('phrase the')
    if count_phrase('target floor.', 'target floor') != 1:
        die('phrase floor')
    if count_phrase('not to exceed', 'not to exceed') != 1:
        die('phrase exceed')
    if normalize_wording('FY2026 First') != 'FY0 First':
        die('norm')
    if fold('Ab  C' + NL + 'D') != 'ab c d':
        die('fold')
    if format_number(-12, True) != '-12':
        die('fmt neg')
    if format_number(12, True) != '$12':
        die('fmt money')
    if format_number(12, False) != '12':
        die('fmt plain')


def validate(rows):
    self_check()
    seen_ids = set()
    seen_fold = set()
    groups = {}
    groups_lower = {}
    directions = set()
    index = 0
    while index < len(rows):
        row = rows[index]
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            die('row keys')
        if not check_id(row['id']):
            die('id')
        if row['id'] in seen_ids:
            die('dup id')
        seen_ids.add(row['id'])
        if row['sample_no'] != 170 or isinstance(row['sample_no'], bool):
            die('sample')
        text = row['input']
        if not isinstance(text, str) or text.strip() == '':
            die('input')
        if 'at_least' in text or 'at_most' in text:
            die('enum token')
        facts = row['facts']
        if not check_schema(facts):
            die('schema')
        period = facts['period']
        objectives = facts['objectives']
        spec = SPECS[index % len(SPECS)]
        if len(objectives) != len(spec['slots']):
            die('slot count')
        if count_phrase(text, period) < 1:
            die('period missing')
        if count_phrase(text, TASK) < 1:
            die('task missing')
        year_nums = digit_runs(period)
        if len(year_nums) != 1:
            die('period digits')
        year = year_nums[0]
        expected_cues = {}
        need = {}
        j = 0
        while j < len(objectives):
            obj = objectives[j]
            if obj['direction'] != spec['slots'][j][1]:
                die('direction')
            directions.add(obj['direction'])
            if count_phrase(text, obj['name']) < 1:
                die('name missing')
            cue = cue_for(index, j, obj['direction'])
            expected_cues[cue] = expected_cues.get(cue, 0) + 1
            money = spec['money']
            if format_number(obj['target'], money) not in text:
                die('target text')
            if format_number(obj['actual'], money) not in text:
                die('actual text')
            need[obj['target']] = need.get(obj['target'], 0) + 1
            need[obj['actual']] = need.get(obj['actual'], 0) + 1
            j += 1
        for phrase in ALL_CUES:
            if count_phrase(text, phrase) != expected_cues.get(phrase, 0):
                die('cue count')
        found = {}
        for num in digit_runs(text):
            found[num] = found.get(num, 0) + 1
        if found.get(year, 0) < 1:
            die('year missing')
        for num in need:
            if found.get(num, 0) < need[num]:
                die('number missing')
        allowed = {year}
        for num in need:
            allowed.add(num)
        for num in found:
            if num not in allowed:
                die('extra number')
        folded = fold(text)
        if folded in seen_fold:
            die('dup input')
        seen_fold.add(folded)
        key = normalize_wording(text)
        groups[key] = groups.get(key, 0) + 1
        low = normalize_wording(text).lower()
        groups_lower[low] = groups_lower.get(low, 0) + 1
        index += 1
    if 'at_least' not in directions or 'at_most' not in directions:
        die('enum variety')
    if len(rows) >= 2:
        for key in groups:
            if groups[key] * 2 > len(rows):
                die('wording')
        for key in groups_lower:
            if groups_lower[key] * 2 > len(rows):
                die('wording lower')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 1:
        die('per-task must be positive')
    rows = build(args.seed, args.per_task)
    validate(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
