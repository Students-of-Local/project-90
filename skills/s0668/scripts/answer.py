from __future__ import annotations


def _grade(percent: float, cutoffs: dict) -> str:
    for letter in ("A", "B", "C", "D"):
        if percent >= cutoffs[letter]:
            return letter
    return "F"


def answer(facts: dict) -> dict:
    records = []
    for s in facts["students"]:
        rate = round(s["sessions_attended"] / s["sessions_held"] * 100, 1)
        if s["record_status"] == "missing_grade":
            letter = "none"
        else:
            letter = _grade(s["course_percent"], facts["grade_cutoffs"])
        records.append({
            "name": s["name"],
            "attendance_rate": rate,
            "letter_grade": letter,
            "record_status": s["record_status"],
        })
    return {"course": facts["course"], "records": records}
