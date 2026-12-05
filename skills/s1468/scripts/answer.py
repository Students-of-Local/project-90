from __future__ import annotations

from datetime import datetime
from typing import Any


def _dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    reg = facts["regulations"]
    totals = {"driving": 0.0, "on_duty_not_driving": 0.0, "off_duty": 0.0, "sleeper": 0.0}
    for event in facts["duty_events"]:
        hours = (_dt(event["end"]) - _dt(event["start"])).total_seconds() / 3600.0
        totals[event["duty_status"]] += hours

    driving = round(totals["driving"], 1)
    on_duty = round(totals["driving"] + totals["on_duty_not_driving"], 1)
    off_duty = round(totals["off_duty"] + totals["sleeper"], 1)
    cycle = round(reg["cycle_hours_used_before"] + on_duty, 1)

    codes: list[str] = []
    if driving > reg["max_driving_hours"] + 1e-9:
        codes.append("driving_over_limit")
    if on_duty > reg["max_on_duty_hours"] + 1e-9:
        codes.append("on_duty_over_limit")
    if off_duty < reg["min_off_duty_hours"] - 1e-9:
        codes.append("off_duty_under_min")
    if cycle > reg["cycle_limit_hours"] + 1e-9:
        codes.append("cycle_over_limit")
    if not codes:
        codes = ["none"]

    statuses: list[dict[str, Any]] = []
    for rec in facts["service_records"]:
        miles_remaining = rec["interval_miles"] - (rec["current_odometer"] - rec["last_service_odometer"])
        days_remaining = rec["interval_days"] - (_dt(rec["current_date"]) - _dt(rec["last_service_date"])).days
        if miles_remaining < 0 or days_remaining < 0:
            status = "overdue"
        elif miles_remaining <= 500 or days_remaining <= 7:
            status = "due_soon"
        else:
            status = "ok"
        statuses.append({
            "service_type": rec["service_type"],
            "status": status,
            "miles_until_due": max(0, miles_remaining),
            "days_until_due": max(0, days_remaining),
        })

    service_compliant = "noncompliant" if any(s["status"] == "overdue" for s in statuses) else "compliant"
    return {
        "log_date": facts["log_date"],
        "total_driving_hours": driving,
        "total_on_duty_hours": on_duty,
        "total_off_duty_hours": off_duty,
        "cycle_hours_after": cycle,
        "hours_compliant": "violation" if codes != ["none"] else "compliant",
        "violation_codes": codes,
        "service_statuses": statuses,
        "service_compliant": service_compliant,
    }
