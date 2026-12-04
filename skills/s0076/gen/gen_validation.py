import argparse
import hashlib
import json

NL = chr(10)

def h(seed, n, tag):
    return int(hashlib.sha256(f'{seed}-{n}-{tag}'.encode()).hexdigest(), 16)

def fmt_amount(x):
    return f'${x:,.2f}'

site_names = ['Quillon Yard', 'Alder Basin', 'Morrow Flats', 'Cinder Park', 'Vantage Row', 'Larkspur Lot', 'Ironwood Site', 'Pale Harbor', 'Sable Creek', 'Northgate Parcel', 'Copper Meadow', 'Driftwood Acre']
applicants = ['Harbor Supply Co', 'Nimbus Civil Works', 'Redstone Environmental', 'Cobalt Builders', 'Juniper Restoration', 'Atlas Groundworks', 'Pinnacle Site Services', 'Meridian Contracting', 'Orchard Groundworks', 'Stonebridge Partners', 'Vireo Environmental', 'Kestrel Partners']
fee_descs = ['Plan review', 'Inspection', 'Site monitoring', 'Waste handling', 'Traffic control', 'Erosion control', 'Final survey', 'Permit issuance', 'Environmental sampling', 'Debris disposal', 'Utility disconnect', 'Grading review']

def t1(f, n):
    site = f['project']['site_name']
    app = f['project']['applicant']
    ptype = f['permit_type']
    area = f['area_sqft']
    lines = []
    for it in f['fee_items']:
        lines.append(it['description'] + ' ......... ' + fmt_amount(it['amount_usd']))
    return ('CITY OF NORTHFIELD PERMIT INTAKE' + NL +
            'Form PX-' + str(n).zfill(3) + NL +
            'Site: ' + site + NL +
            'Applicant: ' + app + NL +
            'Scope: ' + ptype + ' of the parcel' + NL +
            'Affected area: ' + f'{area:,}' + ' sq ft' + NL +
            'Fee schedule:' + NL +
            NL.join(lines))

def t2(f, n):
    site = f['project']['site_name']
    app = f['project']['applicant']
    ptype = f['permit_type']
    area = f['area_sqft']
    lines = []
    for it in f['fee_items']:
        lines.append('- ' + it['description'] + ': ' + fmt_amount(it['amount_usd']) + ' USD')
    return ('WORK ORDER ' + str(n).zfill(4) + NL +
            'Site name: ' + site + NL +
            'Customer of record: ' + app + NL +
            'Description of work: ' + ptype + ' of the parcel' + NL +
            'Invoice lines:' + NL +
            NL.join(lines) + NL +
            'Area disturbed: ' + f'{area:,}' + ' square feet')

def t3(f, n):
    site = f['project']['site_name']
    app = f['project']['applicant']
    ptype = f['permit_type']
    area = f['area_sqft']
    lines = []
    for i, it in enumerate(f['fee_items'], 1):
        lines.append(str(i) + ' | ' + it['description'] + ' | ' + fmt_amount(it['amount_usd']))
    return ('APPROPRIATION ' + str(n).zfill(4) + NL +
            'Project site: ' + site + NL +
            'Applicant: ' + app + NL +
            'Classification: ' + ptype + NL +
            'Purchasing register:' + NL +
            'Line | Description | Amount' + NL +
            NL.join(lines) + NL +
            'Site area (sq ft): ' + f'{area:,}')

def t4(f, n):
    site = f['project']['site_name']
    app = f['project']['applicant']
    ptype = f['permit_type']
    area = f['area_sqft']
    lines = []
    for it in f['fee_items']:
        lines.append(it['description'] + ' - ' + fmt_amount(it['amount_usd']))
    date = '2024-05-1' + str(n % 10)
    return ('DELIVERY LOG ' + date + NL +
            'Site: ' + site + NL +
            'Applicant: ' + app + NL +
            'Work type: ' + ptype + NL +
            'Survey notes: affected area ' + f'{area:,}' + ' sq ft.' + NL +
            'Charges:' + NL +
            NL.join(lines))

def t5(f, n):
    site = f['project']['site_name']
    app = f['project']['applicant']
    ptype = f['permit_type']
    area = f['area_sqft']
    lines = []
    for it in f['fee_items']:
        lines.append(it['description'] + '  ' + fmt_amount(it['amount_usd']))
    return ('INVOICE ' + str(n).zfill(5) + NL +
            'Bill to: ' + app + NL +
            'Project site: ' + site + NL +
            'Scope reference: ' + ptype + NL +
            'Line items:' + NL +
            NL.join(lines) + NL +
            'Area: ' + f'{area:,}' + ' sq ft')

def t6(f, n):
    site = f['project']['site_name']
    app = f['project']['applicant']
    ptype = f['permit_type']
    area = f['area_sqft']
    lines = []
    for it in f['fee_items']:
        lines.append(it['description'] + ': ' + fmt_amount(it['amount_usd']))
    return ('PERMIT APPLICATION COVER' + NL +
            'Applicant: ' + app + NL +
            'Site name: ' + site + NL +
            'Requested action: ' + ptype + NL +
            'Schedule of charges:' + NL +
            NL.join(lines) + NL +
            'Affected area: ' + f'{area:,}' + ' sq ft')

def t7(f, n):
    site = f['project']['site_name']
    app = f['project']['applicant']
    ptype = f['permit_type']
    area = f['area_sqft']
    lines = []
    for it in f['fee_items']:
        lines.append(it['description'] + ' | ' + fmt_amount(it['amount_usd']))
    date = '2024-06-1' + str(n % 10)
    return ('VENDOR INVOICE' + NL +
            'Invoice date: ' + date + NL +
            'Site: ' + site + NL +
            'Applicant: ' + app + NL +
            'Service: ' + ptype + NL +
            'Description | Amount' + NL +
            NL.join(lines) + NL +
            'Total area: ' + f'{area:,}' + ' sq ft')

def t8(f, n):
    site = f['project']['site_name']
    app = f['project']['applicant']
    ptype = f['permit_type']
    area = f['area_sqft']
    lines = []
    for it in f['fee_items']:
        lines.append(it['description'] + ' .... ' + fmt_amount(it['amount_usd']))
    return ('SERVICE REQUEST' + NL +
            'Requestor: ' + app + NL +
            'Location: ' + site + NL +
            'Category: ' + ptype + NL +
            'Area: ' + f'{area:,}' + ' sq ft' + NL +
            'Charges:' + NL +
            NL.join(lines))

def t9(f, n):
    site = f['project']['site_name']
    app = f['project']['applicant']
    ptype = f['permit_type']
    area = f['area_sqft']
    lines = []
    for it in f['fee_items']:
        lines.append(it['description'] + '  ' + fmt_amount(it['amount_usd']))
    return ('PERMIT FEE WORKSHEET' + NL +
            'Site: ' + site + NL +
            'Applicant: ' + app + NL +
            'Permit category: ' + ptype + NL +
            'Projected area: ' + f'{area:,}' + ' sq ft' + NL +
            'Worksheet lines:' + NL +
            NL.join(lines))

def t10(f, n):
    site = f['project']['site_name']
    app = f['project']['applicant']
    ptype = f['permit_type']
    area = f['area_sqft']
    lines = []
    for it in f['fee_items']:
        lines.append(it['description'] + ' - ' + fmt_amount(it['amount_usd']))
    return ('PROJECT PACKET' + NL +
            'To: ' + app + NL +
            'Re: ' + site + NL +
            'Action: ' + ptype + NL +
            'Enclosed charges:' + NL +
            NL.join(lines) + NL +
            'Affected area: ' + f'{area:,}' + ' sq ft')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    N = args.per_task
    off_site = h(seed, 0, 'site') % len(site_names)
    off_app = h(seed, 0, 'app') % len(applicants)
    off_perm = h(seed, 0, 'perm') % 10
    perm_seq = ['demolition', 'cleanup', 'remediation', 'construction', 'demolition', 'cleanup', 'remediation', 'construction', 'demolition', 'cleanup']
    perm_seq = perm_seq[off_perm:] + perm_seq[:off_perm]
    off_t = h(seed, 0, 'tmpl') % 10
    templates = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]
    for n in range(1, N + 1):
        site = site_names[(off_site + n - 1) % len(site_names)]
        app = applicants[(off_app + n - 1) % len(applicants)]
        ptype = perm_seq[(n - 1) % 10]
        fc = 2 + h(seed, n, 'fc') % 2
        start = h(seed, n, 'fd') % len(fee_descs)
        descs = [fee_descs[(start + i * 3) % len(fee_descs)] for i in range(fc)]
        base = 75 + h(seed, n, 'amt') % 500
        amounts = [float(base + i * 37 + h(seed, n, 'amt' + str(i)) % 200) for i in range(fc)]
        area = 1200 + h(seed, n, 'area') % 8600
        facts = {
            'project': {'site_name': site, 'applicant': app},
            'permit_type': ptype,
            'fee_items': [{'description': d, 'amount_usd': a} for d, a in zip(descs, amounts)],
            'area_sqft': area
        }
        tidx = (n - 1 + off_t) % 10
        inp = templates[tidx](facts, n)
        rid = 'v-' + hashlib.sha256(f'{seed}-{n}-id'.encode()).hexdigest()[:10]
        row = {'id': rid, 'sample_no': 76, 'input': inp, 'facts': facts}
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
