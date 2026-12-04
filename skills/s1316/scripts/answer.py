from __future__ import annotations


def answer(facts: dict) -> dict:
    parts = []
    subtotal = 0.0
    for p in facts["parts"]:
        line = round(p["quantity"] * p["unit_price"], 2)
        subtotal += line
        parts.append({
            "part_number": p["part_number"],
            "description": p["description"],
            "quantity": int(p["quantity"]),
            "line_cost": line,
        })
    subtotal = round(subtotal, 2)
    labor = round(facts["labor_hours"] * facts["labor_rate"], 2)
    total = round(subtotal + labor, 2)
    steps = ["Inspect"]
    if parts:
        steps.append("Order parts")
    if facts["work_category"] == "replacement":
        steps.append("Remove component")
        steps.append("Replace component")
    elif facts["work_category"] == "repair":
        steps.append("Remove component")
    steps += ["Test", "Reassemble", "Road test", "Close out"]
    return {
        "job_id": facts["job_id"],
        "parts": parts,
        "parts_subtotal": subtotal,
        "labor_cost": labor,
        "total_estimate": total,
        "work_steps": steps,
    }
