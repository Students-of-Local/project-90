from __future__ import annotations


def answer(facts: dict) -> dict:
    compliant = facts["compliant"] == "yes"
    return {
        "entity": facts["entity_name"],
        "method_category": facts["method_category"],
        "verdict": "compliant" if compliant else "non-compliant",
        "reason": (
            "method matches statutory requirement"
            if compliant
            else "method differs from statutory requirement"
        ),
    }
