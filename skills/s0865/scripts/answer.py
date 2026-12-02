from __future__ import annotations


def answer(facts: dict) -> dict:
    total = facts["entries_recorded"] + facts["entries_missing"]
    status = "complete" if facts["entries_missing"] == 0 else "incomplete"
    return {
        "facility": facts["facility"],
        "record_type": facts["record_type"],
        "animal_count": facts["animal_count"],
        "total_entries": total,
        "completion_status": status,
        "sign_off_date": facts["sign_off_date"],
    }
