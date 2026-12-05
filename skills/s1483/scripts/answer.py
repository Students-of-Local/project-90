from __future__ import annotations


def answer(facts):
    comps = []
    for c in facts["compartments"]:
        total = sum(c["piece_weights_kg"])
        status = "over_limit" if total > c["limit_kg"] else "within_limit"
        comps.append({"name": c["name"], "total_kg": round(total, 6), "status": status})
    return {"aircraft": facts["aircraft"], "compartments": comps}
