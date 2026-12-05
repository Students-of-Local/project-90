from __future__ import annotations


def answer(facts):
    parts = []
    subtotal = 0.0
    for p in facts["parts"]:
        line_total = round(p["unit_price"] * p["quantity"], 2)
        subtotal += line_total
        parts.append({
            "part_number": p["part_number"],
            "part_name": p["part_name"],
            "quantity": int(p["quantity"]),
            "line_total": line_total,
            "status": p["status"],
        })
    total = round(subtotal * (1 + facts["tax_rate_percent"] / 100.0), 2)
    return {
        "vehicle": facts["vehicle"],
        "parts_needed": parts,
        "parts_total": total,
        "work_steps": list(facts["steps"]),
    }
