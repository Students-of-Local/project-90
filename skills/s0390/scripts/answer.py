"""Answer key for s0390: tolerance limits read from a drawing callout.

Conventions: all numbers rounded half-up to 3 decimals; minus tolerance is a
magnitude; status is accept when min <= measured <= max (inclusive).
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _r(d):
    return float(d.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def answer(facts):
    nominal = _d(facts["nominal"])
    plus = abs(_d(facts["plus_tol"]))
    minus = abs(_d(facts["minus_tol"]))
    measured = _d(facts["measured"])
    hi = nominal + plus
    lo = nominal - minus
    status = "accept" if lo <= measured <= hi else "reject"
    return {
        "drawing_number": facts["drawing_number"],
        "unit": facts["unit"],
        "material": facts["material"],
        "quantity": int(facts["quantity"]),
        "max_limit": _r(hi),
        "min_limit": _r(lo),
        "tolerance_band": _r(plus + minus),
        "status": status,
    }
