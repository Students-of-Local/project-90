from __future__ import annotations


def _grade(mark: float) -> str:
    if mark >= 93:
        return "A"
    if mark >= 90:
        return "A-"
    if mark >= 87:
        return "B+"
    if mark >= 83:
        return "B"
    if mark >= 80:
        return "B-"
    if mark >= 77:
        return "C+"
    if mark >= 73:
        return "C"
    if mark >= 70:
        return "C-"
    if mark >= 60:
        return "D"
    return "F"


_POINTS = {"A": 4.0, "A-": 3.7, "B+": 3.3, "B": 3.0, "B-": 2.7, "C+": 2.3, "C": 2.0, "C-": 1.7, "D": 1.0, "F": 0.0, "W": 0.0, "INC": 0.0}


def answer(facts: dict) -> dict:
    students = []
    for s in facts["students"]:
        held = s["sessions_held"]
        attended = s["sessions_attended"]
        excused = s["sessions_excused"]
        denom = held - excused
        rate = round(attended / denom * 100, 2) if denom > 0 else 0.0
        withdrew = s["withdrew"] == "yes"
        letter = "W" if withdrew else _grade(s["final_mark"])
        status = "withdrawn" if withdrew else ("complete" if s["final_mark"] is not None else "incomplete")
        students.append({
            "student_id": s["student_id"],
            "name": s["name"],
            "sessions_held": held,
            "sessions_attended": attended,
            "attendance_rate": rate,
            "letter_grade": letter,
            "grade_points": _POINTS[letter],
            "record_status": status,
        })
    return {"course": facts["course"], "term": facts["term"], "students": students}
