from __future__ import annotations


def answer(facts):
    lines = []
    for row in facts["budget_lines"]:
        planned = row["planned"]
        disbursed = row["disbursed"]
        remaining = planned - disbursed
        if disbursed < planned:
            status = "under"
        elif disbursed == planned:
            status = "on_plan"
        else:
            status = "over"
        lines.append({
            "line": row["line"],
            "planned": planned,
            "disbursed": disbursed,
            "remaining": remaining,
            "status": status,
        })
    return {"study": facts["study_name"], "lines": lines}
