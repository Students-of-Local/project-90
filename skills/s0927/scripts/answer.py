from __future__ import annotations


def answer(facts):
    return {
        "requisition": [
            {"item": it["name"], "quantity": it["quantity"], "unit": it["unit"]}
            for it in facts["items"]
        ]
    }
