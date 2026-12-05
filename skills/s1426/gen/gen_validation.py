import argparse
import hashlib
import json

CATEGORIES = [
    ('spares', ['spare', 'spares', 'replacement part']),
    ('consumables', ['consumable', 'consumables', 'filter media']),
    ('lubricants', ['lubricant', 'oil', 'grease']),
    ('fasteners', ['fastener', 'bolt', 'nut']),
    ('safety', ['safety', 'ppe', 'protective']),
]
CONDITIONS = [
    ('serviceable', ['serviceable', 'in service', 'usable']),
    ('quarantined', ['quarantined', 'quarantine', 'on hold']),
    ('obsolete', ['obsolete', 'superseded', 'discontinued']),
]
DEPOTS = ['Quillon Depot', 'Marrow Store', 'Cinder Depot', 'Harrow Store', 'Pell Depot', 'Vesper Store', 'Larch Depot', 'Brine Store']
DESCRIPTIONS = ['Feed auger bearing', 'Conveyor belt splice kit', 'Hydraulic filter element', 'Gearbox oil', 'Hex bolt set', 'Face shield', 'Pump seal', 'Drive chain', 'Lubricating grease', 'Safety goggles', 'Fan belt', 'Pressure gauge']
UNITS = ['each', 'litre', 'box', 'kg', 'set', 'pair']

def make_row(seed, n):
    d = hashlib.sha256((seed + '-' + str(n)).encode()).digest()
    depot = DEPOTS[n % len(DEPOTS)]
    cat, cues = CATEGORIES[n % len(CATEGORIES)]
    cue = cues[int.from_bytes(d[0:2], 'big') % len(cues)]
    cond, cond_cues = CONDITIONS[n % len(CONDITIONS)]
    cond_cue = cond_cues[int.from_bytes(d[2:4], 'big') % len(cond_cues)]
    part_no = 'BX-' + str(1000 + n * 37 + int.from_bytes(d[4:6], 'big') % 50) + '-' + chr(65 + n % 26)
    desc = DESCRIPTIONS[n % len(DESCRIPTIONS)]
    unit = UNITS[n % len(UNITS)]
    book = 20 + int.from_bytes(d[6:8], 'big') % 200
    receipts = int.from_bytes(d[8:10], 'big') % 30
    issues = int.from_bytes(d[10:12], 'big') % 30
    counted = book + receipts - issues + (int.from_bytes(d[12:14], 'big') % 7 - 3)
    if counted < 0:
        counted = 0
    reorder = 5 + int.from_bytes(d[14:16], 'big') % 40
    order_multiple = [1, 5, 10, 20, 25][int.from_bytes(d[16:18], 'big') % 5]
    lead = [7, 14, 21, 28, 35][int.from_bytes(d[18:20], 'big') % 5]
    open_orders = 0 if n % 4 == 0 else int.from_bytes(d[20:22], 'big') % 20
    unit_cost = round(5 + (int.from_bytes(d[22:26], 'big') % 500000) / 100.0, 2)
    facts = {
        'depot': depot,
        'item': {
            'part_no': part_no,
            'description': desc,
            'category': cat,
            'unit': unit,
            'book_qty': book,
            'receipts_qty': receipts,
            'issues_qty': issues,
            'counted_qty': counted,
            'reorder_point': reorder,
            'order_multiple': order_multiple,
            'lead_time_days': lead,
            'open_orders_qty': open_orders,
            'unit_cost': unit_cost,
            'condition': cond,
        }
    }
    t = n % 5
    if t == 0:
        text = f'''STOCK LEDGER - {depot}
Page 1 of 1
Part No. | Description | Category | UOM | Book | Rec'd | Issued | Counted | Reorder | Pack | Lead | Open | Unit Cost | Condition
{part_no} | {desc} | {cue} | {unit} | {book:,} | {receipts:,} | {issues:,} | {counted:,} | {reorder:,} | {order_multiple:,} | {lead:,} | {open_orders:,} | ${unit_cost:.2f} | {cond_cue}
Prepared by stores clerk.'''
    elif t == 1:
        text = f'''CYCLE COUNT SHEET
Depot: {depot}
Line {n + 1}
Part number: {part_no}
Item: {desc}
Stock category: {cue}
Unit of measure: {unit}
Book quantity: {book:,}
Receipts since last count: {receipts:,}
Issues since last count: {issues:,}
Physical count: {counted:,}
Reorder point: {reorder:,}
Order multiple: {order_multiple:,}
Lead time: {lead:,} days
Open orders: {open_orders:,}
Unit cost: ${unit_cost:.2f}
Condition: {cond_cue}
Counted by: stores team.'''
    elif t == 2:
        text = f'''WORK ORDER PACKET
Work order WO-{4000 + n}
Depot {depot}
Requested part {part_no} - {desc}
Category note: {cue}
UOM {unit}
Ledger balance {book:,}
Received {receipts:,}
Issued {issues:,}
Physical verification {counted:,}
Reorder trigger {reorder:,}
Supplier pack {order_multiple:,}
Lead time {lead:,} days
On order {open_orders:,}
Cost per unit ${unit_cost:.2f}
Stock status {cond_cue}
Technician: maintenance stores.'''
    elif t == 3:
        text = f'''INVENTORY RECONCILIATION MEMO
To: Stores Supervisor
Re: {depot} - {part_no}
Description: {desc}
Class: {cue}
Measure: {unit}
Book on hand: {book:,}
Add receipts: {receipts:,}
Less issues: {issues:,}
Counted on floor: {counted:,}
Minimum stock: {reorder:,}
Order in multiples of: {order_multiple:,}
Supplier lead time: {lead:,} days
Open purchase orders: {open_orders:,}
Standard cost: ${unit_cost:.2f}
Condition code: {cond_cue}
Prepared for weekly review.'''
    else:
        text = f'''DELIVERY / ISSUE LOG
Depot: {depot}
Part: {part_no}
Description: {desc}
Category: {cue}
Unit: {unit}
Opening book: {book:,}
Deliveries: {receipts:,}
Issues: {issues:,}
Count: {counted:,}
Reorder point: {reorder:,}
Pack size: {order_multiple:,}
Lead days: {lead:,}
Open qty: {open_orders:,}
Unit price: ${unit_cost:.2f}
Status: {cond_cue}
Logged by receiving.'''
    return {'id': 'v-1426-' + format(n, '02d'), 'sample_no': 1426, 'input': text, 'facts': facts}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()