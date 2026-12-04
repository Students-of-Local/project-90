from __future__ import annotations

import datetime


def _add_weeks(start: str, weeks: int) -> str:
    d = datetime.date.fromisoformat(start)
    return (d + datetime.timedelta(days=7 * weeks)).isoformat()


def answer(facts: dict) -> dict:
    el = facts["element"]
    st = facts["structure"]
    mat = facts["materials"]
    col = facts["color"]
    costs = facts["costs"]
    sched = facts["schedule"]

    equipment = []
    for e in facts["equipment"]:
        equipment.append({
            "item": e["item"],
            "quantity": int(e["quantity"]),
            "line_total": float(e["quantity"]) * float(e["unit_cost"]),
        })

    base = float(costs["material_cost"]) + float(costs["labour_cost"])
    pct = float(costs["contingency_percent"])
    if pct > 0:
        total = base + base * pct / 100.0
        basis = "materials_labour_contingency"
    else:
        total = base
        basis = "materials_labour"

    return {
        "element": {"name": el["name"], "design_status": el["design_status"]},
        "structure": {
            "system": st["system"],
            "span_m": float(st["span_m"]),
            "load_kpa": float(st["load_kpa"]),
        },
        "materials": {"primary": mat["primary"], "finish": mat["finish"]},
        "color": {"code": col["code"], "name": col["name"]},
        "equipment": equipment,
        "estimated_cost": {"total": round(total, 2), "basis": basis},
        "construction_time": {
            "start_date": sched["start_date"],
            "end_date": _add_weeks(sched["start_date"], int(sched["duration_weeks"])),
        },
    }
