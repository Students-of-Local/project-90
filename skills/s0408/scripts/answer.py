"""Reference answer for family s0408: shift work-assignment plan."""
from __future__ import annotations


def answer(facts):
    limit = int(facts["overtime_limit_min"])
    out_jobs = []
    needing = 0
    for job in facts["jobs"]:
        units = int(job["units"])
        rate = int(job["rate_per_hr"])
        eff = int(job["efficiency_pct"])
        delay = int(job["delay_min"])
        slot = int(job["window_min"])
        den = rate * eff
        if den > 0:
            run = -(-(units * 6000) // den)
        else:
            run = 0
        required = run + delay
        over = required - slot
        if over < 0:
            over = 0
        if over == 0:
            action = "on_plan"
        elif over <= limit:
            action = "overtime"
        else:
            action = "reassign"
        if action != "on_plan":
            needing += 1
        out_jobs.append({
            "job_id": job["job_id"],
            "worker": job["worker"],
            "machine": job["machine"],
            "slot_minutes": slot,
            "required_minutes": required,
            "overrun_minutes": over,
            "action": action,
        })
    return {"jobs": out_jobs, "jobs_needing_action": needing}
