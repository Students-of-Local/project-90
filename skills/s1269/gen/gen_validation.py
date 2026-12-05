import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1269

CHANGE_TYPES = [
    ('coverage_increase', ['raise the limit', 'increase coverage', 'higher limit']),
    ('coverage_decrease', ['lower the limit', 'reduce coverage', 'decrease coverage']),
    ('add_driver', ['add driver', 'add a driver', 'new driver']),
    ('remove_driver', ['remove driver', 'drop driver', 'remove a driver']),
    ('address_change', ['new address', 'moved to', 'change of address']),
    ('vehicle_change', ['replace vehicle', 'new vehicle', 'sold the vehicle']),
    ('no_change', ['no change', 'no changes needed', 'just confirming'])
]

SOURCES = [
    'letter of 2026-02-03',
    'agent memo',
    'application amendment dated 2026-03-11',
    'policyholder email of 2026-04-02',
    'underwriting worksheet UW-118',
    'endorsement request form ER-204',
    'agent letter of 2026-05-19',
    'company file note CF-77',
    'original application dated 2025-11-08',
    'service request SR-3301'
]

FIRST = ['Dana', 'Miguel', 'Priya', 'Jonas', 'Elena', 'Marcus', 'Tessa', 'Omar', 'Lena', 'Victor', 'Nadia', 'Caleb']
LAST = ['Whitfield', 'Ortega', 'Nandakumar', 'Berg', 'Petrova', 'Hale', 'Quinn', 'Rahman', 'Voss', 'Marsh', 'Ibrahim', 'Cole']
AGENTS = ['R. Calder', 'S. Nwosu', 'M. Feld', 'T. Ibarra', 'K. Sato', 'L. Brennan']

LIMITS = [100000, 150000, 200000, 250000, 300000, 500000, 75000, 400000, 125000, 350000]
DEDUCTIBLES = [250, 500, 1000, 2500, 5000]
ANNUALS = [980.00, 1180.00, 1425.50, 760.25, 2100.00, 1340.75, 890.00, 1650.40, 1120.10, 990.99]
RATES = [12.5, 8.0, -3.5, 0.0, 15.0, 5.5, -2.0, 10.0, 7.5, 0.0]

def hval(seed, i, part):
    h = hashlib.sha256((seed + '-' + str(i) + '-' + str(part)).encode()).digest()
    return int.from_bytes(h[:8], 'big')

def money(n):
    return '${:,.0f}'.format(n)

def annual(n):
    return '${:,.2f}'.format(n)

def pct(n):
    return '{:.1f}%'.format(n)

def render(kind, d):
    if kind == 0:
        return (
            'NORTHBRIDGE MUTUAL\n'
            'Date: ' + d['date'] + '\n'
            'Re: ' + d['source'] + '\n'
            'Policyholder: ' + d['insured_name'] + '\n'
            'Policy: ' + d['policy_number'] + '\n\n'
            'Dear Claims Unit,\n'
            'I am writing about my policy. The schedule currently shows a limit of ' + d['current_limit'] + ' and a deductible of ' + d['current_ded'] + '. My request is: ' + d['cue'] + '. The requested limit is ' + d['proposed_limit'] + ' with a deductible of ' + d['proposed_ded'] + '. The annual premium on file is ' + d['annual'] + '. The company file notes a rate change of ' + d['rate'] + ' for this request.\n'
            'Please review and advise.\n'
            'Sincerely,\n' + d['insured_name']
        )
    if kind == 1:
        return (
            'AGENT MEMORANDUM\n'
            'To: Policy Service Desk\n'
            'From: ' + d['agent'] + '\n'
            'Date: ' + d['date'] + '\n'
            'File: ' + d['source'] + '\n'
            'Insured: ' + d['insured_name'] + '\n'
            'Policy No.: ' + d['policy_number'] + '\n\n'
            'The insured contacted our office. Current coverage is ' + d['current_limit'] + ' per occurrence with a ' + d['current_ded'] + ' deductible. Request: ' + d['cue'] + '. Proposed coverage would be ' + d['proposed_limit'] + ' with a ' + d['proposed_ded'] + ' deductible. Current annual premium is ' + d['annual'] + '; the rate change shown in the company file is ' + d['rate'] + '.'
        )
    if kind == 2:
        return (
            'APPLICATION AMENDMENT\n'
            'Original application source: ' + d['source'] + '\n'
            'Named insured: ' + d['insured_name'] + '\n'
            'Policy identifier: ' + d['policy_number'] + '\n'
            'Date: ' + d['date'] + '\n\n'
            'The applicant has indicated: ' + d['cue'] + '.\n'
            'Existing limits: ' + d['current_limit'] + '; deductible ' + d['current_ded'] + '.\n'
            'Requested limits: ' + d['proposed_limit'] + '; deductible ' + d['proposed_ded'] + '.\n'
            'Premium currently billed: ' + d['annual'] + '. Company rate adjustment: ' + d['rate'] + '.'
        )
    if kind == 3:
        return (
            'UNDERWRITING WORKSHEET\n'
            'Worksheet ref: ' + d['source'] + '\n'
            'Policy: ' + d['policy_number'] + '\n'
            'Insured: ' + d['insured_name'] + '\n'
            'Request code note: ' + d['cue'] + '\n\n'
            'Field | On file | Requested\n'
            'Coverage limit | ' + d['current_limit'] + ' | ' + d['proposed_limit'] + '\n'
            'Deductible | ' + d['current_ded'] + ' | ' + d['proposed_ded'] + '\n'
            'Annual premium | ' + d['annual'] + ' | rate change ' + d['rate']
        )
    if kind == 4:
        return (
            'ENDORSEMENT REQUEST\n'
            'Form source: ' + d['source'] + '\n'
            'Policyholder: ' + d['insured_name'] + '\n'
            'Policy: ' + d['policy_number'] + '\n'
            'Reason entered by service rep: ' + d['cue'] + '\n'
            'Current limit ' + d['current_limit'] + ', deductible ' + d['current_ded'] + '.\n'
            'Requested limit ' + d['proposed_limit'] + ', deductible ' + d['proposed_ded'] + '.\n'
            'Premium on account ' + d['annual'] + '; approved rate change ' + d['rate'] + '.'
        )
    if kind == 5:
        return (
            'COMPANY FILE NOTE\n'
            'File: ' + d['source'] + '\n'
            'Policy: ' + d['policy_number'] + '\n'
            'Insured: ' + d['insured_name'] + '\n'
            'Note: The policyholder letter says ' + d['cue'] + '.\n'
            'The policy currently carries ' + d['current_limit'] + ' coverage and a ' + d['current_ded'] + ' deductible. The proposed endorsement would show ' + d['proposed_limit'] + ' and ' + d['proposed_ded'] + '. Annual premium is ' + d['annual'] + '. The file rate change entry is ' + d['rate'] + '.'
        )
    if kind == 6:
        return (
            'From: ' + d['insured_name'] + '\n'
            'To: policy.service@example.test\n'
            'Subject: ' + d['source'] + '\n'
            'Policy ' + d['policy_number'] + '\n\n'
            'Hello,\n'
            'Our current policy shows ' + d['current_limit'] + ' limit and ' + d['current_ded'] + ' deductible. Our request: ' + d['cue'] + '. The requested limit is ' + d['proposed_limit'] + ' and deductible ' + d['proposed_ded'] + '. The premium currently due is ' + d['annual'] + '. The company file lists a rate change of ' + d['rate'] + '.\n'
            'Thanks,\n' + d['insured_name']
        )
    if kind == 7:
        return (
            'SERVICE REQUEST\n'
            'Request source: ' + d['source'] + '\n'
            'Account: ' + d['insured_name'] + '\n'
            'Policy number: ' + d['policy_number'] + '\n'
            'Customer instruction: ' + d['cue'] + '\n'
            'Coverage now: ' + d['current_limit'] + '; deductible now: ' + d['current_ded'] + '.\n'
            'Coverage requested: ' + d['proposed_limit'] + '; deductible requested: ' + d['proposed_ded'] + '.\n'
            'Current annual premium: ' + d['annual'] + '. Rate change on file: ' + d['rate'] + '.'
        )
    if kind == 8:
        return (
            'ORIGINAL APPLICATION EXTRACT\n'
            'Application source: ' + d['source'] + '\n'
            'Named insured: ' + d['insured_name'] + '\n'
            'Policy: ' + d['policy_number'] + '\n'
            'Change requested by applicant: ' + d['cue'] + '\n'
            'The application currently records a limit of ' + d['current_limit'] + ' and deductible of ' + d['current_ded'] + '. The requested figures are ' + d['proposed_limit'] + ' and ' + d['proposed_ded'] + '. The annual premium shown is ' + d['annual'] + ', and the company rate change is ' + d['rate'] + '.'
        )
    return (
        'CHANGE REVIEW PACKET\n'
        'Packet source: ' + d['source'] + '\n'
        'Policyholder: ' + d['insured_name'] + '\n'
        'Policy: ' + d['policy_number'] + '\n'
        'Summary of correspondence: ' + d['cue'] + '\n'
        'Schedule A - current: limit ' + d['current_limit'] + ', deductible ' + d['current_ded'] + '.\n'
        'Schedule B - proposed: limit ' + d['proposed_limit'] + ', deductible ' + d['proposed_ded'] + '.\n'
        'Schedule C - premium: ' + d['annual'] + ' annually; rate change ' + d['rate'] + '.'
    )

def make_case(seed, i, n):
    h0 = hval(seed, i, 0)
    h1 = hval(seed, i, 1)
    h2 = hval(seed, i, 2)
    h3 = hval(seed, i, 3)
    ct_index = (i + h0 % 7) % 7
    change_type, cues = CHANGE_TYPES[ct_index]
    cue = cues[h1 % len(cues)]
    source = SOURCES[(i + h2 % len(SOURCES)) % len(SOURCES)]
    first = FIRST[h3 % len(FIRST)]
    last = LAST[(h0 >> 8) % len(LAST)]
    insured = first + ' ' + last
    policy_number = 'POL-{:05d}'.format(10000 + i * 97 + h1 % 89)
    current_limit = LIMITS[(i + h2 % len(LIMITS)) % len(LIMITS)]
    current_ded = DEDUCTIBLES[(h3 + i) % len(DEDUCTIBLES)]
    if change_type == 'coverage_increase':
        step = [50000, 75000, 100000, 150000][h0 % 4]
        proposed_limit = current_limit + step
        proposed_ded = current_ded
    elif change_type == 'coverage_decrease':
        step = [25000, 50000, 75000][h1 % 3]
        proposed_limit = max(25000, current_limit - step)
        proposed_ded = current_ded
    elif change_type == 'no_change':
        proposed_limit = current_limit
        proposed_ded = current_ded
    else:
        proposed_limit = current_limit
        proposed_ded = current_ded
    annual_val = ANNUALS[(i + h3 % len(ANNUALS)) % len(ANNUALS)]
    if change_type == 'no_change':
        rate = 0.0
    else:
        rate = RATES[(i + h0 % len(RATES)) % len(RATES)]
        if rate == 0.0:
            rate = 4.0
    d = {
        'policy_number': policy_number,
        'insured_name': insured,
        'source': source,
        'change_type': change_type,
        'cue': cue,
        'current_limit': money(current_limit),
        'current_ded': money(current_ded),
        'proposed_limit': money(proposed_limit),
        'proposed_ded': money(proposed_ded),
        'annual': annual(annual_val),
        'rate': pct(rate),
        'agent': AGENTS[h2 % len(AGENTS)],
        'date': '2026-{:02d}-{:02d}'.format(1 + h0 % 12, 1 + h1 % 28)
    }
    text = render(i % 10, d)
    facts = {
        'policy': {'policy_number': policy_number, 'insured_name': insured},
        'request': {'change_type': change_type, 'source': source},
        'current': {'limit_usd': current_limit, 'deductible_usd': current_ded},
        'proposed': {'limit_usd': proposed_limit, 'deductible_usd': proposed_ded},
        'premium': {'current_annual_usd': annual_val, 'rate_change_percent': rate}
    }
    return {'id': 'v-1269-{:02d}'.format(i), 'sample_no': SAMPLE_NO, 'input': text, 'facts': facts}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, default=10)
    a = p.parse_args()
    for i in range(a.per_task):
        row = make_case(a.seed, i, a.per_task)
        sys.stdout.write(json.dumps(row, separators=(',', ':')) + chr(10))

if __name__ == '__main__':
    main()
