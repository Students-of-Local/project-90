from __future__ import annotations


def answer(facts):
    target = float(facts["target_value"])
    actual = float(facts["actual_value"])
    variance = actual - target
    pct = round(actual / target * 100, 2) if target else 0.0
    if actual >= target:
        status = "met"
    elif actual >= 0.5 * target:
        status = "partially_met"
    else:
        status = "not_met"
    summary = {
        "met": "Objective met.",
        "partially_met": "Objective partially met.",
        "not_met": "Objective not met.",
    }[status]
    return {
        "objective": facts["objective"],
        "status": status,
        "target_value": target,
        "actual_value": actual,
        "variance": variance,
        "achievement_pct": pct,
        "summary": summary,
    }
