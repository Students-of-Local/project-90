"""Reference answer for s0467."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _c(x):
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def answer(facts):
    out_lines = []
    written_sum = Decimal("0")
    corrected_sum = Decimal("0")
    needing = 0
    for ln in facts["lines"]:
        qty_ok = ln["drawing_qty"] == ln["estimate_qty"]
        ext = _c(_d(ln["estimate_qty"]) * _d(ln["unit_cost"]))
        ext_ok = ext == _c(_d(ln["estimate_extended"]))
        code_ok = ln["drawing_rating"] >= ln["code_min_rating"]
        est_ok = qty_ok and ext_ok
        if est_ok and code_ok:
            action = "approve"
        elif code_ok:
            action = "correct_estimate"
        elif est_ok:
            action = "revise_drawing"
        else:
            action = "correct_both"
        if action != "approve":
            needing += 1
        corr = _c(_d(ln["drawing_qty"]) * _d(ln["unit_cost"]))
        written_sum += _d(ln["estimate_extended"])
        corrected_sum += corr
        out_lines.append({
            "item": ln["item"],
            "qty_status": "match" if qty_ok else "mismatch",
            "extension_status": "correct" if ext_ok else "incorrect",
            "code_status": "conforms" if code_ok else "violates",
            "action": action,
            "corrected_extended": float(corr),
        })
    total_ok = _c(written_sum) == _c(_d(facts["estimate_total_stated"]))
    return {
        "project": facts["project"],
        "lines": out_lines,
        "stated_total_status": "correct" if total_ok else "incorrect",
        "corrected_total": float(_c(corrected_sum)),
        "lines_needing_action": needing,
        "decision": "approved" if (needing == 0 and total_ok) else "returned",
    }
