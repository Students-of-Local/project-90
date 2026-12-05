"""Answer key for family s0467: review of an electrical drawing package."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

MAX_BREAKER = {14: 15, 12: 20, 10: 30, 8: 40, 6: 55}
CENT = Decimal("0.01")


def _d(x) -> Decimal:
    return Decimal(str(x))


def answer(facts):
    rev_status = "match" if facts["drawing_revision"] == facts["estimate_revision"] else "mismatch"

    lines_out = []
    total = Decimal("0")
    wrong_lines = 0
    for ln in facts["lines"]:
        correct = (_d(ln["qty"]) * _d(ln["unit_cost"])).quantize(CENT, rounding=ROUND_HALF_UP)
        total += correct
        ok = _d(ln["stated_amount"]) == correct
        if not ok:
            wrong_lines += 1
        lines_out.append({
            "item": ln["item"],
            "correct_amount": float(correct),
            "line_status": "correct" if ok else "wrong",
        })

    total_ok = _d(facts["stated_total"]) == total

    circuits_out = []
    bad_circuits = 0
    for c in facts["circuits"]:
        max_amp = MAX_BREAKER.get(int(c["wire_gauge"]), 0)
        breaker = _d(c["breaker_amps"])
        load = _d(c["load_amps"])
        if breaker > max_amp:
            finding = "breaker_exceeds_wire"
        elif load * 5 > breaker * 4:
            finding = "load_over_80_percent"
        else:
            finding = "conforms"
        if finding != "conforms":
            bad_circuits += 1
        circuits_out.append({"circuit": c["circuit"], "finding": finding})

    issues = wrong_lines + (0 if total_ok else 1) + bad_circuits + (1 if rev_status == "mismatch" else 0)
    return {
        "project": facts["project"],
        "revision_status": rev_status,
        "estimate_lines": lines_out,
        "corrected_total": float(total),
        "total_status": "correct" if total_ok else "wrong",
        "circuit_checks": circuits_out,
        "issue_count": issues,
        "decision": "approve" if issues == 0 else "return_for_correction",
    }
