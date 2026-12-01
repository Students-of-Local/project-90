from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "action": facts["action"],
        "client": facts["client"],
        "amount": float(facts["amount"]),
    }
