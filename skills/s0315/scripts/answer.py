from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    project_id = str(facts["project_id"])
    deliverable_id = str(facts["deliverable_id"])
    min_pass = float(facts["min_pass_rate_pct"])
    actual_pass = float(facts["actual_pass_rate_pct"])
    max_defects = int(facts["max_critical_defects"])
    actual_defects = int(facts["actual_critical_defects"])

    meets = (actual_pass >= min_pass) and (actual_defects <= max_defects)

    if meets:
        decision = "APPROVED"
    elif actual_defects > max_defects:
        decision = "REJECTED"
    else:
        decision = "REVISE_AND_RESUBMIT"

    return {
        "project_id": project_id,
        "deliverable_id": deliverable_id,
        "test_pass_rate_pct": actual_pass,
        "critical_defects_count": actual_defects,
        "meets_quality_standards": meets,
        "submission_decision": decision,
    }
