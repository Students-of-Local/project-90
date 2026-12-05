"""Answer key for family s0946: animal care log -> structured record."""
from __future__ import annotations

from fractions import Fraction


def _num(x):
    return Fraction(str(x))


def _status(category, value, baseline):
    v = _num(value)
    b = _num(baseline)
    if category == "health":
        # stable = within 2 percent of the previous weight, limits included
        if v > b * Fraction(102, 100):
            return "gain"
        if v < b * Fraction(98, 100):
            return "loss"
        return "stable"
    if category == "diet":
        if v >= b * Fraction(9, 10):
            return "full"
        if v >= b * Fraction(1, 2):
            return "partial"
        return "poor"
    # behavior
    if v >= b * Fraction(4, 5):
        return "on_target"
    if v >= b * Fraction(1, 2):
        return "developing"
    return "off_target"


def answer(facts):
    entries = []
    flagged = 0
    for e in facts["entries"]:
        status = _status(e["category"], e["value"], e["baseline"])
        follow = "yes" if status in ("poor", "gain", "loss", "off_target") else "no"
        if follow == "yes":
            flagged += 1
        entries.append(
            {
                "date": e["date"],
                "category": e["category"],
                "status": status,
                "follow_up": follow,
            }
        )
    return {
        "animal": facts["animal_name"],
        "entries": entries,
        "follow_up_count": flagged,
    }
