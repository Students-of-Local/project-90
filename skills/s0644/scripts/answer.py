from __future__ import annotations


def _round2(x: float) -> float:
    return round(x + 0.0, 2)


def answer(facts: dict) -> dict:
    required = list(facts["required_records"])
    students_out = []
    on_file_anywhere: set[str] = set()
    for s in facts["students"]:
        on_file_anywhere.update(s["records_on_file"])
        missing = [r for r in required if r not in s["records_on_file"]]
        att = _round2(s["sessions_attended"] / s["sessions_held"] * 100.0)
        grd = _round2(s["grade_points"] / s["grade_weight"] * 100.0)
        students_out.append({
            "name": s["name"],
            "attendance_rate_percent": att,
            "grade_percent": grd,
            "missing_records": missing,
        })
    top_missing = [r for r in required if r not in on_file_anywhere]
    return {
        "course_code": facts["course_code"],
        "term": facts["term"],
        "students": students_out,
        "missing_records": top_missing,
    }
