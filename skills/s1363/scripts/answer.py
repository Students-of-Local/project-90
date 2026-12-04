from __future__ import annotations


def answer(facts: dict) -> dict:
    batch = facts["batch"]
    product = facts["product"]
    return {
        "batch_id": batch["id"],
        "product_name": product["name"],
        "product_type": product["kind"],
        "line": facts["line"],
        "weight_kg": float(batch["weight_kg"]),
        "units_processed": int(batch["units_processed"]),
        "start_time": batch["start_time"],
        "end_time": batch["end_time"],
        "temperature_c": float(batch["temperature_c"]),
    }
