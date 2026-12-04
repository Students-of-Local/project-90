"""Answer key for s0390: tolerance check of drawing features against inspection readings."""
from __future__ import annotations

from decimal import Decimal


def _d(x):
    return Decimal(str(x))


def _disposition(f):
    lo = _d(f["nominal"]) - _d(f["tol_minus"])
    hi = _d(f["nominal"]) + _d(f["tol_plus"])
    m = _d(f["measured"])
    if lo <= m <= hi:
        return "accept"
    internal = f["feature_type"] == "internal"
    if m > hi:
        return "scrap" if internal else "rework"
    return "rework" if internal else "scrap"


def answer(facts):
    feats = []
    for f in facts["features"]:
        feats.append({"feature_id": f["feature_id"], "disposition": _disposition(f)})
    disp = [x["disposition"] for x in feats]
    if "scrap" in disp:
        lot = "scrap"
    elif "rework" in disp:
        lot = "rework"
    else:
        lot = "release"
    return {
        "drawing_number": facts["drawing_number"],
        "part_name": facts["part_name"],
        "features": feats,
        "lot_decision": lot,
        "nonconforming_count": sum(1 for d in disp if d != "accept"),
    }
