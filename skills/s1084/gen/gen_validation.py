#!/usr/bin/env python3
'''Blind validation cases for teller statements and correspondence.'''

import argparse
import datetime
import hashlib
import json

SAMPLE_NO = 1084
NL = chr(10)

STATUS = ['current', 'past_due']
METHOD = ['first_class', 'certified']
STATUS_CUES = {
    'current': ['current', 'up to date'],
    'past_due': ['past due', 'overdue'],
}
METHOD_CUES = {
    'first_class': ['first class', 'regular mail'],
    'certified': ['certified', 'return receipt'],
}

FIRST = [
    'Helen', 'Marcus', 'Priya', 'Owen', 'Claire', 'Jonah', 'Ruth', 'Elliot',
    'Nadia', 'Samuel', 'Grace', 'Victor', 'Irene', 'Patrick', 'Celia', 'Arthur',
    'Lydia', 'Simon', 'June', 'Wesley', 'Rosa', 'Dean', 'Lois', 'Carl',
    'Mina', 'Hugh', 'Vera', 'Paul', 'Edith', 'Leon',
]
LAST = [
    'Ward', 'Pellegrino', 'Okada', 'Brennan', 'Shah', 'Vogel', 'Nguyen', 'Hartley',
    'Kowalski', 'Abebe', 'Drummond', 'Castillo', 'Bergstrom', 'Ibarra', 'Lang', 'Moffatt',
    'Quintero', 'Sato', 'Talbot', 'Ueda', 'Voss', 'Yates', 'Zoll', 'Crowe',
    'Daley', 'Eng', 'Frost', 'Gold', 'Hahn', 'Ivers',
]
STREETS = [
    'Sycamore', 'Cedar', 'Market', 'Ridge', 'Orchard', 'Maple', 'Walnut', 'Prospect',
    'Canal', 'Birch', 'Highland', 'Meadow', 'Summit', 'Valley', 'Harbor', 'Pine',
    'Elm', 'Quarry', 'Westmill', 'North',
]
TYPES = ['Street', 'Avenue', 'Lane', 'Road', 'Drive', 'Court', 'Place', 'Way']
CITIES = [
    'Redford', 'Millford', 'Fairhaven', 'Weston', 'Brookfield', 'Calder', 'Dunmore',
    'Elmsworth', 'Fenton', 'Galesburg', 'Hartwell', 'Ironton', 'Jasper', 'Kenwood',
    'Lonsdale', 'Pembroke', 'Queensbury', 'Riverton', 'Stockton', 'Tilden',
]
WINDOWS = ['one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
ACCT_PREFIX = ['CHK', 'SAV', 'DDA', 'MMA', 'NOW']
ITEM_PREFIX = ['UI', 'NSF', 'ODF', 'FEE', 'HLD', 'LNS']
DESCS = [
    'duplicate debit card charge',
    'unposted night deposit',
    'foreign ATM surcharge',
    'teller drawer shortage',
    'misapplied loan payment',
    'counterfeit bill seizure',
    'encoding error on check',
    'wrong account transfer',
    'cash back overage',
    'missing teller credit',
    'double posted withdrawal',
    'rejected mobile deposit',
    'fee assessed in error',
    'deposit ticket off by cash',
]
BANKS = [
    'Northbridge Bank',
    'Fairline Savings',
    'Kestrel National Bank',
    'Ironwood Trust Company',
    'Bramble County Bank',
    'Hearth Mutual Bank',
    'Plover Savings Bank',
    'Sandpiper Bank',
    'Wicket Trust Bank',
    'Bramley Bank',
]
TITLES = [
    'Statement desk packet',
    'Correspondence queue ticket',
    'Cycle close jacket',
    'Platform referral memo',
    'Balancing worksheet',
    'Carrier room jacket',
    'Window recap sheet',
    'Dual issue letter order',
    'Night audit exception packet',
    'Branch outbox slip',
]
JOBS = [
    'Compose a customer statement, type the customer statement, and mail the customer statement. The statement must discuss each discrepancy and each outstanding unpaid item.',
    'Compose other correspondence, type that letter, and mail that letter. The letter must discuss each discrepancy and each outstanding unpaid item.',
    'Compose the customer statement for the cycle, type it, and mail it, including the discrepancies and the outstanding unpaid items.',
    'Compose other correspondence for the platform, type it, and mail it, about the discrepancies and the outstanding unpaid items.',
    'Compose, type, and mail the customer statement so the customer can see the discrepancies and the outstanding unpaid items.',
    'Compose the other correspondence, type the notice, and mail the notice. Explain the discrepancies and the outstanding unpaid items.',
    'Compose a customer statement from the window recap, type it, and mail it, covering the discrepancies and the outstanding unpaid items.',
    'Compose one letter of other correspondence, type that letter, and mail that letter, on the discrepancies and the outstanding unpaid items.',
    'Compose a customer statement and other correspondence, type both, and mail both, covering the discrepancies and the outstanding unpaid items.',
    'Compose other correspondence for the outbox, type it, and mail it. Lead with the outstanding unpaid items and also state the discrepancies.',
]
LETTERHEAD = [
    'Print on bank letterhead.',
    'Use full-page letterhead for the letter.',
    'Letterhead is required for the cycle statement.',
    'Type on letterhead and leave room for a signature.',
    'Letterhead stock is in the lower cabinet.',
    'The carrier room wants letterhead, not plain paper.',
    'Print the statement on letterhead.',
    'The letter uses bank letterhead.',
    'Both pieces go on letterhead.',
    'Letterhead only, with no handwritten note.',
]
INTERNAL = [
    'Do not hand the customer the internal blotter. The typed piece is what goes out.',
    'The letter should be calm and specific. Do not argue about the figure by phone.',
    'Cycle sheets stay internal. Only the typed statement leaves the branch.',
    'Referral notes stay in the jacket. The customer receives the typed letter.',
    'Worksheet figures are internal. The typed statement is the customer copy.',
    'Carrier staff see the envelope, not this jacket.',
    'Recap lines stay with the teller bundle. The customer gets the typed statement.',
    'Keep the order in the jacket and send only the typed letter.',
    'Exception notes are internal. Both typed pieces go to the customer.',
    'The slip stays at the desk. The typed letter goes in the envelope.',
]
CLOSES = [
    'After mailing, bring this packet back to the statement desk bin.',
    'After mailing, file this ticket on the correspondence queue.',
    'Cycle files stay in the nightly pouch.',
    'The platform keeps the referral with the account jacket.',
    'Balancing signs off when the statement leaves the branch.',
    'The carrier log is marked when the piece leaves the cage.',
    'The window recap is stored with the daily teller bundle.',
    'The letter order stays attached to the typed copy.',
    'The night packet goes back to the exception file.',
    'The outbox slip is marked when the carrier arrives.',
]
DISC_HEAD = [
    'Discrepancy blotter',
    'Notes on each discrepancy',
    'Discrepancies posted this cycle',
    'Discrepancy detail for the letter',
    'Cycle discrepancies',
    'Exception discrepancies',
    'Drawer discrepancies',
    'Letter discrepancies',
    'Night discrepancies',
    'Outbox discrepancies',
]
UNPAID_HEAD = [
    'Outstanding unpaid items',
    'Outstanding unpaid items for the letter',
    'Register of outstanding unpaid items',
    'Outstanding unpaid items to list',
    'Outstanding unpaid items on the worksheet',
    'Outstanding unpaid items for the carrier',
    'Outstanding unpaid items from the window',
    'Outstanding unpaid items in the letter',
    'Outstanding unpaid items from the night',
    'Outstanding unpaid items for the outbox',
]
DISC_MODES = [
    'blotter', 'prose', 'row', 'note', 'slash',
    'blotter', 'row', 'prose', 'note', 'slash',
]
UNPAID_MODES = [
    'reg', 'prose', 'row', 'reg', 'short',
    'prose', 'short', 'row', 'prose', 'reg',
]
ORDERS = [
    ('head', 'job', 'meta', 'cust', 'acct', 'disc', 'unpaid', 'mail', 'close'),
    ('head', 'mail', 'job', 'unpaid', 'disc', 'meta', 'acct', 'cust', 'close'),
    ('head', 'acct', 'mail', 'meta', 'cust', 'job', 'unpaid', 'disc', 'close'),
    ('head', 'job', 'cust', 'acct', 'disc', 'unpaid', 'mail', 'meta', 'close'),
    ('head', 'unpaid', 'disc', 'job', 'meta', 'cust', 'acct', 'mail', 'close'),
    ('head', 'mail', 'cust', 'job', 'acct', 'disc', 'unpaid', 'meta', 'close'),
    ('job', 'head', 'acct', 'cust', 'disc', 'unpaid', 'mail', 'meta', 'close'),
    ('head', 'job', 'disc', 'unpaid', 'mail', 'cust', 'acct', 'meta', 'close'),
    ('head', 'acct', 'disc', 'unpaid', 'cust', 'mail', 'meta', 'job', 'close'),
    ('mail', 'head', 'unpaid', 'disc', 'job', 'meta', 'cust', 'acct', 'close'),
]


def dig(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def num(digest, mod):
    return int.from_bytes(digest[:8], 'big') % mod


def canon(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def quarters_to_number(quarters):
    if quarters < 0:
        return -quarters_to_number(-quarters)
    whole, rem = divmod(quarters, 4)
    if rem == 0:
        return whole
    if rem == 1:
        return whole + 0.25
    if rem == 2:
        return whole + 0.5
    return whole + 0.75


def money_from(seed, n, lo_q, hi_q):
    picked = lo_q + num(dig(seed, n), hi_q - lo_q)
    if picked % 4 == 0:
        picked = picked + 1
    return canon(quarters_to_number(picked))


def negate(value):
    value = canon(value)
    if value == 0:
        return -1.25
    return canon(-value)


def token(value):
    value = canon(value)
    if isinstance(value, int):
        text = str(value)
    else:
        negative = value < 0
        magnitude = -value if negative else value
        whole = int(magnitude)
        frac = magnitude - whole
        if abs(frac - 0.25) < 1e-9:
            body = str(whole) + '.25'
        elif abs(frac - 0.5) < 1e-9:
            body = str(whole) + '.5'
        elif abs(frac - 0.75) < 1e-9:
            body = str(whole) + '.75'
        else:
            raise RuntimeError('frac')
        text = '-' + body if negative else body
    if text != json.dumps(value):
        raise RuntimeError('dump')
    return text


def present_phrase(text, phrase):
    if phrase.strip() == '':
        return False
    start = 0
    size = len(phrase)
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ' '
        after_at = found + size
        after = text[after_at] if after_at < len(text) else ' '
        if before.isalnum() or after.isalnum():
            start = found + 1
            continue
        return True


def present_token(text, number_token):
    start = 0
    size = len(number_token)
    while True:
        found = text.find(number_token, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ' '
        after_at = found + size
        after = text[after_at] if after_at < len(text) else ' '
        if before.isdigit() or before in '-.':
            start = found + 1
            continue
        if after.isdigit() or after == '.':
            start = found + 1
            continue
        return True


def count_phrase(count, singular, plural):
    words = {1: 'one', 2: 'two', 3: 'three'}
    if count == 1:
        return words[count] + ' ' + singular
    return words[count] + ' ' + plural


def static_text(kind):
    return ' '.join([
        BANKS[kind], TITLES[kind], JOBS[kind], LETTERHEAD[kind],
        INTERNAL[kind], CLOSES[kind], DISC_HEAD[kind], UNPAID_HEAD[kind],
    ])


def name_ok(name, kind):
    blob = static_text(kind)
    for part in name.split(' '):
        if present_phrase(blob, part):
            return False
    return True


def city_ok(city, street, name, kind, descs):
    blob = static_text(kind) + ' ' + street + ' ' + name + ' ' + ' '.join(descs)
    return not present_phrase(blob, city)


def pick_name(seed, base, kind):
    attempt = 0
    while attempt < 20:
        first = FIRST[num(dig(seed, base + 180 + attempt), len(FIRST))]
        last = LAST[num(dig(seed, base + 210 + attempt), len(LAST))]
        cand = first + ' ' + last
        if name_ok(cand, kind):
            return cand
        attempt = attempt + 1
    return 'Helen Ward'


def pick_city(seed, base, street, name, kind, descs):
    attempt = 0
    while attempt < 20:
        cand = CITIES[num(dig(seed, base + 60 + attempt), len(CITIES))]
        if city_ok(cand, street, name, kind, descs):
            return cand
        attempt = attempt + 1
    for cand in CITIES:
        if city_ok(cand, street, name, kind, descs):
            return cand
    return 'Redford'


def pick_many(seed, n0, k, pool):
    chosen = []
    attempt = 0
    while len(chosen) < k and attempt < 40:
        choice = pool[num(dig(seed, n0 + attempt), len(pool))]
        attempt = attempt + 1
        if choice not in chosen:
            chosen.append(choice)
    if len(chosen) < k:
        for choice in pool:
            if choice not in chosen:
                chosen.append(choice)
            if len(chosen) == k:
                break
    return chosen


def counts_for(kind, seed, base):
    if kind == 0:
        return 1, 1
    if kind == 2:
        return 1, 3
    if kind == 3:
        return 3, 2
    if kind == 7:
        return 2, 3
    if kind == 8:
        return 3, 3
    return (
        1 + num(dig(seed, base + 10), 3),
        1 + num(dig(seed, base + 11), 3),
    )


def balance_for(kind, seed, base):
    if kind == 4:
        return 0
    if kind == 9:
        return 0.75
    if kind == 5:
        return money_from(seed, base + 9, 40000, 72000)
    value = money_from(seed, base + 9, 40, 8000)
    if kind == 1:
        return negate(value)
    return value


def fresh_before(anchor, gap, used):
    day = anchor - datetime.timedelta(days=gap)
    while day.isoformat() in used:
        day = day - datetime.timedelta(days=1)
    used.add(day.isoformat())
    return day.isoformat()


def fresh_after(anchor, gap, used):
    day = anchor + datetime.timedelta(days=gap)
    while day.isoformat() in used:
        day = day + datetime.timedelta(days=1)
    used.add(day.isoformat())
    return day.isoformat()


def line_disc(entry, mode):
    posted = entry['date']
    desc = entry['description']
    amt = token(entry['amount'])
    if mode == 'blotter':
        return posted + '    ' + desc + '    ' + amt
    if mode == 'prose':
        return (
            'On ' + posted + ' the discrepancy recorded is ' + desc
            + ' for ' + amt + ' on the blotter'
        )
    if mode == 'row':
        return 'posting ' + posted + ' | ' + desc + ' | ' + amt
    if mode == 'note':
        return 'Difference dated ' + posted + ': ' + desc + ', difference ' + amt
    if mode == 'slash':
        return posted + ' / ' + desc + ' / ' + amt
    raise RuntimeError('mode')


def line_unpaid(entry, mode):
    item = entry['item_number']
    posted = entry['date']
    amt = token(entry['amount'])
    if mode == 'reg':
        return item + '    ' + posted + '    ' + amt
    if mode == 'prose':
        return (
            'Item ' + item + ' from ' + posted
            + ' is still open for ' + amt + ' on the register'
        )
    if mode == 'row':
        return 'item ' + item + ' | date ' + posted + ' | open ' + amt
    if mode == 'short':
        return item + ' dated ' + posted + ' unpaid ' + amt
    raise RuntimeError('mode')


def customer_block(ctx, kind):
    if kind % 4 == 0:
        return 'Customer' + NL + ctx['name'] + NL + ctx['street'] + NL + ctx['city']
    if kind % 4 == 1:
        return 'Mail to' + NL + ctx['name'] + NL + ctx['street'] + NL + ctx['city']
    if kind % 4 == 2:
        return 'Address block' + NL + ctx['name'] + NL + ctx['street'] + NL + ctx['city']
    return (
        'Deliver to ' + ctx['name'] + '.' + NL
        + 'Street line ' + ctx['street'] + '.' + NL
        + 'City ' + ctx['city'] + '.'
    )


def account_block(ctx, kind):
    if kind % 3 == 0:
        return (
            'Account number' + NL + ctx['acct'] + NL
            + 'Statement date' + NL + ctx['stmt'] + NL
            + 'Ending balance' + NL + ctx['bal'] + NL
            + 'Account standing' + NL + ctx['status_cue']
        )
    if kind % 3 == 1:
        return (
            'Account number ' + ctx['acct']
            + ' | statement date ' + ctx['stmt']
            + ' | ending balance ' + ctx['bal']
            + ' | account standing ' + ctx['status_cue']
        )
    return (
        'Use account number ' + ctx['acct']
        + ' with statement date ' + ctx['stmt']
        + '. The ending balance is ' + ctx['bal']
        + ' on this statement. The account standing is '
        + ctx['status_cue'] + '.'
    )


def mail_block(ctx, kind):
    if kind % 3 == 0:
        return 'Mail date' + NL + ctx['mail'] + NL + 'Service' + NL + ctx['method_cue']
    if kind % 3 == 1:
        return 'Mail date ' + ctx['mail'] + ' by ' + ctx['method_cue']
    return 'Service ' + ctx['method_cue'] + '. Mail date ' + ctx['mail']


def header(ctx, kind):
    return (
        ctx['bank'] + NL
        + TITLES[kind] + NL
        + 'Work order ' + ctx['wo'] + NL
        + 'Teller window ' + ctx['window'] + NL
        + 'Clerk ' + ctx['clerk']
    )


def meta_block(ctx, kind):
    return (
        LETTERHEAD[kind] + ' ' + INTERNAL[kind]
        + ' Type from the registers in this packet, not from memory.'
        + ' The blotter holds ' + ctx['disc_count']
        + '. The register holds ' + ctx['unpaid_count'] + '.'
    )


def render(kind, ctx):
    parts = {
        'head': header(ctx, kind),
        'job': ctx['job'],
        'meta': meta_block(ctx, kind),
        'cust': customer_block(ctx, kind),
        'acct': account_block(ctx, kind),
        'disc': DISC_HEAD[kind] + NL + NL.join(line_disc(item, DISC_MODES[kind]) for item in ctx['discs']),
        'unpaid': UNPAID_HEAD[kind] + NL + NL.join(line_unpaid(item, UNPAID_MODES[kind]) for item in ctx['unpaid']),
        'mail': mail_block(ctx, kind),
        'close': CLOSES[kind],
    }
    return (NL + NL).join(parts[key] for key in ORDERS[kind]) + NL


def build_row(seed, i, status_phase, method_phase, status_cue_phase, method_cue_phase):
    kind = i % 10
    base = 1000 + i * 250
    name = pick_name(seed, base, kind)
    street_number = 100 + num(dig(seed, base + 2), 9000)
    street_name = STREETS[num(dig(seed, base + 3), len(STREETS))]
    street_type = TYPES[num(dig(seed, base + 4), len(TYPES))]
    street = str(street_number) + ' ' + street_name + ' ' + street_type
    n_disc, n_unpaid = counts_for(kind, seed, base)
    descs = pick_many(seed, base + 120, n_disc, DESCS)
    city = pick_city(seed, base, street, name, kind, descs)
    acct = (
        ACCT_PREFIX[num(dig(seed, base + 6), len(ACCT_PREFIX))]
        + '-'
        + format(10000 + num(dig(seed, base + 7), 90000), '05d')
    )
    anchor = datetime.date(2026, 6, 1) + datetime.timedelta(days=num(dig(seed, base + 8), 100))
    used = {anchor.isoformat()}
    balance = balance_for(kind, seed, base)
    status = STATUS[(status_phase + i) % 2]
    method = METHOD[(method_phase + i) % 2]
    status_cue = STATUS_CUES[status][(status_cue_phase + (i // 2)) % 2]
    method_cue = METHOD_CUES[method][(method_cue_phase + (i // 2)) % 2]
    discs = []
    slot = 0
    while slot < n_disc:
        gap = 1 + num(dig(seed, base + 23 + slot), 12)
        amount = money_from(seed, base + 26 + slot, 4, 2400)
        if kind == 3 and slot == 0:
            amount = negate(amount)
        discs.append({
            'date': fresh_before(anchor, gap, used),
            'description': descs[slot],
            'amount': amount,
        })
        slot = slot + 1
    shift = num(dig(seed, base + 29), len(ITEM_PREFIX))
    unpaid = []
    slot = 0
    while slot < n_unpaid:
        gap = 1 + num(dig(seed, base + 33 + slot), 12)
        amount = money_from(seed, base + 36 + slot, 4, 2400)
        if kind == 6 and slot == 0:
            amount = 0.25
        prefix = ITEM_PREFIX[(shift + slot) % len(ITEM_PREFIX)]
        serial = 1000 + num(dig(seed, base + 30 + slot), 9000)
        unpaid.append({
            'item_number': prefix + '-' + format(serial, '04d'),
            'date': fresh_before(anchor, gap, used),
            'amount': amount,
        })
        slot = slot + 1
    mail_gap = 1 + num(dig(seed, base + 41), 10)
    mail = fresh_after(anchor, mail_gap, used)
    discs.sort(key=lambda item: (item['date'], item['description']))
    unpaid.sort(key=lambda item: (item['date'], item['item_number']))
    clerk = (
        LETTERS[num(dig(seed, base + 18), len(LETTERS))]
        + LETTERS[num(dig(seed, base + 19), len(LETTERS))]
    )
    ctx = {
        'bank': BANKS[kind],
        'wo': 'WO-' + format(10000 + num(dig(seed, base + 16), 90000), '05d'),
        'window': WINDOWS[num(dig(seed, base + 17), len(WINDOWS))],
        'clerk': clerk,
        'job': JOBS[kind],
        'name': name,
        'street': street,
        'city': city,
        'acct': acct,
        'stmt': anchor.isoformat(),
        'bal': token(balance),
        'status_cue': status_cue,
        'method_cue': method_cue,
        'mail': mail,
        'discs': discs,
        'unpaid': unpaid,
        'disc_count': count_phrase(len(discs), 'discrepancy', 'discrepancies'),
        'unpaid_count': count_phrase(len(unpaid), 'outstanding unpaid item', 'outstanding unpaid items'),
    }
    facts = {
        'customer': {
            'name': name,
            'street': street,
            'city': city,
        },
        'account': {
            'number': acct,
            'statement_date': anchor.isoformat(),
            'ending_balance': balance,
            'status': status,
        },
        'discrepancies': discs,
        'unpaid_items': unpaid,
        'mailing': {
            'method': method,
            'mail_date': mail,
        },
    }
    ident = 'v-s1084-' + dig(seed, base + 90).hex()[:8] + '-' + format(i, '02d')
    return {
        'id': ident,
        'sample_no': SAMPLE_NO,
        'input': render(kind, ctx),
        'facts': facts,
    }


def build_rows(seed, count):
    if not (
        len(JOBS) == len(TITLES) == len(ORDERS) == len(BANKS) == 10
        and len(DISC_MODES) == len(UNPAID_MODES) == 10
    ):
        raise RuntimeError('lists')
    status_phase = num(dig(seed, 11), 2)
    method_phase = num(dig(seed, 12), 2)
    status_cue_phase = num(dig(seed, 13), 2)
    method_cue_phase = num(dig(seed, 14), 2)
    rows = []
    index = 0
    while index < count:
        rows.append(build_row(
            seed,
            index,
            status_phase,
            method_phase,
            status_cue_phase,
            method_cue_phase,
        ))
        index = index + 1
    return rows


def is_num(value):
    if isinstance(value, bool):
        return False
    return isinstance(value, (int, float))


def is_text(value):
    return isinstance(value, str) and value.strip() != '' and value == value.strip()


def is_date(value):
    if not isinstance(value, str) or len(value) != 10:
        return False
    if value[4] != '-' or value[7] != '-':
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def assert_only_cues(text, table, value):
    found = []
    for key in table:
        for phrase in table[key]:
            if present_phrase(text, phrase):
                found.append(key)
    if not found:
        raise RuntimeError('missing cue')
    for key in found:
        if key != value:
            raise RuntimeError('wrong cue')


def assert_shape(facts):
    if set(facts) != {'customer', 'account', 'discrepancies', 'unpaid_items', 'mailing'}:
        raise RuntimeError('shape')
    customer = facts['customer']
    account = facts['account']
    mailing = facts['mailing']
    if set(customer) != {'name', 'street', 'city'}:
        raise RuntimeError('shape')
    if set(account) != {'number', 'statement_date', 'ending_balance', 'status'}:
        raise RuntimeError('shape')
    if set(mailing) != {'method', 'mail_date'}:
        raise RuntimeError('shape')
    if account['status'] not in STATUS or mailing['method'] not in METHOD:
        raise RuntimeError('enum')
    for key in ('name', 'street', 'city'):
        if not is_text(customer[key]):
            raise RuntimeError('text')
    if ' ' not in customer['name'] or ' ' in customer['city']:
        raise RuntimeError('text')
    if customer['street'].count(' ') < 2:
        raise RuntimeError('text')
    if not is_text(account['number']) or '-' not in account['number']:
        raise RuntimeError('text')
    if not is_date(account['statement_date']) or not is_date(mailing['mail_date']):
        raise RuntimeError('date')
    if not is_num(account['ending_balance']):
        raise RuntimeError('num')
    if not isinstance(facts['discrepancies'], list) or len(facts['discrepancies']) < 1:
        raise RuntimeError('list')
    if not isinstance(facts['unpaid_items'], list) or len(facts['unpaid_items']) < 1:
        raise RuntimeError('list')
    for item in facts['discrepancies']:
        if set(item) != {'date', 'description', 'amount'}:
            raise RuntimeError('shape')
        if not is_date(item['date']) or not is_text(item['description']) or not is_num(item['amount']):
            raise RuntimeError('item')
    for item in facts['unpaid_items']:
        if set(item) != {'item_number', 'date', 'amount'}:
            raise RuntimeError('shape')
        if not is_text(item['item_number']) or '-' not in item['item_number']:
            raise RuntimeError('item')
        if not is_date(item['date']) or not is_num(item['amount']):
            raise RuntimeError('item')


def assert_stated(text, facts):
    customer = facts['customer']
    account = facts['account']
    for key in ('name', 'street', 'city'):
        if not present_phrase(text, customer[key]):
            raise RuntimeError('missing string')
    if not present_phrase(text, account['number']):
        raise RuntimeError('missing string')
    if not present_phrase(text, account['statement_date']):
        raise RuntimeError('missing string')
    if not present_token(text, token(account['ending_balance'])):
        raise RuntimeError('missing number')
    if not present_phrase(text, facts['mailing']['mail_date']):
        raise RuntimeError('missing string')
    for item in facts['discrepancies']:
        if not present_phrase(text, item['date']) or not present_phrase(text, item['description']):
            raise RuntimeError('missing string')
        if not present_token(text, token(item['amount'])):
            raise RuntimeError('missing number')
    for item in facts['unpaid_items']:
        if not present_phrase(text, item['item_number']) or not present_phrase(text, item['date']):
            raise RuntimeError('missing string')
        if not present_token(text, token(item['amount'])):
            raise RuntimeError('missing number')
    assert_only_cues(text, STATUS_CUES, account['status'])
    assert_only_cues(text, METHOD_CUES, facts['mailing']['method'])
    lowered = text.lower()
    for label in ('ending balance', 'statement date', 'account number', 'account standing', 'mail date'):
        if label not in lowered:
            raise RuntimeError('label')
    for needle in ('compose', 'type', 'mail', 'discrepan', 'outstanding unpaid'):
        if needle not in lowered:
            raise RuntimeError('cover')


def valid_id(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    body = value[2:]
    if len(body) < 1 or len(body) > 40:
        return False
    for ch in body:
        if ch.isdigit() or ch.isalpha() or ch == '-':
            continue
        return False
    return True


def fold_input(text):
    return ' '.join(text.lower().split())


def norm_digits(text):
    collapsed = ' '.join(text.split())
    out = []
    prev_digit = False
    for ch in collapsed:
        if ch.isdigit():
            if not prev_digit:
                out.append('0')
            prev_digit = True
        else:
            prev_digit = False
            out.append(ch)
    return ''.join(out)


def check_rows(rows, count):
    if count < 0 or len(rows) != count:
        raise RuntimeError('count')
    seen_id = set()
    seen_input = set()
    wording = {}
    wording_lower = {}
    statuses = set()
    methods = set()
    blob = []
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise RuntimeError('row')
        if row['sample_no'] != SAMPLE_NO:
            raise RuntimeError('sample')
        if not valid_id(row['id']) or row['id'] in seen_id:
            raise RuntimeError('id')
        seen_id.add(row['id'])
        text = row['input']
        if not isinstance(text, str) or len(text) < 400 or NL not in text:
            raise RuntimeError('input')
        folded = fold_input(text)
        if folded in seen_input:
            raise RuntimeError('dup')
        seen_input.add(folded)
        for bucket, key in ((wording, norm_digits(text)), (wording_lower, norm_digits(text.lower()))):
            bucket[key] = bucket.get(key, 0) + 1
        facts = row['facts']
        assert_shape(facts)
        assert_stated(text, facts)
        statuses.add(facts['account']['status'])
        methods.add(facts['mailing']['method'])
        blob.append(text.lower())
    if count >= 2:
        if len(statuses) < 2 or len(methods) < 2:
            raise RuntimeError('enum')
        for bucket in (wording, wording_lower):
            for key in bucket:
                if bucket[key] * 2 > count:
                    raise RuntimeError('wording')
        joined = NL.join(blob)
        if 'customer statement' not in joined or 'other correspondence' not in joined:
            raise RuntimeError('cover')


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = parser.parse_args(argv)
    rows = build_rows(args.seed, args.per_task)
    check_rows(rows, args.per_task)
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main(None)
