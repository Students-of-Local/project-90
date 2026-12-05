from __future__ import annotations


def answer(facts):
    abnormal = facts["abnormal_count"]
    status = "normal" if abnormal == 0 else "abnormal"
    return {
        "patient_id": facts["patient_id"],
        "test_type": facts["test_type"],
        "summary_status": status,
        "abnormal_findings_count": abnormal,
        "report_text": facts["report_text"],
    }
