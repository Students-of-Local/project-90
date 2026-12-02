"""Compute the expected production record from facts."""
from __future__ import annotations

DATE = "2026-01-01"


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def answer(facts: dict) -> dict:
    r = facts["run"]
    start = r["start_time"]
    end = r["end_time"]
    minutes = _minutes(end) - _minutes(start)
    return {
        "machine": r["machine"],
        "product_type": r["product_type"],
        "product_name": r["product_name"],
        "input_weight_kg": float(r["input_weight_kg"]),
        "output_weight_kg": float(r["output_weight_kg"]),
        "units_processed": int(r["units_processed"]),
        "start_time": f"{DATE}T{start}:00Z",
        "end_time": f"{DATE}T{end}:00Z",
        "processing_minutes": minutes,
        "setpoint_temp_c": float(r["setpoint_temp_c"]),
    }
