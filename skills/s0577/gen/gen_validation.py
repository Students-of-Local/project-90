#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

PARAMS = {
    '00060': 'Discharge (cfs)',
    '00065': 'Gage height (ft)',
    '00010': 'Water Temperature (C)',
    '00045': 'Precipitation (in)',
    '00400': 'Turbidity (FNU)',
    '62614': 'Specific conductance (uS/cm)',
    '80154': 'Suspended sediment (mg/L)',
}

BASINS = [
    ('Willamette River Basin', [
        ('OR-WLM-01', 'Willamette River at Portland', ['00060', '00065', '00010']),
        ('OR-CLW-02', 'Clackamas River near Oregon City', ['00060', '00065']),
        ('OR-TNT-03', 'Tualatin River at West Linn', ['00060', '00010', '00045']),
    ]),
    ('Snake River Basin', [
        ('ID-SNK-11', 'Snake River near Twin Falls', ['00060', '00065', '62614']),
        ('ID-BRK-12', 'Boise River at Boise', ['00060', '00010']),
        ('ID-PAY-13', 'Payette River near Council', ['00065', '00045', '00400']),
    ]),
    ('Colorado River Basin', [
        ('AZ-COL-21', 'Colorado River at Lees Ferry', ['00060', '00065', '00010']),
        ('UT-VIR-22', 'Virgin River near Saint George', ['00060', '00400']),
        ('UT-ESC-23', 'Escalante River near Escalante', ['00065', '00045']),
    ]),
    ('Platte River Basin', [
        ('NE-PLT-31', 'Platte River at Ashland', ['00060', '00065', '80154']),
        ('CO-SBR-32', 'South Platte River at Henderson', ['00060', '00010', '62614']),
        ('WY-NBR-33', 'North Platte River near Douglas', ['00065', '00045']),
    ]),
    ('Sacramento River Basin', [
        ('CA-SAC-41', 'Sacramento River at Bend Bridge', ['00060', '00065', '00010']),
        ('CA-FEA-42', 'Feather River at Oroville', ['00060', '00400']),
        ('CA-YUB-43', 'Yuba River near Smartville', ['00065', '80154']),
    ]),
]

CUSTOMER_NAMES = {
    'contractor': ['Cascade Civil Constructors', 'Ridgeline Pipeline Contractors', 'Harborline Dredging and Fill', 'Summit Grade Engineering'],
    'government_entity': ['North Fork Municipal Water District', 'State Office of Water Resources', 'Cedar County Public Works', 'Basin Reclamation Agency'],
    'public_member': ['Dana Whitlock', 'Miguel Arriaga', 'Priya Venkataraman', 'Tobias Fenner'],
}

TYPE_CUES = {
    'contractor': ['contractor', 'engineering contractor', 'construction firm'],
    'government_entity': ['government entity', 'agency', 'municipal water district'],
    'public_member': ['member of the public', 'citizen', 'homeowner'],
}

DELIVERY_CUES = {
    'email_attachment': ['email attachment', 'email'],
    'secure_portal': ['secure portal', 'web portal download'],
    'ftp_push': ['FTP push', 'sFTP transfer'],
    'hardcopy_mail': ['postal mail', 'printed hardcopy report'],
}

STATUS_CUES = {
    'active': ['active', 'in service', 'currently operating'],
    'inactive': ['inactive', 'decommissioned', 'out of service'],
}

STATION_BASIN = {}
for _b, _pool in BASINS:
    for _s in _pool:
        STATION_BASIN[_s[0]] = _b


def rnd(seed, n, tag):
    h = hashlib.sha256((str(seed) + '-' + str(n)).encode() + tag.encode())
    return int.from_bytes(h.digest()[:8], 'big')


def pick(seq, seed, n, tag):
    return seq[rnd(seed, n, tag) % len(seq)]


def build(seed, n):
    types = ['contractor', 'government_entity', 'public_member']
    ctype = types[(n - 1) % 3]
    methods = ['email_attachment', 'secure_portal', 'ftp_push', 'hardcopy_mail']
    method = methods[(n - 1) % 4]
    basin, pool = pick(BASINS, seed, n, 'basin')
    prim = pool[rnd(seed, n, 'prim') % len(pool)]
    pool_codes = prim[2]
    k = 1 + rnd(seed, n, 'k') % 3
    idxs = list(range(len(pool_codes)))
    idxs.sort(key=lambda i: rnd(seed, n, 'o' + str(i)))
    req = [pool_codes[i] for i in idxs[:k]]

    def mk(st, bname, status):
        sid, sname, codes = st
        params = []
        for c in codes:
            cnt = 90 + rnd(seed, n, sid + c) % 1500
            params.append({'parameter_code': c, 'parameter_name': PARAMS[c], 'record_count': cnt})
        return {'station_id': sid, 'station_name': sname, 'basin_name': bname,
                'station_status': status, 'parameters': params}

    stations = [mk(prim, basin, 'active')]
    others = [s for s in pool if s[0] != prim[0]]
    if others and rnd(seed, n, 'extra') % 2 == 0:
        st = pick(others, seed, n, 'x1')
        stations.append(mk(st, basin, pick(['active', 'inactive'], seed, n, 's1')))
    ob, opool = pick([b for b in BASINS if b[0] != basin], seed, n, 'ob')
    st = pick(opool, seed, n, 'x2')
    stations.append(mk(st, ob, 'inactive'))

    ctx = {
        'cust_cue': pick(TYPE_CUES[ctype], seed, n, 'cc'),
        'deliv_cue': pick(DELIVERY_CUES[method], seed, n, 'dc'),
        'status': {s['station_id']: pick(STATUS_CUES[s['station_status']], seed, n, 'st' + s['station_id']) for s in stations},
    }

    facts = {
        'request_id': 'REQ-2026-' + str(1000 + n * 7 + rnd(seed, n, 'rid') % 90),
        'customer_name': pick(CUSTOMER_NAMES[ctype], seed, n, 'cn'),
        'customer_type': ctype,
        'delivery_method': method,
        'requested_basin': basin,
        'requested_parameter_codes': req,
        'stations': stations,
    }
    return facts, ctx


def t1(f, c, n):
    out = ['HYDROLOGIC DATA SERVICES - REQUEST INTAKE TICKET',
           'Ticket no.: ' + f['request_id'],
           'Customer: ' + f['customer_name'],
           'Customer class: ' + c['cust_cue'],
           'Transmission requested: ' + c['deliv_cue'],
           'Area of interest: ' + f['requested_basin'],
           'Series wanted: ' + ', '.join(f['requested_parameter_codes']),
           'Regional inventory screened:']
    for s in f['stations']:
        ps = '; '.join(p['parameter_code'] + ' ' + p['parameter_name'] + ' ' + format(p['record_count'], ',') for p in s['parameters'])
        out.append('  ' + s['station_id'] + '  ' + s['station_name'] + '  [' + s['basin_name'] + ']  ' + c['status'][s['station_id']] + '  ' + ps)
    return '\n'.join(out)


def t2(f, c, n):
    out = ['From: ' + f['customer_name'],
           'To: Hydrologic Data Desk',
           'Subject: ' + f['requested_basin'] + ' data pull ' + f['request_id'],
           '',
           'Hello, this is ' + f['customer_name'] + ' filing request ' + f['request_id'] + '.',
           'Customer class on file: ' + c['cust_cue'] + '.',
           'Please pull the ' + ', '.join(f['requested_parameter_codes']) + ' series for the ' + f['requested_basin'] + ' and send the package by ' + c['deliv_cue'] + '.',
           'Stations already in the regional inventory that we reviewed:']
    for s in f['stations']:
        ps = '; '.join(p['parameter_code'] + ' ' + p['parameter_name'] + ' ' + format(p['record_count'], ',') for p in s['parameters'])
        out.append('  - ' + s['station_id'] + ' (' + s['station_name'] + ') ' + s['basin_name'] + ' ' + c['status'][s['station_id']] + ' ' + ps)
    return '\n'.join(out)


def t3(f, c, n):
    out = ['WORK ORDER PACKET - SHEET 1 OF 2',
           'Work order ' + f['request_id'],
           'Issued to: ' + f['customer_name'],
           'Customer classification: ' + c['cust_cue'],
           'Return channel: ' + c['deliv_cue'],
           'Watershed: ' + f['requested_basin'],
           'Requested series: ' + ', '.join(f['requested_parameter_codes']),
           '',
           'STATION SCREEN (regional inventory)',
           'ID | NAME | BASIN | STATE | SERIES ON FILE']
    for s in f['stations']:
        ps = '; '.join(p['parameter_code'] + ' ' + p['parameter_name'] + ' (' + format(p['record_count'], ',') + ')' for p in s['parameters'])
        out.append(s['station_id'] + ' | ' + s['station_name'] + ' | ' + s['basin_name'] + ' | ' + c['status'][s['station_id']] + ' | ' + ps)
    return '\n'.join(out)


def t4(f, c, n):
    out = ['CODEBOOK (excerpt) - export layout for ' + f['request_id'],
           'col1 station_id  col2 station_name  col3 basin_name  col4 station_status  col5 parameter_code parameter_name record_count',
           'Request header: ' + f['request_id'] + ' / ' + f['customer_name'] + ' / class ' + c['cust_cue'] + ' / channel ' + c['deliv_cue'] + ' / basin ' + f['requested_basin'] + ' / series ' + ', '.join(f['requested_parameter_codes']),
           'DATA']
    for s in f['stations']:
        ps = '; '.join(p['parameter_code'] + ' ' + p['parameter_name'] + ' ' + format(p['record_count'], ',') for p in s['parameters'])
        out.append(s['station_id'] + ' ~ ' + s['station_name'] + ' ~ ' + s['basin_name'] + ' ~ ' + c['status'][s['station_id']] + ' ~ ' + ps)
    return '\n'.join(out)


def t5(f, c, n):
    out = ['MEMORANDUM',
           'To: Data Services Queue',
           'From: ' + f['customer_name'],
           'Re: ' + f['request_id'],
           'The requester is a ' + c['cust_cue'] + ' and wants the ' + f['requested_basin'] + ' package delivered by ' + c['deliv_cue'] + '.',
           'Series requested: ' + ', '.join(f['requested_parameter_codes']) + '.',
           'Inventory notes:']
    for s in f['stations']:
        ps = '; '.join(p['parameter_code'] + ' ' + p['parameter_name'] + ' ' + format(p['record_count'], ',') for p in s['parameters'])
        out.append('  * ' + s['station_id'] + ' ' + s['station_name'] + ', ' + s['basin_name'] + ', ' + c['status'][s['station_id']] + ' - ' + ps)
    return '\n'.join(out)


def t6(f, c, n):
    out = ['DISPATCH LOG - HYDROLOGIC DATA DELIVERY',
           'Entry ' + f['request_id'],
           'Account: ' + f['customer_name'],
           'Account type: ' + c['cust_cue'],
           'Mode: ' + c['deliv_cue'],
           'Basin: ' + f['requested_basin'],
           'Series: ' + ', '.join(f['requested_parameter_codes']),
           'Stations pulled from inventory:']
    for s in f['stations']:
        ps = '; '.join(p['parameter_code'] + ' ' + p['parameter_name'] + ' ' + format(p['record_count'], ',') for p in s['parameters'])
        out.append('  ' + s['station_id'] + ' / ' + s['station_name'] + ' / ' + s['basin_name'] + ' / ' + c['status'][s['station_id']] + ' / ' + ps)
    return '\n'.join(out)


def t7(f, c, n):
    out = [f['customer_name'],
           'Re: data request ' + f['request_id'],
           '',
           'To the Hydrologic Data Desk:',
           'We are a ' + c['cust_cue'] + ' and request the ' + f['requested_basin'] + ' records for ' + ', '.join(f['requested_parameter_codes']) + '.',
           'Please use ' + c['deliv_cue'] + ' for the reply.',
           'Candidate stations from the regional inventory:']
    for s in f['stations']:
        ps = '; '.join(p['parameter_code'] + ' ' + p['parameter_name'] + ' ' + format(p['record_count'], ',') for p in s['parameters'])
        out.append('  - ' + s['station_id'] + ' (' + s['station_name'] + ') in the ' + s['basin_name'] + ', ' + c['status'][s['station_id']] + ', holding ' + ps)
    return '\n'.join(out)


def t8(f, c, n):
    out = ['BASIN DATA COORDINATION MEETING - MINUTES (excerpt)',
           'Item 4. Request ' + f['request_id'] + ' from ' + f['customer_name'] + ', a ' + c['cust_cue'] + '.',
           'Requested area ' + f['requested_basin'] + '; series ' + ', '.join(f['requested_parameter_codes']) + '.',
           'Delivery set to ' + c['deliv_cue'] + '.',
           'Inventory reviewed:']
    for s in f['stations']:
        ps = '; '.join(p['parameter_code'] + ' ' + p['parameter_name'] + ' ' + format(p['record_count'], ',') for p in s['parameters'])
        out.append('  ' + s['station_id'] + ' ' + s['station_name'] + ' [' + s['basin_name'] + '] ' + c['status'][s['station_id']] + ': ' + ps)
    return '\n'.join(out)


def t9(f, c, n):
    out = ['REGISTER OF DATA REQUESTS - EXCERPT',
           'request_id,customer,class,channel,basin,series',
           f['request_id'] + ',' + f['customer_name'] + ',' + c['cust_cue'] + ',' + c['deliv_cue'] + ',' + f['requested_basin'] + ',' + ', '.join(f['requested_parameter_codes']),
           'station register']
    for s in f['stations']:
        ps = '; '.join(p['parameter_code'] + ' ' + p['parameter_name'] + ' ' + format(p['record_count'], ',') for p in s['parameters'])
        out.append(s['station_id'] + ' ~ ' + s['station_name'] + ' ~ ' + s['basin_name'] + ' ~ ' + c['status'][s['station_id']] + ' ~ ' + ps)
    return '\n'.join(out)


def t10(f, c, n):
    out = ['TASK ORDER ' + f['request_id'] + ' - DELIVERABLE SCHEDULE',
           'Customer: ' + f['customer_name'] + ' (' + c['cust_cue'] + ')',
           'Deliverable: ' + f['requested_basin'] + ' series ' + ', '.join(f['requested_parameter_codes']),
           'Transmission: ' + c['deliv_cue'],
           'Source inventory:']
    for s in f['stations']:
        ps = '; '.join(p['parameter_code'] + ' ' + p['parameter_name'] + ' ' + format(p['record_count'], ',') for p in s['parameters'])
        out.append('  ' + s['station_id'] + ' | ' + s['station_name'] + ' | ' + s['basin_name'] + ' | ' + c['status'][s['station_id']] + ' | ' + ps)
    return '\n'.join(out)


TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    a = ap.parse_args()
    rows = []
    for n in range(1, a.per_task + 1):
        f, c = build(a.seed, n)
        text = TEMPLATES[(n - 1) % len(TEMPLATES)](f, c, n)
        rows.append({'id': 'v-t577-' + ('%02d' % n), 'sample_no': 577, 'input': text, 'facts': f})
    for r in rows:
        sys.stdout.write(json.dumps(r) + '\n')


if __name__ == '__main__':
    main()
