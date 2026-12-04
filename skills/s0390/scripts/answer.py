"""Answer key for s0390: judge each drawing feature against the inspection report."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def answer(facts):
    rows = []
    out_n = 0
    crit_out = 0
    for f in facts["features"]:
        nom = _d(f["nominal"])
        upper = nom + _d(f["tol_plus"])
        lower = nom - _d(f["tol_minus"])
        m = _d(f["measured"])
        if m > upper:
            status = "over_limit"
        elif m < lower:
            status = "under_limit"
        else:
            status = "in_tolerance"
        dev = (m - nom).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        devf = 0.0 if dev == 0 else float(dev)
        if status != "in_tolerance":
            out_n += 1
            if f["criticality"] == "critical":
                crit_out += 1
        rows.append({
            "id": f["id"],
            "criticality": f["criticality"],
            "deviation": devf,
            "status": status,
        })
    if crit_out > 0:
        disp = "reject"
    elif out_n > 0:
        disp = "review"
    else:
        disp = "accept"
    return {
        "part_number": facts["part_number"],
        "revision": facts["revision"],
        "report_no": facts["report_no"],
        "units": facts["units"],
        "features": rows,
        "out_of_tolerance_count": out_n,
        "critical_out_count": crit_out,
        "disposition": disp,
    }
