from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "job_name": facts["job_name"],
        "review_state": facts["review_state"],
        "revision_count": int(facts["revision_count"]),
        "latest_instruction": facts["latest_instruction"],
        "latest_date": facts["latest_date"],
    }
