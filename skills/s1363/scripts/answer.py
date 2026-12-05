"""Deterministic answer key for s1363. Converts facts to the expected output."""
from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "machine_id": facts["machine_id"],
        "product_type": facts["product_type"],
        "product_name": facts["product_name"],
        "weight_kg": float(facts["weight_kg"]),
        "amount_processed_units": int(facts["amount_processed_units"]),
        "processing_minutes": int(facts["processing_minutes"]),
        "temperature_c": float(facts["temperature_c"]),
    }
