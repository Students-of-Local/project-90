#!/usr/bin/env python3
"""Reference answer for family s0221: audit findings report.

Conventions (all live here):
- diff = recorded - audited; amount = abs(diff), whole dollars.
- severity: 0 -> none; <= trivial -> trivial; >= materiality -> material; else reportable.
- action: amount 0 -> no_action; else by cause map; other/none -> investigate.
- conclusion: total_absolute >= materiality -> material_misstatement; > 0 -> exceptions_noted; else no_exceptions.
"""
from __future__ import annotations

ACTIONS = {
    "pricing_error": "correct_price",
    "cutoff": "move_period",
    "unsupported": "obtain_support",
    "duplicate": "reverse_entry",
    "other": "investigate",
    "none": "investigate",
}


def answer(facts):
    materiality = facts["materiality"]
    trivial = facts["trivial_threshold"]
    findings = []
    total = 0
    net = 0
    count = 0
    for it in facts["items"]:
        diff = it["recorded"] - it["audited"]
        amt = abs(diff)
        if diff > 0:
            direction = "overstated"
        elif diff < 0:
            direction = "understated"
        else:
            direction = "agreed"
        if amt == 0:
            severity = "none"
            action = "no_action"
        else:
            if amt <= trivial:
                severity = "trivial"
            elif amt >= materiality:
                severity = "material"
            else:
                severity = "reportable"
            action = ACTIONS.get(it["cause"], "investigate")
            count += 1
        total += amt
        net += diff
        findings.append({
            "ref": it["ref"],
            "direction": direction,
            "amount": amt,
            "severity": severity,
            "action": action,
        })
    if total >= materiality:
        conclusion = "material_misstatement"
    elif total > 0:
        conclusion = "exceptions_noted"
    else:
        conclusion = "no_exceptions"
    return {
        "client": facts["client"],
        "findings": findings,
        "exception_count": count,
        "total_absolute": total,
        "net_misstatement": net,
        "conclusion": conclusion,
    }
