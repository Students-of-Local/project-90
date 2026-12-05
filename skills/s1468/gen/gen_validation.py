#!/usr/bin/env python3
# Blind validation cases for family s1468, task 10637.
# Prints one JSON object per line: id, sample_no, input, facts (no expected key).

import argparse
import hashlib
import json
import string
import sys

SAMPLE_NO = 1468

FIRST = ['Alvin', 'Corinne', 'Desmond', 'Marisol', 'Tobias', 'Rhea', 'Gunnar',
         'Priya', 'Emmett', 'Lorena', 'Casper', 'Yvette', 'Osvaldo', 'Nadine',
         'Thaddeus', 'Ingrid', 'Malik', 'Bram', 'Delphine', 'Anton']
LAST = ['Corrow', 'Vance', 'Okafor', 'Lindqvist', 'Mabry', 'Fontenot', 'Kestrel',
        'Aguilar', 'Boone', 'Hargrove', 'Petrosky', 'Nakamura', 'Delacroix',
        'Whitlock', 'Sandoval', 'Bracken', 'Oyelaran', 'Vandermeer', 'Castellan',
        'Rutledge']
UNITS = ['Unit 3', 'Unit 7', 'Unit 11', 'Unit 14', 'Unit 18', 'Unit 22',
         'Unit 26', 'Unit 31', 'Unit 40', 'Unit 52', 'Unit 63', 'Unit 77']
PERIODS = ['Week of January 12', 'Week of February 2', 'Week of March 9',
           'Week of April 20', 'Week of May 18', 'Week of June 8',
           'Week of July 13', 'Week of August 24', 'Week of September 14',
           'Week of October 5', 'Week of November 2', 'Week of December 7']
DATES = ['2025-11-14', '2025-12-02', '2025-12-19', '2026-01-08', '2026-01-20',
         '2026-02-11', '2026-03-03', '2026-03-27', '2026-04-15', '2026-05-06',
         '2026-06-01', '2026-06-24']
SHOPS = ['Bay 3', 'Bay 7', 'Bay 12', 'Bay 2', 'Bay 9']
VENDORS = ['Kettleman Diesel Service', 'Ardmore Fleet Care',
           'Two Rivers Truck Shop', 'Pellucid Powertrain',
           'Granite Row Service Center']
TECHS = ['R. Okafor', 'M. Ibarra', 'T. Sneed', 'L. Pomeroy', 'D. Achterberg']
CUES = {'current': ['up to date', 'current'],
        'due': ['due soon', 'due'],
        'overdue': ['overdue', 'past due']}
STATUSES = ['current', 'due', 'overdue']


def pick(b, i, seq):
    k = (i % 16) * 2
    return seq[int.from_bytes(b[k:k + 2], 'big') % len(seq)]


def t1(v, var):
    head = ['RIDGELINE MOTOR FREIGHT - DISPATCH COPY',
            'ELECTRONIC LOGGING DEVICE HOURS SUMMARY (retain 6 months)',
            'ELD record ' + v['rec'] + '   terminal 04']
    body = ['Driver: ' + v['driver'],
            'Power unit: ' + v['unit'],
            'Log period: ' + v['period']]
    tot = ['DUTY STATUS TOTALS',
           '  driving (OD) ......... ' + v['drive'],
           '  on duty, not driving . ' + v['notdrive'],
           '  TOTAL ON-DUTY HOURS .. ' + v['hours'],
           '  off duty and sleeper time excluded from the total']
    mnt = ['UNIT FILE SYNC / MAINTENANCE FLAG',
           v['unit'] + ': PM service ' + v['cue'] + '; last service performed ' + v['date'] + '.',
           'shop work order ' + v['wo'] + '  reviewer ' + v['reviewer']]
    blocks = [head, body, tot, mnt] if var == 0 else [head, mnt, body, tot]
    out = []
    for i, blk in enumerate(blocks):
        if i:
            out.append('')
        out.extend(blk)
    return '\n'.join(out)


def t2(v, var):
    a = ['DRIVER VEHICLE INSPECTION REPORT (DVIR)',
         'carrier: Ridgeline Motor Freight   report ' + v['rec'],
         'inspection type: post-trip, defects corrected before dispatch']
    b = ['driver (print): ' + v['driver'],
         'unit no.: ' + v['unit'],
         'week covered: ' + v['period'],
         'odometer at inspection: ' + v['odo'] + ' mi']
    c = ['HOURS BLOCK (driver declared)',
         'on duty this period, all days: ' + v['hours'],
         '  of which driving ' + v['drive'] + ' and other on duty ' + v['notdrive']]
    d = ['MAINTENANCE / SHOP BLOCK',
         'preventive maintenance for ' + v['unit'] + ': ' + v['cue'],
         'last PM completed ' + v['date'] + ' by ' + v['shop'],
         'next inspection interval 25,000 mi; clerk ' + v['reviewer']]
    blocks = [a, b, c, d] if var == 0 else [a, d, c, b]
    out = []
    for i, blk in enumerate(blocks):
        if i:
            out.append('')
        out.extend(blk)
    return '\n'.join(out)


def t3(v, var):
    g = v['grid']
    a = ['TRANSCRIBED PAPER LOG - 7 DAY GRID',
         'transcribed by ' + v['init'] + ' from the paper book, bundle ' + v['bundle'],
         'grid entries are on duty hours per day, Monday through Sunday']
    b = ['driver ...... ' + v['driver'],
         'tractor ..... ' + v['unit'],
         'period ...... ' + v['period']]
    c = ['day ......... ' + '  '.join(str(i + 1) for i in range(7)),
         'hours ....... ' + '  '.join(g),
         'TOTAL ON DUTY (sum of the grid) ' + v['hours']]
    d = ['fleet note: preventive maintenance ' + v['cue'] + ', last done ' + v['date'] + ' at ' + v['shop'],
         'note filed by ' + v['reviewer']]
    blocks = [a, b, c, d] if var == 0 else [a, c, d, b]
    out = []
    for i, blk in enumerate(blocks):
        if i:
            out.append('')
        out.extend(blk)
    return '\n'.join(out)


def t4(v, var):
    a = ['PAYROLL AND HOURS REGISTER (weekly excerpt)',
         'pay period ' + v['period'] + '   register run ' + v['reg'],
         'employee ..... ' + v['driver'],
         'assigned unit  ' + v['unit'],
         'regular  ' + v['regh'] + '   overtime  ' + v['oth'],
         'TOTAL ON DUTY HOURS PAID ' + v['hours']]
    b = ['FLEET MAINTENANCE SCHEDULE (excerpt)',
         'unit            pm status        last pm',
         v['unit'] + '  ' + v['cue'] + '  ' + v['date'],
         'schedule owner ' + v['reviewer'] + ', ' + v['shop']]
    blocks = [a, b] if var == 0 else [b, a]
    out = []
    for i, blk in enumerate(blocks):
        if i:
            out.append('')
        out.extend(blk)
    return '\n'.join(out)


def t5(v, var):
    a = ['INVOICE',
         'vendor: ' + v['vendor'],
         'invoice ' + v['inv'] + '   bill to: Ridgeline Motor Freight, terminal 12',
         'line 1  preventive maintenance, ' + v['unit'] + ', performed ' + v['date'] + '   ' + v['amt'],
         'line 2  disposal and shop supplies   ' + v['amt2'],
         'terms net 30; unit released to service']
    b = ['ATTACHED DRIVER TIME SHEET',
         'name ' + v['driver'],
         'period ' + v['period'],
         'equipment ' + v['unit'],
         'on duty total ' + v['hours'] + ' hours',
         'vendor service status ' + v['cue']]
    blocks = [a, b] if var == 0 else [b, a]
    out = []
    for i, blk in enumerate(blocks):
        if i:
            out.append('')
        out.extend(blk)
    return '\n'.join(out)


def t6(v, var):
    a = ['COMPLIANCE REVIEW WORKSHEET',
         'review ' + v['rev'] + '   reviewer ' + v['reviewer'],
         'item 1  driver of record: ' + v['driver'],
         'item 2  equipment: ' + v['unit'],
         'item 3  log period under review: ' + v['period'],
         'item 4  total on duty hours on the log: ' + v['hours']]
    b = ['item 5  maintenance file: ' + v['cue'] + ', last service ' + v['date'],
         'item 6  cited sections 395.8 and 396.11, ' + v['shop'],
         'item 7  packet assembled by ' + v['init']]
    blocks = [a, b] if var == 0 else [b, a]
    out = []
    for i, blk in enumerate(blocks):
        if i:
            out.append('')
        out.extend(blk)
    return '\n'.join(out)


def t7(v, var):
    a = ['DISPATCH PACKET - COVER SHEET',
         'packet ' + v['pkt'] + '   terminal 12   dispatcher ' + v['reviewer'],
         'driver assigned ' + v['driver'],
         'tractor ' + v['unit'] + '   odometer ' + v['odo'] + ' mi']
    b = ['hours recap for ' + v['period'] + ': on duty ' + v['hours'],
         'shop line: ' + v['unit'] + ' is ' + v['cue'] + ' for PM, last ' + v['date'],
         'attachments: log pages, fuel receipts, scale tickets']
    blocks = [a, b] if var == 0 else [b, a]
    out = []
    for i, blk in enumerate(blocks):
        if i:
            out.append('')
        out.extend(blk)
    return '\n'.join(out)


def t8(v, var):
    a = ['SHOP BOARD - BAY ASSIGNMENTS',
         'week ' + v['period'] + '   board posted by ' + v['reviewer'],
         v['unit'] + '   ' + v['cue'] + '   last service ' + v['date'] + '   ' + v['shop'],
         'work order ' + v['wo'] + '   technician ' + v['tech']]
    b = ['DRIVER HOURS MEMO',
         'to dispatch, from ' + v['driver'],
         're ' + v['unit'] + ' for ' + v['period'],
         'on duty hours logged ' + v['hours'] + ' (driving ' + v['drive'] + ', other ' + v['notdrive'] + ')',
         'unit history pulled from the board above']
    blocks = [a, b] if var == 0 else [b, a]
    out = []
    for i, blk in enumerate(blocks):
        if i:
            out.append('')
        out.extend(blk)
    return '\n'.join(out)


TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8]


def build_values(b, status):
    hours = 35.0 + (int.from_bytes(b[10:12], 'big') % 60) * 0.5
    drive = round(hours * 0.62, 1)
    notdrive = round(hours - drive, 1)
    base = round(hours / 7.0, 1)
    grid = [format(base, '.1f')] * 6 + [format(round(hours - 6 * base, 1), '.1f')]
    reg = round(hours * 0.8, 1)
    v = {
        'driver': pick(b, 4, FIRST) + ' ' + pick(b, 5, LAST),
        'unit': pick(b, 6, UNITS),
        'period': pick(b, 7, PERIODS),
        'date': pick(b, 8, DATES),
        'cue': pick(b, 3, CUES[status]),
        'hours': format(hours, '.1f'),
        'drive': format(drive, '.1f'),
        'notdrive': format(notdrive, '.1f'),
        'regh': format(reg, '.1f'),
        'oth': format(round(hours - reg, 1), '.1f'),
        'grid': grid,
        'odo': format(300000 + int.from_bytes(b[14:16], 'big') * 7, ','),
        'rec': 'ELD-' + str(1000 + int.from_bytes(b[12:14], 'big') % 9000),
        'reg': str(100 + int.from_bytes(b[12:14], 'big') % 900),
        'inv': 'INV-' + str(4000 + int.from_bytes(b[12:14], 'big') % 5000),
        'rev': 'CR-' + str(200 + int.from_bytes(b[12:14], 'big') % 800),
        'pkt': 'PKT-' + str(700 + int.from_bytes(b[12:14], 'big') % 300),
        'wo': 'WO-' + str(3100 + int.from_bytes(b[12:14], 'big') % 6000),
        'bundle': str(1 + int.from_bytes(b[16:18], 'big') % 40),
        'shop': pick(b, 9, SHOPS),
        'vendor': pick(b, 11, VENDORS),
        'tech': pick(b, 13, TECHS),
        'reviewer': pick(b, 15, FIRST)[0] + '. ' + pick(b, 0, LAST),
        'init': pick(b, 1, string.ascii_uppercase) + pick(b, 2, string.ascii_uppercase),
        'amt': '$' + format(180 + int.from_bytes(b[18:20], 'big') % 900, ','),
        'amt2': '$' + format(10 + int.from_bytes(b[20:22], 'big') % 90, ','),
    }
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    count = args.per_task
    off = int.from_bytes(hashlib.sha256(seed.encode()).digest()[0:2], 'big') % 3
    combos = [(t, var) for t in range(len(TEMPLATES)) for var in range(2)]
    used = set()
    seen_inputs = set()
    for i in range(count):
        b = hashlib.sha256((seed + '-' + str(i)).encode()).digest()
        ci = int.from_bytes(b[0:2], 'big') % len(combos)
        while combos[ci] in used:
            ci = (ci + 1) % len(combos)
        used.add(combos[ci])
        ti, var = combos[ci]
        status = STATUSES[(i + off) % 3]
        v = build_values(b, status)
        text = TEMPLATES[ti](v, var)
        while text in seen_inputs:
            v['bundle'] = v['bundle'] + 'x'
            text = TEMPLATES[ti](v, var)
        seen_inputs.add(text)
        facts = {
            'driver': v['driver'],
            'vehicle': v['unit'],
            'period': v['period'],
            'duty_hours': float(v['hours']),
            'service': {
                'status': status,
                'last_service_date': v['date'],
            },
        }
        row = {
            'id': 'v-s1468-' + format(i, '02d'),
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        }
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
