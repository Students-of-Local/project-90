from __future__ import annotations


def answer(facts):
    records = []
    for o in facts["orders"]:
        records.append({
            "work_order": o["work_order"],
            "equipment": o["equipment"],
            "repair": o["repair"],
            "labor_hours": o["labor_minutes"] / 60,
            "parts": [{"part_number": p["part_number"], "quantity": p["quantity"]} for p in o["parts"]],
        })
    return {"records": records}
