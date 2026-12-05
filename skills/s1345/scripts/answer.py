#!/usr/bin/env python3
"""Deterministic answer for family s1345: status report from facts."""
from __future__ import annotations


def answer(facts: dict) -> dict:
    proj = facts["project"]
    sched = facts["schedule"]
    ms = facts["milestones"]
    total = ms["total"]
    done = ms["completed"]
    pct = round(done * 100.0 / total, 1) if total else 0.0
    variance = sched["planned_days"] - sched["actual_days"]
    if variance > 0:
        status = "ahead"
    elif variance == 0:
        status = "on_schedule"
    else:
        status = "behind"
    if done == total:
        nxt = "close_out_milestones" if proj["phase"] == "commissioning" else "proceed_next_phase"
    elif status == "behind":
        nxt = "escalate_delay"
    else:
        nxt = "await_inspection"
    return {
        "project_id": proj["project_id"],
        "site_name": proj["site_name"],
        "phase": proj["phase"],
        "percent_complete": pct,
        "milestones_done": done,
        "milestones_total": total,
        "schedule_variance_days": variance,
        "schedule_status": status,
        "next_action": nxt,
    }
