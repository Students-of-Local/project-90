from __future__ import annotations


def answer(facts: dict) -> dict:
    counts = {"purchase": 0, "sale": 0, "requisition": 0}
    totals = {"purchase": 0, "sale": 0, "requisition": 0}
    for e in facts["entries"]:
        t = e["record_type"]
        counts[t] += 1
        totals[t] = round(totals[t] + e["amount"], 2)
    return {
        "store": facts["store"],
        "counts": counts,
        "totals": totals,
    }
