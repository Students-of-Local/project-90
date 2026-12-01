"""Answer key for s0274: range check, weighting, weighted mean.

Conventions:
- A record is kept when valid_min <= value <= valid_max (inclusive).
- weighted_value = value * weight, rounded half-up to 2 decimals (kept only); dropped -> 0.
- total_weight = sum of kept weights, 2 decimals.
- weighted_mean = sum(value*weight) / sum(weight) over kept, computed exactly, rounded half-up to 2 decimals; 0 if no kept weight.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

Q = Decimal("0.01")


def _d(x):
    return Decimal(str(x))


def _q(x):
    return float(x.quantize(Q, rounding=ROUND_HALF_UP))


def answer(facts):
    lo = _d(facts["valid_min"])
    hi = _d(facts["valid_max"])
    out = []
    kept = 0
    tw = Decimal(0)
    tv = Decimal(0)
    for r in facts["records"]:
        v = _d(r["value"])
        w = _d(r["weight"])
        if lo <= v <= hi:
            kept += 1
            tw += w
            tv += v * w
            out.append({"id": r["id"], "status": "kept", "weighted_value": _q(v * w)})
        else:
            out.append({"id": r["id"], "status": "dropped", "weighted_value": 0.0})
    mean = _q(tv / tw) if tw > 0 else 0.0
    return {
        "records": out,
        "kept_count": kept,
        "total_weight": _q(tw),
        "weighted_mean": mean,
    }
