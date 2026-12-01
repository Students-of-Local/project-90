from __future__ import annotations


def answer(facts: dict) -> dict:
    submitted = facts["submission_date"] != "none"
    on_time = submitted and facts["submission_date"] <= facts["due_date"]
    passed = facts["quality_criteria_passed"]
    total = facts["quality_criteria_total"]
    return {
        "deliverable": facts["deliverable"],
        "submitted": submitted,
        "on_time": on_time,
        "quality_criteria_passed": passed,
        "quality_criteria_total": total,
        "meets_quality_standards": total > 0 and passed == total,
    }
