#!/usr/bin/env python3
'''Blind cases for reporting all positions or trading results.'''
import argparse
import hashlib
import json
import sys

NL = chr(10)

INSTRUMENTS = [
    'Harbor Supply Co',
    'QTX Index Fund',
    'Lumen Rail Preferred',
    'Cedar Municipal Note',
    'Brightline Metals',
    'Northwind Utilities',
    'Palladium Basket',
    'Westfield Grain Trust',
    'Kiln Paper Common',
    'Sable Freight Units',
    'Redoak Timber Fund',
    'Marlow Transit Bond',
    'Ivy Court REIT',
    'Copperline ETF',
    'Holm Energy Partners',
    'Vale Street Bancorp',
    'Orchard Foods Common',
    'Summit Cable Debenture',
    'Prairie Mills Co',
    'Amber Note Series',
    'Glassworks Preferred',
    'Lowell Canal Bond',
    'Hearthstone REIT',
    'Bramble Foods Common',
    'Cinder Rail Units',
    'Mossbank Utilities',
    'Fairhaven Grain Fund',
    'Plover Transit Preferred',
    'Stonewharf Bancorp',
    'Yarrow Mills Co',
    'Harbor Heating Oil',
    'Prairie Wheat Contract',
    'Redoak Copper Lot',
    'Mill Street Soybean',
]

OFFICES = [
    'Mill Street',
    'Redcedar',
    'Westfield',
    'Lowell Canal',
    'Fairhaven',
    'Hearthstone',
    'Mossbank',
    'Plover',
    'Glassworks',
    'Stonewharf',
]

TAGS = [
    'amber', 'birch', 'cedar', 'dune', 'elm', 'flint', 'grove', 'heath', 'iris', 'juniper',
    'kelp', 'lark', 'maple', 'nord', 'osier', 'pine', 'quill', 'reed', 'spruce', 'thistle',
    'umber', 'violet', 'willow', 'yarrow', 'zephyr', 'ash', 'brook', 'cliff', 'daisy', 'fern',
    'glen', 'hazel', 'ivy', 'jade', 'kite', 'lime', 'moss', 'nectar', 'oak', 'pebble',
]

COLORS = [
    'Branch operations asked for the book before the cash meeting.',
    'Compliance will read the memorandum with the account file.',
    'The letter stays in the client folder near the ticket copies.',
    'The packet was assembled from the morning ticket pile.',
    'Night staff left the sheet for the day agent.',
    'The notes were taken after the client asked for an update.',
    'The extract was pulled from the order blotter after the close.',
    'The statement was printed for the monthly folder.',
    'The log was checked against the ticket pile.',
    'The mail was queued for the meeting chair.',
]

LONG_CUES = ('long', 'bought', 'buy')
SHORT_CUES = ('short', 'sold', 'sell')
CLAUSE = {
    'long': 'the position is long',
    'bought': 'the desk bought the name',
    'buy': 'it was a buy order',
    'short': 'the position is short',
    'sold': 'the desk sold the name',
    'sell': 'it was a sell order',
}

# Side, size, closed result, open result. Tied to the row so every seed hits both sides and the flat books.
SPECS = [
    [('long', 'mid', 'zero', 'neg'), ('short', 'small', 'pos', 'pos'), ('long', 'mid', 'smallpos', 'smallneg')],
    [('short', 'mid', 'neg', 'smallneg')],
    [('long', 'one', 'smallpos', 'pos'), ('short', 'mid', 'neg', 'smallpos')],
    [('short', 'small', 'pos', 'largepos'), ('long', 'mid', 'neg', 'smallneg'), ('short', 'mid', 'smallneg', 'pos'), ('long', 'large', 'zero', 'neg')],
    [('short', 'mid', 'pos', 'zero'), ('short', 'small', 'neg', 'zero')],
    [('long', 'large', 'smallpos', 'smallneg')],
    [('long', 'mid', 'neg', 'zero'), ('short', 'small', 'pos', 'smallpos'), ('long', 'mid', 'smallneg', 'largeneg')],
    [('long', 'small', 'neg', 'pos'), ('long', 'mid', 'smallneg', 'smallpos')],
    [('long', 'small', 'zero', 'zero')],
    [('short', 'small', 'largeneg', 'pos'), ('long', 'one', 'smallpos', 'smallneg'), ('short', 'large', 'pos', 'neg'), ('long', 'mid', 'neg', 'smallpos')],
]


def draw(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest, 'big')


class Stream:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def next(self, mod):
        value = draw(self.seed, self.n) % mod
        self.n += 1
        return value


def money(units, quarters, neg):
    if units <= 0:
        units = 0
        quarters = 0
        neg = False
    frac = ('.0', '.25', '.5', '.75')[quarters]
    token = '%s%s' % (units, frac)
    if neg:
        token = '-' + token
    value = json.loads(token)
    dumped = json.dumps(value)
    if dumped != token:
        sys.exit('unstable number')
    return value, token


def gen_qty(seq, mode):
    if mode == 'one':
        return 1
    if mode == 'small':
        return 2 + seq.next(30)
    if mode == 'mid':
        return 40 + seq.next(900)
    if mode == 'large':
        return 10000 + seq.next(20000)
    sys.exit('qty mode')


def gen_pnl(seq, mode):
    if mode == 'zero':
        return money(0, 0, False)
    quarters = seq.next(4)
    span = 1 + seq.next(9)
    if mode == 'smallpos':
        return money(span, quarters, False)
    if mode == 'smallneg':
        return money(span, quarters, True)
    span = 10 + seq.next(4000)
    if mode == 'pos':
        return money(span, quarters, False)
    if mode == 'neg':
        return money(span, quarters, True)
    span = 20000 + seq.next(50000)
    if mode == 'largepos':
        return money(span, quarters, False)
    if mode == 'largeneg':
        return money(span, quarters, True)
    sys.exit('pnl mode')


def cap(text):
    return text[0].upper() + text[1:]


def tag_for(index):
    size = len(TAGS)
    first = TAGS[index % size]
    if index < size:
        return first
    second = TAGS[(index // size) % size]
    if index < size * size:
        return first + ' ' + second
    third = TAGS[(index // (size * size)) % size]
    return first + ' ' + second + ' ' + third


def take_names(seq, count):
    pool = list(INSTRUMENTS)
    picked = []
    for _ in range(count):
        picked.append(pool.pop(seq.next(len(pool))))
    return picked


def render_0(h, ps):
    lines = [
        'NORTH HARBOR SECURITIES',
        'Branch position book for the securities desk',
        'Office %s' % h['office'],
        'Account %s' % h['account'],
        'Session date %s December 2026' % h['day'],
        'Desk mark %s' % h['tag'],
        h['color'],
        'The book lists every open line the sales agent will use to report all positions. Trading results are written on those same lines and are part of that report. Nothing open was dropped.',
    ]
    for p in ps:
        lines.append(
            'We still carry %s. %s. After the morning count, %s units are on the book. The trading result already closed came through at %s dollars, and the trading result still open is %s dollars.'
            % (p['instrument'], cap(p['clause']), p['q_tok'], p['r_tok'], p['u_tok'])
        )
    lines.append('End of the position book.')
    return NL.join(lines)


def render_1(h, ps):
    lines = [
        'TRADING RESULTS MEMORANDUM',
        'Sales agent at the %s office' % h['office'],
        'Session date %s December 2026' % h['day'],
        'Account %s' % h['account'],
        'Desk mark %s' % h['tag'],
        h['color'],
        'This memorandum is the source for reporting trading results. Each result names the open position under it, so the same pages also support a report of all positions.',
    ]
    for p in ps:
        lines.append(
            'The trading result already closed was recorded at USD %s for the line and the trading result still open was recorded at USD %s for the line. Both figures are for %s. %s. The line has %s units open.'
            % (p['r_tok'], p['u_tok'], p['instrument'], cap(p['clause']), p['q_tok'])
        )
    lines.append('No other trading result is outstanding.')
    return NL.join(lines)


def render_2(h, ps):
    lines = [
        'Letter from the %s sales desk' % h['office'],
        'Client account %s' % h['account'],
        'Session date %s December 2026' % h['day'],
        'Desk mark %s' % h['tag'],
        h['color'],
        'Read every paragraph to report all positions and to report the trading results to the client.',
    ]
    for p in ps:
        lines.append(
            'On %s the trading result still open stands at %s dollars. %s. We show %s units. The trading result already closed for the client is %s dollars.'
            % (p['instrument'], p['u_tok'], cap(p['clause']), p['q_tok'], p['r_tok'])
        )
    lines.append('The letter covers the full book.')
    return NL.join(lines)


def render_3(h, ps):
    lines = [
        'CONFIRMATION PACKET',
        'House %s' % h['office'],
        'Desk mark %s' % h['tag'],
        'Account %s' % h['account'],
        'Session date %s December 2026' % h['day'],
        h['color'],
        'Report all positions from the confirms and report the trading results printed under each name.',
    ]
    for n, p in enumerate(ps, 1):
        lines.append(
            'Confirm %s covers %s. %s. We left %s units open on the confirm. The trading result already closed on the ticket is %s dollars. The trading result still open on the ticket is %s dollars.'
            % (n, p['instrument'], cap(p['clause']), p['q_tok'], p['r_tok'], p['u_tok'])
        )
    lines.append('The packet is complete.')
    return NL.join(lines)


def render_4(h, ps):
    lines = [
        'OVERNIGHT SUPERVISION SHEET',
        'Commodities book and securities book',
        'Desk %s' % h['office'],
        'Session date %s December 2026' % h['day'],
        'Account %s' % h['account'],
        'Desk mark %s' % h['tag'],
        h['color'],
        'The day agent reports all positions from this sheet and reports the trading results from this sheet.',
    ]
    for p in ps:
        lines.append(
            'The trading result still open is %s dollars on %s. Against that, the trading result already closed is %s dollars. %s. The unit count on the sheet is %s units.'
            % (p['u_tok'], p['instrument'], p['r_tok'], cap(p['clause']), p['q_tok'])
        )
    lines.append('The sheet ends and every supervised name is included.')
    return NL.join(lines)


def render_5(h, ps):
    lines = [
        'CALL NOTES FOR THE SALES AGENT',
        'Callback desk %s' % h['office'],
        'Account %s' % h['account'],
        'Desk mark %s' % h['tag'],
        'Session date %s December 2026' % h['day'],
        h['color'],
        'On the phone, report the trading results first, then report all positions, and mention only names written here.',
    ]
    for p in ps:
        lines.append(
            'Tell the client that the trading result already closed is %s dollars and that the trading result still open is %s dollars for %s. %s. The size to mention is %s units.'
            % (p['r_tok'], p['u_tok'], p['instrument'], cap(p['clause']), p['q_tok'])
        )
    lines.append('End of the call notes.')
    return NL.join(lines)


def render_6(h, ps):
    lines = [
        'SALES BLOTTER EXTRACT',
        'Daily sales report attachment from %s' % h['office'],
        'Session date %s December 2026' % h['day'],
        'Desk mark %s' % h['tag'],
        'Account %s' % h['account'],
        h['color'],
        'Rows run units, then the name, then the trading result already closed, then how the line was opened, then the trading result still open. Report all positions and the trading results from these rows only.',
    ]
    for p in ps:
        lines.append(
            'The row shows %s units of %s with a trading result already closed of %s dollars. %s. The trading result still open on the row is %s dollars.'
            % (p['q_tok'], p['instrument'], p['r_tok'], cap(p['clause']), p['u_tok'])
        )
    lines.append('End of the blotter extract.')
    return NL.join(lines)


def render_7(h, ps):
    lines = [
        'CLIENT ACCOUNT STATEMENT',
        'Prepared at %s' % h['office'],
        'Account %s' % h['account'],
        'Desk mark %s' % h['tag'],
        'Session date %s December 2026' % h['day'],
        h['color'],
        'The holdings section is for the report of all positions. The trading results section is for the report of trading results. The name is repeated so each section can be read alone.',
        'Holdings section',
    ]
    for p in ps:
        lines.append(
            '%s remains on the statement. %s. The holding is %s units.'
            % (p['instrument'], cap(p['clause']), p['q_tok'])
        )
    lines.append('Trading results section')
    for p in ps:
        lines.append(
            'For %s the trading result already closed is %s dollars and the trading result still open is %s dollars.'
            % (p['instrument'], p['r_tok'], p['u_tok'])
        )
    lines.append('Both sections are complete.')
    return NL.join(lines)


def render_8(h, ps):
    lines = [
        'AFTERNOON DESK LOG',
        'Book kept at %s' % h['office'],
        'Desk mark %s' % h['tag'],
        'Session date %s December 2026' % h['day'],
        'Account %s' % h['account'],
        h['color'],
        'Every entry is included when the agent reports all positions, and the trading results stay on the entry even when the figure is flat.',
    ]
    for p in ps:
        lines.append(
            'Entry follows. %s. The name on the pad is %s. Units open on the pad are %s units. The trading result already closed is %s dollars. The trading result still open is %s dollars.'
            % (cap(p['clause']), p['instrument'], p['q_tok'], p['r_tok'], p['u_tok'])
        )
    lines.append('The log is finished for this session.')
    return NL.join(lines)


def render_9(h, ps):
    lines = [
        'Mail from %s to the morning sales meeting' % h['office'],
        'Session date %s December 2026' % h['day'],
        'Account %s' % h['account'],
        'Desk mark %s' % h['tag'],
        h['color'],
        'Read the mail to report all positions and to report trading results before the cash session. One sentence is one name, and the mail is the whole book.',
    ]
    for p in ps:
        lines.append(
            'Please bring up %s. %s. The trading result still open to quote is %s dollars, the size to quote is %s units, and the trading result already closed to quote is %s dollars.'
            % (p['instrument'], cap(p['clause']), p['u_tok'], p['q_tok'], p['r_tok'])
        )
    lines.append('That mail is the entire book.')
    return NL.join(lines)


RENDERERS = [render_0, render_1, render_2, render_3, render_4, render_5, render_6, render_7, render_8, render_9]


def build_row(seed, index):
    seq = Stream(seed, index * 100)
    spec = SPECS[index % len(SPECS)]
    shift = seq.next(3)
    office = OFFICES[seq.next(len(OFFICES))]
    account = str(100000 + seq.next(900000))
    names = take_names(seq, len(spec))
    shown = []
    facts = []
    for j, item in enumerate(spec):
        side, qmode, rmode, umode = item
        cues = LONG_CUES if side == 'long' else SHORT_CUES
        cue = cues[(index + j + shift) % 3]
        qty = gen_qty(seq, qmode)
        realized, r_tok = gen_pnl(seq, rmode)
        unrealized, u_tok = gen_pnl(seq, umode)
        shown.append({
            'instrument': names[j],
            'clause': CLAUSE[cue],
            'q_tok': str(qty),
            'r_tok': r_tok,
            'u_tok': u_tok,
        })
        facts.append({
            'instrument': names[j],
            'side': side,
            'quantity': qty,
            'realized_pnl': realized,
            'unrealized_pnl': unrealized,
        })
    header = {
        'office': office,
        'account': account,
        'day': str(1 + (index % 28)),
        'tag': tag_for(index),
        'color': COLORS[index % len(COLORS)],
    }
    text = RENDERERS[index % len(RENDERERS)](header, shown)
    return {
        'id': 'v-s1014-%02d' % index,
        'sample_no': 1014,
        'input': text,
        'facts': {'positions': facts},
    }


def words(text):
    found = []
    cur = []
    for ch in text:
        if ch.isalpha():
            cur.append(ch)
        elif cur:
            found.append(''.join(cur))
            cur = []
    if cur:
        found.append(''.join(cur))
    return found


def has_phrase(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ''
        after_at = i + len(phrase)
        after = text[after_at] if after_at < len(text) else ''
        if (not before.isalpha()) and (not after.isalpha()):
            return True
        start = i + 1


def has_number(text, token):
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ''
        end = i + len(token)
        after = text[end] if end < len(text) else ''
        nxt = text[end + 1] if end + 1 < len(text) else ''
        if before.isdigit() or before in '.+':
            start = i + 1
            continue
        if before == '-' and not token.startswith('-'):
            start = i + 1
            continue
        if after.isdigit():
            start = i + 1
            continue
        if after == '.' and nxt.isdigit() and '.' not in token:
            start = i + 1
            continue
        return True


def norm_wording(text):
    parts = []
    i = 0
    size = len(text)
    while i < size:
        if text[i].isdigit():
            while i < size and text[i].isdigit():
                i += 1
            parts.append('0')
        elif text[i].isspace():
            while i < size and text[i].isspace():
                i += 1
            parts.append(' ')
        else:
            parts.append(text[i])
            i += 1
    return ''.join(parts).strip()


def fold_input(text):
    return ' '.join(text.lower().split())


def check_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def check_row(row):
    if set(row) != {'id', 'sample_no', 'input', 'facts'}:
        sys.exit('row keys')
    if row['sample_no'] != 1014 or not check_id(row['id']):
        sys.exit('id or sample')
    text = row['input']
    positions = row['facts']['positions']
    if set(row['facts']) != {'positions'} or not positions:
        sys.exit('facts shape')
    sides = set()
    seen = words(text)
    for p in positions:
        if set(p) != {'instrument', 'side', 'quantity', 'realized_pnl', 'unrealized_pnl'}:
            sys.exit('position keys')
        if p['side'] not in ('long', 'short'):
            sys.exit('side')
        if type(p['quantity']) is not int or p['quantity'] < 1:
            sys.exit('qty')
        if type(p['realized_pnl']) is not float or type(p['unrealized_pnl']) is not float:
            sys.exit('pnl type')
        if not str(p['instrument']).strip() or not has_phrase(text, p['instrument']):
            sys.exit('missing name')
        cues = LONG_CUES if p['side'] == 'long' else SHORT_CUES
        if not any(cue in seen for cue in cues):
            sys.exit('missing cue')
        if not has_number(text, json.dumps(p['quantity'])):
            sys.exit('missing qty')
        if not has_number(text, json.dumps(p['realized_pnl'])):
            sys.exit('missing closed')
        if not has_number(text, json.dumps(p['unrealized_pnl'])):
            sys.exit('missing open')
        sides.add(p['side'])
    if 'long' not in sides:
        for cue in LONG_CUES:
            if cue in seen:
                sys.exit('stray long cue')
    if 'short' not in sides:
        for cue in SHORT_CUES:
            if cue in seen:
                sys.exit('stray short cue')


def check_set(rows):
    ids = [row['id'] for row in rows]
    if len(ids) != len(set(ids)):
        sys.exit('duplicate id')
    folded = [fold_input(row['input']) for row in rows]
    if len(folded) != len(set(folded)):
        sys.exit('duplicate input')
    counts = {}
    sides = set()
    for row in rows:
        check_row(row)
        key = norm_wording(row['input'])
        counts[key] = counts.get(key, 0) + 1
        for p in row['facts']['positions']:
            sides.add(p['side'])
    if rows and max(counts.values()) * 2 > len(rows):
        sys.exit('wording')
    if rows and sides != {'long', 'short'}:
        sys.exit('enum coverage')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    rows = [build_row(args.seed, index) for index in range(args.per_task)]
    check_set(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + NL)


if __name__ == '__main__':
    main()
