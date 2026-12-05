import argparse
import hashlib
import json

SAMPLE_NO = 958
STORES = ['Harbor Supply Co', 'Maple Street Hardware', 'Cedar & Pine Outfitters', 'Northgate Tool Store', 'Willow Creek Mercantile', 'Blue Ridge Supply', 'Elm Street Depot', 'Granite Peak Goods']
VENDORS = ['Delta Wholesale', 'North Fastener Ltd', 'Cedar Paper Co', 'Summit Goods', 'Riverbend Supply', 'Oak Mill Trading']
DEPTS = ['Housewares Dept', 'Receiving Dock', 'Paint Dept', 'Garden Center', 'Hardware Dept', 'Lighting Dept']

def H(seed, n, salt):
    return int(hashlib.sha256(f'{seed}-{n}-{salt}'.encode()).hexdigest(), 16)

def pick(seed, n, salt, seq):
    return seq[H(seed, n, salt) % len(seq)]

def make_facts(seed, n):
    store = pick(seed, n, 'store', STORES)
    ic = 2 + H(seed, n, 'ic') % 3
    items = []
    base = 100 + H(seed, n, 'base') % 800
    for i in range(ic):
        sku = chr(65 + H(seed, n, f'sku{i}') % 26) + str(base + i * 37)
        op = H(seed, n, f'op{i}') % 1500
        rp = H(seed, n, f'rp{i}') % 300
        if n % 5 == 0 and i == 0:
            op = 0
        if n % 7 == 0 and i == 1:
            rp = op
        items.append({'sku': sku, 'opening_on_hand': op, 'reorder_point': rp})
    ec = 4 + H(seed, n, 'ec') % 3
    kinds = ['purchase', 'sale', 'requisition']
    while len(kinds) < ec:
        kinds.append(pick(seed, n, f'k{len(kinds)}', ['purchase', 'sale', 'requisition']))
    kinds = [k for _, k in sorted((H(seed, n, f'ks{i}'), k) for i, k in enumerate(kinds))]
    stats = ['posted', 'void']
    while len(stats) < ec:
        stats.append(pick(seed, n, f's{len(stats)}', ['posted', 'void']))
    stats = [s for _, s in sorted((H(seed, n, f'ss{i}'), s) for i, s in enumerate(stats))]
    entries = []
    used = set()
    for i in range(ec):
        kind = kinds[i]
        st = stats[i]
        sku = items[H(seed, n, f'esk{i}') % len(items)]['sku']
        qty = 1 + H(seed, n, f'q{i}') % 500
        if st == 'void':
            qty = 1 + H(seed, n, f'qv{i}') % 50
        unit = round(0.25 + (H(seed, n, f'u{i}') % 2500) / 100, 2)
        pre = {'purchase': 'RCV', 'sale': 'POS', 'requisition': 'REQ'}[kind]
        dnum = 1000 + H(seed, n, f'd{i}') % 9000
        dn = f'{pre}-{dnum + i * 7}'
        while dn in used:
            dn = f'{pre}-{dnum + i * 7 + 1}'
        used.add(dn)
        if kind == 'purchase':
            cp = pick(seed, n, f'cp{i}', VENDORS)
        elif kind == 'sale':
            reg = 1 + H(seed, n, f'reg{i}') % 4
            cp = f'Register {reg}'
        else:
            cp = pick(seed, n, f'dept{i}', DEPTS)
        entries.append({'doc_no': dn, 'counterparty': cp, 'doc_kind': kind, 'status': st, 'sku': sku, 'qty': qty, 'unit_amount': unit})
    return {'store_name': store, 'items': items, 'entries': entries}

def cue_for(kind, t):
    if t == 0:
        return {'purchase': 'received from', 'sale': 'register sale at', 'requisition': 'stock requisition to'}[kind]
    if t == 1:
        return {'purchase': 'vendor receipt', 'sale': 'POS', 'requisition': 'REQ'}[kind]
    if t == 2:
        return {'purchase': 'received from', 'sale': 'register sale at', 'requisition': 'issued to department'}[kind]
    if t == 3:
        return {'purchase': 'vendor receipt', 'sale': 'sales ticket', 'requisition': 'requisition'}[kind]
    if t == 4:
        return {'purchase': 'against PO', 'sale': 'sold at', 'requisition': 'stock requisition'}[kind]
    return {'purchase': 'received from', 'sale': 'POS', 'requisition': 'REQ'}[kind]

def status_for(st, t):
    if t == 4:
        return 'OK' if st == 'posted' else 'voided'
    return 'posted' if st == 'posted' else 'VOID'

def render(t, facts):
    store = facts['store_name']
    items = facts['items']
    entries = facts['entries']
    L = []
    if t == 0:
        L.append('STOCK RECORD SHEET')
        L.append(f'Store: {store}')
        L.append('Period: current week')
        L.append('')
        L.append('Opening stock list')
        L.append('SKU | On hand | Reorder point')
        for it in items:
            sku = it['sku']
            op = it['opening_on_hand']
            rp = it['reorder_point']
            L.append(f'{sku} | {op} | {rp}')
        L.append('')
        L.append('Documents of the period')
        for idx, e in enumerate(entries, 1):
            dn = e['doc_no']
            cp = e['counterparty']
            kind = e['doc_kind']
            st = e['status']
            sku = e['sku']
            qty = e['qty']
            unit = e['unit_amount']
            L.append(f'{idx}. {dn} {cue_for(kind, t)} {cp}, {status_for(st, t)}, {sku}, {qty} units, ${unit:.2f} each.')
    elif t == 1:
        L.append('DAILY STOCK LEDGER')
        L.append(f'Store heading: {store}')
        L.append('')
        L.append('Opening stock')
        for it in items:
            sku = it['sku']
            op = it['opening_on_hand']
            rp = it['reorder_point']
            L.append(f'{sku} — opening {op}, reorder {rp}.')
        L.append('')
        L.append('Doc | Counterparty | Type | Status | SKU | Qty | Unit')
        for e in entries:
            dn = e['doc_no']
            cp = e['counterparty']
            kind = e['doc_kind']
            st = e['status']
            sku = e['sku']
            qty = e['qty']
            unit = e['unit_amount']
            L.append(f'{dn} | {cp} | {cue_for(kind, t)} | {status_for(st, t)} | {sku} | {qty} | ${unit:.2f}')
    elif t == 2:
        L.append('REQUISITION AND SALES REGISTER')
        L.append(f'Store: {store}')
        L.append('')
        L.append('Opening stock')
        for it in items:
            sku = it['sku']
            op = it['opening_on_hand']
            rp = it['reorder_point']
            L.append(f'Item code: {sku}; on hand {op}; reorder point {rp}.')
        L.append('')
        L.append('Movements')
        for e in entries:
            dn = e['doc_no']
            cp = e['counterparty']
            kind = e['doc_kind']
            st = e['status']
            sku = e['sku']
            qty = e['qty']
            unit = e['unit_amount']
            L.append(f'{dn} {cue_for(kind, t)} {cp}, {status_for(st, t)}, {sku}, qty {qty}, ${unit:.2f}.')
    elif t == 3:
        L.append('PURCHASE/REQUISITION LOG')
        L.append(f'Store: {store}')
        L.append('')
        L.append('Opening stock')
        L.append('Reorder | SKU | On hand')
        for it in items:
            sku = it['sku']
            op = it['opening_on_hand']
            rp = it['reorder_point']
            L.append(f'{rp} | {sku} | {op}')
        L.append('')
        L.append('Entries')
        for e in entries:
            dn = e['doc_no']
            cp = e['counterparty']
            kind = e['doc_kind']
            st = e['status']
            sku = e['sku']
            qty = e['qty']
            unit = e['unit_amount']
            L.append(f'{dn} | {cp} | {cue_for(kind, t)} | {status_for(st, t)} | {sku} | {qty} | {unit:.2f}')
    elif t == 4:
        L.append('STORE RECORD COPY')
        L.append(f'Store name: {store}')
        L.append('')
        L.append('Opening stock')
        L.append('sku; opening; reorder')
        for it in items:
            sku = it['sku']
            op = it['opening_on_hand']
            rp = it['reorder_point']
            L.append(f'{sku}; {op}; {rp}')
        L.append('')
        L.append('Entries')
        for e in entries:
            dn = e['doc_no']
            cp = e['counterparty']
            kind = e['doc_kind']
            st = e['status']
            sku = e['sku']
            qty = e['qty']
            unit = e['unit_amount']
            L.append(f'{dn}; {cp}; {cue_for(kind, t)}; {status_for(st, t)}; {sku}; {qty}; {unit:.2f}')
    else:
        L.append('OPENING STOCK AND MOVEMENTS')
        L.append(f'Store: {store}')
        L.append('')
        L.append('Opening stock')
        L.append('SKU | Reorder | On hand')
        for it in items:
            sku = it['sku']
            op = it['opening_on_hand']
            rp = it['reorder_point']
            L.append(f'{sku} | {rp} | {op}')
        L.append('')
        L.append('Movements')
        for e in entries:
            dn = e['doc_no']
            cp = e['counterparty']
            kind = e['doc_kind']
            st = e['status']
            sku = e['sku']
            qty = e['qty']
            unit = e['unit_amount']
            L.append(f'{status_for(st, t)} | {dn} | {cp} | {cue_for(kind, t)} | {sku} | {qty} | ${unit:.2f}')
    return '\n'.join(L)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, default=10)
    a = p.parse_args()
    N = a.per_task
    for n in range(N):
        facts = make_facts(a.seed, n)
        t = n % 6
        inp = render(t, facts)
        row = {'id': f'v-s0958-{n:02d}', 'sample_no': SAMPLE_NO, 'input': inp, 'facts': facts}
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
