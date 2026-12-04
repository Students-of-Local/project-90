import argparse
import hashlib
import json

SAMPLES = (144,)

PEOPLE = (
    ('Helen Park', 'helen.park@example.com'),
    ('Jonas Reed', 'jonas.reed@example.com'),
    ('Priya Shah', 'priya.shah@example.net'),
    ('Owen Blake', 'owen.blake@example.com'),
    ('Lila Chen', 'lila.chen@example.org'),
    ('Marcus Hale', 'marcus.hale@example.com'),
    ('Nora Pell', 'nora.pell@example.net'),
    ('Edith Crowe', 'edith.crowe@example.com'),
    ('Samir Ghosh', 'samir.ghosh@example.org'),
    ('Greta Holm', 'greta.holm@example.com'),
    ('Felix Dunn', 'felix.dunn@example.net'),
    ('Amina Dar', 'amina.dar@example.com'),
)

CARRIERS = (
    'Northline Parcel',
    'Cedar Route Freight',
    'Brightwharf Logistics',
    'Keystone Parcel Co',
    'Lumen Cargo',
    'Red Lantern Transit',
    'Oak Street Couriers',
    'Miller Dock Freight',
    'Paperplane Haulage',
    'Westbend Parcel',
    'Silver Birch Lines',
    'Lowridge Cartage',
)

SHOPS = (
    'North Glass Market',
    'Little Harbor Goods',
    'Paper Lantern Supply',
    'Kindling House',
    'Blue Wick Studio',
    'Marigold Pantry',
    'Second Maple Outfitters',
    'Quiet Anvil Goods',
    'Fern Table Shop',
    'Copper Kettle Online',
    'Low Star Mercantile',
    'Bright Loom Store',
)

PREFIXES = ('ORD', 'SO', 'WEB', 'BX', 'INV', 'MC', 'PO', 'SHP', 'TKT', 'REF', 'ON', 'SL')
TRACK_PREFIXES = ('NL', 'CR', 'BW', 'KS', 'LM', 'RL', 'OS', 'MD', 'PP', 'WB', 'SB', 'LR')
CURRENCIES = ('USD', 'EUR', 'GBP', 'CAD')
CURRENCY_CUES = {
    'USD': ('USD', 'US dollars'),
    'EUR': ('EUR', 'euros'),
    'GBP': ('GBP', 'pounds sterling'),
    'CAD': ('CAD', 'Canadian dollars'),
}
PAID_CUES = ('payment captured', 'paid')
PENDING_CUES = ('awaiting payment', 'payment pending')
TRANSIT_CHOICES = (2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 15, 16, 20, 21)

PAID_ACTIONS = (
    'Deliver the e-mail confirmation of the completed transaction and the shipment.',
    'Send the e-mail confirmation for the completed transaction, including the shipment.',
    'Issue an e-mail confirmation that ties the completed transaction to the shipment.',
    'Forward an e-mail confirmation of the completed transaction and the shipment.',
    'Transmit the e-mail confirmation covering the completed transaction and the shipment.',
    'Dispatch an e-mail confirmation for that completed transaction and the shipment.',
    'Hand off the e-mail confirmation of the completed transaction plus the shipment.',
    'Queue the e-mail confirmation that reports the completed transaction and the shipment.',
)
PENDING_ACTIONS = (
    'Deliver the e-mail confirmation of the shipment and record that the transaction is not completed.',
    'Send the e-mail confirmation about the shipment while the transaction is still open.',
)

SUBJECT_STYLES = (
    'Confirmation for {number}',
    'Shipment news for {name}',
    'Your dispatch update {number}',
    '{carrier} tracking for {name}',
    'Receipt note {number}',
    'Parcel update from the shop',
    'Message about {number}',
    'Freight notice for {name}',
    'Order update {number} via {carrier}',
    'Delivery confirmation draft',
)

PAID_BODIES = (
    'Hello {name}. This confirms completed work on {number}. {carrier} is moving the shipment, tracking {tracking}, ship date {ship_date}, travel {day_phrase}',
    'Dear {name}, we closed {number} and gave the carton to {carrier} on {ship_date}. Tracking {tracking}. Allow {day_phrase}',
    '{name}, sale {number} has left our dock with {carrier}. Waybill {tracking} dated {ship_date}. Quoted transit {day_phrase}',
    'Hello {name}. Purchase {number} is packed and scanned by {carrier} under {tracking} on {ship_date}. Time in transit {day_phrase}',
    'Dear {name}. File {number} shipped {ship_date} by {carrier}. The tracking number is {tracking}. Please allow {day_phrase}',
    '{name}, thanks for shopping with us. Order {number} went out on {ship_date} via {carrier}, tracking {tracking}, about {day_phrase} in transit',
    'Good day {name}. We recorded {number} as sent with {carrier}. Reference {tracking}. Date on the label {ship_date}. Window {day_phrase}',
    'Dear {name}, keep this confirmation for {number}. Carrier {carrier}, tracking {tracking}, loaded {ship_date}, estimate {day_phrase}',
)
PENDING_BODIES = (
    'Hello {name}. Shipment of {number} is with {carrier}, tracking {tracking}, loaded {ship_date}, estimate {day_phrase}. The charge is still open for now',
    'Dear {name}, {carrier} took {number} on {ship_date}. Tracking {tracking}. Plan {day_phrase}. We have not finished the charge yet',
)


def digest(seed, n):
    return hashlib.sha256(f'{seed}-{n}'.encode()).digest()


def stream(seed, n):
    chunks = []
    block = digest(seed, n)
    for _ in range(4):
        chunks.append(block)
        block = hashlib.sha256(block).digest()
    return b''.join(chunks)


def shuffled(seq, seed, n):
    items = list(seq)
    data = stream(seed, n)
    span = len(data)
    for i in range(len(items) - 1, 0, -1):
        j = data[i % span] % (i + 1)
        items[i], items[j] = items[j], items[i]
    return items


def pick_distinct(seed, n, label, count):
    if n <= 0 or count <= 0:
        return []
    count = min(count, n)
    data = stream(seed, label)
    picks = []
    j = 0
    while len(picks) < count and j < len(data):
        idx = data[j] % n
        j += 1
        if idx not in picks:
            picks.append(idx)
    k = 0
    while len(picks) < count:
        if k not in picks:
            picks.append(k)
        k += 1
    return picks


def stated(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before_ok = i == 0 or not text[i - 1].isalnum()
        end = i + len(phrase)
        after_ok = end == len(text) or not text[end].isalnum()
        if before_ok and after_ok:
            return True
        start = i + 1


def num_token(total):
    if isinstance(total, float):
        return f'{total:.1f}'
    return str(total)


def stated_number(text, total):
    token = num_token(total)
    start = 0
    n = len(token)
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ' '
        after_i = i + n
        after = text[after_i] if after_i < len(text) else ' '
        if before.isdigit() or after.isdigit():
            start = i + 1
            continue
        if before == '.' and i >= 2 and text[i - 2].isdigit():
            start = i + 1
            continue
        if after == '.' and after_i + 1 < len(text) and text[after_i + 1].isdigit():
            start = i + 1
            continue
        return True


def money_text(total, cue):
    num = num_token(total)
    if cue in CURRENCIES:
        return f'{cue} {num}'
    return f'{num} {cue}'


def day_phrase(transit):
    if transit == 1:
        return '1 day'
    return f'{transit} days'


def bump_total(total, banned):
    guard = 0
    while int(total) in banned and guard < 20:
        total = total + 4
        guard += 1
    return total


def layout_warehouse(c):
    return '\n'.join((
        f'Online desk at {c["shop"]} closed the wave with a warehouse release.',
        f'{c["carrier"]} took the carton on {c["ship_date"]}, wrote tracking {c["tracking"]} on the label, and quoted {c["day_phrase"]}.',
        f'Ticket {c["number"]} belongs to {c["name"]}, who can be reached at {c["email"]}.',
        f'I rang {c["money"]} for that ticket. The acquirer line reads {c["pay"]}.',
        c['action'],
        'Put the following line in the subject.',
        c['subject'],
        'Put the following line in the letter.',
        c['body'],
        'Gift wrap was declined.',
    ))


def layout_billing(c):
    return '\n'.join((
        f'Note from the billing desk at {c["shop"]} to the mail clerk.',
        'Please send the confirmation from these records without retyping the approved heading or the approved letter.',
        f'{c["name"]} is the buyer, and the mailbox on the order is {c["email"]}.',
        f'The sale on my screen is {c["number"]}. I posted {c["money"]} on the sale.',
        f'Finance slip says {c["pay"]}.',
        f'{c["carrier"]} already has the shipment, tracking {c["tracking"]}, ship date {c["ship_date"]}, lane time {c["day_phrase"]}.',
        c['action'],
        'The letter heading is the next line.',
        c['subject'],
        'The letter itself is the next line.',
        c['body'],
        'No catalog insert goes with this one.',
    ))


def layout_outbox(c):
    return '\n'.join((
        f'Outbox queue at {c["shop"]}, waiting on the night clerk.',
        c['action'],
        'Customer-facing heading follows.',
        c['subject'],
        'Customer-facing letter follows.',
        c['body'],
        f'The heading belongs to {c["name"]} at {c["email"]}.',
        f'Behind it is sale {c["number"]}, keyed as {c["money"]}, with the till marked {c["pay"]}.',
        f'The matching shipment left with {c["carrier"]} under {c["tracking"]} on {c["ship_date"]} and shows {c["day_phrase"]} on the service card.',
        'Signature is waived.',
    ))


def layout_delivery_log(c):
    return '\n'.join((
        f'Delivery log for {c["shop"]}.',
        f'Departure entry for the outbound shipment names {c["carrier"]}, tracking {c["tracking"]}, ship date {c["ship_date"]}, and {c["day_phrase"]} of travel.',
        f'That entry is matched to {c["number"]} for {c["name"]}.',
        f'Replies go to {c["email"]}.',
        f'The charge written beside the match is {c["money"]}, and the payment notation is {c["pay"]}.',
        c['action'],
        'Heading filed by the merchant is the next line.',
        c['subject'],
        'Wording filed by the merchant is the next line.',
        c['body'],
        'The carton is a plain brown box.',
    ))


def layout_work_order(c):
    return '\n'.join((
        f'Work order from {c["shop"]} to the mail desk.',
        f'The job uses sale {c["number"]}, placed by {c["name"]}, mailbox {c["email"]}.',
        f'Billing entered {c["money"]} and noted {c["pay"]}.',
        f'Shipping logged {c["carrier"]} under {c["tracking"]} on {c["ship_date"]} with {c["day_phrase"]} of transit.',
        c['action'],
        'Do not edit the next line. It is the subject.',
        c['subject'],
        'Do not edit the next line. It is the letter.',
        c['body'],
        'Leave the invoice copy in the sleeve.',
    ))


def layout_bench(c):
    return '\n'.join((
        f'Packing bench log, {c["shop"]}.',
        f'The bench lead set aside the confirmation for {c["name"]} and told me the mailbox is {c["email"]}.',
        f'Scan on the bench shows shipment carrier {c["carrier"]} and tracking {c["tracking"]}.',
        f'Label date {c["ship_date"]}. Quoted road time {c["day_phrase"]}.',
        f'Register copy {c["number"]} was tallied at {c["money"]} before the handoff.',
        f'Card desk marked it {c["pay"]}.',
        c['action'],
        'Subject text, already approved, is the next line.',
        c['subject'],
        'Letter text, already approved, is the next line.',
        c['body'],
        'No backorder remains on this ticket.',
    ))


def layout_handoff(c):
    return '\n'.join((
        f'Shift handoff at {c["shop"]}, from the closer to the opener.',
        f'Please finish the customer message for {c["name"]}. The address on the account is {c["email"]}.',
        f'I recorded {c["pay"]} against {c["number"]} and entered the charge as {c["money"]} on the register.',
        f'The dock already tendered the shipment to {c["carrier"]}. Their tracking is {c["tracking"]}. They stamped ship date {c["ship_date"]} and {c["day_phrase"]}.',
        c['action'],
        'Copy the next line into the subject field.',
        c['subject'],
        'Copy the next line into the letter field.',
        c['body'],
        'The shopper asked for no catalog insert.',
    ))


def layout_marketplace(c):
    return '\n'.join((
        f'Marketplace file note, {c["shop"]}.',
        f'The channel order {c["number"]} is ready for a customer message.',
        f'Buyer name on the channel is {c["name"]}, and the buyer mailbox is {c["email"]}.',
        f'Settlement shows {c["money"]} on this file.',
        f'The payment field was entered as {c["pay"]}.',
        f'Fulfillment pushed the shipment to {c["carrier"]} with tracking {c["tracking"]} on {c["ship_date"]}. The channel window says {c["day_phrase"]}.',
        c['action'],
        'Approved heading is the next line.',
        c['subject'],
        'Approved letter is the next line.',
        c['body'],
        'Ground service only, with no air upgrade.',
    ))


def layout_account(c):
    return '\n'.join((
        f'Customer account memo at {c["shop"]}.',
        f'I opened the account for {c["name"]} before writing the customer.',
        f'Correspondence address on the account is {c["email"]}.',
        f'Latest sale on the account is {c["number"]}.',
        f'The journal shows {c["money"]} and a status line of {c["pay"]}.',
        f'Under shipments, the account lists {c["carrier"]}, tracking {c["tracking"]}, ship date {c["ship_date"]}, transit {c["day_phrase"]}.',
        c['action'],
        'The outbound heading reads as the next line.',
        c['subject'],
        'The outbound letter reads as the next line.',
        c['body'],
        'The packing photo is already on the file.',
    ))


def layout_tender(c):
    return '\n'.join((
        f'Carrier tender recap for {c["shop"]}.',
        f'This morning {c["carrier"]} accepted the shipment and returned tracking {c["tracking"]}.',
        f'Acceptance date {c["ship_date"]}. Their clock says {c["day_phrase"]}.',
        f'The tender packet was clipped to sale {c["number"]} for {c["name"]}.',
        f'Contact printed on the tender is {c["email"]}.',
        f'The amount on the clipped ticket is {c["money"]} for the goods.',
        f'Front desk recorded {c["pay"]}.',
        c['action'],
        'Paste the next line as the subject.',
        c['subject'],
        'Paste the next line as the letter.',
        c['body'],
        'The bin was cleared after the scan.',
    ))


LAYOUTS = (
    layout_warehouse,
    layout_billing,
    layout_outbox,
    layout_delivery_log,
    layout_work_order,
    layout_bench,
    layout_handoff,
    layout_marketplace,
    layout_account,
    layout_tender,
)


def subject_for(style, name, number, carrier):
    return SUBJECT_STYLES[style].format(name=name, number=number, carrier=carrier)


def body_for(style, pending, name, number, carrier, tracking, ship_date, days):
    bank = PENDING_BODIES if pending else PAID_BODIES
    return bank[style].format(
        name=name,
        number=number,
        carrier=carrier,
        tracking=tracking,
        ship_date=ship_date,
        day_phrase=day_phrase(days),
    )


def fold_ws(text):
    return ' '.join(text.lower().split())


def fold_wording(text):
    folded = []
    digit = False
    for ch in text.lower():
        if ch.isdigit():
            if not digit:
                folded.append('0')
                digit = True
        else:
            digit = False
            folded.append(ch)
    return ' '.join(''.join(folded).split())


def valid_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not rest or len(rest) > 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def currency_plan(seed, n):
    order = shuffled(CURRENCIES, seed, 'cur-order')
    flip = stream(seed, 'cue-flip')[0]
    plan = []
    for i in range(n):
        code = order[i % len(order)]
        cue = CURRENCY_CUES[code][(i // len(order) + flip) % 2]
        plan.append((code, cue))
    return plan


def build_rows(seed, sample_no, n):
    people = shuffled(PEOPLE, seed, 'roster')
    carriers = shuffled(CARRIERS, seed, 'lanes')
    shops = shuffled(SHOPS, seed, 'shops')
    layouts = shuffled(LAYOUTS, seed, 'layouts')
    sub_styles = shuffled(range(len(SUBJECT_STYLES)), seed, 'sub-styles')
    paid_actions = shuffled(PAID_ACTIONS, seed, 'paid-acts')
    pend_actions = shuffled(PENDING_ACTIONS, seed, 'pend-acts')
    paid_cues = shuffled(PAID_CUES, seed, 'paid-cues')
    pend_cues = shuffled(PENDING_CUES, seed, 'pend-cues')
    paid_body_styles = shuffled(range(len(PAID_BODIES)), seed, 'paid-bodies')
    pend_body_styles = shuffled(range(len(PENDING_BODIES)), seed, 'pend-bodies')
    currencies = currency_plan(seed, n)
    pend_count = 2 if n >= 4 else (1 if n >= 2 else 0)
    pending_rows = set(pick_distinct(seed, n, 'pending-rows', pend_count))
    edge_rows = pick_distinct(seed, n, 'edge-rows', min(4, n))
    zero_row = edge_rows[0] if n >= 1 else None
    one_row = edge_rows[1] if n >= 2 else None
    small_row = edge_rows[2] if n >= 3 else None
    large_row = edge_rows[3] if n >= 4 else None
    rows = []
    seen_input = set()
    seen_ids = set()
    seen_numbers = set()
    seen_tracking = set()
    paid_i = 0
    pend_i = 0
    wording_counts = {}
    for i in range(n):
        buf = stream(seed, f'{sample_no}-{i}')
        name, email = people[i % len(people)]
        carrier = carriers[i % len(carriers)]
        shop = shops[i % len(shops)]
        prefix = PREFIXES[buf[9] % len(PREFIXES)]
        serial = 10000 + (int.from_bytes(buf[10:14], 'big') % 90000)
        number = f'{prefix}-{serial}'
        while number in seen_numbers:
            serial += 1
            number = f'{prefix}-{serial}'
        seen_numbers.add(number)
        track_prefix = TRACK_PREFIXES[buf[16] % len(TRACK_PREFIXES)]
        track_num = int.from_bytes(buf[24:28], 'big') % 10000000000
        tracking = f'{track_prefix}{track_num:010d}'
        while tracking in seen_tracking:
            track_num = (track_num + 1) % 10000000000
            tracking = f'{track_prefix}{track_num:010d}'
        seen_tracking.add(tracking)
        year = 2025 + (buf[21] % 2)
        month = 1 + (buf[22] % 12)
        day = 1 + (buf[23] % 28)
        ship_date = f'{year:04d}-{month:02d}-{day:02d}'
        if i == zero_row:
            transit = 0
        elif i == one_row:
            transit = 1
        else:
            transit = TRANSIT_CHOICES[buf[20] % len(TRANSIT_CHOICES)]
        if i == small_row:
            base = 7 + (buf[3] % 9)
        elif i == large_row:
            base = 12000 + (int.from_bytes(buf[0:2], 'big') % 7000)
        else:
            base = 40 + (int.from_bytes(buf[0:2], 'big') % 5000)
        total = base + 0.5 if buf[8] % 2 else base
        total = bump_total(total, {year, month, day, transit})
        currency, cue = currencies[i]
        pending = i in pending_rows
        if pending:
            pay = pend_cues[pend_i % len(pend_cues)]
            action = pend_actions[pend_i % len(pend_actions)]
            body_style = pend_body_styles[pend_i % len(pend_body_styles)]
            pend_i += 1
            status = 'pending'
        else:
            pay = paid_cues[paid_i % len(paid_cues)]
            action = paid_actions[paid_i % len(paid_actions)]
            body_style = paid_body_styles[paid_i % len(paid_body_styles)]
            paid_i += 1
            status = 'paid'
        subject = subject_for(sub_styles[i % len(sub_styles)], name, number, carrier)
        body = body_for(body_style, pending, name, number, carrier, tracking, ship_date, transit)
        if subject in body or body in subject:
            subject = f'Desk copy {subject}'
        ctx = {
            'shop': shop,
            'name': name,
            'email': email,
            'number': number,
            'money': money_text(total, cue),
            'pay': pay,
            'carrier': carrier,
            'tracking': tracking,
            'ship_date': ship_date,
            'day_phrase': day_phrase(transit),
            'action': action,
            'subject': subject,
            'body': body,
        }
        text = layouts[i % len(layouts)](ctx)
        facts = {
            'customer': {'name': name, 'email': email},
            'order': {
                'number': number,
                'total': total,
                'currency': currency,
                'payment_status': status,
            },
            'shipment': {
                'carrier': carrier,
                'tracking_number': tracking,
                'ship_date': ship_date,
                'transit_days': transit,
            },
            'email_subject': subject,
            'email_body': body,
        }
        row_id = f'v-{sample_no}-{i:02d}'
        if not valid_id(row_id) or row_id in seen_ids:
            raise SystemExit('bad id')
        seen_ids.add(row_id)
        folded = fold_ws(text)
        if folded in seen_input:
            raise SystemExit('duplicate input')
        seen_input.add(folded)
        wording = fold_wording(text)
        wording_counts[wording] = wording_counts.get(wording, 0) + 1
        check_row(text, facts, cue, pay)
        rows.append({
            'id': row_id,
            'sample_no': sample_no,
            'input': text,
            'facts': facts,
        })
    if n > 0:
        for count in wording_counts.values():
            if count * 2 > n:
                raise SystemExit('wording collapse')
        statuses = {row['facts']['order']['payment_status'] for row in rows}
        currencies_used = {row['facts']['order']['currency'] for row in rows}
        if n >= 2 and len(statuses) < 2:
            raise SystemExit('payment variety')
        if n >= 2 and len(currencies_used) < 2:
            raise SystemExit('currency variety')
        if n >= 4 and currencies_used != set(CURRENCIES):
            raise SystemExit('currency coverage')
    return rows


def check_row(text, facts, cue, pay):
    customer = facts['customer']
    order = facts['order']
    shipment = facts['shipment']
    phrases = (
        customer['name'],
        customer['email'],
        order['number'],
        shipment['carrier'],
        shipment['tracking_number'],
        shipment['ship_date'],
        facts['email_subject'],
        facts['email_body'],
        cue,
        pay,
        day_phrase(shipment['transit_days']),
    )
    for phrase in phrases:
        if phrase.strip() == '' or not stated(text, phrase):
            raise SystemExit('missing phrase')
    lines = text.split('\n')
    if facts['email_subject'] not in lines or facts['email_body'] not in lines:
        raise SystemExit('message line')
    if not stated_number(text, order['total']) or not stated_number(text, shipment['transit_days']):
        raise SystemExit('missing number')
    for code in CURRENCY_CUES:
        for other_cue in CURRENCY_CUES[code]:
            if other_cue != cue and stated(text, other_cue):
                raise SystemExit('extra currency cue')
    for other_cue in PAID_CUES + PENDING_CUES:
        if other_cue != pay and stated(text, other_cue):
            raise SystemExit('extra payment cue')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = parser.parse_args()
    for sample_no in SAMPLES:
        for row in build_rows(args.seed, sample_no, args.per_task):
            print(json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
