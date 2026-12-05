"""Answer key for s1410: sequence of operations and specifications from a work order."""
from __future__ import annotations


def answer(facts):
    ops = facts["operations"]
    wafers = facts["wafer_count"]
    n = len(ops)
    order = [0] * n
    placed = [False] * n
    current = "START"
    pos = 1
    while pos <= n:
        found = -1
        for i, o in enumerate(ops):
            if not placed[i] and o["after"].strip() == current.strip():
                found = i
                break
        if found < 0:
            break
        placed[found] = True
        order[found] = pos
        pos += 1
        current = ops[found]["name"]
    for i in range(n):
        if not placed[i]:
            placed[i] = True
            order[i] = pos
            pos += 1
    out_ops = []
    total = 0
    for i, o in enumerate(ops):
        if o["mode"] == "per_wafer":
            minutes = int(o["minutes"]) * int(wafers)
        else:
            minutes = int(o["minutes"])
        total += minutes
        out_ops.append({
            "name": o["name"],
            "run_order": order[i],
            "total_minutes": minutes,
            "temp_low_c": float(round(o["setpoint_c"] - o["tolerance_c"], 2)),
            "temp_high_c": float(round(o["setpoint_c"] + o["tolerance_c"], 2)),
        })
    return {
        "work_order_no": facts["work_order_no"],
        "lot_id": facts["lot_id"],
        "operations": out_ops,
        "total_process_minutes": total,
    }
