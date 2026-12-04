"""Answer key for s0068: review exception rows against loss prevention limits."""
from __future__ import annotations

from decimal import Decimal


def _d(x):
    return Decimal(str(x))


def _decide(entry, tol, inv, app):
    amt = abs(_d(entry["amount"]))
    if entry["kind"] == "cash_variance":
        if amt <= tol:
            return "compliant"
        if amt <= inv:
            return "document_variance"
        return "investigate"
    if amt <= app:
        return "compliant"
    if entry["approval"] == "manager":
        return "compliant"
    return "missing_approval"


def answer(facts):
    tol = _d(facts["cash_tolerance"])
    inv = _d(facts["investigate_limit"])
    app = _d(facts["approval_limit"])
    rows = []
    flagged = 0
    for e in facts["entries"]:
        dec = _decide(e, tol, inv, app)
        if dec != "compliant":
            flagged += 1
        rows.append({"ref": e["ref"], "decision": dec})
    return {
        "store": facts["store"],
        "report_id": facts["report_id"],
        "entries": rows,
        "flagged_count": flagged,
        "overall": "all_compliant" if flagged == 0 else "exceptions_found",
    }
