from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    """Produce the expected title evidence search intake structure from facts."""
    return {
        "request_id": str(facts["request_id"]),
        "evidence_type": facts["evidence_type"],
        "search_period_years": int(facts["search_period_years"]),
        "property": {
            "parcel_id": str(facts["parcel_id"]),
            "legal_description": str(facts["legal_description"]),
            "county": str(facts["county"]),
            "state": str(facts["state"]),
        },
        "parties": [
            {
                "party_name": str(p["party_name"]),
                "role": str(p["role"]),
            }
            for p in facts.get("parties", [])
        ],
    }
