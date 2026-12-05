"""Deterministic answer for the s0551 remote sensing correction task."""
from __future__ import annotations


def _r3(x: float) -> float:
    return round(x, 3)


def answer(facts: dict) -> dict:
    raw = float(facts["raw_value"])
    skew = _r3(raw * float(facts["skew_factor"]))
    atmos = _r3(raw * float(facts["atmos_factor"]))
    corrected = _r3(raw - skew - atmos)
    return {
        "sensor_id": facts["sensor_id"],
        "raw_value": raw,
        "skew_correction": skew,
        "atmospheric_correction": atmos,
        "corrected_value": corrected,
    }
