"""Reference answer for family s0719: which equipment repairs are major and who gets notified."""
from __future__ import annotations


def answer(facts):
    limit = facts["major_cost_limit"]
    notices = []
    for it in facts["items"]:
        major = it["estimated_cost"] >= limit or it["repair_type"] == "replacement"
        if not major:
            decision = "no_notice"
        elif it["service_status"] == "out_of_service":
            decision = "notify_urgent"
        else:
            decision = "notify_routine"
        notices.append({
            "equipment": it["equipment"],
            "supervisor": it["supervisor"],
            "decision": decision,
        })
    return {"notices": notices}
