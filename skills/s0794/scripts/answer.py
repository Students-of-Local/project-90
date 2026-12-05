"""Compute the expected documentation record from facts."""
from __future__ import annotations


def answer(facts):
    p = facts["procedure"]
    return {
        "procedure_name": p["name"],
        "procedure_date": p["date"],
        "radiologist": p["radiologist"],
        "performance_status": p["performed"],
        "interpretation": p["interpretation"],
        "outcome": p["outcome"],
    }
