"""Answer key for s0129: decide which tax forms a client's records require."""
from __future__ import annotations

from decimal import Decimal

STANDARD = {
    'single': 14600,
    'married_separate': 14600,
    'head_of_household': 21900,
    'married_joint': 29200,
}
ITEMIZABLE = ('mortgage_interest', 'property_tax', 'state_income_tax', 'charitable_gift')
CANON = ['Form 1040', 'Schedule 1', 'Schedule A', 'Schedule B', 'Schedule C',
         'Schedule D', 'Schedule E', 'Schedule SE', 'Form 2441', 'Form 8863', 'Form 8949']

STATIC = {
    'w2_wages': 'Form 1040',
    'social_security': 'Form 1040',
    'retirement_distribution': 'Form 1040',
    'unemployment_comp': 'Schedule 1',
    'student_loan_interest': 'Schedule 1',
    'nec_income': 'Schedule C',
    'business_receipts': 'Schedule C',
    'business_expense': 'Schedule C',
    'stock_sale': 'Form 8949',
    'rental_income': 'Schedule E',
    'rental_expense': 'Schedule E',
    'tuition': 'Form 8863',
    'childcare': 'Form 2441',
}


def _d(x):
    return Decimal(str(x))


def _total(records, kinds):
    t = Decimal('0')
    for r in records:
        if r['doc_type'] in kinds:
            t += _d(r['amount'])
    return t


def _f(x):
    return float(x.quantize(Decimal('0.01')))


def answer(facts):
    recs = facts['records']
    int_div = _total(recs, ('interest_income', 'dividend_income'))
    itemized = _total(recs, ITEMIZABLE)
    std = STANDARD[facts['filing_status']]
    method = 'itemized' if itemized > Decimal(std) else 'standard'
    net = (_total(recs, ('nec_income', 'business_receipts'))
           - _total(recs, ('business_expense',)))

    forms_by_record = []
    for r in recs:
        t = r['doc_type']
        if t in STATIC:
            form = STATIC[t]
        elif t in ('interest_income', 'dividend_income'):
            form = 'Schedule B' if int_div > Decimal('1500') else 'Form 1040'
        else:
            form = 'Schedule A' if method == 'itemized' else 'Form 1040'
        forms_by_record.append(form)

    s = set(forms_by_record)
    needed = {'Form 1040'}
    for f in ('Schedule A', 'Schedule B', 'Schedule C', 'Schedule E',
              'Form 2441', 'Form 8863', 'Form 8949'):
        if f in s:
            needed.add(f)
    if s & {'Schedule 1', 'Schedule C', 'Schedule E'}:
        needed.add('Schedule 1')
    if 'Form 8949' in s:
        needed.add('Schedule D')
    if net >= Decimal('400') and 'Schedule C' in s:
        needed.add('Schedule SE')

    return {
        'taxpayer': facts['taxpayer'],
        'record_forms': [{'source': r['source'], 'form': f}
                         for r, f in zip(recs, forms_by_record)],
        'interest_dividend_total': _f(int_div),
        'itemized_total': _f(itemized),
        'standard_deduction': std,
        'deduction_method': method,
        'net_self_employment': _f(net),
        'forms_needed': [f for f in CANON if f in needed],
    }
