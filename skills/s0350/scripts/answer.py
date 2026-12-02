from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    monitored_hours = facts["total_monitored_hours"]
    downtime_minutes = facts["downtime_minutes"]
    monitored_minutes = monitored_hours * 60

    if monitored_minutes <= 0:
        uptime_percent = 100.0
    else:
        uptime_frac = (monitored_minutes - downtime_minutes) / monitored_minutes
        uptime_percent = round(uptime_frac * 100.0, 4)

    sla_target = facts["sla_target_percent"]
    sla_met = uptime_percent >= sla_target

    return {
        "reporting_month": str(facts["reporting_month"]),
        "network_zone": str(facts["network_zone"]),
        "uptime_percent": float(uptime_percent),
        "sla_met": bool(sla_met),
        "total_incidents": int(facts["incident_count"]),
        "avg_latency_ms": round(float(facts["avg_latency_ms"]), 2),
        "packet_loss_percent": round(float(facts["packet_loss_percent"]), 2),
        "health_status": str(facts["health_status"]),
    }
