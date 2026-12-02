import argparse
import hashlib
import json
import sys

NAMES = [
    'Cedar Ridge Logistics Park',
    'Harborview Medical Annex',
    'Millbrook Commerce Center',
    'Northgate Fabrication Yard',
    'Willow Creek Storage Depot',
    'Eastport Cold Chain Facility',
    'Stonebridge Office Campus',
    'Redwood Terminal Warehouse',
    'Lakeshore Retail Plaza',
    'Fairmont Industrial Lot'
]
UNITS = ['mg/kg', 'ppm', 'ug/L', 'mg/L', 'ppb']
STATUS_SEQ = ['complete', 'pending', 'not_performed', 'complete', 'pending', 'not_performed', 'complete', 'pending', 'not_performed', 'complete']
REM_SEQ = ['yes', 'no', 'yes', 'no', 'yes', 'no', 'yes', 'no', 'yes', 'no']
STATUS_CUES = {
    'complete': ['assessment complete', 'completed', 'final report issued'],
    'pending': ['assessment pending', 'in progress', 'awaiting'],
    'not_performed': ['not performed', 'no assessment', 'not conducted']
}
REM_CUES = {
    'yes': ['remediation required', 'remediation is required', 'cleanup required'],
    'no': ['no remediation', 'remediation not required', 'no cleanup']
}
PREFIXES = ['PRC', 'APN', 'PID', 'LOT', 'ENV']

def digest(seed, n, salt):
    return hashlib.sha256(f'{seed}-{n}-{salt}'.encode()).digest()

def num_from_digest(d, mod):
    return int.from_bytes(d[:8], 'big') % mod

def fmt(x):
    s = f'{x:.2f}'
    if s.endswith('.00'):
        s = s[:-3]
    return s

def make_row(seed, n):
    idx = n % 10
    h = digest(seed, n, 'row')
    h2 = digest(seed, n, 'parcel')
    h3 = digest(seed, n, 'cue')
    h4 = digest(seed, n, 'rem')
    property_name = NAMES[idx]
    prefix = PREFIXES[num_from_digest(h2, len(PREFIXES))]
    parcel_id = f'{prefix}-{1000 + num_from_digest(h2, 9000)}-{10 + n}'
    unit = UNITS[idx % len(UNITS)]
    limit = round(5.0 + num_from_digest(h, 3000) / 100.0, 2)
    mode = idx % 5
    if mode == 0:
        reading = round(limit - 1.25, 2)
    elif mode == 1:
        reading = round(limit + 2.5, 2)
    elif mode == 2:
        reading = limit
    elif mode == 3:
        reading = round(-abs(limit) / 2.0, 2)
    else:
        reading = round(limit * 0.75, 2)
    status = STATUS_SEQ[idx]
    rem = REM_SEQ[idx]
    status_cue = STATUS_CUES[status][num_from_digest(h3, len(STATUS_CUES[status]))]
    rem_cue = REM_CUES[rem][num_from_digest(h4, len(REM_CUES[rem]))]
    r = fmt(reading)
    l = fmt(limit)
    p = property_name
    pid = parcel_id
    u = unit
    sc = status_cue
    rc = rem_cue
    if idx == 0:
        text = f'''PHASE I ENVIRONMENTAL SITE ASSESSMENT
Site: {p}
Parcel reference: {pid}
Laboratory data summary (Table 3):
Sample ID      Analyte       Result       Screening level
SB-14          {u}           {r}          {l}
Assessment status: {sc}
Remediation determination: {rc}'''
    elif idx == 1:
        text = f'''PROPERTY CONDITION DISCLOSURE - ENVIRONMENTAL SECTION
Property name: {p}
Parcel: {pid}
The seller's environmental consultant reported a {u} result of {r} against the applicable {u} limit of {l}. The file note reads {sc} and the closing checklist says {rc}.'''
    elif idx == 2:
        text = f'''DUE DILIGENCE PACKET - ENVIRONMENTAL COMPLIANCE REGISTER
Property: {p}
Parcel ID: {pid}
Register entry:
Ref.        Location       Measurement        Limit       Unit      Status
ENV-221     North lot      {r}                {l}         {u}       {sc}
Remediation flag: {rc}'''
    elif idx == 3:
        text = f'''SITE INSPECTION LOG
Facility: {p}
Parcel no.: {pid}
Inspector note: The {u} reading logged at the north monitoring point was {r}; the regulatory threshold in the permit is {l} {u}. {sc}. {rc}.'''
    elif idx == 4:
        text = f'''ENVIRONMENTAL QUESTIONNAIRE - RESPONSE SUMMARY
Property: {p}
Parcel: {pid}
Question 4: What is the measured concentration and limit? Response: {r} {u} measured; {l} {u} allowed.
Question 7: Assessment status? {sc}
Question 9: Is cleanup needed? {rc}'''
    elif idx == 5:
        text = f'''COUNTY ENVIRONMENTAL COMPLIANCE NOTICE
Re: {p}
Parcel identifier: {pid}
The notice records a {u} concentration of {r} and a {u} regulatory limit of {l}. It lists the assessment as {sc} and the required action as {rc}.'''
    elif idx == 6:
        text = f'''COMMERCIAL REAL ESTATE CLOSING CHECKLIST
Property: {p}
Parcel: {pid}
Environmental line items:
- Phase I ESA: {sc}
- Soil screening: {r} {u} (limit {l} {u})
- Remediation: {rc}'''
    elif idx == 7:
        text = f'''ENVIRONMENTAL CONSULTING INVOICE
Client property: {p}
Parcel reference: {pid}
Line 1  Phase I ESA update ................ {sc}
Line 2  Soil sample analysis, {u} ....... result {r}; limit {l}
Line 3  Remediation scope ................. {rc}'''
    elif idx == 8:
        text = f'''RAW SITE DATA AND CODEBOOK
property_name={p}; parcel_id={pid}
row: {r},{l},{u},{sc},{rc}
Codebook: field 1 contaminant reading, field 2 regulatory limit, field 3 unit, field 4 assessment status, field 5 remediation required.'''
    else:
        text = f'''BROKER ENVIRONMENTAL REVIEW MEMO
To: Transaction file
Property: {p}
Parcel: {pid}
The file contains a {u} measurement of {r} and a {u} limit of {l}. The assessment is recorded as {sc}; the remediation box is marked {rc}.'''
    facts = {
        'property_name': property_name,
        'parcel_id': parcel_id,
        'contaminant_reading': reading,
        'regulatory_limit': limit,
        'unit': unit,
        'assessment_status': status,
        'remediation_required': rem
    }
    return {
        'id': f'v-981-{n:02d}',
        'sample_no': 981,
        'input': text,
        'facts': facts
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        sys.stdout.write(json.dumps(row, separators=(',', ':')) + chr(10))

if __name__ == '__main__':
    main()
