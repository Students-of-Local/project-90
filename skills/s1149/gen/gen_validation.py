#!/usr/bin/env python3
"""Blind cases for preparing a cage bank deposit and balancing assigned funds."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1149

BASES = [
    800, 1000, 1200, 1500, 1800, 2000, 2400, 2500, 3000, 3500, 4000, 4500,
    5000, 6000, 7500, 8000, 9000, 10000, 12500, 15000, 18000, 20000, 25000, 30000,
]
DELTAS = [5, 10, 15, 20, 25, 35, 40, 50, 60, 75, 80, 100, 125, 150, 200, 250, 300, 400, 500]

# direction: 1 over the assigned fund, -1 short, 0 already even, 2 cash counted is zero
PLANS = [
    ([0], False),
    ([1], False),
    ([-1], False),
    ([1, -1], False),
    ([1, 1, 1], False),
    ([-1, -1, 1], False),
    ([1, 0, -1, 1], False),
    ([2, 1], False),
    ([1, -1, 0, 1, -1], False),
    ([1, -1, 0], True),
]

HOUSES = [
    'Red Lantern Gaming',
    'Cape House Casino',
    'Silver Mesa Club',
    'Harbor Lights Rooms',
    'Birch Street House',
    'Low River Casino',
    'Copper Key Club',
    'West Orchard Rooms',
    'Lantern Bay House',
    'Sable Glass Casino',
]
BANKS = [
    'Northline Bank',
    'Field Harbor Bank',
    'Cedar Trust',
    'Millwright Savings',
    'Oak Street Bank',
    'Twin Pier Bank',
    'Prairie Lane Bank',
    'Holt Mason Bank',
    'Red Cedar Bank',
    'Sable Trust',
]
CLERKS = [
    'A. Pell',
    'J. Okonkwo',
    'M. Sato',
    'R. Alvarez',
    'S. Berg',
    'L. Nguyen',
    'C. Ibrahim',
    'P. Novak',
]
SHIFTS = ['Graveyard', 'Swing', 'Day']
MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]
WINGS = [
    'north cage',
    'south cage',
    'high limit cage',
    'main cage',
    'salon cage',
    'poker cage',
    'sports cage',
    'baccarat cage',
    'plaza cage',
    'mezzanine cage',
]
SEALS = ['blue', 'red', 'green', 'gold', 'black', 'white', 'orange', 'tan']
WOODS = ['cedar', 'maple', 'birch', 'alder', 'spruce', 'holly', 'aspen', 'willow', 'poplar', 'rowan']
PHASES = ['opening', 'midshift', 'late', 'early', 'spot', 'vault', 'window', 'drop', 'seal', 'recount']
CYCLES = ['primary', 'followup', 'extra', 'repeat']
LETTERS = 'BCDFGHJKLMNPQRSTVWXYZ'


class Draw:
    def __init__(self, seed, row):
        self.seed = str(seed)
        self.row = row
        self.k = 0

    def u64(self):
        seed = self.seed
        n = self.row * 100000 + self.k
        self.k += 1
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        return int.from_bytes(digest, 'big')

    def randint(self, lo, hi):
        return lo + self.u64() % (hi - lo + 1)

    def choice(self, seq):
        return seq[self.randint(0, len(seq) - 1)]

    def shuffled(self, seq):
        items = list(seq)
        for i in range(len(items) - 1, 0, -1):
            j = self.randint(0, i)
            items[i], items[j] = items[j], items[i]
        return items


def whole_dollars(n):
    if isinstance(n, int):
        return n
    return int(json.dumps(n).split('.')[0])


def shift(n, delta):
    if isinstance(n, int):
        return n + delta
    raw = json.dumps(n)
    whole, frac = raw.split('.')
    return json.loads(f'{int(whole) + delta}.{frac}')


def freeze(n):
    return json.loads(json.dumps(n))


def show(n, style):
    if n == 0:
        return '0'
    raw = json.dumps(n) if isinstance(n, float) else str(n)
    if style == 'usd':
        return '$' + raw
    return raw


def pick_assigned(rng, cents, used):
    bases = rng.shuffled(BASES)
    fracs = rng.shuffled((25, 75)) if cents else (None,)
    for base in bases:
        for frac in fracs:
            if frac is None:
                val = base
            else:
                val = json.loads(f'{base}.{frac:02d}')
            if val not in used:
                return val
    return 48000 + len(used)


def pick_counted(rng, assigned, direction, used):
    if direction == 0:
        return assigned
    if direction == 2:
        return 0
    limit = whole_dollars(assigned) - 100
    for delta in rng.shuffled(DELTAS):
        if delta > limit:
            continue
        counted = shift(assigned, delta if direction > 0 else -delta)
        if counted == assigned or counted in used:
            continue
        if whole_dollars(counted) < 100:
            continue
        return counted
    return shift(assigned, 100 if direction > 0 else -100)


def build_drawers(rng, row):
    directions, cents = PLANS[row % len(PLANS)]
    numbers = rng.shuffled(range(10, 37))[:len(directions)]
    used = set()
    drawers = []
    for direction, num in zip(directions, numbers):
        assigned = freeze(pick_assigned(rng, cents, used))
        used.add(assigned)
        counted = freeze(pick_counted(rng, assigned, direction, used))
        if direction != 0:
            used.add(counted)
        drawers.append({
            'drawer': f'Drawer {num}',
            'assigned': assigned,
            'counted': counted,
        })
    if row % 2 == 1:
        drawers.reverse()
    return drawers


def close_name(row):
    wood = WOODS[row % 10]
    phase = PHASES[row % 10]
    cycle = CYCLES[(row // 10) % 4]
    return f'{wood} {phase} {cycle}'


def packet_code(rng, drawers):
    letters = ''.join(rng.choice(LETTERS) for _ in range(3))
    num = rng.randint(100, 999)
    reserved = set()
    for drawer in drawers:
        reserved.add(drawer['assigned'])
        reserved.add(drawer['counted'])
    while num in reserved:
        num += 1
    return f'{letters}-{num}'


def build_ctx(rng, row, drawers):
    clerks = rng.shuffled(CLERKS)
    return {
        'house': rng.choice(HOUSES),
        'bank': rng.choice(BANKS),
        'clerk': clerks[0],
        'witness': clerks[1],
        'shift': rng.choice(SHIFTS),
        'month': rng.choice(MONTHS),
        'day': rng.randint(1, 28),
        'year': 2026,
        'wing': rng.choice(WINGS),
        'seal': rng.choice(SEALS),
        'packet': packet_code(rng, drawers),
        'close_name': close_name(row),
        'drawers': drawers,
    }


def tpl_ticket(ctx):
    lines = [
        f"{d['drawer']} | {show(d['assigned'], 'usd')} | {show(d['counted'], 'usd')}"
        for d in ctx['drawers']
    ]
    grid = '\n'.join(lines)
    return f'''{ctx['house']}
CAGE BANK DEPOSIT TICKET
Packet {ctx['packet']}
Wing: {ctx['wing']}
Deposit date: {ctx['month']} {ctx['day']}, {ctx['year']}
Shift: {ctx['shift']}
Clerk: {ctx['clerk']}
Receiving bank: {ctx['bank']}
Bag seal: {ctx['seal']}
Drop label: {ctx['close_name']}

Purpose of this ticket: prepare the bank deposit, balancing assigned funds as necessary.
Issued means the assigned cage fund, in dollars.
On hand means the cash counted in the drawer, in dollars.
The grid is the source register for the close. No deposit total is printed on this ticket.

Drawer | Issued | On hand
{grid}

Bank copy, cage copy, and accounting copy stay with the bag.
Pickup is the {ctx['wing']} door after {ctx['witness']} signs the count.
Chip racks and marker trays stay on their own sheet, outside this deposit.
'''


def tpl_carrier(ctx):
    lines = [
        f"{show(d['counted'], 'plain')} | {show(d['assigned'], 'plain')} | {d['drawer']}"
        for d in ctx['drawers']
    ]
    grid = '\n'.join(lines)
    return f'''ARMORED CARRIER PICKUP LOG
House: {ctx['house']}
Desk: {ctx['wing']}
Manifest: {ctx['packet']}
Shift: {ctx['shift']}
Date: {ctx['month']} {ctx['day']}, {ctx['year']}
Bank that receives the deposit: {ctx['bank']}
Guard seal: {ctx['seal']}
Cage clerk: {ctx['clerk']}
Count witness: {ctx['witness']}
Bag nickname: {ctx['close_name']}

The carrier takes the bank deposit only after assigned funds are balanced as necessary.
Each manifest line is cash counted, then the assigned fund, then the drawer name.
Amounts are dollars. The clerk prepares the bank deposit from these lines.

Cash counted | Assigned fund | Drawer
{grid}

Truck bay: rear alley. {ctx['clerk']} releases the sealed bag to the guard.
'''


def tpl_csv(ctx):
    rows = ['drawer_name, cash_counted, assigned_fund']
    for d in ctx['drawers']:
        rows.append(
            f"{d['drawer']}, {show(d['counted'], 'plain')}, {show(d['assigned'], 'plain')}"
        )
    table = '\n'.join(rows)
    return f'''CODEBOOK AND CAGE EXPORT
Property: {ctx['house']}
Area: {ctx['wing']}
File: {ctx['packet']}
Shift: {ctx['shift']}
Export date: {ctx['month']} {ctx['day']}, {ctx['year']}
Deposit bank: {ctx['bank']}
Clerk: {ctx['clerk']}
Witness: {ctx['witness']}
Seal: {ctx['seal']}
Export batch: {ctx['close_name']}

This raw export and its codebook are the source for preparing the bank deposit.
Balance assigned funds as necessary from the columns defined here.
drawer_name is the drawer, copied in full.
cash_counted is the cash counted in the drawer, in dollars.
assigned_fund is the assigned cage fund, in dollars.
Data fields are separated by a comma and a space.
Chip inventory is a different export and is not in this file.

{table}

End of export {ctx['packet']}.
'''


def tpl_super(ctx):
    blocks = []
    for d in ctx['drawers']:
        blocks.append('\n'.join([
            f"Window {d['drawer']}",
            f"Cash counted (dollars): {show(d['counted'], 'usd')}",
            f"Assigned fund (dollars): {show(d['assigned'], 'usd')}",
        ]))
    body = '\n'.join(blocks)
    return f'''SUPERVISOR PACKET FOR THE BANK DEPOSIT
House {ctx['house']} / {ctx['wing']}
Packet {ctx['packet']}
{ctx['shift']} shift on {ctx['month']} {ctx['day']}, {ctx['year']}
Receiving bank {ctx['bank']}
Supervisor {ctx['clerk']}
Second count {ctx['witness']}
Seal {ctx['seal']}
Packet nickname: {ctx['close_name']}

Prepare the bank deposit from the window blocks below.
Balance assigned funds as necessary before the bag is released.
Each block names the drawer, then the cash counted, then the assigned fund.

{body}

Both signatures are required before the carrier moves the bag.
Marker play is excluded from this deposit.
'''


def tpl_email(ctx):
    lines = [
        f"{show(d['assigned'], 'plain')}    {d['drawer']}    {show(d['counted'], 'plain')}"
        for d in ctx['drawers']
    ]
    grid = '\n'.join(lines)
    return f'''To: Deposit desk at {ctx['bank']}
From: {ctx['clerk']}, {ctx['house']}
Subject: Bank deposit for the {ctx['shift']} close, packet {ctx['packet']}
Date: {ctx['month']} {ctx['day']}, {ctx['year']}
Wing: {ctx['wing']}
Seal: {ctx['seal']}
Witness: {ctx['witness']}
Note tag: {ctx['close_name']}

Please prepare the bank deposit from the register in this note.
Balance assigned funds as necessary.
Columns run assigned fund, then drawer, then cash counted.
Amounts are dollars.

Assigned fund    Drawer    Cash counted
{grid}

Chip liability stays on the pit report and is outside this deposit.
'''


def tpl_vault(ctx):
    lines = [
        f"{show(d['counted'], 'plain')}    {d['drawer']}    {show(d['assigned'], 'plain')}"
        for d in ctx['drawers']
    ]
    grid = '\n'.join(lines)
    return f'''VAULT FUND LEDGER
Property {ctx['house']}
Vault window {ctx['wing']}
Folio {ctx['packet']}
{ctx['month']} {ctx['day']}, {ctx['year']}    {ctx['shift']}
Bank deposit destination: {ctx['bank']}
Vault clerk: {ctx['clerk']}
Dual control: {ctx['witness']}
Seal color: {ctx['seal']}
Ledger batch: {ctx['close_name']}

The vault prepares the bank deposit from this ledger and balances assigned funds as necessary.
Ledger order is cash counted, then the drawer, then the assigned fund.
All amounts are dollars.

Cash counted    Drawer    Assigned fund
{grid}

File the ledger with the deposit slip. Table games keep a separate chip count.
'''


def tpl_log(ctx):
    lines = [
        f"{d['drawer']}    {show(d['counted'], 'plain')}    {show(d['assigned'], 'plain')}"
        for d in ctx['drawers']
    ]
    grid = '\n'.join(lines)
    return f'''COUNT ROOM LOG
Location: {ctx['house']}, {ctx['wing']}
Log {ctx['packet']}
{ctx['shift']} shift, {ctx['month']} {ctx['day']}, {ctx['year']}
Count lead: {ctx['clerk']}
Verifier: {ctx['witness']}
Deposit bank: {ctx['bank']}
Seal: {ctx['seal']}
Tape batch: {ctx['close_name']}

The count room closed the drawers so the bank deposit can be prepared.
Assigned funds are balanced as necessary from the count tape.
Tape columns are the drawer, then cash counted, then the assigned fund.
Amounts are dollars.

Count tape
Drawer    Cash counted    Assigned fund
{grid}

The bag for {ctx['bank']} is packed after the tape is signed. Titles and chips stay in the cage.
'''


def tpl_margins(ctx):
    blocks = []
    for d in ctx['drawers']:
        blocks.append('\n'.join([
            '----',
            d['drawer'],
            f"Left column assigned fund {show(d['assigned'], 'usd')}",
            f"Right column cash counted {show(d['counted'], 'usd')}",
            '----',
        ]))
    body = '\n'.join(blocks)
    return f'''TWO-PART DEPOSIT SLIP
{ctx['house']}
{ctx['wing']}
Slip {ctx['packet']}
{ctx['month']} {ctx['day']}, {ctx['year']}
{ctx['shift']} shift
Bank: {ctx['bank']}
Prepared by: {ctx['clerk']}
Checked by: {ctx['witness']}
Seal: {ctx['seal']}
Slip batch: {ctx['close_name']}

Bank copy: prepare the bank deposit from the cage copy.
Cage copy: balance assigned funds as necessary, then release the currency that belongs in the bag.
Each drawer is its own block, and the drawer name stands on a line by itself.
The left column is the assigned fund in dollars.
The right column is the cash counted in dollars.

Cage copy
{body}

Send the bank copy with the bag. Playing cards and chips are omitted from this slip.
'''


def tpl_register(ctx):
    letters = 'ABCDE'
    lines = []
    for idx, d in enumerate(ctx['drawers']):
        lines.append(
            f"Row {letters[idx]}    {d['drawer']}    {show(d['counted'], 'plain')}    {show(d['assigned'], 'plain')}"
        )
    grid = '\n'.join(lines)
    return f'''WINDOW ISSUE REGISTER
House: {ctx['house']}
Register page for the {ctx['wing']}
Page id {ctx['packet']}
{ctx['month']} {ctx['day']}, {ctx['year']}
Shift {ctx['shift']}
Keeper: {ctx['clerk']}
Reviewer: {ctx['witness']}
Deposit bank: {ctx['bank']}
Seal: {ctx['seal']}
Register batch: {ctx['close_name']}

Use this register to prepare bank deposits, balancing assigned funds as necessary.
Bills and coin means the cash counted in the drawer, in dollars.
Imprest means the assigned cage fund, in dollars.
Row letters are labels on this page, not drawer names.

Row    Drawer    Bills and coin    Imprest
{grid}

This register is the source for the deposit. Foreign chips are logged on another page.
'''


def tpl_letter(ctx):
    lines = [
        f"{d['drawer']}; {show(d['assigned'], 'plain')}; {show(d['counted'], 'plain')}"
        for d in ctx['drawers']
    ]
    grid = '\n'.join(lines)
    return f'''TRANSMITTAL TO THE BANK
{ctx['bank']}
From the cage at {ctx['house']}, {ctx['wing']}
Transmittal {ctx['packet']}
{ctx['month']} {ctx['day']}, {ctx['year']}
{ctx['shift']} shift
Sender: {ctx['clerk']}
Counter: {ctx['witness']}
Seal: {ctx['seal']}
Schedule batch: {ctx['close_name']}

We are preparing the bank deposit under this transmittal.
Assigned funds will be balanced as necessary from the enclosed schedule.
The schedule uses a semicolon between fields.
Field order is the drawer, then the assigned fund, then the cash counted.
Amounts are dollars, with cents when the count includes cents.

Enclosed schedule
{grid}

Credit the deposit to the cage account. This schedule is the source list for the bag.
'''


TEMPLATES = [
    tpl_ticket,
    tpl_carrier,
    tpl_csv,
    tpl_super,
    tpl_email,
    tpl_vault,
    tpl_log,
    tpl_margins,
    tpl_register,
    tpl_letter,
]


def build_row(seed, row):
    rng = Draw(seed, row)
    drawers = build_drawers(rng, row)
    ctx = build_ctx(rng, row, drawers)
    text = TEMPLATES[row % len(TEMPLATES)](ctx)
    if not text.endswith('\n'):
        text += '\n'
    return {
        'id': f'v-1149-{row:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {'drawers': drawers},
    }


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = parser.parse_args(argv)
    if args.per_task < 0:
        sys.stderr.write('per-task must be zero or greater\n')
        return 2
    for row in range(args.per_task):
        item = build_row(args.seed, row)
        sys.stdout.write(json.dumps(item, allow_nan=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
