"""Reference answer for s0315: deliverable submission gate."""
from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction


def answer(facts):
    min_rate = Fraction(str(facts["min_pass_rate_percent"]))
    max_major = int(facts["max_major_defects"])
    sub = date.fromisoformat(facts["submission_date"])
    results = []
    submitted = 0
    held = 0
    for d in facts["deliverables"]:
        passed = int(d["tests_passed"])
        total = int(d["tests_total"])
        rate = Fraction(passed * 100, total)
        failed = []
        if int(d["critical_open"]) >= 1:
            failed.append("critical_defects")
        if int(d["major_open"]) > max_major:
            failed.append("major_defects")
        if rate < min_rate:
            failed.append("pass_rate")
        if d["signoff"] != "signed":
            failed.append("signoff")
        rate_dec = Decimal(rate.numerator) / Decimal(rate.denominator)
        rate_out = float(rate_dec.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        due = date.fromisoformat(d["due_date"])
        days_late = max(0, (sub - due).days)
        decision = "submit" if not failed else "hold"
        if decision == "submit":
            submitted += 1
        else:
            held += 1
        results.append({
            "name": d["name"],
            "decision": decision,
            "failed_checks": failed,
            "pass_rate_percent": rate_out,
            "timing": "late" if days_late > 0 else "on_time",
            "days_late": days_late,
        })
    if held == 0:
        batch = "all_submitted"
    elif submitted == 0:
        batch = "none_submitted"
    else:
        batch = "partial"
    return {
        "project": facts["project_name"],
        "results": results,
        "submitted_count": submitted,
        "held_count": held,
        "batch_status": batch,
    }
