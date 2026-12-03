import argparse
import hashlib
import json

SAMPLE_NO = 1338

CUSTOMERS = ['Harbor Supply Co', 'Meadow Lane Landscaping', 'Cedar Ridge Farms', 'Bluebird Property Care', 'Northgate Municipal Parks', 'Willow Creek Nursery', 'Summit Grounds LLC', 'Pine Hollow Estates', 'Riverbend Golf Club', 'Maple Yard Services']
EQUIPMENTS = ['Kestrel 22 Mower', 'Badger 40 Brush Cutter', 'Trailwind 18 Tiller', 'Ironwood 26 Chipper', 'Meadowlark 12 Edger', 'Stonebridge 30 Aerator', 'Foxglove 20 Log Splitter', 'Harborline 16 Pressure Washer', 'Cinder 24 Generator', 'Ridgeway 14 Snow Blower']
REPAIRS = ['replaced carburetor and air filter', 'rebuilt engine and replaced starter', 'repaired fuel line and tuned carburetor', 'replaced blade and sharpened mower deck', 'overhauled transmission and replaced belt', 'repaired ignition coil and spark plug', 'replaced piston rings and gaskets', 'cleaned fuel system and adjusted throttle', 'replaced drive belt and idler pulley', 'repaired hydraulic pump and hoses']
PARTS = ['carburetor assembly', 'air filter', 'starter motor', 'fuel line', 'mower blade', 'drive belt', 'transmission belt', 'ignition coil', 'spark plug', 'piston ring set', 'gasket kit', 'throttle cable', 'idler pulley', 'hydraulic hose', 'oil filter', 'fuel pump']
PRICES = [42.5, 6.25, 89.0, 12.75, 34.5, 18.0, 27.5, 55.25, 9.5, 74.0, 15.75, 23.5, 31.0, 48.75, 7.25, 62.5]
LABORS = [1.5, 2.25, 0.75, 3, 4.5, 2, 1.25, 5.5]
DATES = ['March 4', 'April 11', 'May 19', 'June 7', 'July 23', 'August 15', 'September 2', 'October 18', 'November 6', 'December 12']
TECHS = ['R. Alvarez', 'T. Nguyen', 'M. Okafor', 'J. Petrov', 'S. Haddad', 'L. Moreau', 'D. Kim', 'A. Silva']
PLACES = ['Northfield', 'Cedar Ridge', 'Meadow Lane', 'Pine Hollow', 'Riverbend', 'Summit', 'Willow Creek', 'Maple Yard']

def _digest(seed, n, label):
    return hashlib.sha256(f'{seed}-{n}-{label}'.encode()).digest()

def _pick(seed, n, label, seq):
    d = _digest(seed, n, label)
    return seq[int.from_bytes(d[:4], 'big') % len(seq)]

def _money(x):
    return f'${x:,.2f}'

def _num(x):
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)

def make_facts(seed, n):
    customer = _pick(seed, n, 'customer', CUSTOMERS)
    equipment = _pick(seed, n, 'equipment', EQUIPMENTS)
    repair = _pick(seed, n, 'repair', REPAIRS)
    labor = _pick(seed, n, 'labor', LABORS)
    count = 1 + int.from_bytes(_digest(seed, n, 'pc')[:2], 'big') % 3
    parts = []
    used = set()
    for i in range(count):
        idx = int.from_bytes(_digest(seed, n, f'partidx{i}')[:4], 'big') % len(PARTS)
        while PARTS[idx] in used:
            idx = (idx + 1) % len(PARTS)
        used.add(PARTS[idx])
        qty = 1 + int.from_bytes(_digest(seed, n, f'qty{i}')[:2], 'big') % 4
        price = _pick(seed, n, f'price{i}', PRICES)
        parts.append({'part_name': PARTS[idx], 'quantity': qty, 'unit_price': price})
    return {'customer': customer, 'equipment': equipment, 'repair_summary': repair, 'labor_hours': labor, 'parts': parts}

def _parts_table(f):
    lines = []
    for p in f['parts']:
        lines.append('  ' + p['part_name'] + '  qty ' + str(p['quantity']) + '  @ ' + _money(p['unit_price']))
    return chr(10).join(lines)

def t1(f, n, seed):
    inv = 4100 + int.from_bytes(_digest(seed, n, 'inv1')[:2], 'big') % 800
    date = _pick(seed, n, 'date1', DATES)
    tech = _pick(seed, n, 'tech1', TECHS)
    return f'''NORTHFIELD SMALL ENGINE SERVICE
Work Order #{inv}
Date: {date}
Customer: {f['customer']}
Equipment: {f['equipment']}
Technician: {tech}

Repair performed: {f['repair_summary']}.
Labor time recorded: {_num(f['labor_hours'])} hours.

Parts used:
{_parts_table(f)}
'''

def t2(f, n, seed):
    inv = 5200 + int.from_bytes(_digest(seed, n, 'inv2')[:2], 'big') % 900
    return f'''CEDAR RIDGE REPAIR & SUPPLY
INVOICE
Invoice no. {inv}
Bill to: {f['customer']}
Machine: {f['equipment']}
Service note: {f['repair_summary']}
Labor: {_num(f['labor_hours'])} hrs
Parts line items:
{_parts_table(f)}
'''

def t3(f, n, seed):
    job = 700 + n
    return f'''JOB CARD
Job {job}
Customer name: {f['customer']}
Unit model: {f['equipment']}
Work completed: {f['repair_summary']}
Time spent: {_num(f['labor_hours'])} hours
Parts installed:
{_parts_table(f)}
'''

def t4(f, n, seed):
    job = 810 + n
    place = _pick(seed, n, 'place4', PLACES)
    return f'''SHOP PACKET - COPY 2
Job no. {job}
Location: {place}
Account: {f['customer']}
Asset: {f['equipment']}
Description of repair: {f['repair_summary']}
Total labor hours: {_num(f['labor_hours'])}
Parts consumed (name / qty / unit price):
{_parts_table(f)}
'''

def t5(f, n, seed):
    rec = 9000 + n
    lines = ['WORKORDER_EXPORT', 'codebook: record,customer,equipment,repair,labor_hours,part_name,qty,unit_price', 'record,customer,equipment,repair,labor_hours,part_name,qty,unit_price']
    for p in f['parts']:
        lines.append(str(rec) + ',' + f['customer'] + ',' + f['equipment'] + ',' + f['repair_summary'] + ',' + _num(f['labor_hours']) + ',' + p['part_name'] + ',' + str(p['quantity']) + ',' + str(p['unit_price']))
    return chr(10).join(lines) + chr(10)

def t6(f, n, seed):
    entry = 100 + n
    return f'''SERVICE DELIVERY LOG
Log entry {entry}
Client: {f['customer']}
Equipment delivered for repair: {f['equipment']}
Repair recorded: {f['repair_summary']}
Technician hours: {_num(f['labor_hours'])}
Parts issued:
{_parts_table(f)}
'''

def t7(f, n, seed):
    inv = 6300 + int.from_bytes(_digest(seed, n, 'inv7')[:2], 'big') % 700
    return f'''MEADOW LANE EQUIPMENT CLINIC
Repair invoice {inv}
Prepared for {f['customer']}.
The unit, {f['equipment']}, was serviced as follows: {f['repair_summary']}.
Time on the job: {_num(f['labor_hours'])} hours.
Charged parts:
{_parts_table(f)}
'''

def t8(f, n, seed):
    ticket = 220 + n
    return f'''SHOP MANAGEMENT SYSTEM
Job ticket
Ticket: {ticket}
Customer record: {f['customer']}
Equipment record: {f['equipment']}
Repair code note: {f['repair_summary']}
Labor hours booked: {_num(f['labor_hours'])}
Parts picked:
{_parts_table(f)}
'''

def t9(f, n, seed):
    return f'''CUSTOMER COPY
Dear {f['customer']},
Your {f['equipment']} has been repaired. Work performed: {f['repair_summary']}.
Total time spent: {_num(f['labor_hours'])} hours.
Parts used on this repair:
{_parts_table(f)}
'''

def t10(f, n, seed):
    wo = 330 + n
    return f'''PARTS PICK LIST / LABOR SLIP
Work order for {f['customer']}
Work order no. {wo}
Equipment: {f['equipment']}
Repair: {f['repair_summary']}
Labor slip: {_num(f['labor_hours'])} hours
Pick list:
{_parts_table(f)}
'''

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    templates = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]
    for n in range(args.per_task):
        f = make_facts(args.seed, n)
        inp = templates[n % len(templates)](f, n, args.seed)
        row = {'id': f'v-{SAMPLE_NO}-{n:02d}', 'sample_no': SAMPLE_NO, 'input': inp, 'facts': f}
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
