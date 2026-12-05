"""Deterministic answer key for s0571."""
from __future__ import annotations


def answer(facts: dict) -> dict:
    paperwork = []
    for form in facts["forms"]:
        paperwork.append({"form_name": form["form_name"], "status": form["status"]})
    return {
        "client_name": facts["client_name"],
        "report_date": facts["report_date"],
        "presenting_concern": facts["presenting_concern"],
        "assessment_score": int(facts["assessment_score"]),
        "risk_level": facts["risk_level"],
        "session_count": int(facts["session_count"]),
        "paperwork": paperwork,
    }
