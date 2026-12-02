from __future__ import annotations


def answer(facts: dict) -> dict:
    workers = facts["workers"]
    machines = facts["machines"]
    start_week = facts["delay_weeks"] + 1
    assignments = []
    for job in facts["jobs"]:
        machine = None
        for m in machines:
            if m["capacity_hours"] >= job["required_hours"]:
                machine = m["name"]
                break
        if machine is None:
            machine = machines[0]["name"]
        assignments.append({
            "job": job["name"],
            "worker": workers[0]["name"],
            "machine": machine,
            "hours": job["required_hours"],
            "start_week": start_week,
        })
    return {"assignments": assignments}
