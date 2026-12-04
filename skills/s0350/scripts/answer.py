from __future__ import annotations


def answer(facts):
    total_hours = facts["devices_total"] * facts["hours_in_month"]
    availability = round((1 - facts["devices_down_hours"] / total_hours) * 100, 2)
    meets = "yes" if availability >= facts["uptime_target"] else "no"
    incident_rate = round(facts["incidents"] / facts["devices_total"] * 100, 2)
    bw = round(facts["bandwidth_peak_mbps"] / facts["bandwidth_capacity_mbps"] * 100, 2)
    return {
        "site": facts["site"],
        "month": facts["month"],
        "availability_percent": availability,
        "meets_target": meets,
        "incident_rate_per_100_devices": incident_rate,
        "bandwidth_utilization_percent": bw,
    }
