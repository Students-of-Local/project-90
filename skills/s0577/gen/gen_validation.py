import argparse
import hashlib
import json
import math
import string
import datetime
import decimal
import itertools
import collections
import sys

def dg(seed, n, salt):
    return hashlib.sha256(f'{seed}-{n}-{salt}'.encode()).digest()

def pick(seed, n, salt, seq):
    d = dg(seed, n, salt)
    return seq[int.from_bytes(d[:8], 'big') % len(seq)]

def numstr(v):
    return f'{v:.2f}'

def make_readings(seed, n, param):
    d = dg(seed, n, 'readings')
    length = 2 + (d[0] % 4)
    vals = []
    for i in range(length):
        b = d[1 + i * 2: 3 + i * 2]
        x = int.from_bytes(b, 'big')
        if param == 'stage':
            v = 1.0 + (x % 700) / 100.0
        elif param == 'discharge':
            v = 10.0 + (x % 4900) / 10.0
        elif param == 'precipitation':
            v = (x % 250) / 100.0
        else:
            v = -2.0 + (x % 2700) / 100.0
        vals.append(round(v, 2))
    return vals

def make_dates(seed, n, readings):
    base = datetime.date(2023, 1, 1) + datetime.timedelta(days=int.from_bytes(dg(seed, 0, 'base')[:4], 'big') % 365)
    d = dg(seed, n, 'dates')
    start = base + datetime.timedelta(days=(n * 7 + d[0]) % 300)
    length = 1 + (d[1] % 5)
    if n == 7:
        length = len(readings)
    end = start + datetime.timedelta(days=length - 1)
    return start.isoformat(), end.isoformat()

STATIONS = ['ST-ALPHA-7', 'GAGE-12B', 'RIVER-04', 'BASIN-9C', 'MESO-31', 'HBR-08', 'CREEK-22', 'LAKE-5A', 'TRB-17', 'WLS-03']
ORGS = ['Northbank Contractors', 'County Water Agency', 'J. Doe', 'Ridge Field Services', 'State Hydrologic Office', 'Harbor Public Works', 'Creekside Contracting', 'Lakeview Records Office', 'Transit Authority', 'Willow Survey Group']

CUES = {
    'stage': ['stage', 'gage height'],
    'discharge': ['discharge', 'flow'],
    'precipitation': ['precipitation', 'rainfall'],
    'water_temperature': ['water temperature', 'temp']
}
UNIT_CUES = {
    'ft': ['ft', 'feet'],
    'cfs': ['cfs'],
    'in': ['in', 'inches'],
    'degC': ['degC', 'celsius']
}
RECIP_CUES = {
    'contractor': ['contractor'],
    'government': ['government', 'agency'],
    'public': ['member of the public', 'public']
}

def t0(f, c, org, logdate, ticket):
    return f'''HYDROLOGIC DATA SERVICES — REQUEST LOG
Ticket DS-{ticket}
Logged {logdate}
Customer: {org} ({c['recipient']})
Station: {f['station_id']}
Requested: {c['parameter']} for {f['period_start']} through {f['period_end']}
Units: {c['unit']}
Readings: {f['readings_str']}
'''

def t1(f, c, org, logdate, ticket):
    return f'''From: records@hydrosvc.example
To: fieldops@hydrosvc.example
Subject: Data request — {ticket}
Date: {logdate}

Station ID: {f['station_id']}
Parameter: {c['parameter']}
Unit: {c['unit']}
Period: {f['period_start']} to {f['period_end']}
Values: {f['readings_str']}
Requester: {org} ({c['recipient']})
'''

def t2(f, c, org, logdate, ticket):
    return f'''PUBLIC RECORDS REQUEST
Request no. PR-{ticket}
Date received: {logdate}
Station: {f['station_id']}
Data sought: {c['parameter']}
Measurement unit: {c['unit']}
Coverage: {f['period_start']} through {f['period_end']}
Recorded amounts: {f['readings_str']}
Submitted by: {org}, {c['recipient']}
'''

def t3(f, c, org, logdate, ticket):
    return f'''DAILY FIELD LOG — CONTRACTOR COPY
Contract: {ticket}
Station: {f['station_id']}
Observation: {c['parameter']}
Scale: {c['unit']}
Dates: {f['period_start']} to {f['period_end']}
Log entries: {f['readings_str']}
Prepared for: {org} ({c['recipient']})
'''

def t4(f, c, org, logdate, ticket):
    return f'''MEMORANDUM
TO: {org}
FROM: Hydrologic Data Unit
DATE: {logdate}
SUBJECT: Requested hydrologic data

Station identifier: {f['station_id']}
Parameter requested: {c['parameter']}
Unit of measure: {c['unit']}
Period start: {f['period_start']}
Period end: {f['period_end']}
Readings: {f['readings_str']}
Customer category: {c['recipient']}
'''

def t5(f, c, org, logdate, ticket):
    return f'''DATA DELIVERY MANIFEST
Manifest ID: DM-{ticket}
Station: {f['station_id']}
Variable: {c['parameter']}
Units: {c['unit']}
From: {f['period_start']}
To: {f['period_end']}
Series: {f['readings_str']}
Recipient: {org} ({c['recipient']})
'''

def t6(f, c, org, logdate, ticket):
    return f'''WORK ORDER PACKET
WO-{ticket}
Site: {f['station_id']}
Task: collect {c['parameter']}
Unit: {c['unit']}
Window: {f['period_start']} to {f['period_end']}
Measurements: {f['readings_str']}
Customer: {org} ({c['recipient']})
'''

def t7(f, c, org, logdate, ticket):
    return f'''SERVICE TICKET
Ticket: {ticket}
Opened: {logdate}
Site: {f['station_id']}
Item requested: {c['parameter']}
Measure: {c['unit']}
Service period: {f['period_start']} through {f['period_end']}
Recorded series: {f['readings_str']}
Customer: {org} ({c['recipient']})
'''

def t8(f, c, org, logdate, ticket):
    return f'''DELIVERY LOG
Route: R-{ticket}
Stop 1: Station {f['station_id']}
Requested item: {c['parameter']}
Unit: {c['unit']}
Service dates: {f['period_start']} through {f['period_end']}
Delivered values: {f['readings_str']}
Customer: {org}, {c['recipient']}
'''

def t9(f, c, org, logdate, ticket):
    return f'''CONTRACTOR DATA REQUEST — TICKET {ticket}
Vendor: {org}
Station: {f['station_id']}
Need: {c['parameter']}
Measure: {c['unit']}
Period: {f['period_start']} to {f['period_end']}
Figures: {f['readings_str']}
Billed to: {c['recipient']}
'''

TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    n_total = args.per_task
    params = ['stage', 'discharge', 'precipitation', 'water_temperature']
    recips = ['contractor', 'government', 'public']
    param_unit = {'stage': 'ft', 'discharge': 'cfs', 'precipitation': 'in', 'water_temperature': 'degC'}
    for i in range(n_total):
        n = i
        param = params[i % len(params)]
        unit = param_unit[param]
        recip = recips[i % len(recips)]
        station = pick(seed, n, 'station', STATIONS)
        readings = make_readings(seed, n, param)
        start, end = make_dates(seed, n, readings)
        c = {
            'parameter': pick(seed, n, 'pcue', CUES[param]),
            'unit': pick(seed, n, 'ucue', UNIT_CUES[unit]),
            'recipient': pick(seed, n, 'rcue', RECIP_CUES[recip])
        }
        f = {
            'station_id': station,
            'parameter': param,
            'unit': unit,
            'period_start': start,
            'period_end': end,
            'readings': readings,
            'recipient_category': recip,
            'readings_str': ', '.join(numstr(v) for v in readings)
        }
        org = ORGS[i % len(ORGS)]
        logdate = start
        tb = int.from_bytes(dg(seed, n, 'ticket')[:4], 'big')
        ticket = str(1000 + tb % 9000)
        inp = TEMPLATES[i % len(TEMPLATES)](f, c, org, logdate, ticket)
        facts = {k: f[k] for k in ['station_id', 'parameter', 'unit', 'period_start', 'period_end', 'readings', 'recipient_category']}
        row = {'id': f'v-577-{i:02d}', 'sample_no': 577, 'input': inp, 'facts': facts}
        sys.stdout.write(json.dumps(row) + '\n')

if __name__ == '__main__':
    main()
