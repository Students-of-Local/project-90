from __future__ import annotations


def answer(facts: dict) -> dict:
    objectives = []
    achieved_count = 0
    for obj in facts["objectives"]:
        target = obj["target"]
        actual = obj["actual"]
        variance = actual - target
        if obj["direction"] == "at_least":
            ok = actual >= target
        else:
            ok = actual <= target
        if ok:
            achieved_count += 1
        objectives.append({
            "objective": obj["name"],
            "target": target,
            "actual": actual,
            "variance": variance,
            "status": "achieved" if ok else "missed",
        })
    n = len(objectives)
    if achieved_count == n:
        overall = "all_achieved"
    elif achieved_count == 0:
        overall = "none_achieved"
    else:
        overall = "partially_achieved"
    return {
        "report_period": facts["period"],
        "objectives": objectives,
        "overall_status": overall,
    }
