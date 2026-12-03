import argparse
import hashlib
import json

SAMPLE_NO = 144

PEOPLE = [
    ('Mara Quinn', 'mara.quinn@northbench.example'),
    ('Owen Hale', 'owen.hale@larkmail.example'),
    ('Priya Sen', 'priya.sen@millwork.example'),
    ('Noah Peck', 'noah.peck@sablemail.example'),
    ('Lila Voss', 'lila.voss@bramblemail.example'),
    ('Eden Cho', 'eden.cho@ploveryard.example'),
    ('Samir Cole', 'samir.cole@harrowmail.example'),
    ('Greta Moss', 'greta.moss@quillmail.example'),
    ('Ivan Brecht', 'ivan.brecht@cedarmail.example'),
    ('Helen Ruiz', 'helen.ruiz@linenyard.example'),
    ('Tara Singh', 'tara.singh@dovemail.example'),
    ('Jules Hart', 'jules.hart@wickmail.example'),
    ('Nora Blake', 'nora.blake@fenmail.example'),
    ('Felix Dunn', 'felix.dunn@orbitmail.example'),
    ('Willa Cho', 'willa.cho@keelmail.example'),
    ('Ruth Abebe', 'ruth.abebe@pinemail.example'),
]

CARRIERS = [
    'Cedar Route',
    'Bramble Cartage',
    'Lark Freight',
    'Quill Parcel',
    'Millwork Haul',
    'Harrow Line',
    'Sable Dispatch',
    'Plover Cartage',
    'Dune Wagon',
    'Keel Transit',
]

TAGS = [
    'amber', 'birch', 'cinder', 'dune', 'elm', 'flint', 'grove', 'haze',
    'iris', 'juniper', 'kelp', 'larch', 'maple', 'nectar', 'olive', 'pebble',
    'quill', 'reed', 'spruce', 'thistle', 'umber', 'violet', 'willow', 'yarrow',
    'basil', 'cobalt', 'fennel', 'ginger', 'hazel', 'indigo', 'jasper', 'linen',
]

STATUSES = [
    'completed', 'pending', 'failed', 'completed', 'completed',
    'completed', 'pending', 'failed', 'completed', 'completed',
]

CURRENCIES = [
    'USD', 'EUR', 'GBP', 'USD', 'EUR',
    'GBP', 'USD', 'EUR', 'GBP', 'USD',
]

STATUS_CUES = {
    'completed': ['settled', 'paid', 'completed'],
    'pending': ['pending', 'awaiting'],
    'failed': ['declined', 'failed'],
}

CURRENCY_CUES = {
    'USD': ['USD', '$'],
    'EUR': ['EUR', 'euro'],
    'GBP': ['GBP', 'pound'],
}

TEMPLATES = [
'''NIGHT SCAN LOG
Dock folio {folio}

Outbound crew recorded haul company {carrier} on trace {tracking}. Departure day on the seal is {ship_date}. They counted {items} cartons, then wrote buyer {name} on the pack slip.

Reference {order_id} captured {money}. Gateway batch marked tender word {cue} before the night close. Buyer mailbox on the account is {email}.

Write the buyer confirmation e-mail from this scan and the capture, covering both the tender and the cartons that left. A smudged scrap for another shopper shows 3 pieces at 7.13 and stays off this notice.
''',
'''REGISTER EXPORT
folio {folio}
codebook: mailbox, buyer, departure day, carton count, haul company, trace code, captured figure, tender word, merchant reference

{email} | {name} | {ship_date} | {items} | {carrier} | {tracking} | {money} | {cue} | {order_id}

Fulfillment still owes the shopper a confirmation e-mail. Read the register row, not the voided scrap of 3 pieces at 7.13.
''',
'''{name}
Pack slip folio {folio}
Mailbox for the notice: {email}
Merchant reference {order_id} sits under tender word {cue} with captured figure {money}.

Carriage block
Haul company {carrier}
Departure day {ship_date}
Trace {tracking}
Carton count {items}

The customer notice is still unsent. Build the confirmation e-mail from the pack slip and the carriage block, including the tender and the cartons. Do not pull the voided scrap of 3 pieces at 7.13.
''',
'''From: dock clerk
To: store desk
Subject: buyer notice still open, folio {folio}

Please deliver the confirmation e-mail for reference {order_id}. The capture on that reference reads {money}, and tender word {cue} is what the gateway returned. Send the note to {email}. The buyer on the account is {name}.

The cartons already left with haul company {carrier}. Trace on the label is {tracking}. Departure day is {ship_date}. Carton count on the load sheet reads {items}.

Leave out an unrelated scrap of 3 pieces at 7.13.
''',
'''COMMERCIAL INVOICE PACKET
House folio {folio}

Sold-to block names buyer {name} on merchant reference {order_id}. Captured figure on the charge line reads {money}. Tender word printed by the gateway is {cue}. Direct the confirmation e-mail to {email}.

Shipment schedule
Cartons handed to the driver: {items}
Haul company on the booking: {carrier}
Trace stamped on each label: {tracking}
Departure day on the booking: {ship_date}

The desk delivers one confirmation e-mail covering the charge and the shipment schedule. A crossed-out scrap lists 3 pieces at 7.13 for a different buyer and is not part of this packet.
''',
'''SHIFT CHECKLIST
Folio {folio}
[ ] Trace {tracking} matched the label
[ ] Haul company {carrier} accepted the freight
[ ] Carton count {items} matched the load sheet
[ ] Departure day {ship_date} matched the seal
[ ] Mailbox {email} copied from the account for buyer {name}
[ ] Merchant reference {order_id} tied to tender word {cue}
[ ] Captured figure {money} tied to that same reference

When the checks hold, deliver the confirmation e-mail for the tender and the freight. Ignore a stray scrap of 3 pieces at 7.13.
''',
'''COUNTER TICKET
{tracking}
Accepted on departure day {ship_date} by haul company {carrier}. Cartons on the belt: {items}. Folio {folio}.

Buyer {name} left mailbox {email} for the notice. Captured figure {money} carries tender word {cue} under merchant reference {order_id}.

Hand the buyer a confirmation e-mail that names the tender and this counter shipment. Scrap line 3 pieces at 7.13 is a different ticket.
''',
'''STORE LEDGER CARD
Folio {folio}. The night clerk copied merchant reference {order_id} for buyer {name}, whose mailbox is {email}. Tender word {cue} sits beside captured figure {money}. Departure day {ship_date} is written under haul company {carrier}, trace {tracking}, and carton count {items}.

The clerk delivers the confirmation e-mail from this card, naming the tender and the cartons that moved. A void scrap on the spike shows 3 pieces at 7.13 and is a different card.
''',
'''THREAD, desk and dock
folio {folio}
dock: buyer {name} is packed
dock: haul company {carrier} took trace {tracking} on departure day {ship_date} with carton count {items}
pay: merchant reference {order_id} captured {money} and tender word {cue} came back from the gateway
desk: mailbox {email} is where the confirmation e-mail goes
desk: send that confirmation covering the tender and the shipment, and skip the scrap of 3 pieces at 7.13
''',
'''DELIVERY ROUTE SHEET
Folio {folio}
Stop lists departure day {ship_date}, haul company {carrier}, trace {tracking}, and carton count {items}.
Tied merchant reference {order_id} belongs to buyer {name}.
Notice goes to mailbox {email} once the desk delivers the confirmation e-mail.
Captured figure on the stop reads {money} with tender word {cue}.
The route clerk includes both the tender and the cartons in that e-mail. A leftover scrap shows 3 pieces at 7.13 and belongs on another sheet.
''',
]


def digest(seed, idx, slot):
    n = idx * 20 + slot
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def draw(seed, idx, slot):
    return int.from_bytes(digest(seed, idx, slot), 'big')


def folio_of(idx):
    first = TAGS[idx % 32]
    second = TAGS[(idx // 32) % 32]
    third = TAGS[(idx // 1024) % 32]
    return first + ' ' + second + ' ' + third


def amount_text(dollars, rem, negative, commas):
    if commas and dollars >= 1000:
        body = f'{dollars:,}.{rem:02d}'
    else:
        body = f'{dollars}.{rem:02d}'
    signed = '-' + body if negative else body
    value = json.loads(signed.replace(',', ''))
    return signed, value


def show_money(signed, cue):
    if cue == '$':
        return '$ ' + signed
    if cue == 'euro' or cue == 'pound':
        return signed + ' ' + cue
    return cue + ' ' + signed


def order_id_for(idx, digits):
    text = str(digits)
    kind = idx % 5
    if kind == 0:
        return 'WB-' + text
    if kind == 1:
        return 'MKT-' + text
    if kind == 2:
        return 'Q' + text + 'K'
    if kind == 3:
        return 'HV-' + text + 'A'
    return 'LN' + text + 'T'


def tracking_for(idx, serial):
    core = f'{serial:012d}'
    kind = idx % 5
    if kind == 0:
        return 'CR' + core + 'US'
    if kind == 1:
        return 'LQ' + core + 'B'
    if kind == 2:
        return 'PFX' + core + 'NL'
    if kind == 3:
        return 'H' + core + 'X'
    return 'BN' + core + 'Q'


def build(seed, idx):
    status = STATUSES[idx % 10]
    currency = CURRENCIES[idx % 10]
    name, email = PEOPLE[draw(seed, idx, 0) % len(PEOPLE)]
    carrier = CARRIERS[draw(seed, idx, 1) % len(CARRIERS)]
    order_id = order_id_for(idx, 10000 + draw(seed, idx, 2) % 90000)
    tracking = tracking_for(idx, draw(seed, idx, 3) % (10 ** 12))
    month = 1 + draw(seed, idx, 4) % 12
    day = 1 + draw(seed, idx, 5) % 28
    year = 2024 + draw(seed, idx, 6) % 3
    ship_date = f'{year:04d}-{month:02d}-{day:02d}'
    if idx % 2 == 0:
        dollars = 1000 + draw(seed, idx, 7) % 8000
    else:
        dollars = 20 + draw(seed, idx, 7) % 400
    rem = 1 + draw(seed, idx, 8) % 99
    negative = idx % 5 == 4
    commas = dollars >= 1000 and idx % 4 == 0
    signed, total = amount_text(dollars, rem, negative, commas)
    cue = STATUS_CUES[status][draw(seed, idx, 9) % len(STATUS_CUES[status])]
    money_cue = CURRENCY_CUES[currency][draw(seed, idx, 10) % 2]
    if idx % 9 == 3:
        items = 1
    elif idx % 9 == 6:
        items = 100 + draw(seed, idx, 11) % 40
    else:
        items = 31 + draw(seed, idx, 11) % 20
    text = TEMPLATES[idx % 10].format(
        folio=folio_of(idx),
        carrier=carrier,
        tracking=tracking,
        ship_date=ship_date,
        items=str(items),
        name=name,
        order_id=order_id,
        money=show_money(signed, money_cue),
        cue=cue,
        email=email,
    )
    facts = {
        'order_id': order_id,
        'customer_name': name,
        'customer_email': email,
        'transaction_status': status,
        'transaction_total': total,
        'currency': currency,
        'shipment': {
            'carrier': carrier,
            'tracking_number': tracking,
            'ship_date': ship_date,
            'items_shipped': items,
        },
    }
    tail = digest(seed, idx, 17).hex()[:6]
    row_id = 'v-t144-' + f'{idx:02d}' + '-' + tail
    return {
        'id': row_id,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for idx in range(args.per_task):
        print(json.dumps(build(args.seed, idx), ensure_ascii=False))


if __name__ == '__main__':
    main()
