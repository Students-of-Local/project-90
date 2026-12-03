"""Reference answer for family s0315: gate project deliverables against quality standards."""
from __future__ import annotations

from fractions import Fraction


def _reason(d, min_rate, max_major):
    if d["critical_defects"] >= 1:
        return "critical_defects_open"
    if d["signoff"] != "approved":
        return "signoff_not_approved"
    if d["tests_passed"] * 100 < min_rate * d["tests_run"]:
        return "pass_rate_below_minimum"
    if d["major_defects"] > max_major:
        return "major_defects_over_limit"
    if d["documentation"] != "complete":
        return "documentation_incomplete"
    return "meets_standards"


def answer(facts):
    min_rate = Fraction(str(facts["min_pass_rate_percent"]))
    max_major = facts["max_major_defects"]
    rows = []
    submitted = 0
    held = 0
    for d in facts["deliverables"]:
        reason = _reason(d, min_rate, max_major)
        if reason == "meets_standards":
            decision = "submit"
            submitted += 1
        else:
            decision = "hold"
            held += 1
        rows.append({"name": d["name"], "decision": decision, "reason": reason})
    if held == 0:
        status = "submit_all"
    elif submitted == 0:
        status = "hold_all"
    else:
        status = "submit_partial"
    return {
        "project_name": facts["project_name"],
        "recipient": facts["recipient"],
        "deliverables": rows,
        "submitted_count": submitted,
        "held_count": held,
        "package_status": status,
    }
