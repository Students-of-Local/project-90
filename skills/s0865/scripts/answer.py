from __future__ import annotations


def answer(facts: dict) -> dict:
    missing = facts["records_missing_signature"]
    return {
        "unit": facts["unit"],
        "total_animals": facts["total_animals"],
        "records_filed": facts["records_filed"],
        "records_missing_signature": missing,
        "report_status": "complete" if missing == 0 else "incomplete",
    }
