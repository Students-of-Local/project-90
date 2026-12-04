import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE = 1147

FIRST = (
    'Alma', 'Brent', 'Cora', 'Denis', 'Edie', 'Farid', 'Greta', 'Hugh',
    'Inez', 'Jules', 'Kira', 'Lance', 'Mina', 'Nils', 'Opal', 'Perry',
    'Rhea', 'Seth', 'Tova', 'Wes', 'Boyd', 'Cleo',
)
LAST = (
    'Almquist', 'Braddock', 'Corwin', 'Delaney', 'Elwood', 'Fenwick',
    'Gresham', 'Holcomb', 'Ingram', 'Jessup', 'Keating', 'Lowry',
    'Minton', 'Nesbit', 'Ostler', 'Penrose', 'Redding', 'Sutter',
    'Tilling', 'Underwood', 'Voss', 'Yarrow',
)

SCENARIOS = (
    ('check_cash', 'yes', 'no', 'zero', 'inside'),
    ('card_advance', 'yes', 'no', 'pos', 'inside'),
    ('check_cash', 'yes', 'no', 'pos', 'exact_both'),
    ('card_advance', 'yes', 'no', 'zero', 'exact_single'),
    ('check_cash', 'yes', 'no', 'pos', 'over_single'),
    ('card_advance', 'yes', 'no', 'pos', 'over_daily'),
    ('check_cash', 'no', 'yes', 'pos', 'over_both'),
    ('card_advance', 'yes', 'yes', 'pos', 'over_single'),
    ('check_cash', 'yes', 'no', 'pos', 'neg_daily'),
    ('card_advance', 'no', 'no', 'pos', 'inside'),
)

TYPE_CUES = {
    'check_cash': ('check cashing', 'cash check'),
    'card_advance': ('card advance', 'credit advance'),
}
ID_CUES = {
    'yes': ('ID verified', 'id ok'),
    'no': ('ID not verified', 'no id'),
}
CB_CUES = {
    'yes': ('chargeback on file', 'chargeback flag'),
    'no': ('no chargeback',),
}

OPENINGS = (
    'Night packet left at the Larkspur cage for the closer on the swing watch.',
    'Phone note taken at the Millhouse window during the daylight watch.',
    'Trainee observer sheet from the graveyard watch at the Orchard cage.',
    'Rubber-banded packet from the Hearthside window, swing watch.',
    'Dispute folder cover opened at the Pebblecourt cage on the daylight watch.',
    'Drop-box note from the Windrow window, graveyard watch.',
    'Supervisor margin transcribed at the Sable cage during the swing watch.',
    'Intercom log from the Copperkettle window on the daylight watch.',
    'Vault pickup sheet for the Ashlan cage, graveyard watch.',
    'Relief handover at the Bramble window during the swing watch.',
)
CLOSINGS = (
    'The closer keeps this packet at the window until the drawer is locked.',
    'Read the lines back to the pit before bills leave the drawer.',
    'The trainer waits while the trainee reads every line.',
    'A rubber band holds the pages in this order.',
    'File this cover in front of earlier voided chits for the same patron.',
    'The drop box clerk set this note on top of the sealed envelope.',
    'The margin note was transcribed after the supervisor walked away.',
    'The intercom log ends when the pit hangs up.',
    'Vault will not take the strap until this sheet is complete.',
    'The relief cashier reads this before taking the drawer.',
)
MESS = (
    'A pencil line above the sum was struck through and carries no figure.',
    'Coffee dried on the corner of the policy card.',
    'The patron signed in ink and then waited at the glass.',
    'The strap for this window is still sealed.',
    'A void stamp sits on an older chit with the figure scratched out.',
    'The closer paper-clipped these pages to the shift log.',
    'Pit asked the cage to read the screen before any bills move.',
    'The drawer key is on the hook, not in the packet.',
    'This copy stays with the cage and the patron keeps the duplicate.',
    'The supervisor initialed the margin in pencil.',
)
ORDERS = (
    ('patron', 'cue', 'paper', 'face', 'fee', 'cap', 'left', 'id', 'cb', 'mess', 'action'),
    ('fee', 'cap', 'cb', 'id', 'patron', 'cue', 'face', 'left', 'paper', 'action', 'mess'),
    ('paper', 'patron', 'id', 'cue', 'face', 'cb', 'left', 'cap', 'fee', 'action', 'mess'),
    ('left', 'patron', 'face', 'cue', 'id', 'cb', 'cap', 'fee', 'paper', 'mess', 'action'),
    ('id', 'cb', 'cap', 'fee', 'face', 'cue', 'left', 'paper', 'patron', 'action', 'mess'),
    ('action', 'patron', 'face', 'cue', 'paper', 'fee', 'cap', 'id', 'left', 'cb', 'mess'),
    ('mess', 'cb', 'left', 'fee', 'patron', 'face', 'paper', 'cue', 'id', 'cap', 'action'),
    ('cue', 'patron', 'cap', 'fee', 'left', 'face', 'cb', 'id', 'paper', 'mess', 'action'),
    ('paper', 'left', 'id', 'face', 'cue', 'cb', 'fee', 'patron', 'cap', 'action', 'mess'),
    ('cap', 'fee', 'left', 'cb', 'id', 'paper', 'face', 'cue', 'patron', 'mess', 'action'),
)


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        digest = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], 'big')

    def integer(self, lo, hi):
        span = hi - lo + 1
        if span <= 0:
            raise RuntimeError('empty range')
        return lo + self.take() % span

    def pick(self, seq):
        return seq[self.take() % len(seq)]


def shuffle(bag, items):
    items = list(items)
    i = len(items) - 1
    while i > 0:
        j = bag.take() % (i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def amounts(bag, rel):
    if rel == 'inside':
        single = bag.integer(200, 6000)
        daily = bag.integer(single + 1, single + 5000)
        req = bag.integer(40, single - 1)
    elif rel == 'exact_both':
        single = bag.integer(80, 6000)
        req = single
        daily = single
    elif rel == 'exact_single':
        single = bag.integer(80, 6000)
        req = single
        daily = bag.integer(single + 1, single + 5000)
    elif rel == 'over_single':
        single = bag.integer(80, 4000)
        req = bag.integer(single + 1, single + 3000)
        daily = bag.integer(req, req + 4000)
    elif rel == 'over_daily':
        daily = 0
        req = bag.integer(40, 3000)
        single = bag.integer(req, req + 4000)
    elif rel == 'over_both':
        single = bag.integer(40, 2500)
        daily = bag.integer(0, 2500)
        if 0 < daily < 40:
            daily = 0
        req = max(single, daily) + bag.integer(1, 2000)
    elif rel == 'neg_daily':
        daily = -bag.integer(40, 4000)
        single = bag.integer(100, 6000)
        req = bag.integer(40, single - 1)
    else:
        raise RuntimeError(rel)
    return req, single, daily


def money(n):
    mag = abs(n)
    body = f'{mag:,}' if mag >= 1000 else str(mag)
    if n < 0:
        return '-' + body
    return '$' + body


def fee_text(value, words):
    num = f'{value:.1f}' if isinstance(value, float) else str(value)
    if words:
        return num + ' percent'
    return num + '%'


def fee_for(bag, mode):
    if mode == 'zero':
        return 0
    step = bag.integer(1, 25)
    whole, rem = divmod(step, 2)
    if rem:
        return whole + 0.5
    return whole


def person(bag, seen):
    for _ in range(60):
        name = bag.pick(FIRST) + ' ' + bag.pick(LAST)
        if name not in seen:
            seen.append(name)
            return name
    name = bag.pick(FIRST) + ' Lee ' + bag.pick(LAST)
    seen.append(name)
    return name


def slip_code(bag):
    alphabet = 'abcdefghjkmnpqrstuvwxyz'
    chars = []
    for _ in range(4):
        chars.append(alphabet[bag.take() % len(alphabet)])
    return ''.join(chars)


def cue_from(counter, group, value, options, offset):
    key = (group, value)
    k = counter.get(key, 0)
    counter[key] = k + 1
    return options[(k + offset) % len(options)]


def lines_for(style, ctx):
    patron = ctx['patron']
    cue = ctx['cue']
    face = ctx['face']
    fee = ctx['fee']
    cap = ctx['cap']
    left = ctx['left']
    idcue = ctx['id']
    cbcue = ctx['cb']
    if style == 0:
        bits = {
            'patron': f'The ledger line names {patron}.',
            'cue': f'The request line asks for {cue}.',
            'face': f'The sum on the request line reads {face}.',
            'fee': f'The advance fee rate on the policy line prints {fee}.',
            'cap': f'The single-transaction limit on the policy line prints {cap}.',
            'left': f'The remaining daily limit on the register line prints {left}.',
            'id': f'The identification stamp reads {idcue}.',
            'cb': f'The marker on the register reads {cbcue}.',
        }
    elif style == 1:
        bits = {
            'patron': f'Patron written on the ledger line: {patron}.',
            'cue': f'Service named on the request line: {cue}.',
            'face': f'Asked sum copied from the request line shows {face}.',
            'fee': f'Policy line for the advance fee rate shows {fee}.',
            'cap': f'Policy line for the single-transaction limit shows {cap}.',
            'left': f'Register line for the remaining daily limit shows {left}.',
            'id': f'Identification stamp on the chit: {idcue}.',
            'cb': f'Account marker on the screen: {cbcue}.',
        }
    else:
        bits = {
            'patron': f'Copied onto the ledger line: {patron}.',
            'cue': f'Window work named on the request line: {cue}.',
            'face': f'Payout sum written on the request line shows {face}.',
            'fee': f'Advance fee rate, as printed on the policy line, shows {fee}.',
            'cap': f'Single-transaction limit, as printed on the policy line, shows {cap}.',
            'left': f'Remaining daily limit, as printed on the register line, shows {left}.',
            'id': f'Result of the identification check: {idcue}.',
            'cb': f'Screen marker for this patron: {cbcue}.',
        }
    if ctx['tt'] == 'check_cash':
        bits['paper'] = 'A personal check from a neighborhood bank lies on the glass.'
        bits['action'] = 'Cash the check for this patron from the drawer once the lines are read.'
    else:
        bits['paper'] = 'A bank card from the patron lies on the glass.'
        bits['action'] = 'Process the card advance for this patron from the drawer once the lines are read.'
    bits['mess'] = ctx['mess']
    return bits


def render(template, ctx):
    bits = lines_for(template % 3, ctx)
    body = NL.join(bits[key] for key in ORDERS[template])
    opening = OPENINGS[template] + ' Packet mark ' + ctx['slip'] + '.'
    return opening + NL + NL + body + NL + NL + CLOSINGS[template]


def one_row(bag, index, scenario, template, offsets, seen, counter):
    tt, idv, cb, fee_mode, rel = scenario
    req, single, daily = amounts(bag, rel)
    fee = fee_for(bag, fee_mode)
    patron = person(bag, seen)
    type_off, id_off, cb_off = offsets
    cue = cue_from(counter, 'type', tt, TYPE_CUES[tt], type_off)
    idcue = cue_from(counter, 'id', idv, ID_CUES[idv], id_off)
    cbcue = cue_from(counter, 'cb', cb, CB_CUES[cb], cb_off)
    slip = slip_code(bag)
    ctx = {
        'tt': tt,
        'patron': patron,
        'cue': cue,
        'face': money(req),
        'fee': fee_text(fee, index % 2 == 1),
        'cap': money(single),
        'left': money(daily),
        'id': idcue,
        'cb': cbcue,
        'mess': MESS[template],
        'slip': slip,
    }
    facts = {
        'patron': patron,
        'transaction_type': tt,
        'requested_usd': req,
        'fee_rate_pct': fee,
        'single_limit_usd': single,
        'daily_remaining_usd': daily,
        'id_verified': idv,
        'chargeback_flag': cb,
    }
    return {
        'id': f'v-1147-{index:02d}-{slip}',
        'sample_no': SAMPLE,
        'input': render(template, ctx),
        'facts': facts,
    }


def build_rows(seed, count):
    if count < 1:
        return []
    bag = Bag(seed)
    order_s = shuffle(bag, range(len(SCENARIOS)))
    order_t = shuffle(bag, range(10))
    offsets = (bag.take(), bag.take(), bag.take())
    seen = []
    counter = {}
    rows = []
    for i in range(count):
        rows.append(one_row(
            bag, i, SCENARIOS[order_s[i % 10]], order_t[i % 10], offsets, seen, counter,
        ))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + NL)


if __name__ == '__main__':
    main()
