from __future__ import annotations


def answer(facts: dict) -> dict:
    limit = facts["budget_limit"]
    running = 0
    rows = []
    for t in facts["transactions"]:
        running += t["amount"]
        rows.append({
            "id": t["id"],
            "category": t["category"],
            "amount": t["amount"],
            "authorized": t["authorized"] == "yes",
            "within_budget": running <= limit,
        })
    total = running - limit
    over = total if total > 0 else 0
    return {"transactions": rows, "total_over_budget": over}
