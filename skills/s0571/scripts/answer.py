from __future__ import annotations


def answer(facts):
    forms = [
        {
            "form_type": f["form_type"],
            "status": f["status"],
            "due_date": f["due_date"],
        }
        for f in facts["forms"]
    ]
    attended = facts["scheduled_sessions"] - facts["missed_sessions"]
    return {
        "client_id": facts["client_id"],
        "report_period_start": facts["period_start"],
        "report_period_end": facts["period_end"],
        "sessions_attended": attended,
        "sessions_missed": facts["missed_sessions"],
        "diagnosis_status": facts["diagnosis_state"],
        "treatment_status": facts["treatment_state"],
        "paperwork_entries": forms,
    }
