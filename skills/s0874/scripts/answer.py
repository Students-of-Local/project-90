"""Deterministic answer for s0874: map facts to the patient record entry."""
from __future__ import annotations


def answer(facts: dict) -> dict:
    p = facts["patient"]
    v = facts["vitals"]
    e = facts["eating"]
    b = facts["behavior"]
    pr = facts["progress"]
    t = facts["treatments"]
    d = facts["discharge"]
    return {
        "patient_name": p["name"],
        "unit": p["unit"],
        "temperature_c": v["temperature_c"],
        "pulse_bpm": v["pulse_bpm"],
        "systolic_mmhg": v["systolic_mmhg"],
        "diastolic_mmhg": v["diastolic_mmhg"],
        "respirations_per_min": v["respirations_per_min"],
        "meals_taken": e["meals_taken"],
        "meals_scheduled": e["meals_scheduled"],
        "intake": e["intake"],
        "behavior": b["observation"],
        "agitation_episodes": b["agitation_episodes"],
        "goal_status": pr["goal_status"],
        "medication_given": t["medication_given"],
        "doses_given": t["doses_given"],
        "doses_ordered": t["doses_ordered"],
        "discharge_plan_status": d["plan_status"],
        "target_discharge_date": d["target_date"],
    }
