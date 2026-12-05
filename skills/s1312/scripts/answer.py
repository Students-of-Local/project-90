from __future__ import annotations


def answer(facts):
    events = facts["events"]
    maintenance = sum(1 for e in events if e["kind"] == "maintenance")
    repairs = sum(1 for e in events if e["kind"] == "repair")
    updates = sum(1 for e in events if e["kind"] == "update")
    total = round(sum(e["cost"] for e in events if e["kind"] == "repair"), 2)
    latest = max(e["date"] for e in events)
    return {
        "device_id": facts["device"]["id"],
        "maintenance_count": maintenance,
        "repair_count": repairs,
        "update_count": updates,
        "total_repair_cost": total,
        "latest_service_date": latest,
        "open_updates": list(facts["open_updates"]),
    }
