from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "order_number": facts["order_number"],
        "work_type": facts["work_type"],
        "quantity": int(facts["quantity"]),
        "unit": facts["unit"],
        "materials": [
            {"name": m["name"], "amount": int(m["amount"])} for m in facts["materials"]
        ],
    }
