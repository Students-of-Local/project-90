"""Answer key for s0369: rate security controls from performance indicators."""
from __future__ import annotations


def rate(direction, target, limit, measured):
    if direction == "higher_is_better":
        if measured >= target:
            return "effective"
        if measured >= limit:
            return "needs_improvement"
        return "ineffective"
    if measured <= target:
        return "effective"
    if measured <= limit:
        return "needs_improvement"
    return "ineffective"


def answer(facts):
    rows = []
    eff = need = bad = 0
    for c in facts["controls"]:
        r = rate(c["direction"], c["target"], c["critical_limit"], c["measured"])
        if r == "effective":
            eff += 1
        elif r == "needs_improvement":
            need += 1
        else:
            bad += 1
        rows.append({"control_id": c["control_id"], "rating": r})
    total = len(rows)
    if bad * 3 >= total:
        overall = "weak"
    elif bad == 0 and eff * 4 >= total * 3:
        overall = "strong"
    else:
        overall = "adequate"
    return {
        "controls": rows,
        "effective_count": eff,
        "needs_improvement_count": need,
        "ineffective_count": bad,
        "overall": overall,
    }
