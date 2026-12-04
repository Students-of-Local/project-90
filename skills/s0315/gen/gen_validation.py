import argparse
import hashlib
import json
import sys

SAMPLE_NO = 315
NL = chr(10)
TAB = chr(9)

NAMES = [
    'Atlas Billing Adapter',
    'Ledger Reconciliation Job',
    'Inventory Sync Module',
    'Warehouse Dashboard',
    'API Test Report',
    'User Training Guide',
    'Harbor Billing Portal',
    'Release Notes',
    'Claims Intake Service',
    'Route Optimization Engine',
    'Compliance Archive Export',
    'Mobile Check-in Flow',
    'Partner Onboarding Kit',
    'Data Retention Policy',
    'Alert Routing Rules',
    'Invoice Matching Service',
    'Catalog Search Index',
    'Audit Trail Viewer',
    'Payment Retry Worker',
    'Notification Template Pack',
    'Access Review Script',
    'Migration Runbook',
    'Telemetry Collector',
    'Sandbox Provisioner',
    'Contract Renewal Notice',
    'Shipment Label Service',
    'Refund Approval Queue',
    'Tax Rate Table',
    'Identity Bridge',
    'Reporting Cube'
]

PROJECTS = [
    'Northwind Program',
    'Cedar Platform',
    'Harbor Modernization',
    'Atlas Release',
    'Lumen Initiative',
    'Orchard Upgrade',
    'Beacon Rollout',
    'Slate Migration',
    'Meadow Project',
    'Quarry Program'
]

MIN_CHOICES = [95, 90, 92.5, 96, 97.5, 98, 94, 91.5, 93, 95.5]
MAX_CHOICES = [2, 0, 1, 3, 0, 1, 2, 0, 3, 1]

CUES = {
    'approved': ['Approved', 'Signed off'],
    'conditional': ['Conditionally approved', 'Approved with conditions'],
    'pending': ['Pending', 'In review', 'Awaiting review'],
    'rejected': ['Rejected', 'Returned for rework']
}

def digest(seed, n, *parts):
    raw = f'{seed}-{n}-' + '-'.join(str(p) for p in parts)
    return hashlib.sha256(raw.encode()).digest()

def fmt(x):
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)

def render(t, data):
    p = data['project']
    mn = fmt(data['min'])
    mx = str(data['max'])
    ds = data['dels']
    if t == 0:
        lines = ['Quality gate review packet', f'Project: {p}', f'Acceptance standard: pass rate at least {mn}%, open defects no more than {mx}.', 'Deliverable register:']
        for x in ds:
            nm = x['name']
            ph = x['phrase']
            pr = fmt(x['pass_rate'])
            od = x['open_defects']
            lines.append(f'- {nm} - {ph} - pass {pr}% - open defects {od}')
        return NL.join(lines)
    if t == 1:
        lines = ['Release readiness memo', 'To: Change Control Board', f'Re: {p}', f'The gate requires a minimum test pass rate of {mn}% and no more than {mx} open defects.', '', 'Deliverables under review:']
        for j, x in enumerate(ds):
            nm = x['name']
            ph = x['phrase']
            pr = fmt(x['pass_rate'])
            od = x['open_defects']
            lines.append(f'{j + 1}. {nm}: {ph}; test pass {pr}%; open defects {od}.')
        return NL.join(lines)
    if t == 2:
        lines = ['QA sign-off log - ' + p, f'Quality bar: {mn}% pass, {mx} open defects allowed.', '']
        for x in ds:
            nm = x['name']
            ph = x['phrase']
            pr = fmt(x['pass_rate'])
            od = x['open_defects']
            lines.append(f'* {nm} | defects {od} | {ph} | pass {pr}%')
        return NL.join(lines)
    if t == 3:
        lines = ['Vendor acceptance schedule', f'Contract quality standard: minimum {mn}% pass rate; maximum {mx} open defects.', 'Schedule cells:']
        for x in ds:
            nm = x['name']
            ph = x['phrase']
            pr = fmt(x['pass_rate'])
            od = x['open_defects']
            lines.append(f'{nm}{TAB}{ph}{TAB}{pr}%{TAB}{od}')
        return NL.join(lines)
    if t == 4:
        lines = ['Sprint deliverable tracker', f'Sprint goal: ship only items meeting {mn}% pass and at most {mx} defects.', '']
        for x in ds:
            nm = x['name']
            ph = x['phrase']
            pr = fmt(x['pass_rate'])
            od = x['open_defects']
            lines.append(f'{nm} - status {ph} - {pr}% pass - {od} defects open')
        return NL.join(lines)
    if t == 5:
        lines = ['Project closure checklist', f'Closure criterion: {mn}% minimum pass rate and {mx} maximum open defects.', '']
        for x in ds:
            nm = x['name']
            ph = x['phrase']
            pr = fmt(x['pass_rate'])
            od = x['open_defects']
            lines.append(f'[ ] {nm} ({ph}) pass {pr}% open {od}')
        return NL.join(lines)
    if t == 6:
        lines = ['Build verification report', f'Build gate: {mn}% pass required, {mx} open defects permitted.', '']
        for j, x in enumerate(ds):
            nm = x['name']
            ph = x['phrase']
            pr = fmt(x['pass_rate'])
            od = x['open_defects']
            lines.append(f'{j + 1}. {nm} :: {ph} :: {pr}% :: {od} open')
        return NL.join(lines)
    if t == 7:
        lines = ['Change control board minutes', f'Item {p}. The board will submit only deliverables with at least {mn}% pass and no more than {mx} open defects.', '']
        for x in ds:
            nm = x['name']
            ph = x['phrase']
            pr = fmt(x['pass_rate'])
            od = x['open_defects']
            lines.append(f'Motion record: {nm} - {ph} - pass {pr}% - open defects {od}')
        return NL.join(lines)
    if t == 8:
        lines = ['Supplier delivery log', f'Acceptance terms: {mn}% pass rate floor, {mx} open defect ceiling.', '']
        for x in ds:
            nm = x['name']
            ph = x['phrase']
            pr = fmt(x['pass_rate'])
            od = x['open_defects']
            lines.append(f'{nm} | {pr}% | {ph} | {od}')
        return NL.join(lines)
    lines = ['Portfolio gate worksheet', f'Program: {p}', f'Rule: submit when pass >= {mn}% and open <= {mx} and review is approved.', '']
    for x in ds:
        nm = x['name']
        ph = x['phrase']
        pr = fmt(x['pass_rate'])
        od = x['open_defects']
        lines.append(f'{nm} >> {ph} >> {pr}% >> {od}')
    return NL.join(lines)

def make_row(seed, n):
    d = digest(seed, n)
    min_val = MIN_CHOICES[n % len(MIN_CHOICES)]
    max_val = MAX_CHOICES[n % len(MAX_CHOICES)]
    count = 3 + (n % 2)
    start = (d[0] + n * 5) % len(NAMES)
    names = []
    i = start
    for _ in range(len(NAMES) * 2):
        nm = NAMES[i % len(NAMES)]
        if nm not in names:
            names.append(nm)
        if len(names) == count:
            break
        i += 1
    cycle = ['approved', 'conditional', 'pending', 'rejected']
    statuses = [cycle[(n + j) % 4] for j in range(count)]
    if 'approved' not in statuses:
        statuses[0] = 'approved'
    if all(s == 'approved' for s in statuses):
        statuses[-1] = 'conditional'
    phrases = []
    for j, s in enumerate(statuses):
        opts = CUES[s]
        phrases.append(opts[(d[j + 1] + j) % len(opts)])
    offsets = [2.5, 1.0, 0.0, -1.8, 3.2, -0.6]
    pat = [max_val, max_val + 1, max_val - 1 if max_val > 0 else 0, max_val + 2, 0, max_val]
    dels = []
    for j in range(count):
        rate = round(min_val + offsets[(n + j) % len(offsets)], 1)
        if rate < 0:
            rate = 0.0
        defects = pat[(n + j) % len(pat)]
        dels.append({'name': names[j], 'review_status': statuses[j], 'pass_rate': rate, 'open_defects': defects, 'phrase': phrases[j]})
    ok = False
    for x in dels:
        if x['review_status'] == 'approved' and x['pass_rate'] >= min_val and x['open_defects'] <= max_val:
            ok = True
    if not ok:
        x = dels[0]
        x['review_status'] = 'approved'
        x['phrase'] = 'Approved'
        x['pass_rate'] = max(x['pass_rate'], min_val)
        x['open_defects'] = min(x['open_defects'], max_val)
    bad = False
    for x in dels:
        if not (x['review_status'] == 'approved' and x['pass_rate'] >= min_val and x['open_defects'] <= max_val):
            bad = True
    if not bad:
        x = dels[-1]
        x['review_status'] = 'conditional'
        x['phrase'] = 'Conditionally approved'
        x['pass_rate'] = min_val - 1.0
        x['open_defects'] = max_val
    project = PROJECTS[(d[2] + n) % len(PROJECTS)]
    data = {'project': project, 'min': min_val, 'max': max_val, 'dels': dels}
    text = render(n % 10, data)
    facts = {
        'min_pass_rate': min_val,
        'max_open_defects': max_val,
        'deliverables': [
            {
                'name': x['name'],
                'review_status': x['review_status'],
                'pass_rate': x['pass_rate'],
                'open_defects': x['open_defects']
            }
            for x in dels
        ]
    }
    row = {
        'id': 'v-' + d[:6].hex() + f'-{n:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts
    }
    return row

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        sys.stdout.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + NL)

if __name__ == '__main__':
    main()
