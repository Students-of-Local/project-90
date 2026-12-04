from __future__ import annotations


def answer(facts):
    appointments = [
        {"client": a["client"], "date": a["date"], "status": a["status"]}
        for a in facts["appointments"]
    ]
    payments = [
        {"client": p["client"], "amount": p["amount"], "method": p["method"]}
        for p in facts["payments"]
    ]
    total = round(sum(p["amount"] for p in facts["payments"]), 2)
    remaining = round(facts["budget"]["allocated"] - facts["budget"]["spent"], 2)
    return {
        "clinic": facts["clinic_name"],
        "appointments": appointments,
        "payments_total": total,
        "payments": payments,
        "budget_remaining": remaining,
        "record_count": len(appointments) + len(payments),
    }
