"""Compute the expected treasury monitoring answer from facts."""
from __future__ import annotations


def answer(facts: dict) -> dict:
    checks = []
    all_ok = True
    for r in facts["reserves"]:
        bal = r["balance"]
        mn = r["required_minimum"]
        if bal < mn:
            status = "below"
            all_ok = False
        elif bal == mn:
            status = "meets"
        else:
            status = "exceeds"
        checks.append({"name": r["name"], "status": status})
    cf = facts["cash_flow"]
    cash_ok = cf["net_operating"] >= cf["compliance_floor"]
    return {
        "entity": facts["entity"],
        "period": facts["period"],
        "reserve_checks": checks,
        "cash_flow_compliant": cash_ok,
        "all_requirements_met": bool(all_ok and cash_ok),
    }
