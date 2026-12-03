from __future__ import annotations


def answer(facts: dict) -> dict:
    materials_subtotal = 0.0
    for m in facts["materials"]:
        materials_subtotal += m["quantity"] * m["unit_price"]
    labor_total = facts["labor_hours"] * facts["labor_rate"]
    markup_amount = materials_subtotal * facts["markup_percent"] / 100.0
    grand_total = materials_subtotal + labor_total + markup_amount
    return {
        "client": facts["client"],
        "job_name": facts["job_name"],
        "materials_subtotal": round(materials_subtotal, 2),
        "labor_total": round(labor_total, 2),
        "markup_amount": round(markup_amount, 2),
        "grand_total": round(grand_total, 2),
    }
