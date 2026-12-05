#!/usr/bin/env python3
"""Answer key for s0794: procedure documentation record."""
from __future__ import annotations


def _follow_up(performance, interpretation, outcome):
    if outcome == "major_complication":
        return "within_24_hours"
    if outcome == "minor_complication":
        return "within_1_week"
    if performance == "not_completed":
        return "within_1_week"
    if interpretation == "suspicious":
        return "within_2_weeks"
    if interpretation == "indeterminate":
        return "within_30_days"
    return "routine"


def answer(facts):
    entries = []
    complications = 0
    for p in facts["procedures"]:
        if p["outcome"] in ("minor_complication", "major_complication"):
            complications += 1
        entries.append({
            "accession": p["accession"],
            "procedure": p["procedure"],
            "procedure_date": p["procedure_date"],
            "performance": p["performance"],
            "interpretation": p["interpretation"],
            "outcome": p["outcome"],
            "dose_review": "required" if p["fluoro_minutes"] >= 30 else "not_required",
            "follow_up": _follow_up(p["performance"], p["interpretation"], p["outcome"]),
        })
    return {
        "procedures_documented": len(entries),
        "complications_documented": complications,
        "entries": entries,
    }
