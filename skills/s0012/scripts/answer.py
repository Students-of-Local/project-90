"""Answer key for s0012: budget / authorization / payroll review."""
from decimal import Decimal


def _d(x):
    return Decimal(str(x))


def answer(facts):
    lines = []
    remaining = {}
    for b in facts["budget_lines"]:
        budget = _d(b["budget"])
        rem = budget - _d(b["spent_to_date"])
        if rem < 0:
            status = "over_budget"
        elif rem * 10 <= budget:
            status = "near_limit"
        else:
            status = "on_track"
        remaining.setdefault(b["category"], rem)
        lines.append({"category": b["category"], "remaining": float(rem), "status": status})

    limits = {}
    for a in facts["approvers"]:
        limits.setdefault(a["name"], _d(a["limit"]))

    txs = []
    for t in facts["transactions"]:
        amt = _d(t["amount"])
        authorized = t["approved_by"] in limits and amt <= limits[t["approved_by"]]
        budgeted = t["category"] in remaining and amt <= remaining[t["category"]]
        if authorized and budgeted:
            dec = "ok"
        elif authorized:
            dec = "unbudgeted"
        elif budgeted:
            dec = "unauthorized"
        else:
            dec = "unauthorized_unbudgeted"
        txs.append({"ref": t["ref"], "decision": dec})

    pay = []
    total = Decimal(0)
    for p in facts["payroll"]:
        excess = _d(p["hours_paid"]) - _d(p["scheduled_hours"])
        if excess < 0:
            excess = Decimal(0)
        total += _d(p["gross_pay"])
        pay.append({
            "employee": p["employee"],
            "status": "over_scheduled" if excess > 0 else "within_schedule",
            "excess_hours": float(excess),
        })

    return {
        "budget_lines": lines,
        "transactions": txs,
        "payroll": pay,
        "payroll_total": float(total),
        "payroll_status": "payroll_over" if total > _d(facts["payroll_budget"]) else "payroll_within",
    }
