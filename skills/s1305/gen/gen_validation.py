#!/usr/bin/env python3
# Blind validation rows: carpentry packets, not labeled worksheets.

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1305

CLIENTS = [
    'Northline Millwork',
    'Cedar Bend Builders',
    'Fieldpost Renovations',
    'Maple Court Interiors',
    'Westfork Framing',
    'Pine Hollow Remodeling',
    'Red Clay Construction',
    'Lantern Hill Homes',
    'Brookside Trim Co',
    'Stone Wharf Joinery',
    'Clearwater Casework',
    'Iron Gate Carpentry',
    'South Porch Restoration',
    'Elm Lane Custom Wood',
    'Bright Harbor Kitchens',
    'Quarry Road Homes',
]

GOODS = [
    'Douglas fir studs',
    'sanded birch plywood',
    'exterior deck screws',
    'cedar deck boards',
    'galvanized joist hangers',
    'finish pine casing',
    'construction adhesive',
    'oak stair treads',
    'cedar shingle bundles',
    'cabinet hinges',
    'poplar baseboard',
    'pressure treated posts',
    'tongue and groove pine',
    'metal corner bead',
    'birch veneer panels',
    'oak handrail stock',
    'fir fascia boards',
    'pine shelving stock',
]

SCOPES = [
    'porch rebuild',
    'kitchen cabinet install',
    'deck framing',
    'stair replacement',
    'storefront trim',
    'office built-ins',
    'mudroom benches',
    'window casing run',
    'garage shelving',
    'entry door hanging',
    'breakfast nook',
    'library shelves',
]

JACKETS = [
    'ash', 'beech', 'cypress', 'dogwood', 'elder',
    'gum', 'hickory', 'ironwood', 'juniper', 'koa',
]

INT_MARKUP = [4, 5, 8, 10, 12, 15, 18, 20, 22, 25]
INT_TAX = [4, 5, 6, 7, 8, 9]
HALF_MARKUP = [4.5, 5.5, 6.5, 7.5, 8.5, 9.5, 12.5, 15.5]

# audience, material count, price mode, hours mode, markup mode, tax mode, credit
KINDS = [
    ('client', 3, 'int', 'int', 'int', 'int', False),
    ('employer', 4, 'int', 'int', 'int', 'int', False),
    ('client', 2, 'int', 'int', 'word', 'word', False),
    ('employer', 3, 'int', 'int', 'int', 'int', False),
    ('client', 1, 'int', 'int', 'zero', 'int', False),
    ('employer', 4, 'int', 'int', 'word', 'word', False),
    ('client', 2, 'half', 'half', 'halfword', 'int', False),
    ('employer', 2, 'thou', 'int', 'int', 'int', False),
    ('client', 3, 'int', 'int', 'word', 'word', True),
    ('employer', 3, 'int', 'int', 'int', 'zero', False),
]

HEADERS = [
    'Carpentry yard delivery packet for a client bid.',
    'Carpentry purchasing register and timecard for an employer job.',
    'Carpentry field takeoff clipped to supplier quotes for a client.',
    'Carpentry wage sheet filed with mill slips for an employer.',
    'Short carpentry repair slip from a neighbor visit for a client.',
    'Carpentry packet that pulls several supplier sheets for an employer.',
    'Carpentry quote notes written out in prose for a client.',
    'Carpentry mill order for heavy stock on an employer job.',
    'Carpentry change order with returned stock for a client.',
    'Carpentry day log for an employer job outside the taxing district.',
]

NOTES = [
    'Outside clients expect a written price before work starts, and the driver left the pink copy on the bench.',
    'Employers ask the shop for an internal price before work starts, and accounts will not cut a check until this packet is priced.',
    'The lead carpenter sketched the takeoff on a clipboard while it rained.',
    'Payroll already locked the week, so the hours on this sheet are the ones that count.',
    'The homeowner kept one loose hinge and asked the shop to price just this visit.',
    'Two mills shipped on different days and both sheets belong in the estimate.',
    'The homeowner walked the rooms and the lead wrote the quote that same afternoon.',
    'The mill will not hold the beam price past the end of the month.',
    'Returned pieces were still in the wrapper and the yard took them back.',
    'No city levy applies on this side of the ridge.',
]

PARTY = [
    'Please prepare a cost estimate for the client {client} before pricing the {scope}.',
    'The shop lead asked the office to prepare a cost estimate for the employer {client} on the {scope}.',
    'The bid desk will prepare a cost estimate for the client {client} tied to the {scope}.',
    'Accounting asked the crew to prepare a cost estimate for the employer {client} for the {scope}.',
    'Write up and prepare a cost estimate for the client {client} covering the {scope}.',
    'The office must prepare a cost estimate for the employer {client} against the {scope}.',
    'Estimator, prepare a cost estimate for the client {client} from the notes on the {scope}.',
    'Management wants the shop to prepare a cost estimate for the employer {client} for the {scope}.',
    'After the return is logged, prepare a cost estimate for the client {client} on the revised {scope}.',
    'Payroll asked the shop to prepare a cost estimate for the employer {client} on the {scope}.',
]

MATS = [
    'Yard invoice line for {name} on the {scope} shows the driver dropped off {q} pieces and billed {price} apiece.',
    'Purchasing row for {name} booked to the {scope} records {q} units received and a vendor bill at {price} apiece.',
    'Takeoff entry for {name} on the {scope} calls for {q} pieces, with the supplier quoting {price} apiece.',
    'Mill slip for {name} headed to the {scope} lists {q} pieces received, invoiced at {price} apiece.',
    'Repair line for {name} used on the {scope} records {q} pieces billed at {price} apiece.',
    'Supplier row for {name} assigned to the {scope} enters {q} pieces and a vendor figure at {price} apiece.',
    'Quote row for {name} on the {scope} sets the piece count at {q} and the each figure at {price}.',
    'Beam row for {name} on the {scope} orders {q} pieces and the mill asks {price} apiece.',
    'Change row for {name} on the {scope} keeps bought count at {q} and posts {price} apiece on the stock that stayed.',
    'Day log row for {name} on the {scope} marked {q} pieces and wrote {price} apiece beside the item.',
]

CREDIT = 'Change row for {name} on the {scope} carries credit qty {q} and posts {price} apiece on the returned stock.'

LABOR = [
    'Carpenters on the {scope} were on the tools for {hours} billable hours and the shop bills that time at {rate} an hour.',
    'Payroll for the {scope} closes at {hours} billable hours with carpenter pay at {rate} an hour.',
    'The field log for the {scope} entered {hours} billable hours and each of those hours is charged {rate}.',
    'Wage posting for the {scope} shows {hours} billable hours and pays the crew {rate} an hour.',
    'Timekeeping for the {scope} reads {hours} billable hours and the hour wage is {rate}.',
    'The foreman attested {hours} billable hours on the {scope} and the scale sits at {rate} an hour.',
    'Booked crew time for the {scope} comes to {hours} billable hours and each hour is paid {rate}.',
    'Install time for the {scope} ran {hours} billable hours with the crew paid {rate} an hour.',
    'Adjusted time for the {scope} comes to {hours} billable hours and the wage per hour is {rate}.',
    'Posted shop time for the {scope} comes to {hours} billable hours at a wage of {rate} an hour.',
]

MARKUP = [
    'When the cost estimate is prepared, add {mk} markup on material purchases and carpenter wages together.',
    'Employer pricing adds {mk} markup on stock and on wages as one combined base.',
    'The bid includes {mk} markup on the material spend and the labor spend together.',
    'Overhead and profit go on as {mk} markup covering stock purchases and carpenter pay.',
    'This courtesy repair carries {mk} markup on material purchases and on carpenter wages.',
    'Estimating practice adds {mk} markup to purchased stock and to wages before filing.',
    'Profit and overhead ride as {mk} markup on the lumber bill and the crew bill together.',
    'The packet adds {mk} markup to the material bill and the labor bill as one base.',
    'After the credit line, keep {mk} markup on remaining stock and on labor.',
    'Internal pricing uses {mk} markup on goods and on wages before the job is filed.',
]

TAX = [
    'The county levy hits yard goods at {tx} and does not touch carpenter wages.',
    'Purchased stock is taxed at {tx} while carpenter wages draw no sales tax.',
    'Only material invoices pick up {tx} sales tax, and labor stays outside that levy.',
    'Bought stock carries {tx} sales tax and the levy never touches payroll.',
    'Material purchases on the slip carry {tx} sales tax and the labor lines do not.',
    'Goods bought for the job carry {tx} sales tax, with no levy on the wage side.',
    'Bought materials draw {tx} sales tax and the wage portion draws none.',
    'Mill invoices in the packet are subject to {tx} sales tax and payroll is exempt.',
    'The levy on remaining material after the return sits at {tx} and labor is exempt from it.',
    'Materials on this ridge job carry {tx} sales tax and wages stay untaxed.',
]

ORDERS = [
    ['party', 'note', 'mats', 'labor', 'markup', 'tax'],
    ['mats', 'labor', 'tax', 'markup', 'note', 'party'],
    ['labor', 'party', 'note', 'markup', 'mats', 'tax'],
    ['tax', 'markup', 'note', 'mats', 'labor', 'party'],
    ['party', 'labor', 'mats', 'note', 'tax', 'markup'],
    ['note', 'markup', 'mats', 'party', 'tax', 'labor'],
    ['party', 'markup', 'tax', 'labor', 'note', 'mats'],
    ['mats', 'note', 'labor', 'party', 'tax', 'markup'],
    ['note', 'tax', 'party', 'mats', 'markup', 'labor'],
    ['labor', 'tax', 'note', 'party', 'markup', 'mats'],
]


def rnd(seed, n, salt, lo, hi):
    digest = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    mixed = hashlib.sha256(digest + salt.encode()).digest()
    return lo + int.from_bytes(mixed[:4], 'big') % (hi - lo + 1)


def grab(seed, n, salt, lo, hi, bag):
    span = hi - lo + 1
    start = rnd(seed, n, salt, 0, span - 1)
    for k in range(span):
        v = lo + (start + k) % span
        if v not in bag and -v not in bag:
            bag.add(v)
            return v
    raise RuntimeError(salt)


def grab_half(seed, n, salt, lo, hi, bag):
    span = hi - lo + 1
    start = rnd(seed, n, salt, 0, span - 1)
    for k in range(span):
        base = lo + (start + k) % span
        v = json.loads(f'{base}.5')
        if v not in bag and -v not in bag:
            bag.add(v)
            return v
    raise RuntimeError(salt)


def grab_choice(seed, n, salt, choices, bag):
    start = rnd(seed, n, salt, 0, len(choices) - 1)
    for k in range(len(choices)):
        v = choices[(start + k) % len(choices)]
        if v not in bag and -v not in bag:
            bag.add(v)
            return v
    raise RuntimeError(salt)


def dollars(n):
    if isinstance(n, float):
        return f'${n:,.2f}'
    return f'${n:,}'


def plain(n):
    if isinstance(n, float):
        return f'{n:.1f}'
    return str(n)


def percent_text(n, word):
    body = f'{n:.1f}' if isinstance(n, float) else str(n)
    if word:
        return body + ' percent'
    return body + '%'


def pick_names(seed, n, k):
    start = rnd(seed, n, 'goods', 0, len(GOODS) - 1)
    chosen = []
    i = 0
    while len(chosen) < k:
        name = GOODS[(start + i) % len(GOODS)]
        i += 1
        if name not in chosen:
            chosen.append(name)
    return chosen


def build(seed, n):
    kind = n % 10
    audience, nmat, price_mode, hours_mode, markup_mode, tax_mode, credit = KINDS[kind]
    bag = set()
    if markup_mode == 'zero':
        markup = 0
        bag.add(0)
    elif markup_mode == 'halfword':
        markup = grab_choice(seed, n, 'markup', HALF_MARKUP, bag)
    else:
        markup = grab_choice(seed, n, 'markup', INT_MARKUP, bag)
    if tax_mode == 'zero':
        tax = 0
        bag.add(0)
    else:
        tax = grab_choice(seed, n, 'tax', INT_TAX, bag)
    if hours_mode == 'half':
        hours = grab_half(seed, n, 'hours', 3, 36, bag)
    else:
        hours = grab(seed, n, 'hours', 4, 48, bag)
    rate = grab(seed, n, 'rate', 32, 95, bag)
    names = pick_names(seed, n, nmat)
    scope = SCOPES[rnd(seed, n, 'scope', 0, len(SCOPES) - 1)]
    client = CLIENTS[rnd(seed, n, 'client', 0, len(CLIENTS) - 1)]
    materials = []
    mat_lines = []
    for i, name in enumerate(names):
        qty = grab(seed, n, f'qty{i}', 2, 36, bag)
        if credit and i == 0:
            qty = -qty
            bag.add(qty)
        if price_mode == 'half':
            price = grab_half(seed, n, f'price{i}', 6, 90, bag)
        elif price_mode == 'thou':
            price = grab(seed, n, f'price{i}', 1200, 2400, bag)
        else:
            price = grab(seed, n, f'price{i}', 8, 160, bag)
        materials.append({'quantity': qty, 'unit_price': price})
        if credit and i == 0:
            tmpl = CREDIT
        else:
            tmpl = MATS[kind]
        mat_lines.append(tmpl.format(name=name, scope=scope, q=plain(qty), price=dollars(price)))
    rate_txt = dollars(rate)
    if kind == 3:
        rate_txt = plain(rate) + ' dollars'
    mk_word = markup_mode in ('word', 'halfword')
    tx_word = tax_mode == 'word'
    sections = {
        'party': PARTY[kind].format(client=client, scope=scope),
        'note': NOTES[kind],
        'mats': mat_lines,
        'labor': LABOR[kind].format(scope=scope, hours=plain(hours), rate=rate_txt),
        'markup': MARKUP[kind].format(mk=percent_text(markup, mk_word)),
        'tax': TAX[kind].format(tx=percent_text(tax, tx_word)),
    }
    parts = [HEADERS[kind]]
    for key in ORDERS[kind]:
        block = sections[key]
        if isinstance(block, list):
            parts.extend(block)
        else:
            parts.append(block)
    parts.append('The jacket is marked ' + JACKETS[n % len(JACKETS)] + ' in the corner of the folder.')
    facts = {
        'client': client,
        'materials': materials,
        'labor_hours': hours,
        'labor_rate': rate,
        'markup_percent': markup,
        'tax_percent': tax,
    }
    return '\n'.join(parts), facts


def row_for(seed, n):
    text, facts = build(seed, n)
    tag = hashlib.sha256(f'{seed}-{n}'.encode()).hexdigest()[:6]
    return {
        'id': f'v-{tag}-{n:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        print(json.dumps(row_for(args.seed, n), ensure_ascii=True))


if __name__ == '__main__':
    main()
