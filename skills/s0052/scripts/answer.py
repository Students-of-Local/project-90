from __future__ import annotations


def answer(facts):
    lines = []
    total_planned = 0
    total_disbursed = 0
    for ln in facts["lines"]:
        planned = ln["planned"]
        disbursed = ln["disbursed"]
        variance = planned - disbursed
        if disbursed < planned:
            status = "under"
        elif disbursed == planned:
            status = "on_budget"
        else:
            status = "over"
        total_planned += planned
        total_disbursed += disbursed
        lines.append({
            "category": ln["category"],
            "planned": planned,
            "disbursed": disbursed,
            "variance": variance,
            "status": status,
        })
    return {
        "study": facts["study"],
        "currency": facts["currency"],
        "appropriation": facts["appropriation"],
        "total_planned": total_planned,
        "total_disbursed": total_disbursed,
        "remaining": facts["appropriation"] - total_disbursed,
        "lines": lines,
    }
