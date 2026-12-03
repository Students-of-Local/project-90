from __future__ import annotations


def answer(facts):
    p = facts["attendance"]["days_possible"]
    a = facts["attendance"]["days_absent"]
    rate = round((p - a) * 100.0 / p, 1) if p else 0.0
    complete = bool(facts["student"]["student_id"]) and bool(facts["enrollment"]["term_start"])
    return {
        "student_id": facts["student"]["student_id"],
        "name": facts["student"]["name"],
        "program": facts["enrollment"]["program"],
        "status": facts["enrollment"]["status"],
        "attendance_rate_percent": rate,
        "record_complete": complete,
    }
