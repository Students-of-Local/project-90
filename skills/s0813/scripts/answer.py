"""Answer key for s0813: interpret orthoptic test results."""
from __future__ import annotations

from decimal import Decimal

# code -> (normal max, borderline max); size/value compared with <=
LIMITS = {
    "npc_break_cm": (Decimal("6"), Decimal("10")),
    "distance_deviation_pd": (Decimal("4"), Decimal("10")),
    "near_deviation_pd": (Decimal("6"), Decimal("15")),
    "stereoacuity_arcsec": (Decimal("60"), Decimal("200")),
    "va_worse_eye_logmar": (Decimal("0.10"), Decimal("0.30")),
}
SIGNED = ("distance_deviation_pd", "near_deviation_pd")


def _d(v):
    return Decimal(str(v))


def classify(test, value, age):
    v = _d(value)
    if test == "accommodation_amplitude_d":
        low = Decimal(15) - Decimal("0.25") * Decimal(int(age))
        if v >= low:
            return "normal"
        if v >= low - 2:
            return "borderline"
        return "abnormal"
    if test in SIGNED:
        v = abs(v)
    n_max, b_max = LIMITS[test]
    if v <= n_max:
        return "normal"
    if v <= b_max:
        return "borderline"
    return "abnormal"


def answer(facts):
    age = facts["age_years"]
    results = []
    for t in facts["tests"]:
        results.append({"test": t["test"], "interpretation": classify(t["test"], t["value"], age)})
    abn = sum(1 for r in results if r["interpretation"] == "abnormal")
    bor = sum(1 for r in results if r["interpretation"] == "borderline")
    if abn > 0:
        overall = "refer_ophthalmologist"
    elif bor > 0:
        overall = "recheck_3_months"
    else:
        overall = "no_further_action"
    return {
        "patient_id": facts["patient_id"],
        "results": results,
        "abnormal_count": abn,
        "borderline_count": bor,
        "overall": overall,
    }
