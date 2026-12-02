from __future__ import annotations

STANDARD = {
    'single': 14600,
    'married_joint': 29200,
    'head_of_household': 21900,
    'married_separate': 14600,
}

HOME = {
    'w2_wages': 'Form 1040',
    'nec_income': 'Schedule C',
    'business_pl': 'Schedule C',
    'rental_income': 'Schedule E',
    'interest': 'Schedule B',
    'dividends': 'Schedule B',
    'stock_sale': 'Schedule D',
    'retirement_dist': 'Form 1040',
    'unemployment': 'Form 1040',
    'mortgage_interest': 'Schedule A',
    'property_tax': 'Schedule A',
    'charity': 'Schedule A',
    'childcare': 'Form 2441',
    'tuition': 'Form 8863',
    'equipment': 'Form 4562',
    'not_reportable': 'none',
}

CANON = ['Form 1040', 'Schedule A', 'Schedule B', 'Schedule C', 'Schedule D',
         'Schedule E', 'Form 2441', 'Form 4562', 'Form 8863']

B_LIMIT = 1500


def answer(facts):
    records = []
    itemized_total = 0
    interest_dividend_total = 0
    present = set()
    for r in facts['records']:
        form = HOME[r['doc_type']]
        records.append({'source': r['source'], 'home_form': form})
        present.add(form)
        if form == 'Schedule A':
            itemized_total += int(r['amount'])
        elif form == 'Schedule B':
            interest_dividend_total += int(r['amount'])
    standard = STANDARD[facts['filing_status']]
    method = 'itemized' if itemized_total > standard else 'standard'
    needed = {'Form 1040'}
    for f in present:
        if f == 'none':
            continue
        if f == 'Schedule A' and method != 'itemized':
            continue
        if f == 'Schedule B' and interest_dividend_total <= B_LIMIT:
            continue
        needed.add(f)
    forms = [f for f in CANON if f in needed]
    return {
        'records': records,
        'itemized_total': itemized_total,
        'standard_deduction': standard,
        'deduction_method': method,
        'interest_dividend_total': interest_dividend_total,
        'forms_needed': forms,
    }
