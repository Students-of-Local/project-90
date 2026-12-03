from __future__ import annotations


def answer(facts):
    drawers = []
    total = 0.0
    for d in facts["drawers"]:
        assigned = float(d["assigned"])
        counted = float(d["counted"])
        deposit = round(counted - assigned, 2)
        if abs(counted - assigned) < 1e-9:
            status = "balanced"
        elif counted > assigned:
            status = "over"
        else:
            status = "short"
        total += deposit
        drawers.append({
            "drawer": d["drawer"],
            "assigned": assigned,
            "counted": counted,
            "deposit": deposit,
            "status": status,
        })
    return {"deposit_total": round(total, 2), "drawers": drawers}
