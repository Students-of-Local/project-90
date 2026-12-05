from __future__ import annotations

import calendar
import datetime as _dt


def _add_months(d: _dt.date, n: int) -> _dt.date:
    month_index = d.month - 1 + n
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return _dt.date(year, month, day)


def answer(facts: dict) -> dict:
    first = _dt.date.fromisoformat(facts["first_due_date"])
    outstanding = round(facts["original_principal"] - facts["principal_paid"], 2)
    if outstanding <= 0:
        outstanding = 0.0
        status = "paid_off"
    else:
        status = facts["loan_state"]
    next_due = _add_months(first, facts["payments_made"])
    return {
        "loan_id": facts["loan_id"],
        "customer_name": facts["customer_name"],
        "outstanding_principal": outstanding,
        "next_due_date": next_due.isoformat(),
        "status": status,
    }
