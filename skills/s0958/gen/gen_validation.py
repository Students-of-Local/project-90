import argparse
import hashlib
import json
import sys
import datetime

def digest(seed, tag):
    return hashlib.sha256((seed + '-' + tag).encode()).digest()

def pick(seed, tag, seq):
    return seq[int.from_bytes(digest(seed, tag)[:4], 'big') % len(seq)]

def randint(seed, tag, lo, hi):
    return lo + int.from_bytes(digest(seed, tag)[:4], 'big') % (hi - lo + 1)

stores = ['Maple Court Outfitters', 'Birch Lane Home Goods', 'Cedar Row Provisions', 'Aspen Grove Mercantile', 'Willow Bend Supply', 'Foxglove Terrace Goods', 'Harborview Commons Retail', 'Slate Creek Outfitters', 'Meadow Gate Home', 'Juniper Flat Sundries']

vendors = ['Harbor Supply Co', 'Delta Textile Ltd', 'Northwind Wholesale', 'Crestline Distributors', 'Blue Heron Trading', 'Summit Paper & Pack', 'Red Barn Provisioning', 'Two Rivers Wholesale', 'Granite Peak Supply', 'Old Mill Trading Co']

customers = ['Walk-in customer', 'Counter customer', 'Phone order customer', 'Online pickup customer', 'Curbside customer']

departments = ['Window Display', 'Seasonal Aisle', 'Front End Checkout', 'Stockroom Replenishment', 'Promotions Desk', 'Customer Service Desk']

items = ['Canvas tote', 'Wool scarf', 'Ceramic lamp', 'String lights', 'Stainless kettle', 'Linen napkin set', 'Oak cutting board', 'Glass storage jar', 'Cotton throw blanket', 'Bamboo utensil set', 'Enamel mug', 'Felted coaster set', 'Rattan basket', 'Soy candle', 'Tea towel set']

prefixes = ['PO', 'S', 'RQ', 'REQ', 'TX', 'D', 'MV', 'LN', 'OR', 'GR']

cues = {
    'purchase': ['purchase received from', 'vendor delivery from'],
    'sale': ['sale at register to', 'sold to'],
    'requisition': ['requisition issued to', 'stock requisition for'],
}

kinds = ['purchase', 'sale', 'requisition']

def party_pool(kind):
    if kind == 'purchase':
        return vendors
    if kind == 'sale':
        return customers
    return departments

def qty_range(kind):
    if kind == 'purchase':
        return (10, 1500)
    if kind == 'sale':
        return (1, 6)
    return (1, 24)

def price_range(kind):
    if kind == 'purchase':
        return (150, 2000)
    if kind == 'sale':
        return (800, 5000)
    return (150, 2000)

def fmt_price(p):
    return '$' + format(p, ',.2f')

def make_header(tpl, store, date_str):
    if tpl == 0:
        return store + ' Store — Daily Movement Log\nDate: ' + date_str + '\n'
    if tpl == 1:
        return store + '\nPurchasing & Sales Register — week of ' + date_str + '\ndoc | movement | party | item | units | unit price\n'
    if tpl == 2:
        return store + ' — Stock & Sales Sheet (' + date_str + ')\n'
    if tpl == 3:
        return store + ' / records for ' + date_str + '\n'
    if tpl == 4:
        return store + '\n# doc; movement; party; item; units; price\n'
    if tpl == 5:
        return store + ' — consolidated entry list, ' + date_str + '\n'
    if tpl == 6:
        return store + '\tDaily Log ' + date_str + '\n'
    if tpl == 7:
        return store + ' — narrative ledger for ' + date_str + '\n'
    if tpl == 8:
        return store + '\nDate-stamped movement ledger\n'
    return store + ' — transaction record, ' + date_str + '\n'

def make_line(tpl, e, idx, date_str):
    dn = e['doc_no']
    cue = e['cue']
    party = e['party']
    item = e['item']
    q = e['qty_str']
    p = e['price_str']
    if tpl == 0:
        return dn + '  ' + cue + ' ' + party + ' — ' + item + ', qty ' + q + ' @ ' + p
    if tpl == 1:
        return dn + ' | ' + cue + ' ' + party + ' | ' + item + ' | ' + q + ' | ' + p
    if tpl == 2:
        return item + ' — ' + q + ' units at ' + p + ' each; ' + cue + ' ' + party + ' (' + dn + ')'
    if tpl == 3:
        return '[' + dn + '] ' + item + ' x' + q + ' @ ' + p + ' — ' + cue + ' ' + party
    if tpl == 4:
        return dn + '; ' + cue + ' ' + party + '; ' + item + '; ' + q + '; ' + p
    if tpl == 5:
        return str(idx + 1) + '. ' + cue + ' ' + party + ': ' + item + ', ' + q + ' pcs, ' + p + ' ea. Ref ' + dn
    if tpl == 6:
        return dn + '\t' + cue + ' ' + party + '\t' + item + '\t' + q + '\t' + p
    if tpl == 7:
        return cue + ' ' + party + ' — ' + q + ' ' + item + ' at ' + p + ' each (ref ' + dn + ').'
    if tpl == 8:
        return date_str + ' ' + dn + ' ' + cue + ' ' + party + ' — ' + item + ' (' + q + ' @ ' + p + ')'
    return dn + ': ' + item + ', ' + q + ' @ ' + p + '; ' + cue + ' ' + party

def build_row(seed, i, tpl):
    store = pick(seed, 'row-' + str(i) + '-store', stores)
    day = randint(seed, 'row-' + str(i) + '-day', 0, 520)
    date_str = (datetime.date(2025, 1, 1) + datetime.timedelta(days=day)).isoformat()
    ne = randint(seed, 'row-' + str(i) + '-ne', 2, 5)
    used = set()
    entries = []
    lines = []
    for j in range(ne):
        kind = kinds[(i + j) % 3]
        tag = 'row-' + str(i) + '-e-' + str(j)
        party = pick(seed, tag + '-party', party_pool(kind))
        cue = pick(seed, tag + '-cue', cues[kind])
        item = pick(seed, tag + '-item', items)
        qlo, qhi = qty_range(kind)
        qty = randint(seed, tag + '-qty', qlo, qhi)
        plo, phi = price_range(kind)
        cents = randint(seed, tag + '-price', plo, phi)
        price = round(cents / 100, 2)
        prefix = pick(seed, tag + '-pfx', prefixes)
        num = randint(seed, tag + '-num', 1, 9999)
        while (prefix, num) in used:
            num = num + 1
        used.add((prefix, num))
        doc_no = prefix + '-' + str(num)
        e = {
            'doc_no': doc_no,
            'kind': kind,
            'party': party,
            'item': item,
            'quantity': qty,
            'unit_price': price,
            'cue': cue,
            'qty_str': format(qty, ','),
            'price_str': fmt_price(price),
        }
        entries.append(e)
        lines.append(make_line(tpl, e, j, date_str))
    header = make_header(tpl, store, date_str)
    input_text = header + '\n'.join(lines)
    facts_entries = []
    for e in entries:
        facts_entries.append({
            'doc_no': e['doc_no'],
            'kind': e['kind'],
            'party': e['party'],
            'item': e['item'],
            'quantity': e['quantity'],
            'unit_price': e['unit_price'],
        })
    facts = {'store': store, 'entries': facts_entries}
    row_id = 'v-' + hashlib.sha256((seed + '-id-' + str(i)).encode()).hexdigest()[:12]
    return {'id': row_id, 'sample_no': 958, 'input': input_text, 'facts': facts}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', dest='per_task', type=int, default=10)
    args = parser.parse_args()
    seed = args.seed
    n = args.per_task
    order = sorted(range(10), key=lambda k: int.from_bytes(hashlib.sha256((seed + '-tpl-' + str(k)).encode()).digest()[:8], 'big'))
    out = []
    for i in range(n):
        tpl = order[i % 10]
        row = build_row(seed, i, tpl)
        out.append(json.dumps(row))
    sys.stdout.write('\n'.join(out) + '\n')

if __name__ == '__main__':
    main()
