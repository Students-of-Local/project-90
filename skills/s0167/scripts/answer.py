from __future__ import annotations


def answer(facts: dict) -> dict:
    total = 0.0
    for line in facts["lines"]:
        total += line["declared_value"] * (line["base_rate"] + line["additional_rate"]) / 100.0
    total = round(total, 2)
    return {
        "shipment_id": facts["shipment_id"],
        "currency": "USD",
        "total_duty": total,
        "total_payment": total,
    }
