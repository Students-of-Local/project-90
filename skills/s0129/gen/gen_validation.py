import argparse
import hashlib
import json

NL = chr(10)
STATUSES = ['single', 'married_joint', 'head_of_household']
STATUS_CUES = {'single': 'Single', 'married_joint': 'Married filing jointly', 'head_of_household': 'Head of household'}
DOC_CUES = {'w2_wages': 'Form W-2', 'business_income': '1099-NEC', 'business_expense': 'business supplies', 'interest_income': '1099-INT', 'dividend_income': '1099-DIV', 'stock_sale': '1099-B', 'retirement_distribution': '1099-R', 'unemployment_comp': '1099-G', 'social_security_benefits': 'SSA-1099', 'rental_income': 'rental income', 'rental_expense': 'rental repairs', 'mortgage_interest': '1098 mortgage interest statement', 'property_tax': 'property tax', 'state_income_tax': 'state income tax paid', 'charitable_gift': 'donation receipt', 'tuition_paid': '1098-T', 'childcare_expense': 'daycare', 'student_loan_interest': '1098-E', 'estimated_tax_payment': '1040-ES'}
ISSUERS = {'w2_wages': ['Brightwater Dental Group', 'Pinecrest Logistics', 'Northstar Manufacturing', 'Cedar Valley Schools'], 'business_income': ['Harbor Supply Co', 'Lumen Studio LLC', 'Fieldwork Consulting', 'Mason & Reed'], 'business_expense': ['Corner Stationery', 'Reliable Plumbing', 'Atlas Office Supply', 'Greenline Freight'], 'interest_income': ['Lakeview Credit Union', 'First Prairie Bank', 'Summit Savings'], 'dividend_income': ['Northgate Brokerage', 'Eastfield Investments', 'Harborline Securities'], 'stock_sale': ['Eastfield Brokerage', 'Northgate Brokerage', 'Clearwater Trading'], 'retirement_distribution': ['Pension Trust of Alder', 'Meadow IRA Services', 'Crown Retirement Group'], 'unemployment_comp': ['State Employment Agency', 'Regional Workforce Board'], 'social_security_benefits': ['Federal Benefits Office', 'Social Security Administration'], 'rental_income': ['Unit 2B tenant', 'Maple Court Rentals', 'Unit 7 tenant'], 'rental_expense': ['Reliable Plumbing', 'Roofline Contractors', 'Hearth Maintenance'], 'mortgage_interest': ['Summit Home Loans', 'Cedar Mortgage Co', 'Anchor Lending'], 'property_tax': ['Marlow County', 'Alder County', 'Pine County'], 'state_income_tax': ['State Revenue Dept', 'State Treasury Office'], 'charitable_gift': ['Riverside Food Bank', 'Open Library Fund', 'Hope Community Center'], 'tuition_paid': ['Calder Community College', 'Westfield Technical College', 'Brookside University'], 'childcare_expense': ['Little Oaks Learning', 'Bright Beginnings Daycare', 'Sunnyvale Child Care'], 'student_loan_interest': ['Northline Student Loans', 'Alder Education Finance'], 'estimated_tax_payment': ['Federal Estimated Payments', 'State Estimated Payments']}
INCOME_TYPES = ['w2_wages', 'business_income', 'interest_income', 'dividend_income', 'stock_sale', 'retirement_distribution', 'unemployment_comp', 'social_security_benefits', 'rental_income']
EXPENSE_TYPES = ['business_expense', 'rental_expense', 'mortgage_interest', 'property_tax', 'state_income_tax', 'charitable_gift', 'tuition_paid', 'childcare_expense', 'student_loan_interest', 'estimated_tax_payment']
NAMES = ['Dana Whitfield', 'Omar Castellanos', 'Priya Raman', 'Luis Ortega', 'Mina Patel', 'Jonas Reed', 'Aisha Bello', 'Theo Marsh', 'Elena Voss', 'Marcus Hale', 'Nina Park', 'Samir Khan']

def digest(seed, sample_no, i, part):
    return hashlib.sha256((seed + '-' + str(sample_no) + '-' + str(i) + '-' + str(part)).encode()).digest()

def pick(seq, d, off):
    return seq[d[off] % len(seq)]

def make_facts(seed, sample_no, i):
    d = digest(seed, sample_no, i, 0)
    name = NAMES[i % len(NAMES)]
    status = STATUSES[(d[0] + i) % len(STATUSES)]
    if d[1] % 4 == 0:
        ages = []
    else:
        n = 1 + d[2] % 3
        ages = [1 + d[3 + j] % 17 for j in range(n)]
    ni = 2 + d[4] % 2
    ne = 2 + d[5] % 2
    inc = []
    for k in range(ni):
        idx = (d[6 + k] + i + k) % len(INCOME_TYPES)
        t = INCOME_TYPES[idx]
        while t in inc:
            idx = (idx + 1) % len(INCOME_TYPES)
            t = INCOME_TYPES[idx]
        inc.append(t)
    exp = []
    for k in range(ne):
        idx = (d[8 + k] + i + k) % len(EXPENSE_TYPES)
        t = EXPENSE_TYPES[idx]
        while t in exp:
            idx = (idx + 1) % len(EXPENSE_TYPES)
            t = EXPENSE_TYPES[idx]
        exp.append(t)
    types = inc + exp
    if i % 2 == 1:
        types = exp + inc
    docs = []
    for j, t in enumerate(types):
        dd = digest(seed, sample_no, i, 10 + j)
        issuer = pick(ISSUERS[t], dd, 0)
        amount = 100 + int.from_bytes(dd[1:5], 'big') % 49900
        amount = (amount // 10) * 10
        docs.append({'doc_type': t, 'issuer': issuer, 'amount': amount})
    return {'taxpayer_name': name, 'filing_status': status, 'dependent_child_ages': ages, 'documents': docs}

def deps_text(ages):
    if not ages:
        return 'none'
    return 'ages ' + ', '.join(str(a) for a in ages)

def doc_line(doc):
    cue = DOC_CUES[doc['doc_type']]
    return cue + ' - ' + doc['issuer'] + ' - $' + format(doc['amount'], ',')

def render(facts, style):
    name = facts['taxpayer_name']
    status = STATUS_CUES[facts['filing_status']]
    deps = deps_text(facts['dependent_child_ages'])
    lines = [doc_line(d) for d in facts['documents']]
    if style == 0:
        return 'TAX RETURN INTAKE ORGANIZER' + NL + 'Client: ' + name + NL + 'Filing status: ' + status + NL + 'Dependent children: ' + deps + NL + NL + 'Documents received' + NL + NL.join(lines)
    if style == 1:
        return 'CLIENT FOLDER COVER SHEET' + NL + 'Name: ' + name + NL + 'Status: ' + status + NL + 'Dependents: ' + deps + NL + NL + 'Index of statements and receipts' + NL + NL.join('- ' + l for l in lines)
    if style == 2:
        return 'WORKPAPER PACKET - TAX PREP' + NL + 'Taxpayer: ' + name + NL + 'Filing: ' + status + NL + 'Children: ' + deps + NL + NL + 'Source documents logged' + NL + NL.join(str(idx + 1) + '. ' + l for idx, l in enumerate(lines))
    if style == 3:
        return 'INTAKE QUESTIONNAIRE' + NL + 'Full name: ' + name + NL + 'Filing status: ' + status + NL + 'Dependent children: ' + deps + NL + NL + 'Attachments listed by preparer' + NL + NL.join('* ' + l for l in lines)
    if style == 4:
        return 'DOCUMENT CHECKLIST' + NL + 'Prepared for ' + name + NL + 'Filing status: ' + status + NL + 'Dependent children: ' + deps + NL + NL + 'Received items' + NL + NL.join('[ ] ' + l for l in lines)
    if style == 5:
        return 'TAX PREP WORKPAPER' + NL + 'Client name: ' + name + NL + 'Filing status: ' + status + NL + 'Dependent child ages: ' + deps + NL + NL + 'Income and expense records reviewed' + NL + NL.join(lines)
    if style == 6:
        return 'CLIENT ORGANIZER SUMMARY' + NL + name + NL + status + NL + 'Dependents: ' + deps + NL + NL + 'Schedule of forms and receipts' + NL + NL.join(lines)
    if style == 7:
        return 'FOLDER TRANSMITTAL' + NL + 'To: Tax Preparer' + NL + 'From: ' + name + NL + 'Filing status: ' + status + NL + 'Dependent children: ' + deps + NL + NL + 'Enclosed records' + NL + NL.join(str(idx + 1) + ') ' + l for idx, l in enumerate(lines))
    if style == 8:
        return 'PREP WORKSHEET' + NL + 'Taxpayer name: ' + name + NL + 'Filing status: ' + status + NL + 'Dependent children: ' + deps + NL + NL + 'Records on hand' + NL + NL.join(lines)
    return 'REVIEW PACKET' + NL + 'Client: ' + name + NL + 'Status: ' + status + NL + 'Children: ' + deps + NL + NL + 'Documents in folder' + NL + NL.join('(' + str(idx + 1) + ') ' + l for idx, l in enumerate(lines))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    for sample_no in [129]:
        for i in range(args.per_task):
            facts = make_facts(args.seed, sample_no, i)
            inp = render(facts, i % 10)
            row = {'id': 'v-' + str(sample_no) + '-' + format(i, '02d'), 'sample_no': sample_no, 'input': inp, 'facts': facts}
            print(json.dumps(row, ensure_ascii=False, separators=(',', ':')))

if __name__ == '__main__':
    main()
