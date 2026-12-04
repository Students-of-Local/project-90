"""Answer key for s0012: budget, payroll and transaction review."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _q(x):
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def answer(facts):
    limits = {}
    for a in facts["approvers"]:
        limits[a["name"]] = _d(a["limit"])
    budgets = {}
    running = {}
    for b in facts["budget_lines"]:
        budgets[b["category"]] = _d(b["budget"])
        running[b["category"]] = _d(b["spent_before"])

    tx_out = []
    for t in facts["transactions"]:
        amt = _d(t["amount"])
        cat = t["category"]
        if cat in running:
            running[cat] += amt
        who = t["approver"]
        if who not in limits or amt > limits[who]:
            dec = "unauthorized"
        elif cat not in budgets:
            dec = "unbudgeted"
        elif running[cat] > budgets[cat]:
            dec = "over_budget"
        else:
            dec = "ok"
        tx_out.append({"ref": t["ref"], "decision": dec})

    bl_out = []
    for b in facts["budget_lines"]:
        cat = b["category"]
        total = running[cat]
        remaining = budgets[cat] - total
        bl_out.append({
            "category": cat,
            "total_spent": float(_q(total)),
            "remaining": float(_q(remaining)),
            "status": "within_budget" if remaining >= 0 else "over_budget",
        })

    thr = _d(facts["overtime_after_hours"])
    mult = _d(facts["overtime_multiplier"])
    pay_out = []
    total_paid = Decimal(0)
    for p in facts["payroll"]:
        hours = _d(p["hours"])
        rate = _d(p["rate"])
        regular = min(hours, thr)
        overtime = max(Decimal(0), hours - thr)
        expected = _q(regular * rate + overtime * rate * mult)
        paid = _q(_d(p["paid"]))
        total_paid += paid
        if paid == expected:
            st = "correct"
        elif paid > expected:
            st = "overpaid"
        else:
            st = "underpaid"
        pay_out.append({
            "employee": p["employee"],
            "expected_gross": float(expected),
            "status": st,
        })

    total_paid = _q(total_paid)
    return {
        "transactions": tx_out,
        "budget_lines": bl_out,
        "payroll": pay_out,
        "payroll_total_paid": float(total_paid),
        "payroll_status": "within_budget" if total_paid <= _d(facts["payroll_budget"]) else "over_budget",
    }
