"""Compute the expected setup records from schedule facts."""
from __future__ import annotations


def _process(name: str) -> str:
    n = name.lower()
    if "zinc" in n:
        return "zinc_plate"
    if "nickel" in n:
        return "nickel_plate"
    if "chrome" in n or "chromium" in n:
        return "chrome_plate"
    return "anodize"


def _summary(amps: float, minutes: int) -> str:
    high = amps >= 100
    long_cycle = minutes >= 45
    if high and long_cycle:
        return "high_current_long_cycle_setup"
    if high:
        return "high_current_setup"
    if long_cycle:
        return "long_cycle_setup"
    return "standard_setup"


def answer(facts: dict) -> dict:
    setups = []
    for r in facts["runs"]:
        setups.append({
            "run_id": r["run_id"],
            "machine": r["machine"],
            "process": _process(r["process"]),
            "bath_chemistry": r["bath_chemistry"],
            "rack_type": r["rack_type"],
            "current_amps": float(r["current_amps"]),
            "duration_min": int(r["duration_min"]),
            "setup_summary": _summary(float(r["current_amps"]), int(r["duration_min"])),
        })
    return {"schedule_id": facts["schedule_id"], "setups": setups}
