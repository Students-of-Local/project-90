import argparse
import hashlib
import json
import sys

def digest(seed, n, *parts):
    raw = f'{seed}-{n}-' + '-'.join(str(p) for p in parts)
    return hashlib.sha256(raw.encode()).digest()

def shuffled(seq, d):
    out = list(seq)
    for i in range(len(out)-1, 0, -1):
        j = d[i % len(d)] % (i+1)
        out[i], out[j] = out[j], out[i]
    return out

NAMES = ['Site Payments', 'Lab Services', 'Participant Stipends', 'Equipment', 'Travel', 'Data Management', 'Regulatory Fees', 'Shipping', 'Training', 'Analysis', 'Recruitment', 'Materials']
PREFIXES = ['PRT', 'GRT', 'STU', 'CLN', 'RES', 'TRN']
CURRENCIES = ['USD', 'EUR', 'GBP', 'CAD']
CUES = {'within': ['on budget', 'within budget', 'as planned'], 'over': ['overrun', 'over budget', 'exceeded'], 'under': ['underspent', 'under budget', 'savings']}
STATUS_PATTERNS = [['under', 'within'], ['over', 'under'], ['within', 'over'], ['under', 'over', 'within'], ['over', 'within', 'under'], ['within', 'under', 'over'], ['under', 'within', 'over'], ['over', 'under', 'within'], ['within', 'over', 'under'], ['under', 'over']]

def t1(d):
    sid = d['study_id']
    cur = d['currency']
    lines = ['MEMORANDUM', 'To: Grants Office', 'From: Clinical Research Coordinator', f'Re: Budget packet {sid}', f'Currency: {cur}', 'The approved budget and ledger totals for the current reporting period are summarized below.', 'Category | Approved | Disbursed | Note']
    for c in d['categories']:
        name = c['name']
        b = c['budgeted']
        x = c['disbursed']
        p = c['phrase']
        lines.append(f'{name} | {b:,} | {x:,} | {p}')
    lines.append('Prepared for reconciliation.')
    return '\n'.join(lines)

def t2(d):
    sid = d['study_id']
    cur = d['currency']
    lines = [f'From: coordinator@{sid.lower()}.example', f'Subject: {sid} disbursement review ({cur})', 'Hi team,', 'I pulled the category lines from the budget workbook. The figures below are the approved amounts and the totals posted in the ledger.', '']
    for c in d['categories']:
        name = c['name']
        b = c['budgeted']
        x = c['disbursed']
        p = c['phrase']
        lines.append(f'- {name}: approved {b:,}; posted {x:,}; {p}.')
    lines += ['', 'Please use these for the management meeting.', 'Thanks,', 'Clinical Research Coordinator']
    return '\n'.join(lines)

def t3(d):
    sid = d['study_id']
    cur = d['currency']
    lines = ['Budget workbook extract', f'Study: {sid}', f'Currency code: {cur}', 'Row | Category | Approved | Posted | Flag']
    for i, c in enumerate(d['categories']):
        name = c['name']
        b = c['budgeted']
        x = c['disbursed']
        p = c['phrase']
        lines.append(f'{i+1} | {name} | {b:,} | {x:,} | {p}')
    lines.append('Totals carried to summary.')
    return '\n'.join(lines)

def t4(d):
    sid = d['study_id']
    cur = d['currency']
    lines = [f'{sid} - {cur} budget reconciliation packet', 'Invoice register attached to grant file.', '']
    for j, c in enumerate(d['categories']):
        name = c['name']
        b = c['budgeted']
        x = c['disbursed']
        p = c['phrase']
        lines.append(f'Line {j+1}: {name}. Approved {b:,}. Ledger total {x:,}. Review note: {p}.')
    lines += ['', 'Coordinator signature: ____________________']
    return '\n'.join(lines)

def t5(d):
    sid = d['study_id']
    cur = d['currency']
    lines = [f'Management log {sid}', f'Currency {cur}', '']
    for j, c in enumerate(d['categories']):
        name = c['name']
        b = c['budgeted']
        x = c['disbursed']
        p = c['phrase']
        lines.append(f'Entry {j+1}: Category {name}; budget {b:,}; disbursed {x:,}; classification {p}.')
    lines.append('Log reviewed by coordinator.')
    return '\n'.join(lines)

def t6(d):
    sid = d['study_id']
    cur = d['currency']
    lines = [f'Register for {sid} ({cur})', 'Columns: category, approved budget, disbursed to date, status', '']
    for c in d['categories']:
        name = c['name']
        b = c['budgeted']
        x = c['disbursed']
        p = c['phrase']
        lines.append(f'{name} | {b:,} | {x:,} | {p}')
    lines.append('Prepared by coordinator.')
    return '\n'.join(lines)

def t7(d):
    sid = d['study_id']
    cur = d['currency']
    lines = [f'Re: {sid} monetary disbursements', f'The {cur} budget file shows the following category positions.', '']
    for c in d['categories']:
        name = c['name']
        b = c['budgeted']
        x = c['disbursed']
        p = c['phrase']
        lines.append(f'* {name} - approved {b:,}, disbursed {x:,}; {p}.')
    lines.append('Please file with the grant record.')
    return '\n'.join(lines)

def t8(d):
    sid = d['study_id']
    cur = d['currency']
    lines = [f'Study {sid}; currency {cur}', 'Status | Disbursed | Budgeted | Category']
    for c in d['categories']:
        name = c['name']
        b = c['budgeted']
        x = c['disbursed']
        p = c['phrase']
        lines.append(f'{p} | {x:,} | {b:,} | {name}')
    lines.append('End of extract.')
    return '\n'.join(lines)

def t9(d):
    sid = d['study_id']
    cur = d['currency']
    lines = [f'Reconciliation worksheet {sid}', f'Currency: {cur}', 'For each category, the approved line and the sum of posted entries are:']
    for c in d['categories']:
        name = c['name']
        b = c['budgeted']
        x = c['disbursed']
        p = c['phrase']
        lines.append(f'{name}: approved {b:,}; posted entries total {x:,}; result {p}.')
    lines.append('Reconciled by coordinator.')
    return '\n'.join(lines)

def t10(d):
    sid = d['study_id']
    cur = d['currency']
    lines = [f'{sid} budget amendment and disbursement summary', f'Currency {cur}', 'The coordinator reviewed the following lines:']
    for c in d['categories']:
        name = c['name']
        b = c['budgeted']
        x = c['disbursed']
        p = c['phrase']
        lines.append(f'Category: {name}')
        lines.append(f'Approved: {b:,}')
        lines.append(f'Disbursed: {x:,}')
        lines.append(f'Position: {p}')
        lines.append('')
    lines.append('Amendment filed.')
    return '\n'.join(lines)

TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]

def make_row(seed, n, idx, template_idx):
    d = digest(seed, n, idx)
    prefix = PREFIXES[d[0] % len(PREFIXES)]
    num = f'{idx+1:02d}{d[1]:02d}'
    sid = f'{prefix}-{num}'
    cur = CURRENCIES[d[2] % len(CURRENCIES)]
    count = 2 + d[3] % 3
    start = d[4] % len(NAMES)
    names = [NAMES[(start+j) % len(NAMES)] for j in range(count)]
    pats = shuffled(STATUS_PATTERNS, d)
    pat = pats[idx % len(pats)]
    statuses = [pat[j % len(pat)] for j in range(count)]
    cats = []
    for j in range(count):
        status = statuses[j]
        b = 2000 + int.from_bytes(d[5+j*2:7+j*2], 'big') % 50000
        if status == 'under':
            delta = 100 + int.from_bytes(d[20+j:21+j], 'big') % max(100, b//3)
            x = max(0, b-delta)
        elif status == 'over':
            delta = 100 + int.from_bytes(d[20+j:21+j], 'big') % max(100, b//2)
            x = b + delta
        else:
            x = b
        phrase = CUES[status][d[(30+j) % len(d)] % len(CUES[status])]
        cats.append({'name': names[j], 'budgeted': b, 'disbursed': x, 'status_cue': status, 'phrase': phrase})
    data = {'study_id': sid, 'currency': cur, 'categories': cats}
    text = TEMPLATES[template_idx](data)
    facts_cats = [{'name': c['name'], 'budgeted': c['budgeted'], 'disbursed': c['disbursed'], 'status_cue': c['status_cue']} for c in cats]
    facts = {'study_id': sid, 'currency': cur, 'categories': facts_cats}
    rid = f'v-s0052-{idx:02d}-{d[31]:02x}'
    return {'id': rid, 'sample_no': 52, 'input': text, 'facts': facts}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    n = args.per_task
    perm = shuffled(list(range(len(TEMPLATES))), digest(args.seed, n, 'perm'))
    for idx in range(n):
        row = make_row(args.seed, n, idx, perm[idx % len(perm)])
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
