"""Answer key for s0390: judge each drawing feature against its tolerance limits."""
from __future__ import annotations

from decimal import Decimal


def _d(x):
    return Decimal(str(x))


def _out(x):
    return float(x.quantize(Decimal("0.0001")))


def answer(facts):
    feats = []
    bad = 0
    for f in facts["features"]:
        nominal = _d(f["nominal"])
        lower = nominal - _d(f["tol_minus"])
        upper = nominal + _d(f["tol_plus"])
        m = _d(f["measured"])
        if m < lower:
            status = "undersize"
        elif m > upper:
            status = "oversize"
        else:
            status = "in_tolerance"
        if status != "in_tolerance":
            bad += 1
        feats.append({
            "feature": f["feature"],
            "measured": _out(m),
            "lower_limit": _out(lower),
            "upper_limit": _out(upper),
            "status": status,
        })
    return {
        "drawing_number": facts["drawing_number"],
        "revision": facts["revision"],
        "unit": facts["unit"],
        "features": feats,
        "nonconforming_count": bad,
        "disposition": "accept" if bad == 0 else "reject",
    }
