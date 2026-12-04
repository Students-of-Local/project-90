import argparse
import hashlib
import json
import sys

STATUSES = ['meets', 'below', 'exceeds']
CUES = {
    'meets': ['equal to the minimum', 'at the minimum', 'meets minimum'],
    'below': ['below minimum', 'shortfall', 'under the minimum'],
    'exceeds': ['above minimum', 'exceeds minimum', 'surplus']
}
COMP_CUES = {
    'in_compliance': ['in compliance', 'covenant met'],
    'out_of_compliance': ['out of compliance', 'covenant breach']
}

def money(n):
    if n < 0:
        return f'-{abs(n):,}'
    return f'${n:,}'

def cue_for(status, d, n, salt):
    arr = CUES[status]
    return arr[(d[salt] + n) % len(arr)]

def make_facts(seed, n):
    d = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    entities = ['Harbor Supply Co', 'Northgate Fabrication LLC', 'Cedar Ridge Health Partners', 'Bluewater Logistics Inc', 'Maple Street Foods', 'Ironwood Manufacturing', 'Lakeshore Property Group', 'Summit Ridge Utilities', 'Pinecrest Medical Center', 'Redstone Materials Co']
    periods = ['FY2025 Q3', 'FY2026 Q1', 'FY2025 Q4', 'FY2026 Q2', 'FY2024 Q4', 'FY2026 Q3', 'FY2025 Q2', 'FY2024 Q3', 'FY2026 Q4', 'FY2025 Q1']
    names = ['Operating Reserve', 'Debt Service Reserve', 'Capital Reserve', 'Maintenance Reserve', 'Insurance Reserve', 'Pension Reserve', 'Contingency Reserve', 'Equipment Reserve']
    entity = entities[d[0] % len(entities)]
    period = periods[d[1] % len(periods)]
    count = 2 + (d[2] % 2)
    reserves = []
    cues = []
    for j in range(count):
        name = names[(d[3] + j * 3) % len(names)]
        status = STATUSES[(n + d[4 + j] + j) % 3]
        minv = 50000 + ((d[5 + j] + n * 7 + j * 13) % 20) * 5000
        if status == 'meets':
            bal = minv
        elif status == 'below':
            bal = minv - (5000 + ((d[6 + j] + n) % 10) * 1000)
            if bal < 1000:
                bal = 1000
        else:
            bal = minv + (5000 + ((d[7 + j] + n) % 10) * 1000)
        reserves.append({'name': name, 'balance': bal, 'required_minimum': minv, 'status': status})
        cues.append(cue_for(status, d, n, 20 + j))
    floor = 100000 + ((d[8] + n * 3) % 15) * 5000
    comp = 'in_compliance' if (n + d[9]) % 2 == 0 else 'out_of_compliance'
    if comp == 'in_compliance':
        net = floor + 5000 + ((d[10] + n) % 10) * 1000
    else:
        net = floor - (5000 + ((d[10] + n) % 10) * 1000)
        if d[11] % 4 == 0:
            net = -(1000 + (d[12] % 20) * 500)
    comp_cue = COMP_CUES[comp][(d[13] + n) % 2]
    facts = {
        'entity': entity,
        'period': period,
        'reserves': reserves,
        'cash_flow': {
            'net_operating': net,
            'compliance_floor': floor,
            'compliance': comp
        }
    }
    return facts, cues, comp_cue, d

def t1(f, cues, cc):
    entity = f['entity']
    period = f['period']
    cf = f['cash_flow']
    lines = ['TREASURY COMPLIANCE PACKET', f'Entity: {entity}', f'Reporting period: {period}', '', 'RESERVE SCHEDULE', 'Fund | Balance | Regulatory minimum | Category']
    for r, c in zip(f['reserves'], cues):
        name = r['name']
        bal = r['balance']
        mn = r['required_minimum']
        lines.append(f'{name} | {money(bal)} | {money(mn)} | {c}')
    net = cf['net_operating']
    fl = cf['compliance_floor']
    lines += ['', 'COVENANT CERTIFICATE', f'Net operating cash flow: {money(net)}', f'Covenant floor: {money(fl)}', f'Result: {cc}']
    return '\n'.join(lines)

def t2(f, cues, cc):
    entity = f['entity']
    period = f['period']
    cf = f['cash_flow']
    lines = ['MEMORANDUM', 'To: Audit Committee', 'From: Controller Office', f'Re: {entity} reserve and cash-flow review for {period}', '', 'The reserve schedule reports the following monitored funds:']
    for r, c in zip(f['reserves'], cues):
        name = r['name']
        bal = r['balance']
        mn = r['required_minimum']
        lines.append(f'- {name}: balance {money(bal)}, required minimum {money(mn)}, {c}.')
    net = cf['net_operating']
    fl = cf['compliance_floor']
    lines.append(f'Cash-flow covenant: net operating cash flow {money(net)} versus floor {money(fl)}; {cc}.')
    return '\n'.join(lines)

def t3(f, cues, cc):
    entity = f['entity']
    period = f['period']
    cf = f['cash_flow']
    net = cf['net_operating']
    fl = cf['compliance_floor']
    lines = ['BANK COVENANT REPORT', f'Borrower: {entity}', f'Period: {period}', '', 'Section 1 - Cash flow', f'Net operating cash flow ... {money(net)}', f'Minimum required ... {money(fl)}', f'Compliance determination: {cc}', '', 'Section 2 - Reserve levels']
    for r, c in zip(f['reserves'], cues):
        name = r['name']
        bal = r['balance']
        mn = r['required_minimum']
        lines.append(f'{name} - balance ... {money(bal)}; minimum ... {money(mn)}; status ... {c}')
    return '\n'.join(lines)

def t4(f, cues, cc):
    entity = f['entity']
    period = f['period']
    cf = f['cash_flow']
    lines = ['APPROPRIATION AND RESERVE LEDGER', f'{period} | {entity}', '', 'Account | Fund | Balance | Required minimum | Note']
    for i, (r, c) in enumerate(zip(f['reserves'], cues)):
        name = r['name']
        bal = r['balance']
        mn = r['required_minimum']
        lines.append(f'{i + 1} | {name} | {money(bal)} | {money(mn)} | {c}')
    net = cf['net_operating']
    fl = cf['compliance_floor']
    lines += ['', 'CASH FLOW RECONCILIATION', f'Operating receipts less disbursements: {money(net)}', f'Covenant threshold: {money(fl)}', f'Certificate: {cc}']
    return '\n'.join(lines)

def t5(f, cues, cc):
    entity = f['entity']
    period = f['period']
    cf = f['cash_flow']
    lines = ['DATA EXTRACT - TREASURY MONITORING', f'entity={entity}', f'period={period}', 'reserve_code|reserve_name|balance|required_minimum|status_note']
    for i, (r, c) in enumerate(zip(f['reserves'], cues)):
        name = r['name']
        bal = r['balance']
        mn = r['required_minimum']
        lines.append(f'R{i + 1}|{name}|{money(bal)}|{money(mn)}|{c}')
    net = cf['net_operating']
    fl = cf['compliance_floor']
    lines += ['CODEBOOK', 'status_note values: equal to the minimum / at the minimum / meets minimum; below minimum / shortfall / under the minimum; above minimum / exceeds minimum / surplus', f'cash_flow_net_operating={money(net)}', f'cash_flow_compliance_floor={money(fl)}', f'cash_flow_compliance_note={cc}']
    return '\n'.join(lines)

def t6(f, cues, cc):
    entity = f['entity']
    period = f['period']
    cf = f['cash_flow']
    lines = ['BOARD RESOLUTION 2026-14', f'Entity: {entity}', f'Period: {period}', '', 'RESOLVED that the following reserve funds be monitored:']
    for r, c in zip(f['reserves'], cues):
        name = r['name']
        bal = r['balance']
        mn = r['required_minimum']
        lines.append(f'{name} with balance {money(bal)} and required minimum {money(mn)} is {c}.')
    net = cf['net_operating']
    fl = cf['compliance_floor']
    lines.append(f'The Treasurer reported net operating cash flow of {money(net)} against a covenant floor of {money(fl)}; the report is {cc}.')
    return '\n'.join(lines)

def t7(f, cues, cc):
    entity = f['entity']
    period = f['period']
    cf = f['cash_flow']
    lines = ['REGULATORY FILING - TREASURY SCHEDULE', f'Filer: {entity}', f'Reporting period: {period}', '', 'Item 4. Reserve funds']
    for r, c in zip(f['reserves'], cues):
        name = r['name']
        bal = r['balance']
        mn = r['required_minimum']
        lines.append(f'{name}: {money(bal)} reported; {money(mn)} required; {c}.')
    net = cf['net_operating']
    fl = cf['compliance_floor']
    lines += ['', 'Item 5. Liquidity covenant', f'Net operating cash flow {money(net)}; required minimum {money(fl)}; {cc}.']
    return '\n'.join(lines)

def t8(f, cues, cc):
    entity = f['entity']
    period = f['period']
    cf = f['cash_flow']
    lines = ['CONTROLLER MONTHLY COMPLIANCE CHECKLIST', f'Entity: {entity}', f'Period: {period}', '']
    for r, c in zip(f['reserves'], cues):
        name = r['name']
        bal = r['balance']
        mn = r['required_minimum']
        lines.append(f'[ ] {name} - balance {money(bal)} - minimum {money(mn)} - {c}')
    net = cf['net_operating']
    fl = cf['compliance_floor']
    lines.append(f'[ ] Cash flow - net operating {money(net)} - floor {money(fl)} - {cc}')
    return '\n'.join(lines)

def t9(f, cues, cc):
    entity = f['entity']
    period = f['period']
    cf = f['cash_flow']
    lines = ['AUDIT WORKPAPER WP-88', f'Client: {entity}', f'Period: {period}', '', 'Reserve testing:']
    for r, c in zip(f['reserves'], cues):
        name = r['name']
        bal = r['balance']
        mn = r['required_minimum']
        lines.append(f'{name} | {money(bal)} | {money(mn)} | {c}')
    net = cf['net_operating']
    fl = cf['compliance_floor']
    lines += ['', 'Cash-flow covenant testing:', f'Net operating {money(net)} | Floor {money(fl)} | {cc}']
    return '\n'.join(lines)

def t10(f, cues, cc):
    entity = f['entity']
    period = f['period']
    cf = f['cash_flow']
    lines = ['From: Treasury Operations', 'To: Legal and Regulatory Compliance', f'Subject: {entity} {period} monitoring package', '', f'Attached are the reserve levels and cash-flow certificate for {period}.', 'Reserve levels:']
    for r, c in zip(f['reserves'], cues):
        name = r['name']
        bal = r['balance']
        mn = r['required_minimum']
        lines.append(f'{name} shows {money(bal)} against a required minimum of {money(mn)}; {c}.')
    net = cf['net_operating']
    fl = cf['compliance_floor']
    lines.append(f'Cash flow: net operating {money(net)}, covenant floor {money(fl)}, {cc}.')
    return '\n'.join(lines)

TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    nrows = args.per_task
    for n in range(nrows):
        facts, cues, cc, d = make_facts(args.seed, n)
        idx = (n + d[11]) % len(TEMPLATES)
        inp = TEMPLATES[idx](facts, cues, cc)
        row = {'id': f'v-{n:02d}-{d.hex()[:8]}', 'sample_no': 88, 'input': inp, 'facts': facts}
        sys.stdout.write(json.dumps(row, separators=(',', ':')) + '\n')

if __name__ == '__main__':
    main()
