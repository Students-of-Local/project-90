from __future__ import annotations


def answer(facts):
    minutes = facts["labor_minutes"]
    hours = round(minutes / 60.0, 2)
    labor_total = round(minutes / 60.0 * facts["labor_rate"], 2)
    parts_total = round(sum(p["unit_price"] * p["quantity"] for p in facts["parts"]), 2)
    expense_total = round(sum(facts["expenses"]), 2)
    base = labor_total + parts_total
    tax_total = round(base * facts["tax_rate_percent"] / 100.0, 2)
    grand_total = round(labor_total + parts_total + expense_total + tax_total, 2)
    return {
        "record_id": facts["record_id"],
        "customer": facts["customer"],
        "labor_hours": hours,
        "labor_total": labor_total,
        "parts_total": parts_total,
        "expense_total": expense_total,
        "tax_total": tax_total,
        "grand_total": grand_total,
        "status": facts["status_cue"],
    }
