"""Answer key for s1056: code documents by company procedure."""
from __future__ import annotations

ACCOUNT = {
    'office_supplies': '6100',
    'postage_shipping': '6200',
    'utilities': '6300',
    'rent': '6400',
    'repairs': '6500',
    'travel_meals': '6600',
    'software': '6700',
    'professional_fees': '6800',
    'equipment': '1500',
    'other': '6900',
}
JOURNAL = {'invoice': 'PJ', 'credit_memo': 'CM', 'expense_report': 'EX'}
CENTER = {'sales': '200', 'operations': '300', 'administration': '400', 'warehouse': '500'}


def answer(facts):
    docs = []
    for d in facts['documents']:
        side = 'CR' if d['doc_type'] == 'credit_memo' else 'DR'
        lines = []
        for i, ln in enumerate(d['lines'], 1):
            acct = ACCOUNT[ln['category']]
            amt = ln['amount']
            review = 'yes' if (amt >= 1000 or acct == '1500') else 'no'
            lines.append({
                'line_no': i,
                'account': acct,
                'side': side,
                'amount': amt,
                'review': review,
            })
        docs.append({
            'doc_number': d['doc_number'],
            'vendor': d['vendor'],
            'journal': JOURNAL[d['doc_type']],
            'cost_center': CENTER[d['department']],
            'lines': lines,
        })
    return {'documents': docs}
