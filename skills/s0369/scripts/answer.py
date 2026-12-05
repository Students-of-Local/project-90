"""Answer key for s0369: rate security controls from performance indicators."""
from __future__ import annotations


def rate(direction, measured, target, red_line):
    if direction == "higher_better":
        if measured >= target:
            return "effective"
        if measured >= red_line:
            return "needs_improvement"
        return "ineffective"
    if measured <= target:
        return "effective"
    if measured <= red_line:
        return "needs_improvement"
    return "ineffective"


def answer(facts):
    rows = []
    counts = {"effective": 0, "needs_improvement": 0, "ineffective": 0}
    for c in facts["controls"]:
        r = rate(c["direction"], c["measured"], c["target"], c["red_line"])
        counts[r] += 1
        rows.append({"control_id": c["control_id"], "rating": r})
    if counts["ineffective"] >= 1:
        overall = "weak"
    elif counts["needs_improvement"] >= 1:
        overall = "adequate"
    else:
        overall = "strong"
    return {
        "controls": rows,
        "effective_count": counts["effective"],
        "needs_improvement_count": counts["needs_improvement"],
        "ineffective_count": counts["ineffective"],
        "overall_quality": overall,
    }
