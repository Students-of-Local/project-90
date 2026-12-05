import argparse
import hashlib
import json
import sys

NAMES = (
    'Harbor Supply Co',
    'Cedar Mill',
    'Northline Freight',
    'Maple Grain',
    'Iron Range',
    'Lakeside Power',
    'Quarry Glass',
    'Redbrook Paper',
    'Summit Copper',
    'Willow Transit',
    'Brighton Malt',
    'Oakfield Timber',
    'Pineridge Coal',
    'Eastwell Salt',
    'Kestrel Yarn',
    'Dunbar Lime',
    'Harrow Steel',
    'Moss Glen',
    'Cobalt Creek',
    'Fairmont Wool',
    'Ashbury Glass',
    'Lowell Brick',
    'Sable River',
    'Tern Dock',
)
LONG_CUES = ('long', 'bought', 'buy')
SHORT_CUES = ('short', 'sold', 'sell')
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
REPS = ('K Alm', 'R Pell', 'J Soto', 'M Keene', 'D Voss', 'S Tran', 'L Peck', 'H Cho')
OFFICES = ('Mill Wharf', 'Station Road', 'Depot Lane', 'Third Avenue', 'Elm Counter', 'River Dock')
CLEARING = ('Elm Clearing', 'Dock Clearing', 'Wharf Clearing', 'Lane Clearing')
SAMPLE_NOS = (1014,)
COUNTS = (3, 4, 1, 2, 5, 3, 4, 1, 2, 3)
FEE_LABELS = (
    'courier bill',
    'window charge',
    'postage item',
    'storage bill',
    'wire charge',
    'copy charge',
    'messenger fee',
    'binder charge',
    'media charge',
    'staple charge',
)


def digest(seed, n):
    return hashlib.sha256(f'{seed}-{n}'.encode()).digest()


def spell_int(n, commas):
    if commas and abs(n) >= 1000:
        return f'{n:,}'
    return str(n)


def quarters_to_value(q):
    if q % 4 == 0:
        return q // 4
    return q / 4


def spell_quarters(q, commas):
    sign = '-' if q < 0 else ''
    whole, rem = divmod(abs(q), 4)
    if commas and whole >= 1000:
        text = f'{whole:,}'
    else:
        text = str(whole)
    if rem:
        text += ('.25', '.5', '.75')[rem - 1]
    return sign + text


def pick_avoid(seed, tag, low, span, used):
    n = low + int.from_bytes(digest(seed, tag)[:3], 'big') % span
    for _ in range(span):
        if n not in used:
            return n
        n += 1
        if n >= low + span:
            n = low
    return None


def choose_qty(seed, i, j, used):
    qty = 1 + int.from_bytes(digest(seed, f'qty-{i}-{j}')[:2], 'big') % 15000
    if i % 10 == 2 and j == 0:
        qty = 1
    elif i % 10 == 6 and j == 0:
        qty = 12000
    elif i % 10 == 9 and j == 0:
        qty = 0
    start = qty
    for _ in range(20001):
        if qty not in used and qty >= 0:
            return qty
        qty += 1
        if qty > 20000:
            qty = 0
    return start


def choose_quarters(seed, i, j, used, qty):
    q = int.from_bytes(digest(seed, f'pnl-{i}-{j}')[:3], 'big') % 80001 - 40000
    if i % 10 == 3 and j == 0:
        q = 0
    elif i % 10 == 4 and j == 0:
        q = -1
    elif i % 10 == 5 and j == 0:
        q = -14
    elif i % 10 == 6 and j == 0:
        q = 40000
    elif i % 10 == 8 and j == 0:
        q = -40002
    for _ in range(80002):
        val = quarters_to_value(q)
        if val != qty and val not in used:
            return q
        q += 1
        if q > 40000:
            q = -40000
    return 0


def side_for(seed, i, j):
    if i % 10 in (0, 7):
        return 'long'
    if i % 10 in (1, 2):
        return 'short'
    if j == 0:
        return 'long'
    if j == 1:
        return 'short'
    bit = digest(seed, f'side-{i}-{j}')[0] % 2
    return 'long' if bit == 0 else 'short'


def build_positions(seed, i):
    npos = COUNTS[i % 10]
    style = i % 3
    commas = i % 2 == 0
    used = set()
    taken_names = set()
    positions = []
    for j in range(npos):
        base = digest(seed, f'name-{i}-{j}')[0]
        name = NAMES[base % len(NAMES)]
        shift = 0
        while name in taken_names:
            shift += 1
            name = NAMES[(base + shift) % len(NAMES)]
        taken_names.add(name)
        side = side_for(seed, i, j)
        cue = (LONG_CUES if side == 'long' else SHORT_CUES)[style]
        qty = choose_qty(seed, i, j, used)
        used.add(qty)
        q = choose_quarters(seed, i, j, used, qty)
        val = quarters_to_value(q)
        used.add(val)
        ticket = pick_avoid(seed, f'tix-{i}-{j}', 10000, 80000, used)
        used.add(ticket)
        plain = spell_quarters(q, commas)
        positions.append({
            'instrument': name,
            'side': side,
            'quantity': qty,
            'realized_result': val,
            'cue': cue,
            'qty_text': spell_int(qty, commas),
            'pnl_text': plain,
            'pnl_dollar': '$' + plain,
            'ticket': str(ticket),
        })
    return positions, used


def meta_for(seed, i, used):
    day = pick_avoid(seed, f'day-{i}', 2, 27, used)
    year = pick_avoid(seed, f'year-{i}', 2024, 8, used)
    if day is not None:
        used.add(day)
    if year is not None:
        used.add(year)
    account = pick_avoid(seed, f'acct-{i}', 10000, 90000, used)
    used.add(account)
    fee = pick_avoid(seed, f'fee-{i}', 2, 37, used)
    month = MONTHS[digest(seed, f'month-{i}')[0] % 12]
    if day is not None and year is not None:
        dated = f'{day} {month} {year}'
    elif day is not None:
        dated = f'{day} {month}'
    else:
        dated = month
    return {
        'rep': REPS[digest(seed, f'rep-{i}')[0] % len(REPS)],
        'office': OFFICES[digest(seed, f'off-{i}')[0] % len(OFFICES)],
        'clearing': CLEARING[digest(seed, f'clr-{i}')[0] % len(CLEARING)],
        'account': str(account),
        'fee': str(fee),
        'dated': dated,
        'folio': 'ABCDEFGH'[digest(seed, f'folio-{i}')[0] % 8],
    }


def fee_line(layout, meta):
    label = FEE_LABELS[layout]
    fee = meta['fee']
    return f'A {label} of {fee} dollars is on the facilities slip, not on a security line.'


def head(title, purpose, meta, layout):
    rep = meta['rep']
    office = meta['office']
    account = meta['account']
    dated = meta['dated']
    clearing = meta['clearing']
    folio = meta['folio']
    return '\n'.join([
        title,
        purpose,
        f'Rep {rep} at {office}, account {account}, dated {dated}.',
        fee_line(layout, meta),
        f'Clearing shop on the packet is {clearing}. Folio {folio}.',
        'Prior-hour scratch was voided by the cage and is not in this packet.',
    ])


def holding_clause(p):
    cue = p['cue']
    qty = p['qty_text']
    if cue == 'bought':
        return f'the desk bought {qty} units'
    if cue == 'sold':
        return f'the desk sold {qty} units'
    if cue == 'buy':
        return f'the order ticket is marked buy for {qty} units'
    if cue == 'sell':
        return f'the order ticket is marked sell for {qty} units'
    if cue == 'long':
        return f'the open stance is long for {qty} units'
    return f'the open stance is short for {qty} units'


def render(layout, positions, meta):
    if layout == 0:
        lines = [
            head(
                'RIVERTOWN BRANCH POSITION BOOK',
                'Source sheets for the report of all positions carried at the close.',
                meta,
                layout,
            ),
            'Each line is one open name: security, stance word, units carried, dollars booked, ticket.',
        ]
        for p in positions:
            name = p['instrument']
            cue = p['cue']
            qty_text = p['qty_text']
            pnl_text = p['pnl_text']
            ticket = p['ticket']
            lines.append(f'{name} | {cue} | {qty_text} | {pnl_text} | ticket {ticket}')
        lines.append('End of branch position book. Cage stamp is present.')
        return '\n'.join(lines)
    if layout == 1:
        lines = [
            head(
                'RIVERTOWN DESK NOTE FOR THE FILE',
                'The night desk wrote this note so the morning crew can report trading results.',
                meta,
                layout,
            ),
        ]
        for p in positions:
            name = p['instrument']
            pnl_text = p['pnl_text']
            ticket = p['ticket']
            clause = holding_clause(p)
            lines.append(
                f'For {name}, {clause}, and dollars booked {pnl_text} on ticket {ticket}.'
            )
        lines.append('End of desk note. The voided scratch tape was not copied here.')
        return '\n'.join(lines)
    if layout == 2:
        rep = meta['rep']
        office = meta['office']
        account = meta['account']
        dated = meta['dated']
        clearing = meta['clearing']
        folio = meta['folio']
        lines = [
            'RIVERTOWN BRANCH MAIL',
            'To: sales.file@rivertown.example',
            'From: branch.ops@rivertown.example',
            'Subject: open book for the sales file',
            'Please report all positions still carried when the bell rang.',
            f'Rep {rep} at {office}, account {account}, dated {dated}.',
            fee_line(layout, meta),
            f'Clearing shop on the packet is {clearing}. Folio {folio}.',
            'Prior-hour scratch was voided by the cage and is not in this packet.',
        ]
        for p in positions:
            name = p['instrument']
            cue = p['cue']
            qty_text = p['qty_text']
            pnl_dollar = p['pnl_dollar']
            ticket = p['ticket']
            lines.append(
                f'Action {cue}, units {qty_text}, name {name}, dollars booked {pnl_dollar}, ticket {ticket}'
            )
        lines.append('Mail ends. Do not fold in the facilities invoice.')
        return '\n'.join(lines)
    if layout == 3:
        lines = [
            head(
                'RIVERTOWN TICKET BATCH',
                'Batch pulled from the drawer so trading results can be reported name by name.',
                meta,
                layout,
            ),
        ]
        for p in positions:
            name = p['instrument']
            cue = p['cue']
            qty_text = p['qty_text']
            pnl_dollar = p['pnl_dollar']
            ticket = p['ticket']
            lines.append('----')
            lines.append(f'Ticket {ticket}')
            lines.append(f'Dollars booked at the close: {pnl_dollar}')
            lines.append(f'Units at the bell: {qty_text}')
            lines.append(f'Opening word: {cue}')
            lines.append(f'Security name: {name}')
        lines.append('----')
        lines.append('Batch ends. Ribbon cost is the facilities slip above.')
        return '\n'.join(lines)
    if layout == 4:
        lines = [
            head(
                'RIVERTOWN TWO PART CLOSE',
                'Part one is the open book. Part two is the dollars. Use both to report all positions or trading results.',
                meta,
                layout,
            ),
            'PART ONE, units still on the book',
        ]
        for p in positions:
            name = p['instrument']
            cue = p['cue']
            qty_text = p['qty_text']
            ticket = p['ticket']
            lines.append(
                f'{name} | stance word {cue} | units still carried {qty_text} | ticket {ticket}'
            )
        lines.append('PART TWO, dollars booked for those same tickets')
        for p in positions:
            name = p['instrument']
            pnl_text = p['pnl_text']
            ticket = p['ticket']
            lines.append(f'Ticket {ticket} | {name} | dollars booked {pnl_text}')
        lines.append('End of two part close.')
        return '\n'.join(lines)
    if layout == 5:
        lines = [
            head(
                'RIVERTOWN NIGHT LOG',
                'Log page kept so the sales desk can report trading results in the morning.',
                meta,
                layout,
            ),
        ]
        for p in positions:
            name = p['instrument']
            pnl_text = p['pnl_text']
            ticket = p['ticket']
            clause = holding_clause(p)
            lines.append(
                f'We still carry {name} on ticket {ticket}; {clause}, and the dollars booked stand at {pnl_text}.'
            )
        lines.append('Log closed. Coffee money stays in the jar and off this page.')
        return '\n'.join(lines)
    if layout == 6:
        lines = [
            head(
                'RIVERTOWN CLOSE GRID',
                'Grid the sales agent reads to report all positions on the book.',
                meta,
                layout,
            ),
            'Column order on each line: booked dollars, units, stance word, security name, ticket.',
        ]
        for p in positions:
            name = p['instrument']
            cue = p['cue']
            qty_text = p['qty_text']
            pnl_text = p['pnl_text']
            ticket = p['ticket']
            lines.append(f'{pnl_text} | {qty_text} | {cue} | {name} | {ticket}')
        lines.append('Grid ends.')
        return '\n'.join(lines)
    if layout == 7:
        lines = [
            head(
                'RIVERTOWN SALES MEMORANDUM',
                'Memorandum for the sales file, written to report trading results beside the open names.',
                meta,
                layout,
            ),
        ]
        for p in positions:
            name = p['instrument']
            cue = p['cue']
            qty_text = p['qty_text']
            pnl_dollar = p['pnl_dollar']
            ticket = p['ticket']
            lines.append(
                f'Name on the ticket {ticket}: {name}. Stance word: {cue}. Units carried overnight: {qty_text}. Dollars booked: {pnl_dollar}.'
            )
        lines.append('Memorandum ends. Scanning the file did not change any figure.')
        return '\n'.join(lines)
    if layout == 8:
        lines = [
            head(
                'RIVERTOWN CODE EXTRACT',
                'Raw extract plus the legend a clerk needs to report all positions from the file.',
                meta,
                layout,
            ),
            'Legend. Field A is the security name. Field B is the stance word. Field C is units held at the close. Field D is dollars booked. Field E is the ticket.',
            'On each row the fields run D, then A, then C, then B, then E.',
            'Rows follow.',
        ]
        for p in positions:
            name = p['instrument']
            cue = p['cue']
            qty_text = p['qty_text']
            pnl_text = p['pnl_text']
            ticket = p['ticket']
            lines.append(
                f'D={pnl_text} | A={name} | C={qty_text} | B={cue} | E={ticket}'
            )
        lines.append('End of extract. The legend above is the only key for the letters.')
        return '\n'.join(lines)
    lines = [
        head(
            'RIVERTOWN SUPERVISOR RECAP',
            'Supervisor recap the branch uses to report trading results for every name still open.',
            meta,
            layout,
        ),
    ]
    for p in positions:
        name = p['instrument']
        cue = p['cue']
        qty_text = p['qty_text']
        pnl_text = p['pnl_text']
        ticket = p['ticket']
        lines.append(f'Security written as {name}')
        lines.append(f'The order word is {cue}')
        lines.append(f'Units held on the sheet: {qty_text}')
        lines.append(f'Dollars booked on the sheet: {pnl_text}')
        lines.append(f'Ticket on the sheet: {ticket}')
        lines.append('Next name')
    lines.append('Recap ends.')
    return '\n'.join(lines)


def build_row(seed, sample_no, i):
    positions, used = build_positions(seed, i)
    meta = meta_for(seed, i, used)
    shift = digest(seed, 'layout')[0] % 10
    layout = (i + shift) % 10
    text = render(layout, positions, meta)
    facts = {
        'positions': [
            {
                'instrument': p['instrument'],
                'side': p['side'],
                'quantity': p['quantity'],
                'realized_result': p['realized_result'],
            }
            for p in positions
        ]
    }
    return {
        'id': f'v-t23198-{i:02d}',
        'sample_no': sample_no,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for sample_no in SAMPLE_NOS:
        for i in range(args.per_task):
            row = build_row(args.seed, sample_no, i)
            sys.stdout.write(json.dumps(row, ensure_ascii=True) + '\n')


if __name__ == '__main__':
    main()
