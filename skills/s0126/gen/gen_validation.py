import argparse
import hashlib
import json
import sys

SAMPLE_NO = 126

NAMES = ['Cedar Grove Bank', 'Maple Ridge Trust', 'Harbor Supply Bank', 'Northgate Trust', 'Pine Hollow Bank', 'Willow Creek Trust', 'Stonebridge Bank', 'Elmwood Trust', 'Riverbend Bank', 'Oakmont Trust']
LIABILITIES = [1000000, 2250000, 3400000, 4750000, 5600000, 6800000, 7200000, 8100000, 9300000, 10400000]
EQUITY = [250000, 375000, 480000, 525000, 640000, 710000, 825000, 940000, 1050000, 1200000]
OP_INCOME = [120000, 145000, 160000, 180000, 205000, 230000, 260000, 290000, 315000, 340000]
OP_EXP = [80000, 95000, 100000, 110000, 125000, 140000, 155000, 170000, 190000, 210000]
LOAN_COUNTS = [6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
REQUIRED = ['institution', 'total_assets', 'total_liabilities', 'total_equity', 'net_operating_income', 'loan_count', 'loans_documented', 'loans_missing_documentation', 'documentation_status']

def money(n):
    return '$' + format(n, ',')

def make_facts(seed, n):
    d = hashlib.sha256((seed + '-' + str(n) + '-facts').encode()).digest()
    status = 'complete' if n % 2 == 0 else 'incomplete'
    inst = NAMES[int.from_bytes(d[0:2], 'big') % len(NAMES)]
    liab = LIABILITIES[int.from_bytes(d[2:4], 'big') % len(LIABILITIES)]
    eq = EQUITY[int.from_bytes(d[4:6], 'big') % len(EQUITY)]
    assets = liab + eq
    op_inc = OP_INCOME[int.from_bytes(d[6:8], 'big') % len(OP_INCOME)]
    op_exp = OP_EXP[int.from_bytes(d[8:10], 'big') % len(OP_EXP)]
    net = op_inc - op_exp
    count = LOAN_COUNTS[int.from_bytes(d[10:12], 'big') % len(LOAN_COUNTS)]
    if status == 'complete':
        documented = count
        missing = 0
    else:
        missing = 1 + int.from_bytes(d[12:14], 'big') % (count - 1)
        documented = count - missing
    cue = 'all files complete' if status == 'complete' else 'files outstanding'
    return {'institution': inst, 'total_assets': assets, 'total_liabilities': liab, 'total_equity': eq, 'net_operating_income': net, 'loan_count': count, 'loans_documented': documented, 'loans_missing_documentation': missing, 'documentation_status': status, 'operating_income': op_inc, 'operating_expenses': op_exp, 'cue': cue}

def t0(f):
    return f'''EXAMINATION PACKET
Institution: {f['institution']}
Prepared by: Financial Examination Unit

BALANCE SHEET
Total assets: {money(f['total_assets'])}
Total liabilities: {money(f['total_liabilities'])}
Total equity: {money(f['total_equity'])}

INCOME AND EXPENSE SCHEDULE
Operating income: {money(f['operating_income'])}
Operating expenses: {money(f['operating_expenses'])}
Net operating income: {money(f['net_operating_income'])}

LOAN DOCUMENTATION REGISTER
Loan files listed: {f['loan_count']}
Complete files: {f['loans_documented']}
Missing documentation: {f['loans_missing_documentation']}
Register footer: {f['cue']}
'''

def t1(f):
    return f'''LOAN DOCUMENTATION REGISTER
Register footer: {f['cue']}
Missing documentation: {f['loans_missing_documentation']}
Complete files: {f['loans_documented']}
Loan files listed: {f['loan_count']}

INCOME AND EXPENSE SCHEDULE
Net operating income: {money(f['net_operating_income'])}
Operating expenses: {money(f['operating_expenses'])}
Operating income: {money(f['operating_income'])}

BALANCE SHEET
Total equity: {money(f['total_equity'])}
Total liabilities: {money(f['total_liabilities'])}
Total assets: {money(f['total_assets'])}

Packet header: {f['institution']}
'''

def t2(f):
    return f'''FINANCIAL EXAMINATION FILE
Institution name: {f['institution']}

LOAN DOCUMENTATION REGISTER
Loan files listed: {f['loan_count']}
Complete files: {f['loans_documented']}
Missing documentation: {f['loans_missing_documentation']}
Status note: {f['cue']}

BALANCE SHEET
Total assets: {money(f['total_assets'])}
Total liabilities: {money(f['total_liabilities'])}
Total equity: {money(f['total_equity'])}

OPERATING ACCOUNTS
Operating income: {money(f['operating_income'])}
Operating expenses: {money(f['operating_expenses'])}
Net operating income: {money(f['net_operating_income'])}
'''

def t3(f):
    return f'''WORKPAPER COVER
Institution: {f['institution']}
Examination period: current cycle

INCOME AND EXPENSE SCHEDULE
Operating income: {money(f['operating_income'])}
Operating expenses: {money(f['operating_expenses'])}
Net operating income: {money(f['net_operating_income'])}

LOAN DOCUMENTATION REGISTER
Loan files listed: {f['loan_count']}
Complete files: {f['loans_documented']}
Missing documentation: {f['loans_missing_documentation']}
Register footer: {f['cue']}

BALANCE SHEET
Total assets: {money(f['total_assets'])}
Total liabilities: {money(f['total_liabilities'])}
Total equity: {money(f['total_equity'])}
'''

def t4(f):
    return f'''EXAMINER'S PACKET
Institution: {f['institution']}

BALANCE SHEET
Total liabilities: {money(f['total_liabilities'])}
Total assets: {money(f['total_assets'])}
Total equity: {money(f['total_equity'])}

LOAN DOCUMENTATION REGISTER
Loan files listed: {f['loan_count']}
Complete files: {f['loans_documented']}
Missing documentation: {f['loans_missing_documentation']}
Register footer: {f['cue']}

INCOME AND EXPENSE SCHEDULE
Operating income: {money(f['operating_income'])}
Operating expenses: {money(f['operating_expenses'])}
Net operating income: {money(f['net_operating_income'])}
'''

def t5(f):
    return f'''PACKET OF RECORDS
Institution: {f['institution']}

LOAN DOCUMENTATION REGISTER
Loan files listed: {f['loan_count']}
Complete files: {f['loans_documented']}
Missing documentation: {f['loans_missing_documentation']}
Register footer: {f['cue']}

INCOME AND EXPENSE SCHEDULE
Operating income: {money(f['operating_income'])}
Operating expenses: {money(f['operating_expenses'])}
Net operating income: {money(f['net_operating_income'])}

BALANCE SHEET
Total assets: {money(f['total_assets'])}
Total liabilities: {money(f['total_liabilities'])}
Total equity: {money(f['total_equity'])}
'''

def t6(f):
    return f'''FINANCIAL REVIEW PACKET
Institution: {f['institution']}

OPERATING ACCOUNTS
Operating income: {money(f['operating_income'])}
Operating expenses: {money(f['operating_expenses'])}
Net operating income: {money(f['net_operating_income'])}

BALANCE SHEET
Total assets: {money(f['total_assets'])}
Total liabilities: {money(f['total_liabilities'])}
Total equity: {money(f['total_equity'])}

LOAN DOCUMENTATION REGISTER
Loan files listed: {f['loan_count']}
Complete files: {f['loans_documented']}
Missing documentation: {f['loans_missing_documentation']}
Register footer: {f['cue']}
'''

def t7(f):
    return f'''EXAMINATION WORKPAPERS
Institution: {f['institution']}

LOAN DOCUMENTATION REGISTER
Loan files listed: {f['loan_count']}
Complete files: {f['loans_documented']}
Missing documentation: {f['loans_missing_documentation']}
Register footer: {f['cue']}

BALANCE SHEET
Total assets: {money(f['total_assets'])}
Total liabilities: {money(f['total_liabilities'])}
Total equity: {money(f['total_equity'])}

INCOME AND EXPENSE SCHEDULE
Operating income: {money(f['operating_income'])}
Operating expenses: {money(f['operating_expenses'])}
Net operating income: {money(f['net_operating_income'])}
'''

def t8(f):
    return f'''INSTITUTION EXAMINATION FILE
Institution: {f['institution']}

BALANCE SHEET
Total assets: {money(f['total_assets'])}
Total liabilities: {money(f['total_liabilities'])}
Total equity: {money(f['total_equity'])}

INCOME AND EXPENSE SCHEDULE
Operating income: {money(f['operating_income'])}
Operating expenses: {money(f['operating_expenses'])}
Net operating income: {money(f['net_operating_income'])}

LOAN DOCUMENTATION REGISTER
Loan files listed: {f['loan_count']}
Complete files: {f['loans_documented']}
Missing documentation: {f['loans_missing_documentation']}
Register footer: {f['cue']}
'''

def t9(f):
    return f'''REVIEW PACKET
Institution: {f['institution']}

INCOME AND EXPENSE SCHEDULE
Operating income: {money(f['operating_income'])}
Operating expenses: {money(f['operating_expenses'])}
Net operating income: {money(f['net_operating_income'])}

LOAN DOCUMENTATION REGISTER
Loan files listed: {f['loan_count']}
Complete files: {f['loans_documented']}
Missing documentation: {f['loans_missing_documentation']}
Register footer: {f['cue']}

BALANCE SHEET
Total assets: {money(f['total_assets'])}
Total liabilities: {money(f['total_liabilities'])}
Total equity: {money(f['total_equity'])}
'''

TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]

def make_id(seed, n):
    return 'v-' + hashlib.sha256((seed + '-' + str(n) + '-id').encode()).hexdigest()[:16]

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, required=True)
    args = p.parse_args()
    for n in range(args.per_task):
        facts = make_facts(args.seed, n)
        inp = TEMPLATES[n % len(TEMPLATES)](facts)
        out_facts = {k: facts[k] for k in REQUIRED}
        row = {'id': make_id(args.seed, n), 'sample_no': SAMPLE_NO, 'input': inp, 'facts': out_facts}
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + chr(10))

if __name__ == '__main__':
    main()
