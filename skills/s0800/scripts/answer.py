"""Answer key for s0800: summarize a neurodiagnostic worksheet for the physician."""
from __future__ import annotations


def _status(value, low, high):
    if value < low:
        return "below_range"
    if value > high:
        return "above_range"
    return "within_range"


def answer(facts):
    findings = []
    for f in facts["findings"]:
        findings.append({
            "parameter": f["parameter"],
            "status": _status(f["value"], f["low"], f["high"]),
        })
    count = sum(1 for f in findings if f["status"] != "within_range")
    critical = facts["critical_finding"] == "yes"
    overall = "abnormal" if (count > 0 or critical) else "normal"
    delivery = "phone" if critical else facts["delivery_preference"]
    return {
        "report_type": facts["study_type"],
        "patient_id": facts["patient_id"],
        "physician": facts["physician"],
        "delivery": delivery,
        "findings": findings,
        "abnormal_count": count,
        "overall": overall,
    }
