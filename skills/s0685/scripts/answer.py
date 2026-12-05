"""Answer key for s0685: student records audit."""
from __future__ import annotations

DOC_FIELDS = ("birth_certificate", "immunization", "emergency_contact")


def decide(attendance_check, problem_count):
    if attendance_check == "mismatch" and problem_count > 0:
        return "correct_and_request"
    if attendance_check == "mismatch":
        return "correct_attendance"
    if problem_count > 0:
        return "request_documents"
    return "no_action"


def answer(facts):
    out = []
    flagged = 0
    for r in facts["records"]:
        total = r["days_present"] + r["days_absent"]
        att = "matches" if total == r["days_enrolled"] else "mismatch"
        problems = sum(1 for k in DOC_FIELDS if r[k] != "on_file")
        act = decide(att, problems)
        if act != "no_action":
            flagged += 1
        out.append({
            "student": r["student"],
            "attendance_check": att,
            "problem_count": problems,
            "action": act,
        })
    return {"school": facts["school"], "records": out, "flagged_count": flagged}
