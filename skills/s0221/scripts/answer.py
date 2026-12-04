"""Answer key for the audit findings report family s0221."""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

REC = {
    "training": "train_staff",
    "system": "enforce_system_control",
    "policy_gap": "document_procedure",
    "oversight": "add_supervisory_review",
    "override": "restrict_and_monitor_overrides",
    "none_noted": "no_action",
}


def _d(x):
    return Decimal(str(x))


def _round(x, q):
    return x.quantize(Decimal(q), rounding=ROUND_HALF_UP)


def answer(facts):
    mat = _d(facts["materiality"])
    rows = []
    counts = {"high": 0, "medium": 0, "low": 0, "no_exception": 0}
    total_ex = 0
    total_proj = 0
    open_items = 0
    for f in facts["findings"]:
        ex = int(f["exceptions"])
        ss = _d(f["sample_size"])
        sv = _d(f["sample_value"])
        if ss > 0:
            rate = _round(_d(ex) * 100 / ss, "0.1")
        else:
            rate = Decimal("0.0")
        if sv > 0:
            proj = _round(_d(f["error_amount"]) * _d(f["population_value"]) / sv, "1")
        else:
            proj = Decimal(0)
        if ex == 0:
            sev = "no_exception"
        elif proj >= mat:
            sev = "high"
        elif proj * 2 >= mat or rate >= 10:
            sev = "medium"
        else:
            sev = "low"
        counts[sev] += 1
        resp = f["management_response"]
        if sev == "no_exception":
            status = "closed"
            rec = "no_action"
        else:
            rec = REC[f["cause"]]
            if resp in ("disagreed", "no_response"):
                status = "open_unresolved"
            else:
                status = "open_in_remediation"
        if status != "closed":
            open_items += 1
        total_ex += ex
        total_proj += int(proj)
        rows.append({
            "control_ref": f["control_ref"],
            "area": f["area"],
            "condition": f["condition"],
            "criteria": f["criteria"],
            "cause": f["cause"],
            "exceptions": ex,
            "exception_rate_pct": float(rate),
            "projected_misstatement": int(proj),
            "severity": sev,
            "recommendation": rec,
            "management_response": resp,
            "status": status,
        })
    rd = date.fromisoformat(facts["report_date"])
    if counts["high"] >= 1:
        opinion = "ineffective"
    elif counts["medium"] + counts["low"] >= 1:
        opinion = "effective_with_exceptions"
    else:
        opinion = "effective"
    agg = "at_or_above_materiality" if Decimal(total_proj) >= mat else "below_materiality"
    return {
        "entity": facts["entity"],
        "audit_period": facts["audit_period"],
        "report_date": facts["report_date"],
        "management_response_due": (rd + timedelta(days=30)).isoformat(),
        "follow_up_date": (rd + timedelta(days=90)).isoformat(),
        "findings": rows,
        "total_exceptions": total_ex,
        "total_projected_misstatement": total_proj,
        "high_count": counts["high"],
        "medium_count": counts["medium"],
        "low_count": counts["low"],
        "clean_count": counts["no_exception"],
        "open_items": open_items,
        "aggregate_vs_materiality": agg,
        "overall_opinion": opinion,
    }
