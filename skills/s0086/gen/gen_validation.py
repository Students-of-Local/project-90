import argparse
import hashlib
import json
import sys


PROPERTIES = [
    'Cedar Court Lodge',
    'Northline Suites',
    'Millrace Hotel',
    'Lantern House',
    'Briar Field Inn',
    'Oakwharf Lodge',
    'Red Lantern Motel',
    'Stonepier Hotel',
    'Westbend Inn',
    'Copper Kettle Lodge',
    'Fairmile Suites',
    'Glassworks Hotel',
    'Pebbleford Inn',
    'Highwater House',
    'Marigold Suites',
    'Ashlane Hotel',
]

GUESTS = [
    'Alex Kim',
    'Robin Hale',
    'Casey Dunn',
    'Morgan Blake',
    'Jordan Peck',
    'Riley Cho',
    'Avery Lang',
    'Quinn Frost',
    'Parker Nye',
    'Drew Salas',
    'Shawn Ibarra',
    'Elliot Marsh',
]

VENDORS = [
    'Lumen Linen',
    'Brightwash Laundry',
    'Hearth Grocery',
    'North Supply Co',
    'Peak Plumbing',
    'Clearwater Ice',
    'Greenbin Disposal',
    'City Power Utility',
    'Kindling Bakery',
    'Fieldstone Electric',
    'Pebble Soap Works',
    'Lantern Glass Co',
]

CLERKS = [
    'A. Cole',
    'R. Nguyen',
    'M. Ellis',
    'J. Patel',
    'S. Okonkwo',
    'L. Berg',
]

WEEKDAYS = [
    'Monday',
    'Tuesday',
    'Wednesday',
    'Thursday',
    'Friday',
    'Saturday',
    'Sunday',
]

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

TAGS = [
    'linden',
    'maple',
    'poplar',
    'spruce',
    'willow',
    'yarrow',
    'hazel',
    'juniper',
    'laurel',
    'myrtle',
    'sorrel',
    'tansy',
    'ulmus',
    'verbena',
    'walnut',
    'yew',
    'alder',
    'beech',
    'cypress',
    'dogwood',
]

STYLES = [
    'dollar',
    'usd',
    'bare',
    'dollar',
    'usd',
    'bare',
    'dollar',
    'usd',
    'bare',
    'dollar',
]

SCENARIOS = [
    ([{}, {'frac': 1}, {'sign': -1, 'frac': 1}], [{}, {'whole': 1}]),
    ([{'large': 1, 'whole': 1}], [{'zero': 1}, {}, {'frac': 1}, {'whole': 1}]),
    ([{'small': 1}, {'small': 1}, {'small': 1}, {'small': 1}, {'small': 1}], [{}]),
    ([{}, {'whole': 1}], [{}, {'sign': -1}, {'frac': 1}]),
    ([{'large': 1}, {'large': 1, 'frac': 1}], [{'large': 1, 'whole': 1}, {'large': 1}]),
    ([{'frac': 1}], [{'frac': 1}]),
    ([{}, {'sign': -1, 'whole': 1}, {'frac': 1}, {'small': 1}], [{}, {}, {'whole': 1}]),
    ([{'frac': 1}, {'whole': 1}], [{'sign': -1, 'frac': 1}, {}]),
    ([{'whole': 1}, {'whole': 1}, {'whole': 1}, {'whole': 1}, {'whole': 1}, {'whole': 1}], [{'whole': 1}, {'sign': -1, 'whole': 1}]),
    ([{}, {'zero': 1}], [{}, {'small': 1}, {'frac': 1}, {'whole': 1}, {'small': 1, 'frac': 1}]),
]


def draw(seed, n):
    return hashlib.sha256(f'{seed}-{n}'.encode()).digest()


def hasher(seed, row):
    state = {'n': row * 400}

    def take():
        n = state['n']
        state['n'] = n + 1
        return draw(seed, n)

    return take


def bundle_label(i):
    if i == 0:
        return TAGS[0]
    parts = []
    n = i
    base = len(TAGS)
    while n > 0:
        parts.append(TAGS[n % base])
        n = n // base
    parts.reverse()
    return ' '.join(parts)


def pick_many(h, pool, k):
    n = len(pool)
    start = h[0] % n
    step = 1 + (h[1] % (n - 1))
    out = []
    idx = start
    seen = 0
    while len(out) < k and seen < n * 2:
        item = pool[idx % n]
        if item not in out:
            out.append(item)
        idx += step
        seen += 1
    if len(out) < k:
        j = 0
        while j < n and len(out) < k:
            item = pool[j]
            if item not in out:
                out.append(item)
            j += 1
    return out


def draw_cents(take, spec, used):
    if spec.get('zero'):
        if 0 not in used:
            used.add(0)
            return 0
    h = take()
    if spec.get('large'):
        lo = 2400
        hi = 8600
    elif spec.get('small'):
        lo = 8
        hi = 60
    else:
        lo = 80
        hi = 900
    span = hi - lo
    pick = int.from_bytes(h[:2], 'big')
    if spec.get('whole'):
        frac = 0
    elif spec.get('frac'):
        frac = (25, 50, 75)[h[2] % 3]
    else:
        frac = (0, 25, 50, 75)[h[2] % 4]
    sign = spec.get('sign', 1)
    step = 0
    while step < span:
        dollars = lo + ((pick + step) % span)
        cents = dollars * 100 + frac
        if sign < 0:
            cents = -cents
        if cents not in used:
            used.add(cents)
            return cents
        step += 1
    extra = 10000 + (pick % 4000)
    cents = extra * 100 + frac
    if sign < 0:
        cents = -cents
    while cents in used:
        extra += 1
        cents = extra * 100 + frac
        if sign < 0:
            cents = -cents
    used.add(cents)
    return cents


def money_pair(cents):
    sign_char = '-' if cents < 0 else ''
    ac = -cents if cents < 0 else cents
    whole, frac = divmod(ac, 100)
    if frac == 0:
        literal = sign_char + str(whole)
    elif frac == 25:
        literal = sign_char + str(whole) + '.25'
    elif frac == 50:
        literal = sign_char + str(whole) + '.5'
    else:
        literal = sign_char + str(whole) + '.75'
    value = json.loads(literal)
    dumped = json.dumps(value)
    if dumped != literal:
        literal = dumped
    return value, literal


def format_shown(literal, style):
    if style == 'dollar':
        return '$' + literal
    if style == 'usd':
        return 'USD ' + literal
    return literal


def document(kind, clerk, weekday, month, prop, label, pays, exps):
    lines = []
    if kind == 0:
        lines.append('Night audit drawer sheet')
        lines.append(f'Clerk {clerk} closed the {weekday} shift in {month} at {prop} during the late watch.')
        lines.append(f'This sheet exists so the desk can collect payments and record funds and expenditures before the safe is locked. Bundle mark {label}.')
        lines.append('Cash was counted again, card slips were matched to folios, and the city ledger was left untouched.')
        lines.append('')
        lines.append('Guest payments collected for the funds log:')
        for name, shown in pays:
            lines.append(f'Folio settled for {name}, payment collected {shown}.')
        lines.append('')
        lines.append('Expenditures recorded from paid-out vouchers clipped to the sheet:')
        for name, shown in exps:
            lines.append(f'Voucher for {name} recorded at {shown}.')
        lines.append('')
        lines.append('The drop safe was locked after the funds and the expenditures were both written down.')
    elif kind == 1:
        lines.append('Vendor invoice stack clipped behind the cashier envelope')
        lines.append(f'These operating expenditures were recorded inside {prop} after the {weekday} close in {month}.')
        lines.append(f'Envelope purpose: collect payments, and record funds and expenditures from the bills clipped here. Envelope mark {label}. Clerk {clerk} matched each bill to a receiving note.')
        lines.append('The bar till and the restaurant till stayed outside this envelope.')
        lines.append('')
        lines.append('Expenditure register recorded from the attached vendor bills:')
        for name, shown in exps:
            lines.append(f'Bill entered for {name} on the register as {shown}.')
        lines.append('')
        lines.append('After the bills were filed, the guest payments were collected and the funds were sealed in the same envelope.')
        lines.append('Payments collected and recorded to the house funds:')
        for name, shown in pays:
            lines.append(f'Settlement from {name} collected and entered as {shown}.')
        lines.append('')
        lines.append('No banquet deposit was part of this envelope.')
    elif kind == 2:
        lines.append('Front desk deposit narrative written out for accounting')
        lines.append(f'This note covers collections for {prop} from the {weekday} desk in {month}, kept by {clerk}.')
        lines.append(f'Use the daybook to collect payments and record funds and expenditures as the shift moves. Narrative mark {label}.')
        lines.append('The night manager left the bar tape in a separate pouch.')
        lines.append('')
        lines.append('Running notes from the shift:')
        pi = 0
        ei = 0
        toggle = 0
        while pi < len(pays) or ei < len(exps):
            if (toggle == 0 and pi < len(pays)) or ei >= len(exps):
                name, shown = pays[pi]
                lines.append(f'The desk collected a guest payment from {name} and recorded the funds entry {shown} in the daybook before moving on.')
                pi += 1
            else:
                name, shown = exps[ei]
                lines.append(f'An expenditure was then recorded for {name} at {shown} and the voucher was pinned to the narrative.')
                ei += 1
            toggle = 1 - toggle
        lines.append('')
        lines.append('The narrative stops when the drawer was handed to the overnight clerk.')
    elif kind == 3:
        lines.append('Letter copied into the morning funds file')
        lines.append(f'Dear owner, the {weekday} results in {month} regarding {prop} where the desk stayed busy are set out below.')
        lines.append(f'Owner instruction was to collect payments and record funds and expenditures while {clerk} watched the count. Letter mark {label}.')
        lines.append('The pool was closed and no group master was open.')
        lines.append('')
        lines.append('Payments I collected and recorded:')
        for name, shown in pays:
            lines.append(f'{name} paid the folio and I entered {shown} into the funds book.')
        lines.append('')
        lines.append('I also recorded each expenditure against the operating bills:')
        for name, shown in exps:
            lines.append(f'{shown} was recorded for the bill from {name}.')
        lines.append('')
        lines.append('This letter is the record for those funds and expenditures.')
    elif kind == 4:
        lines.append('Banquet folder from the meeting room close')
        lines.append(f'The folder covering {prop} under the {weekday} banquet in {month} was prepared by {clerk}.')
        lines.append(f'Banquet close requires the lead to collect payments and record funds and expenditures in the folder. Folder mark {label}.')
        lines.append('Audio gear and floral work that arrived without a bill were left out of the folder.')
        lines.append('')
        lines.append('Checklist of expenditures recorded from banquet vendors:')
        for name, shown in exps:
            lines.append(f'Checked and recorded, {name}, expenditure {shown}.')
        lines.append('')
        lines.append('Checklist of payments collected into the banquet funds:')
        for name, shown in pays:
            lines.append(f'Checked and collected, {name}, payment {shown}.')
        lines.append('')
        lines.append('The folder was tied and placed in the office bin.')
    elif kind == 5:
        lines.append('Morning packet left on the office chair')
        lines.append(f'Use this packet about {prop} before the staff meeting on {weekday} in {month}.')
        lines.append(f'Morning rule for this chair packet: collect payments and record funds and expenditures before the meeting. Packet mark {label}. {clerk} handled the overnight close.')
        lines.append('The overnight desk was quiet and the side door stayed locked. What follows is the movement of money for the night.')
        lines.append('')
        lines.append('Funds side, payments collected and recorded:')
        for name, shown in pays:
            lines.append(f'Guest {name} settled and the collected payment recorded in the funds column is {shown}.')
        lines.append('')
        lines.append('Cost side, expenditures recorded from invoices left under the blotter:')
        for name, shown in exps:
            lines.append(f'Supplier {name} was recorded on the expenditure line as {shown}.')
        lines.append('')
        lines.append('Post this packet as it stands and keep the restaurant till separate.')
    elif kind == 6:
        lines.append('Maintenance bundle plus the guest ledger jacket')
        lines.append(f'The bundle across {prop} following the {weekday} engineering round in {month} was assembled by {clerk}.')
        lines.append(f'Engineering handoff asks the desk to collect payments and record funds and expenditures on the jacket. Bundle mark {label}.')
        lines.append('Work orders that still lacked a bill were not written into this bundle.')
        lines.append('')
        lines.append('Payments collected from guests and recorded as funds:')
        for name, shown in pays:
            lines.append(f'Collected from {name} and recorded to funds {shown}.')
        lines.append('')
        lines.append('Expenditures recorded from calls that already had an invoice:')
        for name, shown in exps:
            lines.append(f'Recorded expenditure, vendor {name}, entered {shown}.')
        lines.append('')
        lines.append('The jacket went into the top drawer of the front office.')
    elif kind == 7:
        lines.append('Walk-in desk log for a quiet night')
        lines.append(f'The log named {prop} while the {weekday} shift ran in {month} was kept by {clerk}.')
        lines.append(f'Quiet-night rule: collect payments and record funds and expenditures, writing the daybook ahead of the drawer pull. Log mark {label}.')
        lines.append('No tour bus and no crew allotment arrived.')
        lines.append('')
        lines.append('Daybook expenditures already on the blotter:')
        for name, shown in exps:
            lines.append(f'Daybook expenditure for {name} stands at {shown}.')
        lines.append('')
        lines.append('Payments collected afterward and recorded as funds:')
        for name, shown in pays:
            lines.append(f'Late arrival {name} paid and the collected funds entry is {shown}.')
        lines.append('')
        lines.append('The log ends at the handoff to the morning clerk.')
    elif kind == 8:
        lines.append('House bank notes from the reconciliation')
        lines.append(f'Notes called {prop} when {clerk} reconciled the {weekday} bank in {month}.')
        lines.append(f'Reconciliation rule: collect payments and record funds and expenditures that hit the bank. Note mark {label}.')
        lines.append('ATM cash was kept out of the house bank, and the count was ticked only for the lines below.')
        lines.append('')
        lines.append('Open payments collected on the funds side of the bank:')
        for name, shown in pays:
            lines.append(f'On the funds side the payment collected from {name} was entered as {shown} and ticked.')
        lines.append('')
        lines.append('Bank expenditures recorded on the same reconciliation:')
        for name, shown in exps:
            lines.append(f'On the expenditure side the charge from {name} was recorded as {shown} and ticked.')
        lines.append('')
        lines.append('The notes were signed in ink and stored with the deposit envelope.')
    elif kind == 9:
        lines.append('Weekly purchasing file with the cashier tape')
        lines.append(f'The file serving {prop} until the {weekday} cutoff in {month} was closed by {clerk}.')
        lines.append(f'Weekly rule: collect payments and record funds and expenditures from the tape and the bills. Box mark {label}.')
        lines.append('Gift shop sales are filed elsewhere and are not written here.')
        lines.append('')
        lines.append('Expenditures recorded from vendor bills in the file:')
        for name, shown in exps:
            lines.append(f'Invoice of {name} recorded under expenditures as {shown}.')
        lines.append('')
        lines.append('Cashier tape, payments collected and recorded to funds:')
        for name, shown in pays:
            lines.append(f'Tape line for {name}, payment collected {shown}.')
        lines.append('')
        lines.append('The file was closed and shelved with the weekly funds records.')
    return chr(10).join(lines)


def build_row(seed, i):
    take = hasher(seed, i)
    h = take()
    prop = PROPERTIES[(h[0] + i) % len(PROPERTIES)]
    clerk = CLERKS[h[1] % len(CLERKS)]
    weekday = WEEKDAYS[h[2] % len(WEEKDAYS)]
    month = MONTHS[h[3] % len(MONTHS)]
    pays_spec, exps_spec = SCENARIOS[i % 10]
    guests = pick_many(take(), GUESTS, len(pays_spec))
    vendors = pick_many(take(), VENDORS, len(exps_spec))
    used = set()
    pay_vals = []
    for spec in pays_spec:
        pay_vals.append(draw_cents(take, spec, used))
    exp_vals = []
    for spec in exps_spec:
        exp_vals.append(draw_cents(take, spec, used))
    style = STYLES[i % 10]
    pay_pairs = []
    pay_facts = []
    idx = 0
    while idx < len(pay_vals):
        value, literal = money_pair(pay_vals[idx])
        pay_facts.append({'amount': value})
        pay_pairs.append((guests[idx], format_shown(literal, style)))
        idx += 1
    exp_pairs = []
    exp_facts = []
    idx = 0
    while idx < len(exp_vals):
        value, literal = money_pair(exp_vals[idx])
        exp_facts.append({'amount': value})
        exp_pairs.append((vendors[idx], format_shown(literal, style)))
        idx += 1
    text = document(i % 10, clerk, weekday, month, prop, bundle_label(i), pay_pairs, exp_pairs)
    return {
        'id': 'v-s0086-' + f'{i:02d}',
        'sample_no': 86,
        'input': text,
        'facts': {
            'property': prop,
            'payments': pay_facts,
            'expenditures': exp_facts,
        },
    }


def generate(seed, per_task):
    rows = []
    seen = []
    i = 0
    while i < per_task:
        row = build_row(seed, i)
        folded = ' '.join(row['input'].lower().split())
        if folded in seen:
            row['input'] = row['input'] + chr(10) + 'Supplement mark ' + bundle_label(i + 5000)
            folded = ' '.join(row['input'].lower().split())
        seen.append(folded)
        rows.append(row)
        i += 1
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, separators=(',', ':')) + chr(10))


if __name__ == '__main__':
    main()
