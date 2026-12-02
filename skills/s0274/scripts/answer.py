"""Reference answer for s0274: clean records, weight, weighted mean.

Conventions:
- limits inclusive
- an id seen earlier (any status) makes later records duplicate_id
- out_of_range otherwise when value is outside [lower, upper]
- total_weight and weighted_mean rounded to 2 decimals, half up
- no ok records: both 0.0
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _r(x):
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def answer(facts):
    lo = _d(facts["lower_limit"])
    hi = _d(facts["upper_limit"])
    seen = set()
    out = []
    valid = 0
    total_w = Decimal(0)
    total_vw = Decimal(0)
    for rec in facts["records"]:
        rid = rec["id"]
        v = _d(rec["value"])
        w = _d(rec["weight"])
        if rid in seen:
            st = "duplicate_id"
        elif v < lo or v > hi:
            st = "out_of_range"
        else:
            st = "ok"
            valid += 1
            total_w += w
            total_vw += v * w
        seen.add(rid)
        out.append({"id": rid, "status": st})
    if total_w == 0:
        mean = 0.0
    else:
        mean = _r(total_vw / total_w)
    return {
        "records": out,
        "valid_count": valid,
        "excluded_count": len(out) - valid,
        "total_weight": _r(total_w),
        "weighted_mean": mean,
    }
