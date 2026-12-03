from __future__ import annotations


def answer(facts):
    out = []
    for m in facts["malfunctions"]:
        out.append({
            "machine_id": m["machine_id"],
            "date": m["date"],
            "time": m["time"],
            "malfunction_type": m["malfunction_type"],
            "description": m["description"],
            "action_taken": m["action_taken"],
            "downtime_minutes": int(m["downtime_minutes"]),
        })
    return {"malfunctions": out}
