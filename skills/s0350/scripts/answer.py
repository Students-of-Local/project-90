from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    total = facts["total_devices"]
    up = facts["devices_up"]
    status = facts["health_level"]
    return {
        "period": facts["period"],
        "total_devices": total,
        "devices_up": up,
        "uptime_percent": facts["uptime_percent"],
        "incident_count": facts["incident_count"],
        "status": status,
    }
