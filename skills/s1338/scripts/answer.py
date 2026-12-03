from __future__ import annotations


def answer(facts: dict) -> dict:
    parts_used = []
    for p in facts["parts"]:
        line_total = round(p["quantity"] * p["unit_price"], 2)
        parts_used.append({
            "part_name": p["part_name"],
            "quantity": p["quantity"],
            "line_total": line_total,
        })
    return {
        "customer": facts["customer"],
        "equipment": facts["equipment"],
        "repair_performed": facts["repair_summary"],
        "total_labor_hours": float(facts["labor_hours"]),
        "parts_used": parts_used,
    }
