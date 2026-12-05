#!/usr/bin/env python3
"""Answer key for skill s1483: per-compartment aircraft cargo load weights.

Conventions (the only place they live):
- load_weight_kg = chart tare_kg + sum of gross_kg of cargo lines assigned to that compartment.
- remaining_kg = max_gross_kg - load_weight_kg (may be negative).
- status = "over_limit" only when load_weight_kg > max_gross_kg (strict); equality is "within_limit".
- total_load_kg = sum of all load_weight_kg.
- overall_status = "over_limit" if any compartment is over, else "within_limits".
- All weights are kilograms, one decimal, no thousands separators.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

_Q = Decimal("0.1")


def _d(value: Any) -> Decimal:
    return Decimal(str(value))


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    flight = facts["flight"]
    compartments = facts["compartments"]
    lines = facts["cargo_lines"]

    out_rows: list[dict[str, Any]] = []
    total = Decimal("0.0")
    overall = "within_limits"

    for row in compartments:
        name = row["name"]
        tare = _d(row["tare_kg"]).quantize(_Q)
        load = tare
        for line in lines:
            if line["compartment"] == name:
                load += _d(line["gross_kg"])
        load = load.quantize(_Q)
        max_gross = _d(row["max_gross_kg"]).quantize(_Q)
        remaining = (max_gross - load).quantize(_Q)
        status = "over_limit" if load > max_gross else "within_limit"
        if status == "over_limit":
            overall = "over_limit"
        total += load
        out_rows.append(
            {
                "name": name,
                "container_id": row["container_id"],
                "tare_kg": float(tare),
                "load_weight_kg": float(load),
                "max_gross_kg": float(max_gross),
                "remaining_kg": float(remaining),
                "status": status,
            }
        )

    return {
        "tail_number": flight["tail_number"],
        "flight_number": flight["flight_number"],
        "compartments": out_rows,
        "total_load_kg": float(total.quantize(_Q)),
        "overall_status": overall,
    }
