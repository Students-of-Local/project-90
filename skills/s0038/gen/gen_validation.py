import argparse
import hashlib
import json

SAMPLE_NO = 38
NAMES = ['Marisol Quenby', 'Tavian Brooks', 'Elina Voss', 'Corin Mabry', 'Sable Orin', 'Darin Pell', 'Mira Cade', 'Joren Vale', 'Tamsin Rook', 'Kellan Dace']
PERIODS = ['2025-01-10', '2025-02-21', '2025-03-14', '2025-04-25', '2025-05-09', '2025-06-20', '2025-07-11', '2025-08-22', '2025-09-05', '2025-10-17']
DEPTS = ['Receiving', 'Accounts Payable', 'Facilities', 'Warehouse', 'Payroll', 'Operations', 'Maintenance', 'Logistics', 'Procurement', 'Finance']
LOCS = ['Bay 4', 'Dock 2', 'Plant B', 'Annex C', 'North Yard', 'Building 7', 'Unit 12', 'West Hub', 'Depot 3', 'Campus A']

def h(seed, n, salt):
    return hashlib.sha256((seed + '-' + str(n) + '-' + salt).encode('utf-8')).hexdigest()

def pick(seed, n, salt, seq):
    return seq[int(h(seed, n, salt), 16) % len(seq)]

def money(v):
    if isinstance(v, float) and not v.is_integer():
        return '$' + format(v, ',.2f')
    return '$' + format(int(v), ',')

def pct(v):
    if isinstance(v, float) and not v.is_integer():
        return format(v, 'g') + '%'
    return str(int(v)) + '%'

def make_brackets(v):
    if v == 0:
        s = [{'over': 0, 'base': 0, 'rate_pct': 0}, {'over': 600, 'base': 0, 'rate_pct': 10}, {'over': 1500, 'base': 90, 'rate_pct': 12}, {'over': 3000, 'base': 270, 'rate_pct': 22}]
        m = [{'over': 0, 'base': 0, 'rate_pct': 0}, {'over': 1000, 'base': 0, 'rate_pct': 10}, {'over': 2500, 'base': 150, 'rate_pct': 12}, {'over': 4500, 'base': 390, 'rate_pct': 22}]
    elif v == 1:
        s = [{'over': 0, 'base': 0, 'rate_pct': 0}, {'over': 500, 'base': 0, 'rate_pct': 10}, {'over': 1400, 'base': 90, 'rate_pct': 12}, {'over': 2800, 'base': 258, 'rate_pct': 22}]
        m = [{'over': 0, 'base': 0, 'rate_pct': 0}, {'over': 900, 'base': 0, 'rate_pct': 10}, {'over': 2300, 'base': 140, 'rate_pct': 12}, {'over': 4200, 'base': 380, 'rate_pct': 22}]
    else:
        s = [{'over': 0, 'base': 0, 'rate_pct': 0}, {'over': 700, 'base': 0, 'rate_pct': 10}, {'over': 1600, 'base': 110, 'rate_pct': 12}, {'over': 3200, 'base': 300, 'rate_pct': 22}]
        m = [{'over': 0, 'base': 0, 'rate_pct': 0}, {'over': 1100, 'base': 0, 'rate_pct': 10}, {'over': 2600, 'base': 160, 'rate_pct': 12}, {'over': 4600, 'base': 420, 'rate_pct': 22}]
    return s, m

def make_facts(seed, i):
    off = int(h(seed, 0, 'offset'), 16) % len(NAMES)
    idx = (i + off) % len(NAMES)
    s, m = make_brackets(idx % 3)
    return {
        'employee_name': NAMES[idx],
        'filing_status': ['single', 'married'][i % 2],
        'regular_pay': [2400.0, 3000.0, 1850.0, 4200.0, 2750.0, 3600.0, 2100.0, 3900.0, 2600.0, 3300.0][idx],
        'overtime_pay': [150.0, 0.0, 0.0, 320.5, 75.0, 0.0, 210.0, 0.0, 0.0, 125.25][idx],
        'retirement_type': ['traditional', 'roth'][(i // 2) % 2],
        'retirement_pct': [5, 10, 3, 6, 12, 0, 4, 8, 15, 5][idx],
        'health_premium': [120.0, 100.0, 0.0, 145.5, 85.0, 210.0, 0.0, 100.0, 120.0, 0.0][idx],
        'state_rate_pct': [3, 4, 2, 4.5, 5, 3, 2.5, 4, 3.5, 5][idx],
        'ytd_ss_wages': [12000.0, 167000.0, 0.0, 50000.0, 120000.0, 168000.0, 5000.0, 100000.0, 30000.0, 160000.0][idx],
        'ss_wage_base': 168600.0,
        'garnishment': [75.0, 0.0, 0.0, 200.0, 0.0, 120.0, 0.0, 0.0, 75.0, 0.0][idx],
        'union_dues': [25.0, 0.0, 40.0, 0.0, 60.0, 0.0, 25.0, 0.0, 0.0, 40.0][idx],
        'single_brackets': s,
        'married_brackets': m
    }

def table_text(s, m, style):
    NL = chr(10)
    def rows(arr):
        out = []
        for r in arr:
            out.append(format(r['over'], ',') + ' | ' + format(r['base'], ',') + ' | ' + pct(r['rate_pct']))
        return NL.join(out)
    if style == 0:
        return 'Single table' + NL + 'Over | Base | Rate' + NL + rows(s) + NL + 'Married table' + NL + 'Over | Base | Rate' + NL + rows(m)
    if style == 1:
        return 'Single: over/base/rate' + NL + rows(s) + NL + 'Married: over/base/rate' + NL + rows(m)
    if style == 2:
        return 'Single brackets' + NL + rows(s) + NL + 'Married brackets' + NL + rows(m)
    return 'Single rows (over, base, rate)' + NL + rows(s) + NL + 'Married rows (over, base, rate)' + NL + rows(m)

def context(facts, seed, i):
    if facts['filing_status'] == 'single':
        filing = pick(seed, i, 'filingcue', ['Single', 'Single or Married filing separately'])
    else:
        filing = pick(seed, i, 'filingcue', ['Married filing jointly', 'Married'])
    if facts['retirement_type'] == 'traditional':
        ret = pick(seed, i, 'retcue', ['Traditional 401(k)', 'pre-tax 401(k)'])
    else:
        ret = pick(seed, i, 'retcue', ['Roth 401(k)', 'after-tax 401(k)'])
    return {
        'name': facts['employee_name'],
        'filing': filing,
        'ret': ret,
        'regular': money(facts['regular_pay']),
        'overtime': money(facts['overtime_pay']),
        'retpct': pct(facts['retirement_pct']),
        'health': money(facts['health_premium']),
        'state': pct(facts['state_rate_pct']),
        'ytd': money(facts['ytd_ss_wages']),
        'ssbase': money(facts['ss_wage_base']),
        'garn': money(facts['garnishment']),
        'union': money(facts['union_dues']),
        'period': pick(seed, i, 'period', PERIODS),
        'dept': pick(seed, i, 'dept', DEPTS),
        'loc': pick(seed, i, 'loc', LOCS),
        'table': table_text(facts['single_brackets'], facts['married_brackets'], i % 4)
    }

def t0(c):
    return f'''PAYROLL REGISTER
Pay period: {c['period']}
Department: {c['dept']}
Employee: {c['name']}
Filing status: {c['filing']}
Regular earnings: {c['regular']}
Overtime earnings: {c['overtime']}
Retirement election: {c['ret']} at {c['retpct']}
Health premium (Section 125): {c['health']}
State income tax rate: {c['state']}
YTD Social Security wages before this check: {c['ytd']}
Social Security wage base: {c['ssbase']}
Garnishment: {c['garn']}
Union dues: {c['union']}
{c['table']}'''

def t1(c):
    return f'''BENEFIT AND PAYROLL ELECTION SUMMARY
Location: {c['loc']}
Employee name: {c['name']}
Payroll register line for {c['period']}:
  Filing status: {c['filing']}
  Regular pay: {c['regular']}
  Overtime pay: {c['overtime']}
  Retirement deferral: {c['ret']} at {c['retpct']}
  Health premium: {c['health']}
  State rate: {c['state']}
  YTD SS wages before check: {c['ytd']}
  SS wage base: {c['ssbase']}
  Garnishment: {c['garn']}
  Union dues: {c['union']}
Federal withholding table excerpt:
{c['table']}'''

def t2(c):
    return f'''PAYROLL BATCH CONTROL SHEET
Batch: {c['period']}
Employee | Status | Regular | OT | Deferral | Health | State | YTD SS | SS base | Garn | Dues
{c['name']} | {c['filing']} | {c['regular']} | {c['overtime']} | {c['ret']} {c['retpct']} | {c['health']} | {c['state']} | {c['ytd']} | {c['ssbase']} | {c['garn']} | {c['union']}
Withholding table reference:
{c['table']}'''

def t3(c):
    return f'''TIMEKEEPING AND PAYROLL EXPORT
record: {c['period']}
location: {c['loc']}
employee: {c['name']}
status: {c['filing']}
regular: {c['regular']}
overtime: {c['overtime']}
retirement: {c['ret']} {c['retpct']}
health: {c['health']}
state: {c['state']}
ytd_ss: {c['ytd']}
ss_base: {c['ssbase']}
garnish: {c['garn']}
dues: {c['union']}
table:
{c['table']}'''

def t4(c):
    return f'''MEMORANDUM
To: Payroll Operations
From: {c['dept']}
Re: {c['period']} payroll packet
The attached register covers {c['name']} at {c['loc']}. The employee's own withholding line reads {c['filing']}. Regular earnings are {c['regular']} and overtime is {c['overtime']}. The elected deferral is {c['ret']} at {c['retpct']}. Section 125 health premium is {c['health']}. The flat state rate is {c['state']}. Year-to-date Social Security wages before this check are {c['ytd']} against a wage base of {c['ssbase']}. Court-ordered garnishment is {c['garn']} and union dues are {c['union']}.
Attachment A, federal withholding table:
{c['table']}'''

def t5(c):
    return f'''EARNINGS STATEMENT
{c['loc']} - {c['period']}
Employee: {c['name']}
Filing: {c['filing']}
Regular: {c['regular']}
Overtime: {c['overtime']}
Retirement: {c['ret']} at {c['retpct']}
Health: {c['health']}
State tax rate: {c['state']}
YTD Social Security wages before this check: {c['ytd']}
Social Security wage base: {c['ssbase']}
Garnishment: {c['garn']}
Union dues: {c['union']}
Appendix - withholding table:
{c['table']}'''

def t6(c):
    return f'''PAYROLL JOURNAL VOUCHER
Voucher for {c['period']} - {c['dept']}
Payee: {c['name']}
Withholding status: {c['filing']}
Earnings: regular {c['regular']}; overtime {c['overtime']}
Deferral election: {c['ret']} at {c['retpct']}
Pre-tax health: {c['health']}
State rate: {c['state']}
SS wages YTD before check: {c['ytd']}
SS wage base: {c['ssbase']}
Garnishment order amount: {c['garn']}
Union dues: {c['union']}
Reference table:
{c['table']}'''

def t7(c):
    return f'''PAYROLL FILE LAYOUT - RECORD 0001
site={c['loc']}
period={c['period']}
name={c['name']}
filing={c['filing']}
regular={c['regular']}
overtime={c['overtime']}
retirement={c['ret']} {c['retpct']}
health={c['health']}
state={c['state']}
ytd_ss={c['ytd']}
ss_base={c['ssbase']}
garnishment={c['garn']}
union={c['union']}
table_start
{c['table']}
table_end'''

def t8(c):
    return f'''AUDIT WORKPAPER - PAYROLL DEDUCTIONS
Client location: {c['loc']}
Period: {c['period']}
Employee: {c['name']}
The register shows filing status {c['filing']}, regular pay {c['regular']}, and overtime {c['overtime']}. The 401(k) election is {c['ret']} at {c['retpct']}. Health premium is {c['health']}. State rate is {c['state']}. YTD Social Security wages before this paycheck are {c['ytd']}; the annual wage base is {c['ssbase']}. Garnishment withheld is {c['garn']}; union dues are {c['union']}.
Withholding table used:
{c['table']}'''

def t9(c):
    return f'''WEEKLY PAYROLL REGISTER (continued)
{c['period']} / {c['dept']}
Employee {c['name']} - status {c['filing']}
Regular {c['regular']} | Overtime {c['overtime']}
Retirement {c['ret']} {c['retpct']} | Health {c['health']}
State {c['state']} | YTD SS {c['ytd']} | SS base {c['ssbase']}
Garnishment {c['garn']} | Union {c['union']}
Tax table:
{c['table']}'''

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    templates = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]
    for i in range(args.per_task):
        facts = make_facts(args.seed, i)
        c = context(facts, args.seed, i)
        inp = templates[i % len(templates)](c)
        row = {
            'id': 'v-' + h(args.seed, i, 'id')[:8] + '-' + format(i, '02d'),
            'sample_no': SAMPLE_NO,
            'input': inp,
            'facts': facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
