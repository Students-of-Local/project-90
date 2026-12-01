from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "evidence_id": facts["evidence_id"],
        "destination": facts["destination"],
        "purpose": "legal_proceeding",
        "submitted_on": facts["submitted_on"],
    }
