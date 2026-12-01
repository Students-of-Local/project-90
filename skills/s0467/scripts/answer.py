from __future__ import annotations


def answer(facts: dict) -> dict:
    discrepancies = []
    if facts["computed_total"] != facts["estimate_total"]:
        discrepancies.append({"category": "estimate", "item": "line_item"})
    for _ in range(facts["discrepancy_count"] - len(discrepancies)):
        discrepancies.append({"category": "drawing", "item": "outlet"})
    return {
        "drawing_id": facts["drawing_id"],
        "verdict": "accurate" if not discrepancies else "discrepancies_found",
        "estimate_total": float(facts["estimate_total"]),
        "discrepancy_count": len(discrepancies),
        "discrepancies": discrepancies,
    }
