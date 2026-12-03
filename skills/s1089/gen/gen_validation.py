#!/usr/bin/env python3
# Validation cases for checking customer problem fixes. Sample 1089.

import argparse
import hashlib
import json
import sys

NL = chr(10)
Q = chr(34)
SAMPLE_NO = 1089

ORDER = ['billing', 'delivery', 'account_access', 'product_defect']

CAT_CUES = {
    'billing': ['billing', 'charge', 'invoice'],
    'delivery': ['delivery', 'shipment', 'package'],
    'account_access': ['login', 'password', 'access'],
    'product_defect': ['defect', 'broken', 'faulty'],
}

YES_CUES = ['completed', 'done', 'applied']
NO_CUES = ['pending', 'skipped']
RESULT_CUES = {
    'resolved': ['verified', 'resolved', 'confirmed'],
    'not_resolved': ['still failing', 'reproduced'],
    'not_checked': ['not checked'],
}

ALL_CAT = [cue for group in CAT_CUES.values() for cue in group]
ALL_APP = ['applied', 'completed', 'done', 'not applied', 'pending', 'skipped']
ALL_RES = [
    'verified',
    'resolved',
    'confirmed',
    'still failing',
    'not resolved',
    'reproduced',
    'not checked',
    'unverified',
]

PROBLEMS = {
    'billing': [
        ('extra charge on the march statement', 'charge'),
        ('invoice total higher than the quote', 'invoice'),
        ('billing posted an extra time', 'billing'),
    ],
    'delivery': [
        ('package never arrived at the dock', 'package'),
        ('shipment missed the friday window', 'shipment'),
        ('delivery left at the wrong door', 'delivery'),
    ],
    'account_access': [
        ('password reset never finished', 'password'),
        ('login loop on the portal', 'login'),
        ('access badge rejected at the gate', 'access'),
    ],
    'product_defect': [
        ('hinge was broken on arrival', 'broken'),
        ('faulty latch on the unit', 'faulty'),
        ('defect along the side seam', 'defect'),
    ],
}

CHANGES = {
    'billing': [
        'Credit posted for the duplicate posting',
        'Ledger note sent to the finance desk',
        'Statement copy mailed to the customer',
        'Fee waiver entered on the ledger',
        'Duplicate posting reversed',
    ],
    'delivery': [
        'Replacement sent to the revised street',
        'Carrier trace opened with the dock',
        'Hold released for a fresh drop',
        'Address corrected on the order',
        'Dock hold lifted for a new drop',
    ],
    'account_access': [
        'Reset link issued to the customer',
        'Portal lock cleared by the help line',
        'New credentials written on the file',
        'Session token revoked',
        'Help line cleared the lockout',
    ],
    'product_defect': [
        'Replacement unit ordered from the warehouse',
        'Return label sent for the damaged item',
        'Inspection photo added to the file',
        'Swap scheduled with the repair bench',
        'Spare unit pulled from the cage',
    ],
}

# count, pattern, result, category, use the next category's change pool
PROFILES = [
    (2, 'all_yes', 'resolved', 'billing', False),
    (2, 'all_no', 'not_resolved', 'delivery', False),
    (3, 'all_yes', 'not_resolved', 'account_access', False),
    (1, 'all_yes', 'not_checked', 'product_defect', False),
    (1, 'all_no', 'not_checked', 'billing', False),
    (3, 'all_yes', 'resolved', 'delivery', False),
    (2, 'mixed', 'not_checked', 'account_access', False),
    (2, 'all_yes', 'not_resolved', 'product_defect', True),
    (3, 'all_no', 'not_resolved', 'billing', False),
    (2, 'mixed', 'resolved', 'delivery', False),
]

CUSTOMERS = [
    'Jordan Hale',
    'Casey Nguyen',
    'Amina Farouk',
    'Robin Keller',
    'Samir Haddad',
    'Elena Voss',
    'Chris Dalton',
    'Leah Pinto',
    'Omar Bennett',
    'Nina Solano',
]
AGENTS = [
    'Noah Berger',
    'Ruth Kaplan',
    'Idris Lang',
    'Celia Brooks',
    'Jonah Adler',
    'Mina Costa',
    'Paul Okoye',
    'Greta Holm',
]
VERIFIERS = [
    'Mara Chen',
    'Ellis Tran',
    'Luis Ortega',
    'Helen Cho',
    'Owen Blake',
    'Priya Shah',
    'Night Audit Desk',
    'Floor Lead Office',
    'Case Review Pool',
    'West Counter Lead',
]
COMPANIES = [
    'Northline Goods',
    'Brightwater Office Supply',
    'Cedar Finch Wholesale',
    'Hill and Mercer',
    'Lakeshore Paper Co',
    'Pine Street Outfitters',
    'Red Oak Stationers',
    'Maple Court Goods',
]
CHANNELS = ['phone', 'letter', 'web form']
SHIFTS = ['morning', 'evening', 'overnight']
SITES = ['River Ward', 'South Hall', 'East Lot', 'Midtown Counter']
QUEUES = ['Elm', 'Blue', 'Gold', 'Gray']
MONTHS = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December',
]


def draw(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def pick(seed, n, size):
    return int.from_bytes(draw(seed, n)[:8], 'big') % size


def row_n(row, slot):
    return 500 + row * 40 + slot


def word_tokens(text):
    words = []
    cur = []
    for ch in text:
        if ch.isalpha():
            cur.append(ch.lower())
        elif cur:
            words.append(''.join(cur))
            cur = []
    if cur:
        words.append(''.join(cur))
    return words


def count_phrase(text, phrase):
    words = word_tokens(text)
    target = phrase.lower().split()
    span = len(target)
    found = 0
    for i in range(len(words) - span + 1):
        if words[i:i + span] == target:
            found += 1
    return found


def sticky(ch):
    return bool(ch) and (ch.isalnum() or ch == '_')


def appears_exact(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ''
        after_at = i + len(phrase)
        after = text[after_at] if after_at < len(text) else ''
        if not sticky(before) and not sticky(after):
            return True
        start = i + 1


def clean_fact(label, value):
    if not isinstance(value, str) or value.strip() == '' or value != ' '.join(value.split()):
        raise SystemExit('bad string fact: ' + label)


def wording_key(text):
    out = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                out.append('0')
            in_digits = True
            in_space = False
        elif ch.isspace():
            if not in_space:
                out.append(' ')
            in_space = True
            in_digits = False
        else:
            out.append(ch)
            in_digits = False
            in_space = False
    return ''.join(out).strip()


def fold_input(text):
    return ' '.join(text.casefold().split())


def valid_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def flags_for(pattern, count):
    if pattern == 'all_yes':
        return ['yes'] * count
    if pattern == 'all_no':
        return ['no'] * count
    return ['yes' if i % 2 == 0 else 'no' for i in range(count)]


def shuffled(seed, n0, pool):
    order = list(range(len(pool)))
    for i in range(len(order) - 1, 0, -1):
        j = pick(seed, n0 + i, i + 1)
        order[i], order[j] = order[j], order[i]
    return [pool[i] for i in order]


def route_line(cue):
    return 'The intake stamp says ' + cue + '.'


def verifier_line(name, cue):
    if cue == 'verified':
        return name + ' verified the file after a fresh look.'
    if cue == 'resolved':
        return 'A fresh look by ' + name + ' shows it resolved.'
    if cue == 'confirmed':
        return name + ' confirmed the file after a fresh look.'
    if cue == 'still failing':
        return name + ' found the complaint still failing.'
    if cue == 'reproduced':
        return name + ' reproduced the complaint on a retest.'
    if cue == 'not checked':
        return name + ' left the file not checked.'
    raise SystemExit('bad result cue')


def render_sheet(ctx):
    lines = [
        ctx['company'],
        'Counter sheet',
        'Site ' + ctx['site'],
        'Queue ' + ctx['queue'],
        'Shift ' + ctx['shift'],
        'Channel ' + ctx['channel'],
        'Clerk ' + ctx['agent'],
        'Ext ' + str(ctx['ext']),
        'Customer ' + ctx['customer'],
        'When ' + ctx['date'],
        'File ' + ctx['case_id'],
        '',
        'Customer words',
        ctx['problem'],
        '',
        ctx['route'],
        '',
        'Work typed',
    ]
    for desc, cue in ctx['pairs']:
        lines.append('- ' + desc + ' -- ' + cue)
    lines.append('')
    lines.append(ctx['verifier'])
    lines.append('End of counter sheet.')
    return NL.join(lines)


def render_email(ctx):
    lines = [
        'To: floor lead at ' + ctx['site'],
        'From: ' + ctx['agent'],
        'Date: ' + ctx['date'],
        'Subject: ' + ctx['company'] + ' file ' + ctx['case_id'],
        '',
        ctx['verifier'],
        '',
        'The contact came in by ' + ctx['channel'] + ' from ' + ctx['customer'] + '.',
        ctx['route'],
        '',
        'Actions typed:',
    ]
    for desc, cue in ctx['pairs']:
        lines.append(desc + ' (' + cue + ')')
    lines.append('')
    lines.append('Customer words: ' + ctx['problem'])
    lines.append('Sent from the floor desk.')
    return NL.join(lines)


def render_slip(ctx):
    lines = [
        ctx['company'],
        'Quality slip',
        ctx['site'] + ' / ' + ctx['shift'],
        '',
        ctx['verifier'],
        '',
        'Actions typed before the slip was pulled',
    ]
    for desc, cue in ctx['pairs']:
        lines.append(desc + ' -- ' + cue)
    lines.extend([
        '',
        ctx['route'],
        'Customer ' + ctx['customer'] + ' reached the desk by ' + ctx['channel'] + ' on ' + ctx['date'],
        'Words used: ' + ctx['problem'],
        'File token ' + ctx['case_id'],
        'Typed by ' + ctx['agent'],
        'Slip pulled for the night queue.',
    ])
    return NL.join(lines)


def render_log(ctx):
    actions = '; '.join(desc + ', tagged ' + cue for desc, cue in ctx['pairs'])
    lines = [
        ctx['shift'] + ' shift at ' + ctx['site'] + '. ' + ctx['agent'] + ' took a contact by ' + ctx['channel'] + ' from ' + ctx['customer'] + ' for ' + ctx['company'] + '.',
        'The file token is ' + ctx['case_id'] + ' dated ' + ctx['date'] + '.',
        'The customer said ' + ctx['problem'] + '.',
        ctx['route'],
        'Actions typed on the log: ' + actions + '.',
        ctx['verifier'],
        'End of shift entry.',
    ]
    return NL.join(lines)


def render_order(ctx):
    lines = [
        'WORK ORDER ' + ctx['company'],
        'Slip ' + str(ctx['slip']),
        'Channel ' + ctx['channel'],
        'Shift ' + ctx['shift'],
        'Site ' + ctx['site'],
        'Queue ' + ctx['queue'],
        'Customer ' + ctx['customer'],
        'Words: ' + ctx['problem'],
        ctx['route'],
        'Later note',
        ctx['verifier'],
        'Clerk ' + ctx['agent'],
        'When ' + ctx['date'],
        'File ' + ctx['case_id'],
    ]
    for desc, cue in ctx['pairs']:
        lines.append(desc + ' | ' + cue)
    lines.append('Work order sent to the file room.')
    return NL.join(lines)


def render_thread(ctx):
    lines = [
        'Thread for ' + ctx['company'] + ' at ' + ctx['site'],
        ctx['date'] + ' ' + ctx['agent'] + ' opened a contact by ' + ctx['channel'] + ' with ' + ctx['customer'],
        ctx['date'] + ' words: ' + ctx['problem'],
        ctx['date'] + ' ' + ctx['route'],
    ]
    for desc, cue in ctx['pairs']:
        lines.append(ctx['date'] + ' action ' + desc + ' / ' + cue)
    lines.append(ctx['date'] + ' ' + ctx['verifier'])
    lines.append(ctx['date'] + ' file token ' + ctx['case_id'])
    lines.append('Thread stored with the file room.')
    return NL.join(lines)


def render_closure(ctx):
    lines = [
        'CLOSURE SHEET',
        'Site: ' + ctx['site'],
        'Company: ' + ctx['company'],
        'Customer: ' + ctx['customer'],
        'When: ' + ctx['date'],
        'Clerk: ' + ctx['agent'],
        'Channel: ' + ctx['channel'],
        'Queue: ' + ctx['queue'],
        'Ext: ' + str(ctx['ext']),
        'Reference: ' + ctx['case_id'],
        '',
        'What the customer said',
        ctx['problem'],
        '',
        ctx['route'],
        '',
        'Actions on the file',
    ]
    for desc, cue in ctx['pairs']:
        lines.append('- ' + desc + ' => ' + cue)
    lines.extend([
        '',
        'Who looked again',
        ctx['verifier'],
        'Sheet returned to the file room.',
    ])
    return NL.join(lines)


def render_memo(ctx):
    lines = [
        'Memo',
        ctx['date'],
        'From ' + ctx['agent'] + ', ' + ctx['site'] + ', ' + ctx['shift'] + ' shift',
        'To the file room',
        '',
        'Please read ' + ctx['company'] + ' file ' + ctx['case_id'] + '.',
        ctx['route'],
        ctx['customer'] + ' reached us by ' + ctx['channel'] + ' and said',
        ctx['problem'],
        '',
        'Recorded actions',
    ]
    for desc, cue in ctx['pairs']:
        lines.append('* ' + desc + ' :: ' + cue)
    lines.extend(['', ctx['verifier'], 'Memo filed at the site.'])
    return NL.join(lines)


def render_dump(ctx):
    lines = [
        'CODEBOOK',
        'This dump is a service file from the night queue.',
        'ticket is the file token.',
        'speaker is the customer.',
        'clerk is who typed the note.',
        'words are what the customer said.',
        'routing is the intake sentence.',
        'activity lines list each action, then a disposition word.',
        'closer is the sentence from the person who looked again.',
        'company, site, channel, and shift are desk context.',
        '',
        'DUMP',
        'Night queue dump for a service file. Read the codebook above before the fields.',
        'company: ' + ctx['company'],
        'site: ' + ctx['site'],
        'channel: ' + ctx['channel'],
        'shift: ' + ctx['shift'],
        'when: ' + ctx['date'],
        'ticket: ' + ctx['case_id'],
        'speaker: ' + ctx['customer'],
        'clerk: ' + ctx['agent'],
        'words: ' + ctx['problem'],
        'routing: ' + ctx['route'],
    ]
    for desc, cue in ctx['pairs']:
        lines.append('activity: ' + desc + ' || ' + cue)
    lines.append('closer: ' + ctx['verifier'])
    lines.append('End of dump row.')
    return NL.join(lines)


def render_phone(ctx):
    lines = [
        'Transcribed ' + ctx['channel'] + ' note',
        ctx['agent'],
        ctx['shift'] + ' shift',
        ctx['site'],
        ctx['date'],
        ctx['company'],
        '',
        Q + ctx['problem'] + Q,
        '',
        'Customer on the line: ' + ctx['customer'] + '.',
        ctx['route'],
        'Actions I wrote',
    ]
    for desc, cue in ctx['pairs']:
        lines.append(desc + ' -- ' + cue)
    lines.extend([
        'File token ' + ctx['case_id'] + '.',
        ctx['verifier'],
        'End of transcribed note.',
    ])
    return NL.join(lines)


RENDERERS = [
    render_sheet,
    render_email,
    render_slip,
    render_log,
    render_order,
    render_thread,
    render_closure,
    render_memo,
    render_dump,
    render_phone,
]


def vet(text, facts, cat_cue, result_cue, pairs):
    clean_fact('case_id', facts['case_id'])
    clean_fact('problem_reported', facts['problem_reported'])
    clean_fact('checked_by', facts['verification']['checked_by'])
    if not appears_exact(text, facts['case_id']):
        raise SystemExit('missing case_id')
    if not appears_exact(text, facts['problem_reported']):
        raise SystemExit('missing problem')
    if not appears_exact(text, facts['verification']['checked_by']):
        raise SystemExit('missing checked_by')
    if count_phrase(text, cat_cue) != 2:
        raise SystemExit('category cue count ' + cat_cue)
    for cue in ALL_CAT:
        if cue != cat_cue and count_phrase(text, cue):
            raise SystemExit('stray category cue ' + cue)
    if count_phrase(text, result_cue) != 1:
        raise SystemExit('result cue count ' + result_cue)
    for cue in ALL_RES:
        if cue != result_cue and count_phrase(text, cue):
            raise SystemExit('stray result cue ' + cue)
    yes_cue = None
    no_cue = None
    yes_n = 0
    no_n = 0
    for desc, flag, cue in pairs:
        clean_fact('description', desc)
        if not appears_exact(text, desc):
            raise SystemExit('missing description')
        if flag == 'yes':
            yes_n += 1
            yes_cue = cue
        else:
            no_n += 1
            no_cue = cue
    for cue in ALL_APP:
        got = count_phrase(text, cue)
        want = 0
        if cue == yes_cue:
            want = yes_n
        elif cue == no_cue:
            want = no_n
        if got != want:
            raise SystemExit('applied cue ' + cue)
    if count_phrase(text, 'yes') or count_phrase(text, 'no') or count_phrase(text, 'expected'):
        raise SystemExit('leaked label')
    for raw in (
        'account_access',
        'product_defect',
        'not_resolved',
        'not_checked',
        'problem_category',
        'problem_reported',
        'checked_by',
        'case_id',
    ):
        if raw in text:
            raise SystemExit('raw key ' + raw)
    if '{' in text or '}' in text:
        raise SystemExit('braces')


def case_id_for(seed, row, used):
    attempt = 0
    while attempt < 8:
        num = 10000 + pick(seed, row_n(row, 30 + attempt), 90000)
        cid = 'CS-' + str(num).zfill(5)
        attempt += 1
        if cid not in used:
            used.add(cid)
            return cid
    raise SystemExit('case id collision')


def build_rows(seed, count):
    offset = pick(seed, 4, len(PROFILES))
    rot = {}
    for i, cat in enumerate(ORDER):
        rot[cat] = pick(seed, 20 + i, len(PROBLEMS[cat]))
    seen = {cat: 0 for cat in ORDER}
    used_ids = set()
    rows = []
    for row in range(count):
        n_changes, pattern, result, category, foreign = PROFILES[(row + offset) % len(PROFILES)]
        occ = seen[category]
        seen[category] += 1
        problem, cat_cue = PROBLEMS[category][(rot[category] + occ) % len(PROBLEMS[category])]
        flags = flags_for(pattern, n_changes)
        src = category
        if foreign:
            src = ORDER[(ORDER.index(category) + 1) % len(ORDER)]
        pool = shuffled(seed, row_n(row, 20), CHANGES[src])
        descs = pool[:n_changes]
        if len(descs) != n_changes:
            raise SystemExit('short pool')
        yes_cue = YES_CUES[pick(seed, row_n(row, 8), len(YES_CUES))]
        no_cue = NO_CUES[pick(seed, row_n(row, 9), len(NO_CUES))]
        result_cue = RESULT_CUES[result][pick(seed, row_n(row, 10), len(RESULT_CUES[result]))]
        customer = CUSTOMERS[pick(seed, row_n(row, 0), len(CUSTOMERS))]
        agent = AGENTS[pick(seed, row_n(row, 1), len(AGENTS))]
        company = COMPANIES[pick(seed, row_n(row, 2), len(COMPANIES))]
        channel = CHANNELS[pick(seed, row_n(row, 3), len(CHANNELS))]
        shift = SHIFTS[pick(seed, row_n(row, 4), len(SHIFTS))]
        site = SITES[pick(seed, row_n(row, 5), len(SITES))]
        queue = QUEUES[pick(seed, row_n(row, 14), len(QUEUES))]
        day = 1 + pick(seed, row_n(row, 6), 28)
        month = MONTHS[pick(seed, row_n(row, 7), len(MONTHS))]
        ext = 100 + pick(seed, row_n(row, 12), 900)
        slip = 1000 + pick(seed, row_n(row, 13), 9000)
        verifier = VERIFIERS[pick(seed, row_n(row, 11), len(VERIFIERS))]
        cid = case_id_for(seed, row, used_ids)
        date = str(day) + ' ' + month + ' 2026'
        pairs = []
        change_facts = []
        for desc, flag in zip(descs, flags):
            cue = yes_cue if flag == 'yes' else no_cue
            pairs.append((desc, flag, cue))
            change_facts.append({'description': desc, 'applied': flag})
        ctx = {
            'case_id': cid,
            'problem': problem,
            'route': route_line(cat_cue),
            'pairs': [(desc, cue) for desc, flag, cue in pairs],
            'verifier': verifier_line(verifier, result_cue),
            'customer': customer,
            'company': company,
            'date': date,
            'agent': agent,
            'channel': channel,
            'shift': shift,
            'site': site,
            'queue': queue,
            'ext': ext,
            'slip': slip,
        }
        text = RENDERERS[row % len(RENDERERS)](ctx).strip() + NL
        facts = {
            'case_id': cid,
            'problem_category': category,
            'problem_reported': problem,
            'changes': change_facts,
            'verification': {'checked_by': verifier, 'result': result},
        }
        vet(text, facts, cat_cue, result_cue, pairs)
        hx = draw(seed, 9000 + row).hex()[:4]
        ident = 'v-t1089-' + str(row).zfill(2) + '-' + hx
        if not valid_id(ident):
            raise SystemExit('bad id')
        rows.append({
            'id': ident,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    return rows


def assert_set(rows):
    if not rows:
        return
    ids = [row['id'] for row in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit('duplicate id')
    folded = [fold_input(row['input']) for row in rows]
    if len(folded) != len(set(folded)):
        raise SystemExit('duplicate input')
    keys = [wording_key(row['input']) for row in rows]
    most = max(keys.count(key) for key in set(keys))
    if len(rows) >= 2 and most > len(rows) / 2:
        raise SystemExit('wording variety')
    cats = {row['facts']['problem_category'] for row in rows}
    applied = {item['applied'] for row in rows for item in row['facts']['changes']}
    results = {row['facts']['verification']['result'] for row in rows}
    if len(rows) >= 2 and (len(cats) < 2 or len(applied) < 2 or len(results) < 2):
        raise SystemExit('enum variety')
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise SystemExit('row keys')
        if row['sample_no'] != SAMPLE_NO or not isinstance(row['sample_no'], int):
            raise SystemExit('sample')
        if not isinstance(row['input'], str) or row['input'].strip() == '':
            raise SystemExit('input')
        facts = row['facts']
        if set(facts) != {
            'case_id',
            'problem_category',
            'problem_reported',
            'changes',
            'verification',
        }:
            raise SystemExit('fact keys')
        ver = facts['verification']
        if set(ver) != {'checked_by', 'result'}:
            raise SystemExit('ver keys')
        if facts['problem_category'] not in ORDER:
            raise SystemExit('category')
        if ver['result'] not in RESULT_CUES:
            raise SystemExit('result')
        if not isinstance(facts['changes'], list) or not facts['changes']:
            raise SystemExit('changes')
        for item in facts['changes']:
            if set(item) != {'description', 'applied'}:
                raise SystemExit('change keys')
            if item['applied'] not in ('yes', 'no'):
                raise SystemExit('applied')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args()
    if args.per_task < 0:
        raise SystemExit('per-task')
    rows = build_rows(args.seed, args.per_task)
    assert_set(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
