"""Answer key for s0369: rate security controls from performance indicators."""
from __future__ import annotations

from fractions import Fraction


def _tenths(counted, population):
    # round(counted*100/population, 1) half up, as integer tenths
    if population <= 0:
        return 0
    n = int(counted) * 1000
    p = int(population)
    return (2 * n + p) // (2 * p)


def _rate_one(c):
    t = _tenths(c["counted"], c["population"])
    rate = Fraction(t, 10)
    target = Fraction(str(c["target_percent"]))
    thr = Fraction(str(c["threshold_percent"]))
    if c["direction"] == "at_least":
        if rate >= target:
            rating = "effective"
        elif rate >= thr:
            rating = "needs_improvement"
        else:
            rating = "ineffective"
    else:
        if rate <= target:
            rating = "effective"
        elif rate <= thr:
            rating = "needs_improvement"
        else:
            rating = "ineffective"
    return t / 10, rating


def answer(facts):
    rows = []
    eff = ni = ine = 0
    for c in facts["controls"]:
        rate, rating = _rate_one(c)
        if rating == "effective":
            eff += 1
        elif rating == "needs_improvement":
            ni += 1
        else:
            ine += 1
        rows.append({"control_id": c["control_id"], "rate_percent": rate, "rating": rating})
    if ine >= 1:
        overall = "weak"
    elif ni == 0:
        overall = "strong"
    else:
        overall = "adequate"
    return {
        "controls": rows,
        "effective_count": eff,
        "needs_improvement_count": ni,
        "ineffective_count": ine,
        "overall_quality": overall,
    }
