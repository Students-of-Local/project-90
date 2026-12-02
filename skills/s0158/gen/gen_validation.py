import argparse
import hashlib
import json

def digest(seed, i):
    return hashlib.sha256(f'{seed}-{i}'.encode()).digest()

def pick(seq, b, off=0):
    return seq[b[off] % len(seq)]

def cue_for(event, b, off):
    cues = {
        'delivered': ['delivered', 'signed for'],
        'in_transit': ['in transit', 'departed', 'en route'],
        'exception': ['exception', 'damaged', 'lost', 'refused']
    }
    return pick(cues[event], b, off)

def row_text(r):
    sid = r['shipment_id']
    cue = r['cue']
    age = r['age_days']
    return f'{sid} {cue}, {age} days since event'

def table_text(recs):
    parts = []
    for r in recs:
        age = r['age_days']
        sid = r['shipment_id']
        cue = r['cue']
        parts.append(f'{age} | {sid} | {cue}')
    return ' | '.join(parts)

def t0(min_days, recs, b, i):
    rows = '; '.join(row_text(r) for r in recs)
    return f'Corporate retention schedule CS-7, section 4.2: records enter extended retention at {min_days} days. Bay 3 dispatch log for 2024-03-{10+i:02d}: {rows}.'

def t1(min_days, recs, b, i):
    rows = '; '.join(row_text(r) for r in recs)
    return f'Warehouse receiving sheet, 2024-04-{11+i:02d}. {rows}. Footnote: the corporate policy sets extended retention minimum age at {min_days} days.'

def t2(min_days, recs, b, i):
    rows = '; '.join(row_text(r) for r in recs)
    return f'MEMO: Logistics record maintenance. Policy reference LR-12 states that extended retention applies from {min_days} days after the logged event. Attached carrier status extract: {rows}.'

def t3(min_days, recs, b, i):
    return f'Freight audit worksheet 2024-05-{12+i:02d}. Columns: age, shipment, status. {table_text(recs)}. Policy note: minimum age for extended retention is {min_days} days.'

def t4(min_days, recs, b, i):
    rows = '; '.join(row_text(r) for r in recs)
    return f'From: dock office. Subject: weekly shipment file. The corporate schedule requires extended retention once a record reaches {min_days} days. Entries: {rows}.'

def t5(min_days, recs, b, i):
    rows = '; '.join(row_text(r) for r in recs)
    return f'Outbound register 2024-06-{13+i:02d}. {rows}. Retention rule printed on reverse: extended retention minimum age {min_days} days.'

def t6(min_days, recs, b, i):
    rows = '; '.join(row_text(r) for r in recs)
    return f'Exception and delivery log 2024-07-{14+i:02d}. {rows}. Records are retained under policy threshold of {min_days} days for extended retention.'

def t7(min_days, recs, b, i):
    return f'Sheet: shipment_status. Policy cell B2: extended retention begins at {min_days} days. Rows: {table_text(recs)}.'

def t8(min_days, recs, b, i):
    rows = '; '.join(row_text(r) for r in recs)
    return f'Vendor packet 2024-08-{15+i:02d}, tab 2. Corporate records policy: extended retention minimum age is {min_days} days. Shipment lines: {rows}.'

def t9(min_days, recs, b, i):
    rows = '; '.join(row_text(r) for r in recs)
    return f'Transcribed dock notes 2024-09-{16+i:02d}. {rows}. Margin note: policy extended retention starts at {min_days} days.'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    events = ['delivered', 'in_transit', 'exception', 'delivered', 'exception', 'in_transit', 'delivered', 'in_transit', 'exception', 'delivered']
    templates = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]
    for i in range(n):
        b = digest(args.seed, i)
        min_days = 180 + (b[0] % 10) * 15
        recs = []
        base = 4100 + i * 17
        for j in range(3):
            event = events[(i + j) % len(events)]
            age = [min_days - 30, min_days, min_days + 45][j]
            sid = f'SHP-{base + j}'
            cue = cue_for(event, b, j + 1)
            recs.append({'shipment_id': sid, 'event': event, 'age_days': age, 'cue': cue})
        text = templates[i % len(templates)](min_days, recs, b, i)
        facts = {
            'policy': {'extended_retention_min_days': min_days},
            'records': [
                {'shipment_id': r['shipment_id'], 'event': r['event'], 'age_days': r['age_days']}
                for r in recs
            ]
        }
        row = {'id': f'v-158-{i:02d}', 'sample_no': 158, 'input': text, 'facts': facts}
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
