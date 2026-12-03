from __future__ import annotations


def answer(facts: dict) -> dict:
    total = facts["sessions_total"]
    attended = facts["sessions_attended"]
    attendance = round(attended / total * 100, 1) if total else 0.0
    weight_sum = 0.0
    weighted = 0.0
    for a in facts["assessments"]:
        pct = a["score"] / a["max_score"] * 100 if a["max_score"] else 0.0
        weighted += pct * a["weight_percent"]
        weight_sum += a["weight_percent"]
    course = round(weighted / weight_sum, 1) if weight_sum else 0.0
    if course >= 90:
        letter = "A"
    elif course >= 80:
        letter = "B"
    elif course >= 70:
        letter = "C"
    elif course >= 60:
        letter = "D"
    else:
        letter = "F"
    status = "complete" if facts["record_fields_present"] == facts["record_fields_required"] else "incomplete"
    return {
        "student": facts["student"],
        "attendance_rate_percent": attendance,
        "course_score_percent": course,
        "letter_grade": letter,
        "record_status": status,
    }
