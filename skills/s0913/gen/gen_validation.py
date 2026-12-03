import argparse
import hashlib
import json

SAMPLE_NO = 913
NL = '\n'

OUTLETS = [
    'Maple Counter',
    'Red Lantern',
    'Birch Room',
    'Lowood Diner',
    'Cedar Tap',
    'Plover House',
    'Sable Counter',
    'Ironwood Bar',
    'Kettle and Rye',
    'North Pier Cafe',
    'Westline Canteen',
    'Little Oak',
    'Brine Street',
    'Copper Kettle',
    'Sunday Porch',
    'Moth Lane',
    'Yellow Booth',
    'Kindling Room',
    'Paper Lantern',
    'Glass Orchard',
]

CASHIERS = [
    'Lena Ortiz',
    'Marcus Hale',
    'Priya Shah',
    'Owen Blake',
    'Nina Cho',
    'Eli Navarro',
    'Tess Okonkwo',
    'Jonah Reid',
    'Maya Ellis',
    'Chris Adeyemi',
    'Ruth Pell',
    'Hugo Marsh',
]

WITNESSES = [
    'Ada Quinn',
    'Benito Cruz',
    'Cora Feldman',
    'Derek Singh',
    'Esther Bloom',
    'Farid Nasser',
    'Greta Holm',
    'Helen Cho',
    'Ivan Petrov',
    'June Harlow',
    'Karl Ito',
    'Lila Brooks',
]

FLOATS = [10000, 12500, 15000, 17500, 20000, 25000, 30000]
TOLS = [75, 125, 250, 375, 550, 1025, 1575]
KINDS = [
    'exact',
    'short_in',
    'over_in',
    'short_out',
    'over_out',
    'short_edge',
    'over_edge',
    'zero_other',
    'zero_card',
    'heavy_gift',
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def money_number(cents):
    return json.loads(f'{cents // 100}.{cents % 100:02d}')


def fmt_money(cents, style):
    whole, frac = divmod(cents, 100)
    body = f'{whole:,}.{frac:02d}'
    if style == 'usd':
        return f'USD {body}'
    return f'${body}'


def cell(label, amount):
    return f'{label} ........ {amount}'


def variance_cents(kind, tolerance, blob):
    room = tolerance - 1
    step = 1 + blob[7] % room
    extra = 200 + blob[8] % 4000
    if kind in ('exact', 'zero_card'):
        return 0
    if kind == 'short_in':
        return -step
    if kind in ('over_in', 'zero_other'):
        return step
    if kind == 'short_edge':
        return -tolerance
    if kind == 'over_edge':
        return tolerance
    if kind in ('short_out', 'heavy_gift'):
        return -(tolerance + extra)
    if kind == 'over_out':
        return tolerance + extra
    raise RuntimeError('unknown kind')


def compute(blob, kind, bump):
    cash_float = FLOATS[blob[3] % len(FLOATS)]
    tolerance = TOLS[blob[4] % len(TOLS)]
    sales = 80000 + (int.from_bytes(blob[0:3], 'big') + bump) % 180000
    if kind == 'zero_other':
        other = 0
    elif kind == 'heavy_gift':
        other = sales * (30 + blob[5] % 20) // 100
        if other % 100 == 0:
            other += 25
    else:
        other = 325 + (blob[5] % 40) * 50
    if other in TOLS:
        other += 50
    remain = sales - other
    if remain < 8000:
        return None
    if kind == 'zero_card':
        card = 0
    else:
        card = remain * (45 + blob[6] % 40) // 100
        if remain - card < 3500:
            card = remain - 3500
        if card < 0:
            return None
    cash_sales = sales - card - other
    if cash_sales < 3500:
        return None
    counted = cash_sales + cash_float + variance_cents(kind, tolerance, blob)
    if counted < 0:
        return None
    vals = [sales, card, other, cash_float, tolerance, counted]
    if len(set(vals)) < 6:
        return None
    year = 2024 + blob[9] % 3
    month = 1 + blob[10] % 12
    day = 1 + blob[11] % 28
    banned = {year, month, day}
    if any((v % 100 == 0) and ((v // 100) in banned) for v in vals):
        return None
    tax = sales * (650 + blob[15] % 250) // 10000
    if tax < 100:
        tax = 137
    used = set(vals)
    guard = 0
    while tax in used or (tax % 100 == 0 and (tax // 100) in banned):
        tax += 13
        guard += 1
        if guard > 50:
            return None
    return {
        'sales': sales,
        'card': card,
        'other': other,
        'float': cash_float,
        'tol': tolerance,
        'cash': counted,
        'tax': tax,
        'date': f'{year:04d}-{month:02d}-{day:02d}',
    }


def build_amounts(seed, index, kind):
    for attempt in range(32):
        blob = digest(seed, f'amt-{index}-{attempt}')
        for bump in range(0, 240, 3):
            rec = compute(blob, kind, bump)
            if rec is not None:
                return rec
    raise RuntimeError('no amounts')


def doc_staple(a):
    c = a['c']
    return NL.join([
        'STAPLE PACKET, FRONT COUNTER, LUNCH TURN',
        'Closer duty at the end of the shift: compile the cash receipts, then balance the cash receipts, before you clock out.',
        f"On duty {a['cashier']}. Witness {a['witness']}.",
        'The staple tore off. Pages were put back in the order that was signed.',
        'No cash was pulled to the safe, and no paid-out was rung.',
        'A guest check with VOID written across it is clipped here. Its amount was scratched out and is not a ring.',
        'REGISTER TAPE',
        'Tape name line',
        a['outlet'],
        'Business date stamp',
        a['date'],
        c('Gross rings on the Z tape, tax already inside this figure', a['sales']),
        c('Memo only, sales tax collected and already inside the gross rings, do not add', a['tax']),
        c('Gift cards and vouchers rung on this same tape', a['other']),
        'CARD BATCH SLIP',
        c('Processor batch, every card brand, closed with the lunch turn', a['card']),
        'DRAWER SHEET',
        c('Opening bank, the cash float put in the well before the first ticket', a['float_amt']),
        c('Bills and coin at lockup, and that cash float remains inside this count', a['cash']),
        'FLAG CARD POSTED BY THE TIME CLOCK',
        c('Over or short may stand up through this amount, and a larger miss is flagged', a['tol']),
        f"Signed {a['cashier']}. Witness initial {a['witness']}.",
    ])


def doc_envelope(a):
    c = a['c']
    return NL.join([
        'NIGHT DEPOSIT ENVELOPE',
        'House instruction for the end of the day: compile the cash receipts onto this envelope and balance the cash receipts before the bag is sealed.',
        f"Prepared by {a['cashier']}. Second count by {a['witness']}.",
        'Coffee stain on the corner. The figures underneath are still clear.',
        'The safe drop has not happened yet. Paid-outs on this tape: none.',
        'STARTING BANK SLIP',
        c('Cash float placed in the drawer before the doors opened', a['float_amt']),
        'COUNT SLIP COPIED ONTO THE ENVELOPE',
        c('Bills and coin counted at lockup, cash float still mixed in', a['cash']),
        'MEMO FROM THE TAPE, NOT A TENDER',
        c('Sales tax memo, already inside gross rings, leave it out of the balance', a['tax']),
        'PROCESSOR SLIP STAPLED TO THE FLAP',
        c('Card batch settled for the whole day, all brands in one batch', a['card']),
        'TAPE TENDER, STORED VALUE',
        c('Gift cards and vouchers, the combined tape line', a['other']),
        'Z TAPE GROSS',
        'Tape name line',
        a['outlet'],
        'Business date stamp',
        a['date'],
        c('Gross rings, tax inside, copied from the Z tape', a['sales']),
        'ENVELOPE FLAG LINE',
        c('Flag the day when the over or short is larger than this amount', a['tol']),
        'Bag sealed after the balance. Nothing else goes in the envelope.',
    ])


def doc_log(a):
    c = a['c']
    return NL.join([
        'DINING ROOM MANAGER LOG',
        'Dinner turn. Purpose of this entry: end of the shift. Compile the cash receipts and balance the cash receipts in the same sitting.',
        f"Writer {a['cashier']}. Watched by {a['witness']}.",
        'Ink skipped on the signature only. The lines below were checked twice.',
        'I did not pull the bank, and I rang no paid-out.',
        'The guest with the birthday cake left a comment card. It has no money figure on it.',
        'COUNT FIRST',
        c('Bills and coin I counted in the dining well, cash float still inside', a['cash']),
        c('Cash float that was in the well before the first dinner ticket', a['float_amt']),
        'POSTED FLAG I COPIED OFF THE OFFICE WALL',
        c('Over or short inside this amount can stand. Past it, the shift is flagged', a['tol']),
        'TAX MEMO, NOT ADDED AGAIN',
        c('Sales tax already sitting inside the gross rings', a['tax']),
        'BATCH SLIP FROM THE CARD TERMINAL',
        c('Cards settled on the dinner batch, all brands together', a['card']),
        'TAPE, STORED VALUE AND GROSS',
        c('Gift cards and vouchers printed on the tape', a['other']),
        'Tape name line',
        a['outlet'],
        'Business date stamp',
        a['date'],
        c('Gross rings for the dinner turn, tax inside', a['sales']),
        'Log closed. Tape, batch, and count left in one folder.',
    ])


def doc_note(a):
    c = a['c']
    return NL.join([
        'NOTE FOR THE OWNER',
        f"From {a['cashier']}. Copied with {a['witness']} still on the floor.",
        'Please, at the end of the day, compile the cash receipts from the blocks below and balance the cash receipts.',
        'Sent from the floor computer. The batch slip is typed below because the photo was blurry.',
        'Nothing has gone to the safe. There was no paid-out.',
        'A training booklet was in the drawer. It is not this live close, and it is not copied here.',
        'BLOCK A, CARD TERMINAL',
        c('Settled card batch for the day, every brand', a['card']),
        c('Tax memo pulled off the tape, already inside gross, do not add', a['tax']),
        'BLOCK B, REGISTER TAPE',
        'Tape name line',
        a['outlet'],
        'Business date stamp',
        a['date'],
        c('Gross rings, tax inside the figure', a['sales']),
        c('Gift cards and vouchers on that tape', a['other']),
        'BLOCK C, DRAWER',
        c('Cash in the drawer at lockup, opening cash float still inside', a['cash']),
        c('Cash float set before the first ticket of the day', a['float_amt']),
        'BLOCK D, FLAG STANDARD',
        c('The day is flagged only when the over or short exceeds this amount', a['tol']),
        'That is the whole close. The comment cards are in the jar, not in this note.',
    ])


def doc_window(a):
    c = a['c']
    return NL.join([
        'SNACK WINDOW CHECKOUT',
        'Checkout task, end of the shift: compile the cash receipts in the sections below and balance the cash receipts against the window well.',
        f"Window lead {a['cashier']}. Checker {a['witness']}.",
        'Drawer was not skimmed. The paid-out key was not used.',
        'A guest check marked VOID is clipped on. The ink line through it leaves no usable figure.',
        'Wind blew the top sheet. It was weighted down with a spoon and recopied in this order.',
        'SECTION GIFT AND GROSS',
        c('Gift cards and vouchers from the window tape', a['other']),
        'Tape name line',
        a['outlet'],
        'Business date stamp',
        a['date'],
        c('Gross rings at the window, tax inside', a['sales']),
        c('Tax collected, memo only, already inside those gross rings', a['tax']),
        'SECTION BANK AND COUNT',
        c('Cash float dropped in the window well before the snack shift', a['float_amt']),
        c('Bills and coin at the end of the snack shift, cash float included', a['cash']),
        'SECTION CARDS',
        c('Card batch from the window terminal, all brands', a['card']),
        'SECTION FLAG',
        c('Flag this shift when the over or short is above this amount', a['tol']),
        'Spoon returned to the pass. Checkout folder left on the window ledge.',
    ])


def doc_dump(a):
    c = a['c']
    return NL.join([
        'POS STORE CLOSE DUMP',
        'Store close job at the end of the day. The operator must compile the cash receipts and balance the cash receipts. Do not skip the batch slip.',
        f"Operator {a['cashier']}. Second operator {a['witness']}.",
        'Reprint. The first tape jammed and was thrown away. This is the reprint.',
        'Safe drop none. Paid out none.',
        'A server meal chit is in the stack with the words no charge. It is not a ring.',
        'LIMIT',
        c('Over or short allowance before the day is flagged', a['tol']),
        'BANK',
        c('Cash float loaded before open', a['float_amt']),
        'TAX MEMO',
        c('Sales tax memo already included in gross rings', a['tax']),
        'COUNT',
        c('Drawer count at close, cash float still in the count', a['cash']),
        'STORED VALUE',
        c('Gift cards and vouchers on the reprinted tape', a['other']),
        'BATCH',
        c('Card settlement, full day, all brands', a['card']),
        'RINGS',
        'Tape name line',
        a['outlet'],
        'Business date stamp',
        a['date'],
        c('Gross rings, tax inside, from the reprint', a['sales']),
        'End of dump. Sign the tape jacket.',
        f"Jacket signed {a['cashier']}.",
    ])


def doc_breakfast(a):
    c = a['c']
    return NL.join([
        'BREAKFAST DRAWER SHEET',
        'Breakfast lead, end of the shift. Compile the cash receipts from this sheet and balance the cash receipts before the lunch bank is set.',
        f"Lead {a['cashier']}. Pass witness {a['witness']}.",
        'Counted at the pass, not in the office. Flour on one corner, figures readable.',
        'The breakfast bank is still in the well. No paid-out.',
        'A burned toast ticket was voided on the screen and the paper was tossed. It is not in this count.',
        'WELL COUNT',
        c('Bills and coin just counted, cash float still in the well', a['cash']),
        'TERMINAL',
        c('Breakfast card batch, settled, all brands', a['card']),
        'TAX LINE OFF THE TAPE',
        c('Tax memo, already inside gross rings, not a tender', a['tax']),
        'TAPE HEADER AND RINGS',
        'Tape name line',
        a['outlet'],
        'Business date stamp',
        a['date'],
        c('Gross rings for breakfast, tax inside', a['sales']),
        'FLAG STRIP ON THE SHEET',
        c('Shift is flagged when over or short passes this amount', a['tol']),
        'GIFT LINE',
        c('Gift cards and vouchers rung at breakfast', a['other']),
        'OPENING BANK STUB',
        c('Cash float counted into the well before the first breakfast ticket', a['float_amt']),
        'Lunch lead has not touched this well yet.',
    ])


def doc_catering(a):
    c = a['c']
    return NL.join([
        'CATERING TIN RECONCILE',
        'Catering day close, end of the day. Compile the cash receipts for the side counter and balance the cash receipts to the tin.',
        f"Counter lead {a['cashier']}. Checked by {a['witness']}.",
        'Side counter only. The main dining packet is a different folder and is not copied here.',
        'Tin was not skimmed. No paid-out from the tin.',
        'One voucher was refused by the guest and never rung. The blank is still in the drawer and has no value written on it.',
        'RINGS ON THE SIDE-COUNTER TAPE',
        'Tape name line',
        a['outlet'],
        'Business date stamp',
        a['date'],
        c('Gross rings on the side counter, tax inside', a['sales']),
        c('Tax memo from that tape, already inside the gross rings', a['tax']),
        'SIDE TERMINAL',
        c('Card batch for the catering counter only', a['card']),
        'TIN BANK',
        c('Cash float put in the tin before the first catering order', a['float_amt']),
        'CERTIFICATES',
        c('Gift cards and vouchers on the side-counter tape', a['other']),
        'TIN COUNT',
        c('Cash counted in the tin at the end of the day, cash float included', a['cash']),
        'CATERING FLAG',
        c('Flag the catering day when the over or short is greater than this amount', a['tol']),
        'Main dining tape stays in the other folder.',
    ])


def doc_bar(a):
    c = a['c']
    return NL.join([
        'BAR WELL BOOK',
        'Bar book, end of the shift. Compile the cash receipts for the well and balance the cash receipts before the gate is locked.',
        f"Well tender {a['cashier']}. Barback witness {a['witness']}.",
        'The well was not skimmed. No paid-out at the well.',
        'Service bar packet is a separate book and is not in these pages.',
        'A tab was transferred to the service bar before close. It is on their book, not on this tape.',
        'WELL TAPE, STORED VALUE',
        c('Gift cards and vouchers at the well', a['other']),
        'WELL TERMINAL',
        c('Card batch at the well. No card tabs means the printed batch is zero', a['card']),
        'TAX MEMO OFF THE WELL TAPE',
        c('Sales tax already inside the well gross rings', a['tax']),
        'WELL BANK',
        c('Cash float set in the well before the shift', a['float_amt']),
        'TAPE HEADER',
        'Tape name line',
        a['outlet'],
        'Business date stamp',
        a['date'],
        c('Gross rings at the well, tax inside', a['sales']),
        'WELL COUNT',
        c('Bills and coin in the well at lockup, cash float included', a['cash']),
        'WELL FLAG',
        c('Flag the well shift if the over or short is larger than this amount', a['tol']),
        'Gate stays open until this book is signed.',
        f"Signed {a['cashier']}.",
    ])


def doc_review(a):
    c = a['c']
    return NL.join([
        'DISTRICT REVIEW COPY',
        'Spot review packet for the end of the day. The supervisor is to compile the cash receipts and balance the cash receipts while the reviewer watches.',
        f"Supervisor {a['cashier']}. Reviewer {a['witness']}.",
        'Reviewer sat through the count. No figure was changed after the count.',
        'No skim and no paid-out before the review count.',
        'The weekly rollup is not part of this copy. This is one day only.',
        'A spilled water glass wrinkled the corner. The lines were read aloud and matched.',
        'ITEM BANK',
        c('Cash float in the drawer before the first sale of the day', a['float_amt']),
        c('Tax memo, already inside gross rings, read aloud and not added', a['tax']),
        'ITEM STORED VALUE',
        c('Gift cards and vouchers read off the tape', a['other']),
        'ITEM FLAG POSTED IN THE OFFICE',
        c('Over or short above this amount flags the day under review', a['tol']),
        'ITEM RINGS',
        'Tape name line',
        a['outlet'],
        'Business date stamp',
        a['date'],
        c('Gross rings read off the tape, tax inside', a['sales']),
        'ITEM BATCH',
        c('Card batch the reviewer watched settle', a['card']),
        'ITEM COUNT',
        c('Cash the reviewer watched get counted, cash float still inside', a['cash']),
        'Review copy stays in the office sleeve. The live tape stays in the drawer jacket.',
    ])


DOCS = [
    doc_staple,
    doc_envelope,
    doc_log,
    doc_note,
    doc_window,
    doc_dump,
    doc_breakfast,
    doc_catering,
    doc_bar,
    doc_review,
]


def build_row(seed, index):
    kind = KINDS[index % len(KINDS)]
    names = digest(seed, f'name-{index}')
    outlet = OUTLETS[names[0] % len(OUTLETS)]
    cashier = CASHIERS[names[1] % len(CASHIERS)]
    witness = WITNESSES[names[2] % len(WITNESSES)]
    if witness == cashier:
        witness = WITNESSES[(names[2] + 1) % len(WITNESSES)]
    amounts = build_amounts(seed, index, kind)
    style = 'usd' if index % 3 == 0 else 'dollar'
    shown = {
        'outlet': outlet,
        'date': amounts['date'],
        'cashier': cashier,
        'witness': witness,
        'sales': fmt_money(amounts['sales'], style),
        'cash': fmt_money(amounts['cash'], style),
        'card': fmt_money(amounts['card'], style),
        'other': fmt_money(amounts['other'], style),
        'float_amt': fmt_money(amounts['float'], style),
        'tol': fmt_money(amounts['tol'], style),
        'tax': fmt_money(amounts['tax'], style),
        'c': cell,
    }
    text = DOCS[index % len(DOCS)](shown)
    tail = digest(seed, f'id-{index}').hex()[:8]
    facts = {
        'outlet': outlet,
        'business_date': amounts['date'],
        'sales_total': money_number(amounts['sales']),
        'cash_counted': money_number(amounts['cash']),
        'card_settled': money_number(amounts['card']),
        'other_tender': money_number(amounts['other']),
        'cash_float': money_number(amounts['float']),
        'tolerance': money_number(amounts['tol']),
    }
    return {
        'id': f'v-913-{index:02d}-{tail}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        print(json.dumps(build_row(args.seed, index), ensure_ascii=True))


if __name__ == '__main__':
    main()
