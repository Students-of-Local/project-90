"""Compute setup changes from schedule facts."""
from __future__ import annotations


def answer(facts):
    jobs = facts["jobs"]
    setups = []
    prev_bath = None
    for i, job in enumerate(jobs):
        bath = job["bath"]
        if i == 0:
            change = "first_job"
        elif bath == prev_bath:
            change = "none"
        else:
            change = "bath_change"
        setups.append({"job_no": job["job_no"], "bath": bath, "setup_change": change})
        prev_bath = bath
    return {"machine_id": facts["machine_id"], "setups": setups}
