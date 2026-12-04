from __future__ import annotations

import datetime


def answer(facts: dict) -> dict:
    req = int(facts["changes_required"])
    app = int(facts["changes_applied"])
    if app == 0:
        verified = "no"
    elif app == req:
        verified = "yes"
    else:
        verified = "partial"
    days = int(facts["resolved_on_time_days"])
    opened = datetime.date.fromisoformat(facts["opened_date"])
    follow = opened + datetime.timedelta(days=days + int(facts["follow_up_offset_days"]))
    return {
        "case_id": facts["case_id"],
        "customer_name": facts["customer_name"],
        "problem_category": facts["problem_category"],
        "change_verified": verified,
        "changes_applied": app,
        "changes_required": req,
        "days_to_resolve": days,
        "follow_up_date": follow.isoformat(),
    }
