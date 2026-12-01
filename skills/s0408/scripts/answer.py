from __future__ import annotations


def answer(facts):
    total = facts["demand_hours"] + facts["delay_hours"]
    workers = facts["workers"]
    machines = facts["machines"]
    out = []
    remaining = total
    for m in machines:
        cap = m["capacity_hours"]
        for w in workers:
            if remaining <= 0 or cap <= 0:
                break
            hrs = min(cap, remaining)
            out.append({"worker": w["name"], "machine": m["name"], "hours": float(hrs)})
            cap -= hrs
            remaining -= hrs
    return {"assignments": out}
