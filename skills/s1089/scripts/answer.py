from __future__ import annotations


def answer(facts):
    checks = facts["checks"]
    target = facts["problem"]["target_value"]
    post = checks["post_change_value"]
    resolved = "resolved" if post == target else "not_resolved"
    return {
        "ticket_id": facts["ticket"]["ticket_id"],
        "resolved": resolved,
        "post_change_value": post,
        "verification_date": checks["checked_on"],
    }
