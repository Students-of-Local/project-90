from __future__ import annotations


def answer(facts):
    return {
        "evidence_types": list(facts["evidence_types"]),
        "properties": [{"description": p["description"]} for p in facts["properties"]],
        "parties": [{"name": p["name"]} for p in facts["parties"]],
    }
