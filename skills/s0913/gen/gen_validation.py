#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

NL = '\n'
SAMPLE_NO = 913

PLACES = [
    'Harborlight', 'Maplerest', 'Cedarbrook', 'Orchardway', 'Quarryhill',
    'Riverbend', 'Milltown', 'Westfield', 'Elmwood', 'Pinestump',
    'Copperpot', 'Silverfork',
]
KINDS = [
    'Cafe', 'Diner', 'Grill', 'Eatery', 'Canteen', 'Kitchen',
    'Lunchroom', 'Pantry', 'Counter', 'Food Hall', 'Snack Bar', 'Supper Club',
]
PEOPLE = [
    'Casey', 'Riley', 'Jordan', 'Avery', 'Morgan',
    'Drew', 'Quinn', 'Parker', 'Skyler', 'Reese',
]
STATIONS = [
    'grill line', 'salad station', 'front counter', 'service bar',
    'drive-up window', 'dining room', 'patio pass', 'catering window',
    'lunch line', 'coffee corner',
]
COLOR = [
    'Servers had already dropped their guest checks in the well.',
    'The expeditor cleared the pass before the count began.',
    'The dish pit stayed open and the till never left the office.',
    'Patio tickets were carried in with the guest checks.',
    'The line was wiped down while the supervisor stayed with the till.',
    'Bar guests were closed out on this drawer only.',
    'Drive-up receipts were stacked under the tape.',
    'The dining room door was locked before the count.',
    'Coffee urns were shut off while the packet was assembled.',
    'Lunch tickets were rubber-banded behind the tape.',
]
LEAVES = [
    'ash', 'birch', 'cedar', 'elm', 'fir',
    'holly', 'ivy', 'juniper', 'larch', 'maple',
]
CUES = {
    'cash': ('CASH', 'Cash tender'),
    'card': ('CARD', 'Credit', 'Debit'),
    'gift_card': ('GIFT', 'Gift card'),
    'refund': ('REFUND', 'Refund'),
}
PATTERNS = [
    ('cash', 'card', 'gift_card', 'refund'),
    ('cash', 'cash', 'card', 'card'),
    ('refund', 'refund', 'cash', 'gift_card'),
    ('gift_card', 'gift_card', 'card', 'cash'),
    ('cash', 'cash', 'cash', 'card', 'refund'),
    ('card', 'card', 'card', 'cash'),
    ('cash', 'gift_card', 'refund'),
    ('refund', 'card', 'gift_card', 'cash', 'cash'),
    ('cash', 'card'),
    ('cash', 'cash', 'gift_card', 'card', 'refund', 'card'),
]
RANGES = {
    'cash': (12000, 160000),
    'card': (2500, 220000),
    'gift_card': (850, 12000),
    'refund': (225, 2800),
}


class Bag:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def _take(self):
        seed = self.seed
        n = self.n
        base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        mixed = hashlib.sha256(base + self.k.to_bytes(4, 'big')).digest()
        self.k += 1
        return mixed

    def num(self, lo, hi):
        span = hi - lo + 1
        value = int.from_bytes(self._take()[:8], 'big')
        return lo + (value % span)

    def shuffle(self, items):
        items = list(items)
        last = len(items) - 1
        while last > 0:
            j = self.num(0, last)
            items[last], items[j] = items[j], items[last]
            last -= 1
        return items


def cents_amount(cents):
    sign = ''
    if cents < 0:
        sign = '-'
        cents = -cents
    whole, frac = divmod(cents, 100)
    if frac == 0:
        tok = str(whole)
    elif frac % 10 == 0:
        tok = str(whole) + '.' + str(frac // 10)
    else:
        tok = str(whole) + '.' + str(frac).zfill(2)
    tok = sign + tok
    num = json.loads(tok)
    dumped = json.dumps(num)
    if dumped != tok:
        tok = dumped
        num = json.loads(tok)
    if json.dumps(num) != tok:
        raise RuntimeError('token drift')
    return num, tok


def clashes(tok, used, date):
    if date.find(tok) >= 0:
        return True
    for other in used:
        if other == '0':
            continue
        if tok == other or other.find(tok) >= 0 or tok.find(other) >= 0:
            return True
    return False


def claim(cents, used, date):
    if cents < 1:
        cents = 17
    trial = cents
    tries = 0
    while tries < 200:
        if trial % 10 == 0:
            trial += 3
        num, tok = cents_amount(trial)
        if not clashes(tok, used, date):
            used.add(tok)
            return num, tok, trial
        trial += 13
        tries += 1
    raise RuntimeError('amount collision')


def has_number(text, token):
    start = 0
    n = len(token)
    digits = '0123456789'
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ''
        after = text[i + n] if i + n < len(text) else ''
        before_ok = before not in digits and before != '.'
        if not token.startswith('-'):
            before_ok = before_ok and before != '-'
        if after == '.':
            nxt = text[i + n + 1] if i + n + 1 < len(text) else ''
            after_ok = nxt not in digits
        else:
            after_ok = after not in digits
        if before_ok and after_ok:
            return True
        start = i + 1


def has_phrase(text, phrase):
    start = 0
    n = len(phrase)
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ''
        after = text[i + n] if i + n < len(text) else ''
        if (not before.isalnum()) and before != '_' and (not after.isalnum()) and after != '_':
            return True
        start = i + 1


def choose_date(bag):
    year = bag.num(2023, 2028)
    month = bag.num(1, 12)
    mdays = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if month == 2 and year % 4 == 0 and (year % 100 != 0 or year % 400 == 0):
        mdays[1] = 29
    day = bag.num(1, mdays[month - 1])
    return str(year).zfill(4) + '-' + str(month).zfill(2) + '-' + str(day).zfill(2)


def cue_for(bag, tender, index):
    options = CUES[tender]
    offset = bag.num(0, len(options) - 1)
    return options[(index + offset) % len(options)]


def lines_block(ctx, style):
    parts = []
    for ln in ctx['lines']:
        cue = ln['cue']
        tok = ln['token']
        if style == 0:
            parts.append('  ' + cue + '    ' + tok)
        elif style == 1:
            parts.append('Settlement marked ' + cue + ' for ' + tok + '.')
        elif style == 2:
            parts.append(cue + ' | ' + tok)
        elif style == 3:
            parts.append(tok + ' was rung as ' + cue)
        elif style == 4:
            parts.append(cue + ' settlement of ' + tok)
        elif style == 5:
            parts.append('[ ] ' + cue + ' ' + tok)
        elif style == 6:
            parts.append('The tape printed ' + cue + ' at ' + tok + '.')
        elif style == 7:
            parts.append(cue + ' shown beside ' + tok)
        elif style == 8:
            parts.append(cue + ' recorded ' + tok)
        else:
            parts.append(cue + ': ' + tok)
    return NL.join(parts)


def render_tape(ctx):
    return NL.join([
        'Z-READ TAPE',
        ctx['store'],
        '====',
        'Taken at the ' + ctx['when'] + ' from the ' + ctx['station'] + '.',
        'Lead ' + ctx['person'] + ' pulled the drawer after the last guest.',
        ctx['color'],
        'Tape header business date ' + ctx['date'] + '.',
        'Cash placed in the drawer at opening stood at ' + ctx['open_tok'] + ' dollars.',
        'Compile the cash receipts from the settlement lines below.',
        'Bank-card lines and gift lines are part of that compile and are not bills in the drawer.',
        lines_block(ctx, 0),
        'Balance the cash receipts against the sales cash counted once the opening cash was removed, ' + ctx['count_tok'] + ' dollars.',
        'The amount on the deposit slip is ' + ctx['dep_tok'] + ' dollars.',
        'Keep the slip with the packet. Do not treat the slip as the drawer count.',
        'No second till was poured into this Z-READ.',
    ])


def render_memo(ctx):
    return NL.join([
        'SHIFT HANDOFF NOTE',
        'To the incoming lead at the ' + ctx['when'] + '.',
        ctx['person'] + ' finished the ' + ctx['station'] + ' and left this note.',
        ctx['color'],
        'Please compile the cash receipts and balance the cash receipts before you sell the first ticket.',
        'Business date on the tape: ' + ctx['date'],
        'House name on the header: ' + ctx['store'],
        'Settlements, in the order reviewed:',
        lines_block(ctx, 1),
        'Card settlements and gift settlements were listed so they can be compiled, and they were not in the cash drawer.',
        'Sales cash left after the opening cash was pulled: ' + ctx['count_tok'] + ' dollars.',
        'The deposit slip is written for ' + ctx['dep_tok'] + ' dollars.',
        'Postscript. Cash placed in the drawer at opening was ' + ctx['open_tok'] + ' dollars, and that money is not inside the count.',
    ])


def render_packet(ctx):
    return NL.join([
        'BANK DEPOSIT PACKET',
        'Prepared at the ' + ctx['when'] + ' for the ' + ctx['station'] + '.',
        ctx['color'],
        'Depositor, copied from the tape header: ' + ctx['store'],
        'Slip business date ' + ctx['date'],
        'Amount on the deposit slip ' + ctx['dep_tok'] + ' dollars',
        'The slip rides along for the bank and is not the drawer balance by itself.',
        '---',
        'DRAWER COUNT',
        'Sales cash counted at close, after the opening cash was taken back out, ' + ctx['count_tok'] + ' dollars',
        '---',
        'OPENING TILL',
        'Cash placed in the drawer at opening ' + ctx['open_tok'] + ' dollars',
        '---',
        'REGISTER RECEIPTS',
        ctx['person'] + ' rang these settlements.',
        'Compile the cash receipts from these lines and balance the cash receipts to the drawer count.',
        'Currency is what the count measures. Card lines and gift lines stay on the tape for the compile.',
        lines_block(ctx, 2),
        'Supervisor packet. No second drawer was added.',
    ])


def render_worksheet(ctx):
    return NL.join([
        'CLOSE WORKSHEET',
        'Use this sheet at the ' + ctx['when'] + ' to compile the cash receipts and balance the cash receipts.',
        'Station ' + ctx['station'] + '. Prepared by ' + ctx['person'] + '.',
        ctx['color'],
        'Settlement lines from the tape, amount then media:',
        lines_block(ctx, 3),
        'Those lines are the receipts. Currency can sit in the drawer. Card lines and gift lines do not.',
        'Sales cash counted with the opening cash excluded: ' + ctx['count_tok'] + ' dollars',
        'Figure written on the deposit slip: ' + ctx['dep_tok'] + ' dollars',
        'IDENTIFICATION',
        'Tape header ' + ctx['store'],
        'Business date ' + ctx['date'],
        'Cash placed in the drawer at opening ' + ctx['open_tok'] + ' dollars',
    ])


def render_email(ctx):
    return NL.join([
        'OWNER CLOSE NOTE',
        'House: ' + ctx['store'],
        'This note covers the ' + ctx['station'] + ' at the ' + ctx['when'] + '.',
        ctx['person'] + ' sealed the packet after the room emptied.',
        ctx['color'],
        'Please compile the cash receipts and balance the cash receipts against the drawer.',
        'The deposit slip already in the safe is made out for ' + ctx['dep_tok'] + ' dollars and it carries business date ' + ctx['date'] + '.',
        'Receipts printed on the tape:',
        lines_block(ctx, 4),
        'Card receipts and gift receipts are on the list for the compile and were not counted as drawer cash.',
        'After the opening cash came out, the sales cash on the mat was ' + ctx['count_tok'] + ' dollars.',
        'Cash placed in the drawer at opening was ' + ctx['open_tok'] + ' dollars.',
    ])


def render_checklist(ctx):
    return NL.join([
        'SHIFT CHECKLIST',
        'Work the list at the ' + ctx['when'] + '.',
        'The job is to compile the cash receipts and balance the cash receipts.',
        ctx['person'] + ' ran the ' + ctx['station'] + '.',
        ctx['color'],
        'Tick each media box from the tape before you touch the deposit bag.',
        '[ ] Cash placed in the drawer at opening ' + ctx['open_tok'] + ' dollars',
        '[ ] Tape header name ' + ctx['store'],
        lines_block(ctx, 5),
        '[ ] Business date ' + ctx['date'],
        '[ ] Amount on the deposit slip ' + ctx['dep_tok'] + ' dollars',
        '[ ] Sales cash counted after removing the opening cash ' + ctx['count_tok'] + ' dollars',
        'Card rows and gift rows are receipts to compile. They are not part of the cash count.',
        'Sign once the balance is finished.',
    ])


def render_log(ctx):
    return NL.join([
        'MANAGER LOGBOOK',
        'Entry at the ' + ctx['when'] + ' for the ' + ctx['station'] + '.',
        ctx['color'],
        'I am writing this entry so we can compile the cash receipts and balance the cash receipts from the book.',
        'The business date stamped in the journal is ' + ctx['date'] + '.',
        'Cash placed in the drawer at opening totaled ' + ctx['open_tok'] + ' dollars.',
        'The register masthead reads ' + ctx['store'] + '.',
        ctx['person'] + ' filled the deposit slip for ' + ctx['dep_tok'] + ' dollars.',
        'Journal of settlements follows.',
        lines_block(ctx, 6),
        'Card settlements and gift settlements stay in the journal for the compile. They were not in the cash pile.',
        'Sales cash still in the drawer after the opening cash was removed was ' + ctx['count_tok'] + ' dollars.',
        'Use that count when you balance.',
    ])


def render_card(ctx):
    return NL.join([
        'DRAWER INDEX CARD',
        'Handoff at the ' + ctx['when'] + ' from ' + ctx['person'] + '.',
        'Station ' + ctx['station'] + '.',
        ctx['color'],
        'Counted sales cash, opening cash not included, ' + ctx['count_tok'] + ' dollars',
        'Compile the cash receipts from every line and balance the cash receipts to the counted figure.',
        'Receipts:',
        lines_block(ctx, 7),
        'Gift lines and card lines are listed so the compile is complete. They were not cash in the till.',
        'Cash placed in the drawer at opening was ' + ctx['open_tok'] + ' dollars.',
        'Deposit slip amount ' + ctx['dep_tok'] + ' dollars.',
        'Business date ' + ctx['date'] + '.',
        'Header ' + ctx['store'] + '.',
        'Do not assume the deposit slip matches the count.',
    ])


def render_audit(ctx):
    return NL.join([
        'NIGHT AUDIT PACKET',
        'Supervisor review at the ' + ctx['when'] + '.',
        ctx['color'],
        'Section A. Header',
        ctx['store'],
        'That is the name printed on the tape header.',
        'Section B. Opening till',
        'Cash placed in the drawer at opening ' + ctx['open_tok'] + ' dollars',
        'Station ' + ctx['station'] + '. Lead ' + ctx['person'] + '.',
        'Section C. Receipts',
        'Compile the cash receipts from each settlement. Count only the currency when you balance the cash receipts.',
        lines_block(ctx, 8),
        'Card lines and gift lines belong in the compile and not in the currency count.',
        'Section D. Business date',
        ctx['date'],
        'Section E. Deposit slip',
        'The amount on the deposit slip is ' + ctx['dep_tok'] + ' dollars.',
        'Section F. Drawer',
        'The sales cash counted at close excludes the opening cash and is ' + ctx['count_tok'] + ' dollars.',
    ])


def render_slip(ctx):
    return NL.join([
        'COUNTER CLOSE SLIP',
        ctx['station'] + ' close at the ' + ctx['when'] + '.',
        ctx['person'] + ' dropped this slip in the office with the guest checks.',
        ctx['color'],
        'Compile the cash receipts before the next crew rings anything.',
        'Receipts',
        lines_block(ctx, 9),
        'The lines above are the whole tape for this drawer. Card lines and gift lines are not drawer cash.',
        'House ' + ctx['store'],
        'Sales cash counted after the starting cash was removed: ' + ctx['count_tok'] + ' dollars',
        'Balance the cash receipts to that sales cash.',
        'Date of business ' + ctx['date'],
        'Cash placed in the drawer at opening ' + ctx['open_tok'] + ' dollars',
        'Deposit slip ' + ctx['dep_tok'] + ' dollars',
        'Guest checks sit behind this slip. No other drawer was added.',
    ])


RENDERERS = [
    render_tape,
    render_memo,
    render_packet,
    render_worksheet,
    render_email,
    render_checklist,
    render_log,
    render_card,
    render_audit,
    render_slip,
]


def check_case(text, facts, lines, when):
    if not has_phrase(text, facts['store']):
        raise RuntimeError('store missing')
    if not has_phrase(text, facts['business_date']):
        raise RuntimeError('date missing')
    if not has_number(text, json.dumps(facts['opening_float'])):
        raise RuntimeError('opening missing')
    if not has_number(text, json.dumps(facts['counted_cash'])):
        raise RuntimeError('count missing')
    if not has_number(text, json.dumps(facts['deposit_amount'])):
        raise RuntimeError('deposit missing')
    for ln in lines:
        if json.dumps(ln['amount']) != ln['token']:
            raise RuntimeError('line drift')
        if not has_phrase(text, ln['cue']):
            raise RuntimeError('cue missing')
        if not has_number(text, ln['token']):
            raise RuntimeError('line amount missing')
    low = text.lower()
    if 'compile the cash receipts' not in low:
        raise RuntimeError('compile missing')
    if 'balance the cash receipts' not in low:
        raise RuntimeError('balance missing')
    if when not in low:
        raise RuntimeError('when missing')
    banned = (
        'opening_float',
        'counted_cash',
        'deposit_amount',
        'sales_lines',
        'business_date',
        'gift_card',
    )
    for key in banned:
        if key in text:
            raise RuntimeError('schema key leaked')


def zero_amount():
    num, tok = cents_amount(0)
    return num, tok, 0


def build_lines(bag, index, used, date):
    order = bag.shuffle(PATTERNS[index % len(PATTERNS)])
    lines = []
    for tender in order:
        lo, hi = RANGES[tender]
        num, tok, cents = claim(bag.num(lo, hi), used, date)
        lines.append({
            'tender': tender,
            'amount': num,
            'token': tok,
            'cue': cue_for(bag, tender, index),
            'cents': cents,
        })
    return lines


def build_case(seed, index):
    bag = Bag(seed, index)
    date = choose_date(bag)
    kind_at = (index * 5 + bag.num(0, len(KINDS) - 1)) % len(KINDS)
    store = PLACES[index % len(PLACES)] + ' ' + KINDS[kind_at]
    used = set()
    lines = build_lines(bag, index, used, date)
    slot = index % 10
    if slot == 4:
        open_num, open_tok, open_cents = zero_amount()
        used.add('0')
    else:
        open_num, open_tok, open_cents = claim(bag.num(6000, 35000), used, date)
    cash_cents = 0
    refund_cents = 0
    for ln in lines:
        if ln['tender'] == 'cash':
            cash_cents += ln['cents']
        elif ln['tender'] == 'refund':
            refund_cents += ln['cents']
    net = cash_cents - refund_cents
    mode = index % 4
    if mode == 0:
        want = net
    elif mode == 1:
        want = net - 525
    elif mode == 2:
        want = net + 815
    else:
        want = net - 255
    if want < 100:
        want = net + 1337
    count_num, count_tok, count_cents = claim(want, used, date)
    if slot == 7:
        dep_num, dep_tok, dep_cents = zero_amount()
        used.add('0')
    elif slot == 0 or slot == 3:
        dep_num, dep_tok, dep_cents = count_num, count_tok, count_cents
    elif slot == 5:
        dep_num, dep_tok, dep_cents = open_num, open_tok, open_cents
    else:
        dep_num, dep_tok, dep_cents = claim(count_cents + 640 + (index * 17), used, date)
    when = 'end of the day' if slot % 2 == 0 else 'end of the shift'
    ctx = {
        'store': store,
        'date': date,
        'open_tok': open_tok,
        'count_tok': count_tok,
        'dep_tok': dep_tok,
        'lines': lines,
        'station': STATIONS[index % len(STATIONS)],
        'person': PEOPLE[index % len(PEOPLE)],
        'color': COLOR[index % len(COLOR)],
        'when': when,
    }
    text = RENDERERS[slot](ctx)
    facts = {
        'store': store,
        'business_date': date,
        'opening_float': open_num,
        'sales_lines': [{'tender': ln['tender'], 'amount': ln['amount']} for ln in lines],
        'counted_cash': count_num,
        'deposit_amount': dep_num,
    }
    check_case(text, facts, lines, when)
    return {
        'id': 'v-t913-' + str(index).zfill(2),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.exit(2)
    seen = set()
    for index in range(args.per_task):
        row = build_case(args.seed, index)
        folded = ' '.join(row['input'].lower().split())
        if folded in seen:
            row['input'] = row['input'] + NL + 'Packet leaf ' + LEAVES[index % len(LEAVES)]
            folded = ' '.join(row['input'].lower().split())
        seen.add(folded)
        sys.stdout.write(json.dumps(row, allow_nan=False) + NL)


if __name__ == '__main__':
    main()
