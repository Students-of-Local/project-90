#!/usr/bin/env python3
from __future__ import annotations


def answer(facts):
    records = []
    for entry in facts.get("entries", []):
        code = str(entry.get("cause_code", ""))
        prefix = code.split("-", 1)[0].strip().upper()
        mapping = {
            "MECH": "mechanical",
            "ELEC": "electrical",
            "SENS": "sensor",
            "FEED": "material_feed",
            "OPER": "operator",
        }
        cause_category = mapping.get(prefix, "unknown")
        downtime = entry.get("downtime_min", 0)
        if isinstance(downtime, str):
            downtime = int(downtime.replace(",", "").strip())
        else:
            downtime = int(downtime)
        records.append({
            "work_order": entry.get("work_order", ""),
            "machine_id": entry.get("machine_id", ""),
            "line": entry.get("line", ""),
            "reported_at": entry.get("reported_at", ""),
            "symptom": entry.get("symptom", ""),
            "cause_category": cause_category,
            "downtime_min": downtime,
            "action_taken": entry.get("action_taken", ""),
            "status": entry.get("status", ""),
        })
    return {"records": records}
