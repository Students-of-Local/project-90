"""Answer key for s0813: classify orthoptic test results against reference ranges."""
from __future__ import annotations


def _status(value, lo, hi):
    if value < lo:
        return "below_range"
    if value > hi:
        return "above_range"
    return "within_range"


def answer(facts):
    results = []
    abnormal = 0
    for t in facts["tests"]:
        st = _status(t["value"], t["normal_min"], t["normal_max"])
        if st != "within_range":
            abnormal += 1
        results.append({"test": t["name"], "eye": t["eye"], "status": st})
    if abnormal == 0:
        impression = "normal_findings"
    elif abnormal == 1:
        impression = "single_abnormal_finding"
    else:
        impression = "multiple_abnormal_findings"
    return {
        "patient_id": facts["patient_id"],
        "results": results,
        "abnormal_count": abnormal,
        "impression": impression,
    }
