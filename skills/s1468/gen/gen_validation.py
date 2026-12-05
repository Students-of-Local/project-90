import argparse
import hashlib
import json
import sys
import datetime

NL = chr(10)

def H(seed, n, salt):
    return int(hashlib.sha256(f'{seed}-{n}-{salt}'.encode()).hexdigest(), 16)

DRIVERS = [
    'Mara Ellison',
    'Tobias Fenwick',
    'Priya Raman',
    'Dale Kowalski',
    'Ines Calderon',
    'Ruth Nakamura',
    'Owen Blackwood',
    'Selma Ortiz',
    'Cyrus Lindqvist',
    'Nadia Petrov',
]

VEHICLES = [
    'Unit TR-4471',
    'Unit TR-2201',
    'Unit TR-9083',
    'Unit TR-6612',
    'Unit TR-3390',
    'Unit TR-7754',
    'Unit TR-1128',
    'Unit TR-5567',
    'Unit TR-8841',
    'Unit TR-0093',
]

HOURS_LABELS = [
    'Morning run',
    'Loading',
    'Pre-trip inspection',
    'Fuel stop',
    'Rest break',
    'Night haul',
    'City delivery',
    'Highway segment',
    'Post-trip walkaround',
    'Warehouse dock',
]

SERVICE_LABELS = [
    'Brake pad replacement',
    'Oil change',
    'Tire rotation',
    'Annual inspection',
    'Transmission service',
    'Coolant flush',
    'Battery test',
    'Suspension check',
    'Wiper blade replacement',
    'Diagnostic scan',
]

HOURS_STATUS = [
    ('driving', 'driving'),
    ('on_duty', 'on-duty'),
    ('off_duty', 'off duty'),
]

SERVICE_STATUS = [
    ('completed', 'completed'),
    ('pending', 'pending'),
]

HOURS_VALUES = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.5, 5.0, 6.25, 7.75]
SERVICE_VALUES = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.5]

def make_entries(seed, n, kind):
    count = 2 + H(seed, n, 'count') % 3
    base = datetime.date(2026, 3, 1) + datetime.timedelta(days=n)
    entries = []
    for i in range(count):
        d = base + datetime.timedelta(days=i)
        if kind == 'hours':
            label = HOURS_LABELS[H(seed, n, f'hl{i}') % len(HOURS_LABELS)]
            status, cue = HOURS_STATUS[H(seed, n, f'hs{i}') % len(HOURS_STATUS)]
            hours = HOURS_VALUES[H(seed, n, f'hv{i}') % len(HOURS_VALUES)]
        else:
            label = SERVICE_LABELS[H(seed, n, f'sl{i}') % len(SERVICE_LABELS)]
            status, cue = SERVICE_STATUS[H(seed, n, f'ss{i}') % len(SERVICE_STATUS)]
            hours = SERVICE_VALUES[H(seed, n, f'sv{i}') % len(SERVICE_VALUES)]
        entries.append({
            'date': d.isoformat(),
            'label': label,
            'hours': hours,
            'status': status,
            'cue': cue,
        })
    return entries

def build_hours(idx, driver, vehicle, entries, seed, n):
    if idx == 0:
        lines = [
            'duty status record',
            'Carrier: Northline Freightways',
            f'Driver: {driver}',
            f'Vehicle: {vehicle}',
            f'Log period: {entries[0]["date"]} to {entries[-1]["date"]}',
            '',
            'Time | Activity | Hours | Status',
        ]
        for e in entries:
            lines.append(f'{e["date"]} | {e["label"]} | {e["hours"]} | {e["cue"]}')
        return NL.join(lines)
    if idx == 1:
        lines = [
            'hours of service log',
            f'Operator: {driver}',
            f'Unit: {vehicle}',
            f'Week ending {entries[-1]["date"]}',
            '',
        ]
        for e in entries:
            lines.append(f'{e["date"]}  {e["label"]}  {e["hours"]} hrs  {e["cue"]}')
        return NL.join(lines)
    if idx == 2:
        lines = [
            f'Daily vehicle log — {vehicle}',
            f'Driver: {driver}',
            f'duty status entries for {entries[0]["date"]}',
            '',
        ]
        for e in entries:
            lines.append(f'- {e["date"]}: {e["label"]}, {e["hours"]} hours, {e["cue"]}')
        return NL.join(lines)
    if idx == 3:
        lines = [
            'Electronic logging device export',
            f'Driver name: {driver}',
            f'Vehicle unit: {vehicle}',
            'driving time summary and on-duty records',
            '',
        ]
        for e in entries:
            lines.append(f'{e["date"]} | {e["label"]} | {e["hours"]} | {e["cue"]}')
        return NL.join(lines)
    lines = [
        'Trip sheet / hours of service',
        f'Driver: {driver}',
        f'Tractor: {vehicle}',
        f'Date: {entries[0]["date"]}',
        '',
        'Activity log:',
    ]
    for e in entries:
        lines.append(f'{e["date"]} - {e["label"]} - {e["hours"]} - {e["cue"]}')
    return NL.join(lines)

def build_service(idx, driver, vehicle, entries, seed, n):
    ticket = f'WO-{H(seed, n, "ticket") % 9000 + 1000}'
    bay = H(seed, n, 'bay') % 12 + 1
    shop = ['Northgate Shop', 'Riverside Garage', 'Central Fleet Bay', 'Eastside Service'][H(seed, n, 'shop') % 4]
    if idx == 0:
        lines = [
            f'service ticket {ticket}',
            f'Vehicle: {vehicle}',
            f'Driver: {driver}',
            f'Shop: Bay {bay}',
            '',
            'Work items:',
        ]
        for e in entries:
            lines.append(f'{e["date"]} | {e["label"]} | {e["hours"]} | {e["cue"]}')
        return NL.join(lines)
    if idx == 1:
        lines = [
            f'repair order {ticket}',
            f'Unit: {vehicle}',
            f'Assigned driver: {driver}',
            f'Maintenance facility: {shop}',
            '',
            'Line items:',
        ]
        for e in entries:
            lines.append(f'{e["date"]}  {e["label"]}  {e["hours"]}  {e["cue"]}')
        return NL.join(lines)
    if idx == 2:
        lines = [
            'maintenance log — out of service record',
            f'Vehicle: {vehicle}',
            f'Driver: {driver}',
            f'Record opened {entries[0]["date"]}',
            '',
        ]
        for e in entries:
            lines.append(f'{e["date"]} - {e["label"]} - {e["hours"]} - {e["cue"]}')
        return NL.join(lines)
    if idx == 3:
        lines = [
            'Fleet shop work order',
            f'Ticket: {ticket}',
            f'Tractor: {vehicle}',
            f'Driver: {driver}',
            'service ticket notes:',
            '',
        ]
        for e in entries:
            lines.append(f'{e["date"]} | {e["label"]} | {e["hours"]} | {e["cue"]}')
        return NL.join(lines)
    lines = [
        'vehicle service record',
        f'Unit: {vehicle}',
        f'Operator: {driver}',
        f'repair order {ticket} — maintenance history',
        '',
    ]
    for e in entries:
        lines.append(f'{e["date"]}  {e["label"]}  {e["hours"]}  {e["cue"]}')
    return NL.join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    n_rows = args.per_task
    sample_no = 1468
    for n in range(n_rows):
        kind = 'hours' if n % 2 == 0 else 'service'
        idx = H(seed, n, 'template') % 5
        driver = DRIVERS[n % len(DRIVERS)]
        vehicle = VEHICLES[n % len(VEHICLES)]
        entries = make_entries(seed, n, kind)
        if kind == 'hours':
            inp = build_hours(idx, driver, vehicle, entries, seed, n)
        else:
            inp = build_service(idx, driver, vehicle, entries, seed, n)
        facts_entries = []
        for e in entries:
            facts_entries.append({
                'date': e['date'],
                'label': e['label'],
                'hours': e['hours'],
                'status': e['status'],
            })
        facts = {
            'driver': driver,
            'vehicle': vehicle,
            'log_kind': kind,
            'entries': facts_entries,
        }
        row_id = f'v-{sample_no}-{n:02d}-{H(seed, n, "id") % 100000:05d}'
        row = {
            'id': row_id,
            'sample_no': sample_no,
            'input': inp,
            'facts': facts,
        }
        print(json.dumps(row, ensure_ascii=False))
    sys.exit(0)

if __name__ == '__main__':
    main()
