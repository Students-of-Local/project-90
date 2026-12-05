from __future__ import annotations

import datetime
from decimal import Decimal, ROUND_HALF_UP


def _r2(x: float) -> float:
    return float(Decimal(repr(x)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def _add_months(d: datetime.date, n: int) -> datetime.date:
    y = d.year + (d.month - 1 + n) // 12
    m = (d.month - 1 + n) % 12 + 1
    import calendar
    last = calendar.monthrange(y, m)[1]
    return datetime.date(y, m, min(d.day, last))


def answer(facts: dict) -> dict:
    loan = facts['loan']
    posting = facts['posting']
    payments = facts['payments']
    P = float(loan['principal_original'])
    r = float(loan['annual_rate_percent']) / 100.0 / 12.0
    n = int(loan['term_months'])
    if r > 0:
        pmt = P * r / (1 - (1 + r) ** -n)
    else:
        pmt = P / n
    paid_principal = 0.0
    paid_interest = 0.0
    bal = P
    for p in payments:
        amt = float(p['amount'])
        i = bal * r
        paid_interest += min(amt, i)
        princ = max(amt - i, 0.0)
        paid_principal += princ
        bal = max(bal - princ, 0.0)
    tendered = float(posting['amount_tendered'])
    kind = posting['payment_kind']
    i = bal * r
    if kind == 'payoff':
        bal_after = 0.0
        paid_interest += i
    else:
        paid_interest += min(tendered, i)
        bal_after = max(bal - max(tendered - i, 0.0), 0.0)
    fees = float(loan['fee_outstanding'])
    posted = datetime.date.fromisoformat(posting['posted_on'])
    first = datetime.date.fromisoformat(loan['first_due_date'])
    count = len(payments) + 1
    next_due = _add_months(first, count)
    if bal_after <= 0:
        status = 'paid_off'
        next_due_out = first
    else:
        status = 'late' if posted > _add_months(first, len(payments)) else 'current'
        next_due_out = next_due
    return {
        'loan_id': loan['loan_id'],
        'status': status,
        'outstanding_principal': _r2(bal_after),
        'interest_accrued': _r2(max(i if kind != 'payoff' else 0.0, 0.0)),
        'fees_outstanding': _r2(fees),
        'next_due_date': next_due_out.isoformat(),
    }
