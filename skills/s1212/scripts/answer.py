from __future__ import annotations


def answer(facts: dict) -> dict:
    materials = [
        {"name": m["name"], "quantity": int(m["quantity"])}
        for m in facts["materials"]
    ]
    return {
        "job_id": facts["job_id"],
        "work_type": facts["work_type"],
        "quantity": int(facts["quantity"]),
        "unit": facts["unit"],
        "materials": materials,
    }
