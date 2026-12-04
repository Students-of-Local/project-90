"""Reference answer for s0124: accounting method compliance review."""
from __future__ import annotations

RECEIPTS_LIMIT = 30000000
EQUIPMENT_LIMIT = 2500


def line_ok(method, item_type, treatment, amount):
    if item_type == 'sales_revenue':
        want = 'recognized_when_earned' if method == 'accrual' else 'recognized_when_received'
        return treatment == want
    if item_type == 'operating_expense':
        want = 'deducted_when_incurred' if method == 'accrual' else 'deducted_when_paid'
        return treatment == want
    if item_type == 'equipment_purchase':
        if treatment == 'capitalized_and_depreciated':
            return True
        return treatment == 'expensed_immediately' and amount <= EQUIPMENT_LIMIT
    if item_type == 'bad_debt':
        return treatment == 'direct_write_off'
    return False


def answer(facts):
    method = facts['method_elected']
    barred = (
        facts['entity_type'] == 'c_corporation'
        and method == 'cash'
        and facts['avg_gross_receipts'] > RECEIPTS_LIMIT
    )
    entries = []
    count = 0
    for ln in facts['lines']:
        ok = line_ok(method, ln['item_type'], ln['treatment'], ln['amount'])
        if not ok:
            count += 1
        entries.append({
            'description': ln['description'],
            'item_type': ln['item_type'],
            'treatment': ln['treatment'],
            'decision': 'compliant' if ok else 'exception',
        })
    if barred:
        conclusion = 'change_method'
    elif count == 0:
        conclusion = 'no_change'
    else:
        conclusion = 'adjust_entries'
    return {
        'taxpayer': facts['taxpayer'],
        'method_elected': method,
        'method_permitted': 'not_permitted' if barred else 'permitted',
        'entries': entries,
        'exception_count': count,
        'conclusion': conclusion,
    }
