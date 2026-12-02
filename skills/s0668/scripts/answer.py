from __future__ import annotations

import math


def _grade(score: float) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def answer(facts: dict) -> dict:
    records = []
    for r in facts["records"]:
        rate = round(r["sessions_attended"] / r["sessions_held"] * 100, 1)
        records.append({
            "student_id": r["student_id"],
            "attendance_rate": rate,
            "final_grade": _grade(r["score_percent"]),
        })
    return {"course_code": facts["course_code"], "records": records}
