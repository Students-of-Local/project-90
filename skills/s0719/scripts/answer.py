"""Reference answer for s0719: major-repair supervisor notices."""
from __future__ import annotations


def _notice_row(item, threshold):
    rt = item["repair_type"]
    cost = item["estimated_cost"]
    if rt == "none":
        reason, cls = "not_major", "none"
    elif rt == "vendor_service":
        reason, cls = "vendor_service", "major"
    elif rt == "replace_unit":
        reason, cls = "replace_unit", "major"
    elif cost >= threshold:
        reason, cls = "over_threshold", "major"
    else:
        reason, cls = "not_major", "minor"
    if cls != "major":
        notice = "log_only"
    elif item["condition"] == "failed" or item["days_until_needed"] <= 3:
        notice = "call_now"
    else:
        notice = "email_today"
    return {
        "equipment": item["equipment"],
        "supervisor": item["supervisor"],
        "estimated_cost": int(cost),
        "repair_class": cls,
        "reason": reason,
        "notice": notice,
    }


def answer(facts):
    threshold = facts["major_threshold"]
    notices = [_notice_row(it, threshold) for it in facts["items"]]
    return {
        "facility": facts["facility"],
        "major_count": sum(1 for n in notices if n["repair_class"] == "major"),
        "notices": notices,
    }
