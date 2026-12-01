"""Answer key for s0068: cash discrepancy and exception review."""
from __future__ import annotations

from decimal import Decimal


def answer(facts):
    expected = Decimal(str(facts["expected_cash"]))
    counted = Decimal(str(facts["counted_cash"]))
    tol = Decimal(str(facts["tolerance"]))
    disc = (counted - expected).quantize(Decimal("0.01"))
    if disc > 0:
        status = "over"
    elif disc < 0:
        status = "short"
    else:
        status = "balanced"
    cash_ok = abs(disc) <= tol
    exc_ok = int(facts["exception_count"]) <= int(facts["exception_limit"])
    bad = (0 if cash_ok else 1) + (0 if exc_ok else 1)
    action = ["no_action", "investigate", "escalate"][bad]
    return {
        "store": facts["store"],
        "register": facts["register"],
        "exception_type": facts["exception_type"],
        "discrepancy": float(disc),
        "cash_status": status,
        "cash_result": "within_tolerance" if cash_ok else "exceeds_tolerance",
        "exceptions_result": "within_limit" if exc_ok else "over_limit",
        "action": action,
    }
