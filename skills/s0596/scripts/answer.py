from __future__ import annotations


def answer(facts):
    parties = [{"name": p["name"], "role": p["role"]} for p in facts["parties"]]
    return {
        "evidence_types": list(facts["evidence_requested"]),
        "property_description": facts["property"]["description"],
        "parties": parties,
    }
