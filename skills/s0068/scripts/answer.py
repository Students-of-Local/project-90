"""Reference answer for s0068: loss prevention exception and cash review."""
from decimal import Decimal, ROUND_HALF_UP


def _cents(x):
    return int((Decimal(str(x)) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def answer(facts):
    tol = _cents(facts["cash_tolerance"])
    esc = _cents(facts["cash_escalation"])
    appr = _cents(facts["approval_threshold"])
    limits = facts["count_limits"]

    exception_reviews = []
    flagged_exc = 0
    for row in facts["exceptions"]:
        count_bad = row["count"] > limits[row["exception_type"]]
        approval_bad = _cents(row["total_amount"]) > appr and row["approved"] == "no"
        if count_bad and approval_bad:
            decision = "both"
        elif count_bad:
            decision = "over_count"
        elif approval_bad:
            decision = "missing_approval"
        else:
            decision = "compliant"
        if decision != "compliant":
            flagged_exc += 1
        exception_reviews.append({"associate": row["associate"], "decision": decision})

    drawer_reviews = []
    flagged_dr = 0
    for d in facts["drawers"]:
        var = _cents(d["counted_cash"]) - _cents(d["expected_cash"])
        size = abs(var)
        if size <= tol:
            status = "within_tolerance"
        elif size <= esc:
            status = "investigate"
        else:
            status = "escalate"
        if status != "within_tolerance":
            flagged_dr += 1
        drawer_reviews.append({"register": d["register"], "variance": round(var / 100, 2), "status": status})

    overall = "adherent" if flagged_exc == 0 and flagged_dr == 0 else "follow_up_needed"
    return {
        "overall": overall,
        "exception_reviews": exception_reviews,
        "drawer_reviews": drawer_reviews,
        "flagged_exceptions": flagged_exc,
        "flagged_drawers": flagged_dr,
    }
