from __future__ import annotations

import math
from fractions import Fraction


def _required(quantity, capacity, pct):
    # minutes = quantity * 60 / (capacity * pct / 100), rounded up
    return math.ceil(Fraction(int(quantity) * 6000) / (Fraction(int(capacity)) * pct))


def answer(facts):
    pct = {w["worker_name"]: Fraction(str(w["performance_pct"])) for w in facts["workers"]}
    cap = {m["machine_id"]: int(m["capacity_per_hour"]) for m in facts["machines"]}
    delay = {m["machine_id"]: int(m["delay_minutes"]) for m in facts["machines"]}
    top = max(pct.values())
    out = []
    for j in facts["jobs"]:
        mid = j["machine_id"]
        req = _required(j["quantity"], cap[mid], pct[j["worker_name"]])
        avail = max(0, int(j["due_hours"]) * 60 - delay[mid])
        if req <= avail:
            decision = "run_as_planned"
        elif _required(j["quantity"], cap[mid], top) <= avail:
            decision = "reassign_to_top_worker"
        else:
            decision = "reschedule"
        out.append({
            "job_id": j["job_id"],
            "required_minutes": int(req),
            "available_minutes": int(avail),
            "decision": decision,
        })
    return {"jobs": out}
