from __future__ import annotations


def answer(facts):
    limit = facts["budget_limit"]
    running = 0.0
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
    return {"transactions": rows, "total_spent": running}
