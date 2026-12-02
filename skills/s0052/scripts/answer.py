from __future__ import annotations


def answer(facts):
    lines = facts["budget"]["lines"]
    total_planned = sum(l["planned"] for l in lines)
    total_disbursed = sum(l["disbursed"] for l in lines)
    remaining = facts["budget"]["appropriation"] - total_disbursed
    out_lines = []
    for l in lines:
        variance = l["disbursed"] - l["planned"]
        if variance > 0:
            status = "over"
        elif variance < 0:
            status = "under"
        else:
            status = "on_plan"
        out_lines.append({"category": l["category"], "variance": variance, "status": status})
    return {
        "study_name": facts["study"]["name"],
        "total_planned": total_planned,
        "total_disbursed": total_disbursed,
        "remaining_balance": remaining,
        "over_budget": total_disbursed > facts["budget"]["appropriation"],
        "lines": out_lines,
    }
