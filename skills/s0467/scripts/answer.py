from __future__ import annotations


def answer(facts: dict) -> dict:
    recomputed = 0.0
    for line in facts["estimate_lines"]:
        recomputed += line["quantity"] * line["unit_cost"]
    recomputed = round(recomputed, 2)
    stated = float(facts["stated_total"])
    accurate_arith = abs(stated - recomputed) < 0.005
    nonconf = facts["sheets_nonconforming"]
    verdict = "accurate" if (accurate_arith and nonconf == 0) else "inaccurate"
    return {
        "project": facts["project_name"],
        "standard": facts["standard"],
        "drawing_sheets_reviewed": facts["sheets_total"],
        "nonconforming_sheets": nonconf,
        "estimate_total": stated,
        "recomputed_total": recomputed,
        "arithmetic_accurate": accurate_arith,
        "verdict": verdict,
    }
