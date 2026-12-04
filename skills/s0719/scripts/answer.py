from __future__ import annotations


def answer(facts):
    threshold = facts["major_threshold"]
    items = []
    count = 0
    for it in facts["items"]:
        cost_major = it["repair_cost"] >= threshold
        vendor = it["service"] == "vendor_required"
        if cost_major and vendor:
            reason = "cost_and_vendor"
        elif cost_major:
            reason = "cost_at_or_over_threshold"
        elif vendor:
            reason = "vendor_service_required"
        else:
            reason = "not_major"
        if reason == "not_major":
            decision = "no_notice"
            priority = "none"
        else:
            decision = "notify_supervisor"
            priority = "urgent" if it["status"] == "down" else "routine"
            count += 1
        items.append({
            "equipment": it["equipment"],
            "decision": decision,
            "reason": reason,
            "priority": priority,
        })
    return {
        "supervisor": facts["supervisor"],
        "overall": "notify_supervisor" if count > 0 else "no_notice_needed",
        "notify_count": count,
        "items": items,
    }
