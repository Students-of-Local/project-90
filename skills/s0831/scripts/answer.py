"""Answer key for s0831: compare echo measurements to reference standards."""
from __future__ import annotations


def _status(value, low, high):
    if value < low:
        return "below_range"
    if value > high:
        return "above_range"
    return "within_range"


def answer(facts):
    findings = []
    abnormal = 0
    for m in facts["measurements"]:
        st = _status(m["value"], m["ref_low"], m["ref_high"])
        if st != "within_range":
            abnormal += 1
        findings.append({"label": m["label"], "kind": m["kind"], "status": st})
    return {
        "findings": findings,
        "abnormal_count": abnormal,
        "overall": "abnormal_found" if abnormal else "all_within_range",
    }
