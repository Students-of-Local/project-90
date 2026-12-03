from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "job_id": facts["job_id"],
        "process": facts["process"],
        "base_material": facts["base_material"],
        "part_length_mm": facts["part_length_mm"],
        "tolerance_mm": facts["tolerance_mm"],
        "quantity": facts["quantity"],
        "due_date": facts["due_date"],
        "schedule_status": facts["schedule_status"],
    }
