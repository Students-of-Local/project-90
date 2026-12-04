"""Reference answer for family s0383: compile an electrical study data sheet into a report."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _dec(x):
    return Decimal(str(x))


def _pct(measured, limit):
    lim = _dec(limit)
    if lim == 0:
        return Decimal("0.0")
    v = _dec(measured) / lim * Decimal(100)
    return v.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _status(p):
    if p <= Decimal("80.0"):
        return "within_limit"
    if p <= Decimal("100.0"):
        return "near_limit"
    return "exceeds_limit"


def _recommendation(scope, exceed, near):
    if scope == "existing_installation":
        if exceed > 0:
            return "corrective_action_required"
        if near > 0:
            return "monitor_and_plan_upgrade"
        return "no_action_needed"
    if exceed > 0:
        return "revise_design_before_approval"
    if near > 0:
        return "approve_with_design_margin_review"
    return "proceed_as_designed"


def answer(facts):
    rows = facts["items"]
    pcts = [_pct(r["measured"], r["limit"]) for r in rows]
    statuses = [_status(p) for p in pcts]
    order = sorted(range(len(rows)), key=lambda i: (-pcts[i], i))
    ranks = [0] * len(rows)
    for pos, i in enumerate(order):
        ranks[i] = pos + 1
    items = []
    for i, r in enumerate(rows):
        items.append({
            "name": r["name"],
            "utilization_pct": float(pcts[i]),
            "status": statuses[i],
            "rank": ranks[i],
        })
    within = statuses.count("within_limit")
    near = statuses.count("near_limit")
    exceed = statuses.count("exceeds_limit")
    total = sum((_dec(c["amount"]) for c in facts["cost_items"]), Decimal("0"))
    total = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    highest = max(pcts) if pcts else Decimal("0.0")
    scope = facts["scope"]
    return {
        "project_title": facts["project_title"],
        "site": facts["site"],
        "prepared_by": facts["prepared_by"],
        "study_date": facts["study_date"],
        "study_type": facts["study_type"],
        "scope": scope,
        "report_type": "condition_report" if scope == "existing_installation" else "feasibility_report",
        "items": items,
        "summary": {
            "item_count": len(rows),
            "within_count": within,
            "near_count": near,
            "exceed_count": exceed,
            "highest_utilization_pct": float(highest),
            "total_cost": float(total),
            "recommendation": _recommendation(scope, exceed, near),
        },
    }
