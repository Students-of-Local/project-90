from __future__ import annotations

from datetime import date

LATERAL = ("knee", "shoulder")


def answer(facts):
    region = facts["ordered_region"]
    contrast = facts["ordered_contrast"]
    sig = "pass" if facts["signature"] == "yes" else "fail"
    ind = "pass" if facts["indication"] == "yes" else "fail"
    if region in LATERAL:
        lat = "pass" if facts["ordered_laterality"] in ("left", "right", "bilateral") else "fail"
    else:
        lat = "not_needed"
    days = (date.fromisoformat(facts["exam_date"]) - date.fromisoformat(facts["order_date"])).days
    dt = "pass" if 0 <= days <= 90 else "fail"
    if contrast == "no_contrast":
        saf = "not_needed"
    else:
        saf = "fail" if facts["egfr"] < 30 else "pass"
    match = facts["scheduled_region"] == region and facts["scheduled_contrast"] == contrast
    if region in LATERAL and facts["scheduled_laterality"] != facts["ordered_laterality"]:
        match = False
    sch = "pass" if match else "fail"
    if "fail" in (sig, ind, lat, dt):
        dec = "return_to_physician"
    elif saf == "fail":
        dec = "hold_contrast_safety"
    elif sch == "fail":
        dec = "correct_schedule"
    else:
        dec = "confirm_exam"
    return {
        "order_number": facts["order_number"],
        "prescribed_region": region,
        "prescribed_contrast": contrast,
        "signature_check": sig,
        "indication_check": ind,
        "laterality_check": lat,
        "order_date_check": dt,
        "contrast_safety_check": saf,
        "schedule_check": sch,
        "decision": dec,
    }
