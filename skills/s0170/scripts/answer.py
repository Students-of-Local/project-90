from __future__ import annotations


def answer(facts):
    results = []
    for obj in facts["objectives"]:
        target = obj["target"]
        actual = obj["actual"]
        results.append({
            "objective": obj["name"],
            "kind": obj["kind"],
            "target": target,
            "actual": actual,
            "variance": actual - target,
            "status": obj["status_cue"],
        })
    return {
        "program": facts["program"],
        "period": facts["period"],
        "results": results,
    }
