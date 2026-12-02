from __future__ import annotations


def answer(facts):
    return {
        "branch": facts["branch"],
        "checkouts": int(facts["checkouts"]),
        "returns": int(facts["returns"]),
        "overdue_items": int(facts["overdue_items"]),
        "items_in_repair": int(facts["items_in_repair"]),
        "equipment_loans": int(facts["equipment_loans"]),
        "status": facts["status"],
    }
