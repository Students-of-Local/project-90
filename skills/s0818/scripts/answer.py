from __future__ import annotations


def answer(facts):
    appts = [a for a in facts["appointments"] if a["status"] == "booked"]
    dates = sorted(a["date"] for a in appts)
    total = round(sum(p["amount"] for p in facts["payments"]), 2)
    methods = {}
    for p in facts["payments"]:
        methods[p["method"]] = methods.get(p["method"], 0.0) + p["amount"]
    top = sorted(methods.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if methods else "cash"
    planned = facts["budget_planned"]
    actual = facts["budget_actual"]
    variance = round(actual - planned, 2)
    if actual < planned:
        status = "under"
    elif actual == planned:
        status = "within"
    else:
        status = "over"
    return {
        "clinic": facts["clinic"],
        "appointments_scheduled": len(appts),
        "next_appointment_date": dates[0] if dates else "2026-01-01",
        "payments_accepted_total": total,
        "payment_method": top,
        "budget_status": status,
        "budget_variance": variance,
    }
