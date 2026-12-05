from __future__ import annotations


def _hours(minutes: int) -> float:
    return round(minutes / 60.0, 2)


def _limit_status(driving_hours: float, limit: float) -> str:
    if abs(driving_hours - limit) < 1e-9:
        return "at_limit"
    if driving_hours > limit:
        return "limit_exceeded"
    return "within_limits"


def answer(facts: dict) -> dict:
    duty_log = []
    for day in facts["days"]:
        drive_h = _hours(day["driving_minutes"])
        duty_log.append({
            "date": day["date"],
            "driving_hours": drive_h,
            "on_duty_not_driving_hours": _hours(day["on_duty_minutes"]),
            "off_duty_hours": _hours(day["off_duty_minutes"]),
            "limit_status": _limit_status(drive_h, float(day["driving_limit_hours"])),
        })
    state = facts["vehicle"]["service_state"]
    return {
        "driver": facts["driver"]["name"],
        "vehicle_unit": facts["vehicle"]["unit"],
        "duty_log": duty_log,
        "service_status": {
            "status": state,
            "last_service_date": facts["days"][-1]["date"],
            "open_defects": int(facts["vehicle"]["defects_open"]),
        },
    }
