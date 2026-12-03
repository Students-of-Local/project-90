'''Blind validation cases for balances, totals, and commissions.'''
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1171

NAMES = (
    'Maple Ledger Desk',
    'North Pier Clerical',
    'Cedar Route Office',
    'Elm Street Filing',
    'Quartz Admin Pool',
    'Linden Copy Room',
    'Birch Window Claims',
    'Sable Docket Unit',
    'Wren Postal Cage',
    'Ivy Counter Fund',
    'Pebble Invoice Desk',
    'Hearth Roster Office',
    'Lantern File Nook',
    'Cobalt Stamp Desk',
    'Meadow Bond Window',
    'Kindling Supply Co',
    'Foothill Records Co',
    'Red Lantern Clerical Co',
)

WHOLE_RATES = (
    '1', '2', '3', '4', '5', '6', '7', '8', '9',
    '11', '12', '13', '15', '16', '18', '22', '23', '24', '25', '33', '35', '45',
)

FRAC_RATES = (
    '1.5', '2.5', '3.5', '4.5', '6.5', '7.5', '8.5', '9.5',
    '12.5', '13.5', '15.5', '2.25', '3.25', '4.25', '6.25', '7.25',
    '8.75', '9.75', '11.25', '11.75', '13.25', '15.75',
)

PATTERNS = (
    ('deposit', 'withdrawal'),
    ('credit',),
    ('withdrawal', 'credit', 'debit'),
    ('debit', 'withdrawal'),
    ('deposit', 'debit', 'credit', 'withdrawal'),
    ('credit', 'deposit', 'withdrawal', 'debit', 'deposit'),
    ('withdrawal',),
    ('deposit', 'credit', 'deposit'),
    ('debit', 'withdrawal'),
    ('credit', 'debit', 'withdrawal', 'deposit'),
)

CUE_KIND = {
    'deposit': 'credit',
    'credit': 'credit',
    'withdrawal': 'debit',
    'debit': 'debit',
}


def fail(message):
    sys.stderr.write(message + '\n')
    sys.exit(1)


def anchor_digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed, n, attempt=0):
        self.seed = str(seed)
        self.n = n
        self.attempt = attempt
        first = anchor_digest(self.seed, self.n)
        if attempt:
            self._block = hashlib.sha256(first + str(attempt).encode()).digest()
        else:
            self._block = first
        self._i = 0

    def _pull(self):
        if self._i >= len(self._block):
            self._block = hashlib.sha256(
                self._block + f'{self.seed}-{self.n}-{self.attempt}'.encode()
            ).digest()
            self._i = 0
        value = self._block[self._i]
        self._i += 1
        return value

    def randint(self, lo, hi):
        span = hi - lo + 1
        value = 0
        for _ in range(4):
            value = (value << 8) | self._pull()
        return lo + (value % span)


def parse_canon(canon):
    if not canon or canon[0] == '-':
        return None
    try:
        if '.' in canon:
            if canon.count('.') != 1:
                return None
            num = json.loads(canon)
        else:
            if not canon.isdigit() or (len(canon) > 1 and canon[0] == '0'):
                return None
            num = int(canon)
    except ValueError:
        return None
    if isinstance(num, bool) or json.dumps(num) != canon:
        return None
    return num


def clash(left, right):
    return left in right or right in left


def digit_runs(text):
    runs = []
    current = []
    for ch in text:
        if ch.isdigit():
            current.append(ch)
        elif current:
            runs.append(''.join(current))
            current = []
    if current:
        runs.append(''.join(current))
    return runs


def _digits(bag, length):
    chars = [str(bag.randint(1, 9))]
    extra = 1
    while extra < length:
        chars.append(str(bag.randint(0, 9)))
        extra += 1
    return ''.join(chars)


def take_number(bag, banned, kind):
    if kind == 'penny':
        num = parse_canon('0.01')
        if num is None or any(clash('0.01', item) for item in banned):
            return None
        return num, '0.01'
    tries = 0
    while tries < 2000:
        tries += 1
        if kind == 'whole':
            canon = _digits(bag, bag.randint(2, 5))
        elif kind == 'big':
            canon = _digits(bag, bag.randint(4, 6))
        elif bag.randint(0, 3) == 0:
            cent = bag.randint(1, 99)
            canon = ('0.' + f'{cent:02d}').rstrip('0')
        else:
            cent = bag.randint(1, 99)
            canon = (_digits(bag, bag.randint(1, 4)) + '.' + f'{cent:02d}').rstrip('0')
        num = parse_canon(canon)
        if num is None:
            continue
        if any(clash(canon, item) for item in banned):
            continue
        return num, canon
    return None


def take_rate(bag, banned, mode):
    if mode == 'zero':
        if any(clash('0', item) for item in banned):
            return None
        return 0, '0'
    modes = ('frac', 'whole') if mode == 'frac' else ('whole', 'frac')
    for current in modes:
        pool = FRAC_RATES if current == 'frac' else WHOLE_RATES
        start = bag.randint(0, len(pool) - 1)
        step = 0
        while step < len(pool):
            canon = pool[(start + step) % len(pool)]
            step += 1
            num = parse_canon(canon)
            if num is None:
                continue
            if any(clash(canon, item) for item in banned):
                continue
            return num, canon
    return None


def take_opening(bag, banned, tid):
    if tid == 1:
        if any(clash('0', item) for item in banned):
            return None
        return 0, '0'
    kinds = ('cents', 'whole') if tid in (0, 4, 8) else ('whole',)
    neg = tid == 0
    for kind in kinds:
        tries = 0
        while tries < 40:
            tries += 1
            got = take_number(bag, banned, kind)
            if got is None:
                break
            num, canon = got
            if not neg:
                return num, canon
            neg_num = -num
            if json.dumps(neg_num) == '-' + canon:
                return neg_num, canon
            banned.append(canon)
    return None


def take_sales(bag, banned, tid):
    if tid == 2:
        if any(clash('0', item) for item in banned):
            return None
        return 0, '0'
    order = ('cents', 'big', 'whole') if tid in (4, 9) else ('big', 'whole')
    for kind in order:
        got = take_number(bag, banned, kind)
        if got is not None:
            return got
    return None


def take_amount(bag, banned, tid, t_i):
    if tid == 5 and t_i == 0:
        got = take_number(bag, banned, 'penny')
        if got is not None:
            return got
    if tid in (6, 7) or t_i % 2 == 1:
        order = ('whole', 'cents')
    else:
        order = ('cents', 'whole')
    for kind in order:
        got = take_number(bag, banned, kind)
        if got is not None:
            return got
    return None


def show_money(canon, negative, dollar):
    if negative:
        return '-' + canon
    if dollar:
        return '$' + canon
    return canon


def show_rate(canon, as_word):
    if as_word:
        return canon + ' percent'
    return canon + '%'


def count_phrase(text, phrase):
    count = 0
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return count
        before = text[i - 1] if i else ' '
        after_pos = i + len(phrase)
        after = text[after_pos] if after_pos < len(text) else ' '
        if not (before.isalnum() or before == '_') and not (after.isalnum() or after == '_'):
            count += 1
        start = i + 1


def number_stated(text, canon):
    start = 0
    while True:
        i = text.find(canon, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ' '
        if before == '$':
            before = text[i - 2] if i >= 2 else ' '
        after_pos = i + len(canon)
        after = text[after_pos] if after_pos < len(text) else ' '
        before_ok = not (before.isdigit() or before == '.')
        after_ok = True
        if after.isdigit():
            after_ok = False
        elif after == '.' and after_pos + 1 < len(text) and text[after_pos + 1].isdigit():
            after_ok = False
        if before_ok and after_ok:
            return True
        start = i + 1


def text_ok(text, name, opening, sales, rate, rate_shown, entries, canons):
    if count_phrase(text, name) < 1:
        return False
    if not number_stated(text, json.dumps(opening)):
        return False
    if not number_stated(text, json.dumps(sales)):
        return False
    if not number_stated(text, json.dumps(rate)):
        return False
    if rate_shown not in text:
        return False
    if sorted(digit_runs(text)) != sorted(digit_runs(' '.join(canons))):
        return False
    need = {}
    for cue, shown in entries:
        if shown not in text:
            return False
        need[cue] = need.get(cue, 0) + 1
    for cue in ('deposit', 'credit', 'withdrawal', 'debit'):
        if count_phrase(text, cue) != need.get(cue, 0):
            return False
    return True


def render_closeout(name, opening_shown, sales_shown, rate_shown, entries):
    posted = '\n'.join(('- ' + cue + ' ' + shown for cue, shown in entries))
    parts = [
        'FRONT OFFICE CLOSEOUT',
        'Shift sheet for ' + name,
        'Window: west clerical counter',
        'Count session: March filing week',
        '',
        'Drawer at open: ' + opening_shown,
        '',
        'Lines accepted this shift, in posting order:',
        posted,
        '',
        'Commission clip from the sales pad',
        'Rate applied on the clip: ' + rate_shown,
        'Sales the rate applies to: ' + sales_shown,
        '',
        'The supervisor on duty computes the drawer balance, the posted total, and the commission, then signs the sheet.',
        'Prepared for the admin file. No other drawer is on this sheet.',
        'Signature line follows filing. The clip stays stapled to the closeout.',
    ]
    return '\n'.join(parts)


def render_email(name, opening_shown, sales_shown, rate_shown, entries):
    cue, shown = entries[0]
    parts = [
        'To: shift supervisor',
        'From: window clerk',
        'Subject: posting against a fresh drawer',
        '',
        name + ' opened today at ' + opening_shown + ' before any line was accepted.',
        'The only accepted line is a ' + cue + ' of ' + shown + ' and the clerk stopped there.',
        'Please compute the balance and total that activity.',
        '',
        'The commission note sits under the sales pad.',
        'Sales written up for commission come to ' + sales_shown + ' on that note.',
        'Rate to use: ' + rate_shown + ' when you compute the commission.',
        '',
        'Send back the balance, the activity total, and the commission once the drawer is checked.',
        'This note covers one account only.',
    ]
    return '\n'.join(parts)


def render_statement(name, opening_shown, sales_shown, rate_shown, entries):
    letters = 'ABCDEFGHIJ'
    posted_lines = []
    for i, (cue, shown) in enumerate(entries):
        posted_lines.append('Posting ' + letters[i] + ': ' + cue + ' ' + shown)
    parts = [
        'Statement copy pulled for the supervisor tray.',
        'Name printed on the card: ' + name,
        'Carried forward ' + opening_shown + ' at the top of the card.',
        '',
        'Posted items follow in order.',
        '\n'.join(posted_lines),
        '',
        'Commission addendum attached to this copy',
        'Eligible sales ' + sales_shown + ' are listed on the addendum.',
        'Stated rate ' + rate_shown + ' is printed beside those sales.',
        '',
        'Use this copy to compute the running balance, the item total, and the commission.',
        'Earlier months are not reprinted on this copy.',
    ]
    return '\n'.join(parts)


def render_huddle(name, opening_shown, sales_shown, rate_shown, entries):
    posted = '\n'.join(('Outgoing line (' + cue + ') ' + shown for cue, shown in entries))
    parts = [
        'Notes from the Monday admin huddle',
        'Present: the first-line supervisor and the window lead',
        '',
        'Account under review: ' + name,
        'Balance brought forward ' + opening_shown + ' on the card in the folder.',
        '',
        'The huddle accepted these outgoing lines only',
        posted,
        '',
        'Commission for this account uses rate ' + rate_shown + ' for the period.',
        'The sales book for that commission shows ' + sales_shown + ' as the base.',
        '',
        'Action for the supervisor: compute the balance after the outgoing lines, total those lines, and compute the commission before the notes are filed.',
        'No other account was discussed for figures.',
    ]
    return '\n'.join(parts)


def render_workup(name, opening_shown, sales_shown, rate_shown, entries):
    posted = '\n'.join(('Activity ' + cue + ' recorded at ' + shown for cue, shown in entries))
    parts = [
        'Workup sheet requested by the supervisor',
        '',
        'Commission block',
        'Apply ' + rate_shown + ' to sales of ' + sales_shown + ' when computing the commission.',
        '',
        'Activity block, top to bottom',
        posted,
        '',
        'Certification',
        'Certified for ' + name + '.',
        'Opening figure written above the lines is ' + opening_shown + ' on the pencil copy.',
        '',
        'From this sheet compute the commission, total the activity, and compute the balance.',
        'Nothing outside these blocks is in the calculation.',
    ]
    return '\n'.join(parts)


def render_strip(name, opening_shown, sales_shown, rate_shown, entries):
    posted = ' | '.join((cue + ' ' + shown for cue, shown in entries))
    parts = [
        'Tally strip transcribed from the window clipboard',
        'Holder ' + name,
        '',
        'Open figure ' + opening_shown + ' sits on the left edge.',
        'Entries down the strip:',
        posted,
        '',
        'Sales column reads ' + sales_shown + ' for the commission base.',
        'Commission column reads ' + rate_shown + ' as the rate in force.',
        '',
        'Compute the balance, the total of the strip, and the commission.',
        'Blank rows on the paper strip were not transcribed.',
    ]
    return '\n'.join(parts)


def render_courier(name, opening_shown, sales_shown, rate_shown, entries):
    cue, shown = entries[0]
    parts = [
        'Courier envelope for the clerical supervisor',
        'Contents: one account card and one commission stub',
        'Hand off before the office closes',
        '',
        'Card heading ' + name,
        'Starting balance on the card ' + opening_shown + ' is underlined.',
        'Single movement recorded on the card: ' + cue + ' ' + shown + ' near the bottom.',
        '',
        'Stub attached to the card',
        'Sales on the stub ' + sales_shown + ' are the commission base.',
        'Rate circled on the stub ' + rate_shown + ' is the one to apply.',
        '',
        'The receiver computes the card balance, the movement total, and the commission from this envelope only.',
        'Do not mix in the route slip.',
    ]
    return '\n'.join(parts)


def render_schedules(name, opening_shown, sales_shown, rate_shown, entries):
    posted = '\n'.join(('Cash entry ' + cue + ' ' + shown for cue, shown in entries))
    parts = [
        'Schedule A, cash side',
        'Account printed on Schedule A: ' + name,
        'Balance at the start of Schedule A: ' + opening_shown + ' per the prior close.',
        'Cash entries:',
        posted,
        '',
        'Schedule B, commission side',
        'Sales base ' + sales_shown + ' is the only sales figure on Schedule B.',
        'Rate on Schedule B is ' + rate_shown + ' for this packet.',
        '',
        'Compute a balance and a total from Schedule A.',
        'Compute the commission from Schedule B.',
        'File the two schedules as one packet for the supervisor.',
    ]
    return '\n'.join(parts)


def render_slip(name, opening_shown, sales_shown, rate_shown, entries):
    posted = '\n'.join(('Movement noted as ' + cue + ' for ' + shown for cue, shown in entries))
    parts = [
        'While you were out',
        'Left for the supervisor of the clerical pool',
        '',
        'Please update the balance for ' + name + '.',
        'Starting point written on the chair copy: ' + opening_shown + ' in ink.',
        'Movements the clerk wrote underneath:',
        posted,
        '',
        'Pink slip for commission',
        'Sales figure ' + sales_shown + ' is what the pink slip names.',
        'Rate printed on the pink slip: ' + rate_shown + ' beside the sales figure.',
        '',
        'This note is the source for the balance, the total of the movements, and the commission.',
        'No phone figures were copied onto it.',
    ]
    return '\n'.join(parts)


def render_log(name, opening_shown, sales_shown, rate_shown, entries):
    posted = '\n'.join(('There is a ' + cue + ' of ' + shown + ' on the page.' for cue, shown in entries))
    parts = [
        'Weekly log for the west clerical unit',
        'Sales we will use for commission: ' + sales_shown + ' as written in the log header.',
        'Rate the log says to apply: ' + rate_shown + ' under that sales line.',
        '',
        'The log names the account as ' + name + '.',
        'The week began at ' + opening_shown + ' according to the carrying line.',
        '',
        'Captured entries, from the top of the page:',
        posted,
        '',
        'Compute the commission, the total of the captured entries, and the week-ending balance from this log alone.',
        'The log page is the whole source.',
    ]
    return '\n'.join(parts)


RENDERERS = (
    render_closeout,
    render_email,
    render_statement,
    render_huddle,
    render_workup,
    render_strip,
    render_courier,
    render_schedules,
    render_slip,
    render_log,
)


def wording_key(text):
    chars = []
    in_run = False
    for ch in text:
        if ch.isdigit():
            if not in_run:
                chars.append('0')
                in_run = True
        else:
            in_run = False
            chars.append(ch)
    return ' '.join(''.join(chars).split())


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def valid_id(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    body = value[2:]
    if not 1 <= len(body) <= 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def valid_facts(facts):
    keys = [
        'account_name',
        'opening_balance',
        'transactions',
        'commission_rate_percent',
        'sales_total',
    ]
    if list(facts.keys()) != keys:
        return False
    name = facts['account_name']
    if not isinstance(name, str) or name.strip() == '' or name != name.strip():
        return False
    if not is_number(facts['opening_balance']):
        return False
    if not is_number(facts['sales_total']) or facts['sales_total'] < 0:
        return False
    if not is_number(facts['commission_rate_percent']) or facts['commission_rate_percent'] < 0:
        return False
    txns = facts['transactions']
    if not isinstance(txns, list) or not txns:
        return False
    for txn in txns:
        if list(txn.keys()) != ['kind', 'amount']:
            return False
        if txn['kind'] not in ('credit', 'debit'):
            return False
        if not is_number(txn['amount']) or not txn['amount'] > 0:
            return False
    return True


def choose_names(seed, n):
    bag = Bag(seed, 99991, 0)
    pool = list(NAMES)
    i = len(pool) - 1
    while i > 0:
        j = bag.randint(0, i)
        pool[i], pool[j] = pool[j], pool[i]
        i -= 1
    if n <= len(pool):
        return pool[:n]
    out = []
    while len(out) < n:
        out.extend(pool)
    return out[:n]


def build_one(seed, index, name, attempt):
    bag = Bag(seed, index, attempt)
    tid = index % 10
    cues = PATTERNS[tid]
    banned = []
    if tid == 3:
        rate_mode = 'zero'
    elif tid in (4, 5, 9):
        rate_mode = 'frac'
    else:
        rate_mode = 'whole'
    got = take_rate(bag, banned, rate_mode)
    if got is None:
        return None
    rate, rate_canon = got
    banned.append(rate_canon)
    got = take_opening(bag, banned, tid)
    if got is None:
        return None
    opening, open_canon = got
    banned.append(open_canon)
    got = take_sales(bag, banned, tid)
    if got is None:
        return None
    sales, sales_canon = got
    banned.append(sales_canon)
    negative_open = tid == 0
    dollar = tid in (0, 2, 5, 8)
    if json.dumps(opening) != ('-' + open_canon if negative_open else open_canon):
        return None
    if json.dumps(sales) != sales_canon or json.dumps(rate) != rate_canon:
        return None
    txns = []
    entries = []
    canons = [open_canon, sales_canon, rate_canon]
    for t_i, cue in enumerate(cues):
        got = take_amount(bag, banned, tid, t_i)
        if got is None:
            return None
        amount, canon = got
        if json.dumps(amount) != canon:
            return None
        banned.append(canon)
        canons.append(canon)
        txns.append({'kind': CUE_KIND[cue], 'amount': amount})
        entries.append((cue, show_money(canon, False, dollar)))
    opening_shown = show_money(open_canon, negative_open, dollar)
    sales_shown = show_money(sales_canon, False, dollar)
    rate_shown = show_rate(rate_canon, tid % 2 == 1)
    text = RENDERERS[tid](name, opening_shown, sales_shown, rate_shown, entries)
    if not text_ok(text, name, opening, sales, rate, rate_shown, entries, canons):
        return None
    facts = {
        'account_name': name,
        'opening_balance': opening,
        'transactions': txns,
        'commission_rate_percent': rate,
        'sales_total': sales,
    }
    return text, facts


def build_rows(seed, n):
    if len(RENDERERS) != 10 or len(PATTERNS) != 10:
        fail('layout table')
    names = choose_names(seed, n)
    rows = []
    folded = set()
    seen_ids = set()
    wordings = {}
    kinds = set()
    index = 0
    while index < n:
        built = None
        attempt = 0
        while attempt < 50:
            built = build_one(seed, index, names[index], attempt)
            attempt += 1
            if built is None:
                continue
            text, facts = built
            folded_key = ' '.join(text.lower().split())
            if folded_key in folded:
                built = None
                continue
            break
        if built is None:
            fail('could not build a validation row')
        text, facts = built
        folded.add(' '.join(text.lower().split()))
        row_id = 'v-s1171-' + f'{index:02d}' + anchor_digest(seed, index).hex()[:6]
        if (not valid_id(row_id)) or row_id in seen_ids or (not valid_facts(facts)):
            fail('bad id or facts')
        seen_ids.add(row_id)
        row = {
            'id': row_id,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        }
        rows.append(row)
        key = wording_key(text)
        wordings[key] = wordings.get(key, 0) + 1
        for txn in facts['transactions']:
            kinds.add(txn['kind'])
        index += 1
    if n >= 2 and wordings and max(wordings.values()) * 2 > n:
        fail('wording is not varied')
    if n >= 1 and not {'credit', 'debit'} <= kinds:
        fail('enum values are missing')
    if len(rows) != n:
        fail('row count')
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        fail('per-task must be non-negative')
    rows = build_rows(str(args.seed), args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
