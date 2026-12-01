from __future__ import annotations


def answer(facts):
    return {
        "network_type": facts["network_type"],
        "equipment": list(facts["equipment"]),
        "purpose": facts["purpose"],
        "parameters": [{"name": p["name"], "value": p["value"]} for p in facts["parameters"]],
    }
