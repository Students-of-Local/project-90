from __future__ import annotations


def answer(facts: dict) -> dict:
    s = facts["shipment"]
    received = s["received_count"]
    rejected = s["rejected_count"]
    usable = received - rejected
    pct = round(usable / received * 100, 1)
    return {
        "shipment_id": s["shipment_id"],
        "usable_count": usable,
        "usable_percent": pct,
    }
