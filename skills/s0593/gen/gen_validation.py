import argparse
import hashlib
import json

CLAIMANTS = ['Harbor Supply Co', 'Lakeview Dairy Partners', 'Northgate Fabrication LLC', 'Cedar Ridge Clinic', 'Bluewater Logistics Inc', 'Mason and Pike Holdings', 'Orchard Lane Foods', 'Summit Tool Works', 'Riverbend Care Services', 'Kestrel Data Systems']
CITATIONS = ['Adj. Code 12-304(a)', 'Reg. 410.2', 'Policy Manual 5.2', 'Reg. 8.14', 'Adj. Code 9-118', 'Policy Manual 3.7', 'Reg. 22.5', 'Adj. Code 15-201(b)']
MEASURES = ['days from the incident to filing', 'supporting documents', 'prior claims by this claimant', 'witness statements', 'medical records', 'hours of training', 'vendor invoices', 'site inspection reports']
PRECEDENTS = ['Doe v. Lakeshore Board, 12 Adj. Dec. 55', 'Rowe v. State Fund, 9 Adj. Dec. 201', 'Park v. Valley Agency, 14 Adj. Dec. 8', 'Ellis v. Harbor Review Panel, 7 Adj. Dec. 144', 'Nash v. County Board, 11 Adj. Dec. 77', 'Ito v. Regional Office, 6 Adj. Dec. 19']
HEADERS = ['ADJUDICATION FILE COVER SHEET', 'DOCKET AND EXHIBIT INDEX', 'SETTLEMENT APPROVAL PACKET', 'HEARING OFFICER REVIEW NOTES', 'CLAIMS REGISTER EXTRACT', 'REGULATORY COMPLIANCE CHECKLIST', 'CASE FILE TRANSMITTAL MEMO', 'PRE-HEARING WORKSHEET', 'AWARD RECOMMENDATION FILE', 'COMPROMISE REVIEW SHEET']
ORDERS = [['claim', 'matter', 'amount', 'consent', 'req', 'prec'], ['matter', 'claim', 'consent', 'amount', 'prec', 'req'], ['amount', 'claim', 'req', 'matter', 'prec', 'consent'], ['consent', 'matter', 'claim', 'prec', 'amount', 'req'], ['req', 'claim', 'amount', 'consent', 'prec', 'matter'], ['prec', 'matter', 'amount', 'claim', 'consent', 'req'], ['claim', 'amount', 'matter', 'prec', 'consent', 'req'], ['matter', 'consent', 'req', 'claim', 'amount', 'prec'], ['amount', 'prec', 'claim', 'matter', 'req', 'consent'], ['consent', 'req', 'matter', 'claim', 'prec', 'amount']]

def dg(seed, n):
    return hashlib.sha256((seed + '-' + str(n)).encode()).digest()

def pk(seed, n, arr, off):
    d = dg(seed, n)
    return arr[(d[off % len(d)] + off) % len(arr)]

def money(x):
    return '${:,}'.format(x)

def reqs_for(seed, i, d):
    out = []
    count = 2 + (d[3] % 3)
    for j in range(count):
        kind = ['deadline_days', 'minimum_count', 'maximum_count'][(i + j) % 3]
        measure = MEASURES[(i * 2 + j) % len(MEASURES)]
        citation = CITATIONS[(i + j * 2) % len(CITATIONS)]
        limit = 30 + ((d[4] + j * 17 + i * 11) % 200)
        record = 10 + ((d[5] + j * 23 + i * 7) % 220)
        out.append({'citation': citation, 'measure': measure, 'kind': kind, 'limit': limit, 'record': record})
    return out

def precs_for(seed, i, d):
    out = []
    count = 1 + (d[6] % 2)
    for j in range(count):
        citation = PRECEDENTS[(i + j) % len(PRECEDENTS)]
        holding = 'allowed' if (i + j) % 2 == 0 else 'denied'
        comparison = 'same_facts' if (i + j) % 3 == 0 else 'distinguishable'
        out.append({'citation': citation, 'holding': holding, 'comparison': comparison})
    return out

def kind_cue(kind, i, j):
    if kind == 'deadline_days':
        return 'must be filed within' if (i + j) % 2 == 0 else 'days after'
    if kind == 'minimum_count':
        return 'at least' if (i + j) % 2 == 0 else 'minimum of'
    return 'no more than' if (i + j) % 2 == 0 else 'may not exceed'

def matter_cue(matter, i):
    if matter == 'benefit_claim':
        return 'claim for benefits' if i % 2 == 0 else 'request for award'
    return 'proposed compromise settlement' if i % 2 == 0 else 'offer in compromise'

def consent_cue(consent, i):
    if consent == 'yes':
        return 'signed consent on file' if i % 2 == 0 else 'consent signed'
    return 'no signed consent' if i % 2 == 0 else 'consent not on file'

def holding_cue(h, i, j):
    if h == 'allowed':
        return 'claim allowed' if (i + j) % 2 == 0 else 'benefits awarded'
    return 'claim denied' if (i + j) % 2 == 0 else 'benefits denied'

def comp_cue(c, i, j):
    if c == 'same_facts':
        return 'same material facts' if (i + j) % 2 == 0 else 'on all fours'
    return 'distinguishable' if (i + j) % 2 == 0 else 'different material facts'

def render(i, facts, header, order):
    sep = chr(10)
    blocks = {}
    blocks['claim'] = 'This matter is docketed as ' + facts['claim_number'] + ' on behalf of ' + facts['claimant'] + '.'
    blocks['matter'] = 'The filing is a ' + matter_cue(facts['matter_type'], i) + ' before the office.'
    blocks['amount'] = 'The amount placed at issue is ' + money(facts['amount_at_issue']) + '. The governing cap is ' + money(facts['award_cap']) + ', and the policy floor is ' + str(facts['floor_percent']) + '% of that cap.'
    blocks['consent'] = 'The file reflects ' + consent_cue(facts['consent_on_file'], i) + '.'
    rlines = ['Requirements']
    for j, r in enumerate(facts['requirements']):
        rlines.append('- ' + r['citation'] + ' supplies the test for ' + r['measure'] + ': the rule says ' + kind_cue(r['kind'], i, j) + ' ' + str(r['limit']) + ', while this file records ' + str(r['record']) + '.')
    blocks['req'] = sep.join(rlines)
    plines = ['Precedents']
    for j, p in enumerate(facts['precedents']):
        plines.append('- ' + p['citation'] + ' is cited; there the ' + holding_cue(p['holding'], i, j) + ', and the file treats the precedent as ' + comp_cue(p['comparison'], i, j) + '.')
    blocks['prec'] = sep.join(plines)
    lines = [header]
    for key in order:
        lines.append(blocks[key])
    return sep.join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    sample_no = 593
    for i in range(args.per_task):
        d = dg(args.seed, i)
        matter = 'benefit_claim' if i % 2 == 0 else 'compromise_settlement'
        claimant = pk(args.seed, i, CLAIMANTS, 0)
        if matter == 'benefit_claim':
            claim_number = 'CL-2026-' + str(10000 + (d[1] * 97 + i * 131) % 90000)
        else:
            claim_number = 'SET-2026-' + str(10000 + (d[1] * 89 + i * 149) % 90000)
        if matter == 'benefit_claim':
            amount = 12000 + (d[2] * 37 + i * 211) % 50000
        else:
            amount = 18000 + (d[2] * 41 + i * 173) % 60000
        cap = 10000 + ((d[7] * 13 + i * 97) % 90) * 100
        floor = [50, 60, 65, 70, 75, 80][(d[8] + i) % 6]
        consent = 'yes' if (i + d[9]) % 2 == 0 else 'no'
        reqs = reqs_for(args.seed, i, d)
        precs = precs_for(args.seed, i, d)
        facts = {'claim_number': claim_number, 'claimant': claimant, 'matter_type': matter, 'amount_at_issue': amount, 'award_cap': cap, 'floor_percent': floor, 'consent_on_file': consent, 'requirements': reqs, 'precedents': precs}
        header = HEADERS[i % len(HEADERS)]
        order = ORDERS[i % len(ORDERS)]
        text = render(i, facts, header, order)
        row = {'id': 'v-s' + str(sample_no) + '-' + str(i).zfill(2), 'sample_no': sample_no, 'input': text, 'facts': facts}
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
