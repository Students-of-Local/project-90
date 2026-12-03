from __future__ import annotations


def _pct(num, den):
    if not den:
        return 0.0
    return round(num / den * 100.0, 1)


def answer(facts):
    students = []
    for s in facts["students"]:
        students.append({
            "name": s["name"],
            "attendance_percent": _pct(s["sessions_attended"], s["sessions_held"]),
            "grade_percent": _pct(s["grade_points"], s["grade_max"]),
            "record_status": s["record_status"],
        })
    return {"course": facts["course"], "students": students}
