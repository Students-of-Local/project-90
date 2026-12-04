from __future__ import annotations

LB_TO_KG = 0.45359237


def answer(facts):
    threshold = facts["test_threshold"]
    total_qty = 0
    total_wt = 0.0
    failed = 0
    counts = {"A": 0, "B": 0, "C": 0, "reject": 0}
    accepted = 0.0
    for lot in facts["lots"]:
        qty = lot["quantity"]
        total_qty += qty
        total_wt += lot["weight_kg"]
        grade = lot["quality"]
        counts[grade] += 1
        failing = lot["test_result"] < threshold
        if failing:
            failed += 1
        if grade != "reject" and not failing:
            accepted += qty * lot["unit_value"]
    return {
        "packet_id": facts["packet_id"],
        "total_quantity": total_qty,
        "total_weight_kg": round(total_wt, 6),
        "failed_lots": failed,
        "grade_counts": counts,
        "accepted_value": round(accepted, 6),
    }
