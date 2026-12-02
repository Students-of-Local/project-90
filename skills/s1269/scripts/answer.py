from __future__ import annotations


def answer(facts):
    changes = facts["changes"]
    return {
        "change_needed": "yes" if facts["change_requested"] == "yes" and changes else "no",
        "changes": [
            {
                "field": c["field"],
                "old_value": c["old_value"],
                "new_value": c["new_value"],
                "effect": c["effect"],
            }
            for c in changes
        ],
    }
