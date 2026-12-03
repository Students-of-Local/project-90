"""Answer key for s0315: quality-gate decision for each project deliverable."""
from __future__ import annotations


def answer(facts):
    min_rate = facts["min_pass_rate"]
    max_def = facts["max_open_defects"]
    rows = []
    submit = 0
    hold = 0
    for d in facts["deliverables"]:
        review = "pass" if d["review_status"] == "approved" else "fail"
        defect = "pass" if d["open_defects"] <= max_def else "fail"
        rate = "pass" if d["pass_rate"] >= min_rate else "fail"
        if review == "pass" and defect == "pass" and rate == "pass":
            decision = "submit"
            submit += 1
        else:
            decision = "hold"
            hold += 1
        rows.append({
            "name": d["name"],
            "review_check": review,
            "defect_check": defect,
            "pass_rate_check": rate,
            "decision": decision,
        })
    if hold == 0:
        package = "full_package"
    elif submit == 0:
        package = "nothing_to_submit"
    else:
        package = "partial_package"
    return {
        "deliverables": rows,
        "submit_count": submit,
        "hold_count": hold,
        "package": package,
    }
