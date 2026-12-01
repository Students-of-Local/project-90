from __future__ import annotations


def answer(facts):
    held = facts["sessions_held"]
    attended = facts["sessions_attended"]
    rate = round(attended / held * 100, 2) if held else 0.0
    grade = round(0.4 * facts["assignment_score"] + 0.6 * facts["exam_score"], 2)
    return {
        "student": facts["student"],
        "course": facts["course"],
        "attendance": {
            "sessions_held": held,
            "sessions_attended": attended,
            "attendance_rate_percent": rate,
        },
        "final_grade": grade,
    }
