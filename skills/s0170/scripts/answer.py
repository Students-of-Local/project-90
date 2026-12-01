from __future__ import annotations


def _status(target, actual):
    if actual >= target:
        return "met"
    if actual >= 0.9 * target:
        return "partially_met"
    return "not_met"


def answer(facts):
    objectives = []
    statuses = []
    for o in facts["objectives"]:
        st = _status(o["target"], o["actual"])
        statuses.append(st)
        objectives.append({
            "name": o["name"],
            "target": o["target"],
            "actual": o["actual"],
            "status": st,
        })
    if all(s == "met" for s in statuses):
        overall = "on_track"
    elif any(s == "not_met" for s in statuses):
        overall = "off_track"
    else:
        overall = "at_risk"
    budget = facts["budget"]
    spend = facts["spend"]
    return {
        "report_title": facts["report_title"],
        "period": facts["period"],
        "objectives": objectives,
        "financial_summary": {"budget": budget, "spend": spend, "variance": budget - spend},
        "accomplishments": list(facts["accomplishments"]),
        "overall_status": overall,
    }
