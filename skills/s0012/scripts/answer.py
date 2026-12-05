"""Reference answer for s0012: review expenses and payroll against budgets and approvals."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _money(d):
    return float(d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def answer(facts):
    approvers = set(facts['approvers'])
    budgets = {}
    for line in facts['budget_lines']:
        budgets.setdefault(line['category'], _d(line['budget']))
    running = {}
    tx_out = []
    for t in facts['transactions']:
        cat = t['category']
        running[cat] = running.get(cat, Decimal(0)) + _d(t['amount'])
        if t['approved_by'] not in approvers:
            dec = 'not_authorized'
        elif cat not in budgets:
            dec = 'no_budget_line'
        elif running[cat] > budgets[cat]:
            dec = 'over_budget'
        else:
            dec = 'ok'
        tx_out.append({'ref': t['ref'], 'decision': dec})
    cat_out = []
    for line in facts['budget_lines']:
        cat = line['category']
        spent = running.get(cat, Decimal(0))
        status = 'over_budget' if spent > _d(line['budget']) else 'within_budget'
        cat_out.append({'category': cat, 'spent': _money(spent), 'status': status})
    pay_out = []
    total = Decimal(0)
    for p in facts['payroll']:
        total += _d(p['hours']) * _d(p['rate'])
        dec = 'ok' if p['timesheet'] == 'signed' else 'unsigned_timesheet'
        pay_out.append({'employee': p['employee'], 'decision': dec})
    total_r = total.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    pstatus = 'over_budget' if total_r > _d(facts['payroll_budget']) else 'within_budget'
    return {
        'restaurant': facts['restaurant'],
        'transactions': tx_out,
        'categories': cat_out,
        'payroll': pay_out,
        'payroll_total': float(total_r),
        'payroll_status': pstatus,
    }
