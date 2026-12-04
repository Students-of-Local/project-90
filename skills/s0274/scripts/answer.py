"""Reference answer for s0274: organize, check, adjust and weight raw survey records."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

ORDER = {"Coastal": 0, "Inland": 1, "Highland": 2}


def _d(x):
    return Decimal(str(x))


def _q(d):
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def answer(facts):
    weights = {
        "Coastal": _d(facts["weights"]["coastal"]),
        "Inland": _d(facts["weights"]["inland"]),
        "Highland": _d(facts["weights"]["highland"]),
    }
    factor = _d(facts["unit_factor"])
    lo = facts["range_min"]
    hi = facts["range_max"]
    miss = facts["missing_code"]
    recs = facts["records"]

    seen = set()
    rows = []
    wsum = Decimal(0)
    weight_total = Decimal(0)
    valid = 0
    for r in recs:
        raw = r["raw_value"]
        if r["id"] in seen:
            status = "duplicate"
        elif raw == miss:
            status = "missing"
        elif raw < lo or raw > hi:
            status = "out_of_range"
        else:
            status = "ok"
        seen.add(r["id"])
        if status == "ok":
            w = weights[r["group"]]
            adj = _d(raw) * factor
            wt = adj * w
            adjusted = float(_q(adj))
            weighted = float(_q(wt))
            wsum += wt
            weight_total += w
            valid += 1
        else:
            adjusted = 0.0
            weighted = 0.0
        rows.append({
            "id": r["id"],
            "group": r["group"],
            "sort_rank": 0,
            "status": status,
            "adjusted_value": adjusted,
            "weighted_value": weighted,
        })

    idx = sorted(range(len(recs)), key=lambda i: (ORDER[recs[i]["group"]], i))
    for pos, i in enumerate(idx, 1):
        rows[i]["sort_rank"] = pos

    mean = float(_q(wsum / weight_total)) if weight_total > 0 else 0.0
    return {"records": rows, "valid_count": valid, "weighted_mean": mean}
