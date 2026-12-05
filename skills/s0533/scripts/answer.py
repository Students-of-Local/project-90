"""Answer key for family s0533: differential expression calls on a raw molecular table."""
from __future__ import annotations

from decimal import Decimal
from typing import Any


def _d(x: Any) -> Decimal:
    return Decimal(str(x))


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    fold = _d(facts["fold_cutoff"])
    pcut = _d(facts["p_cutoff"])
    bg = _d(facts["background"])
    calls = []
    counts = {"upregulated": 0, "downregulated": 0, "not_significant": 0, "low_signal": 0}
    for g in facts["genes"]:
        c = _d(g["control"])
        t = _d(g["treated"])
        p = _d(g["p_value"])
        if c < bg and t < bg:
            call = "low_signal"
        elif p >= pcut:
            call = "not_significant"
        elif t >= fold * c:
            call = "upregulated"
        elif c >= fold * t:
            call = "downregulated"
        else:
            call = "not_significant"
        counts[call] += 1
        calls.append({"gene": g["name"], "call": call})
    verdict = (
        "differential_expression_found"
        if counts["upregulated"] + counts["downregulated"] >= 1
        else "no_differential_expression"
    )
    return {
        "dataset_id": facts["dataset_id"],
        "calls": calls,
        "up_count": counts["upregulated"],
        "down_count": counts["downregulated"],
        "not_significant_count": counts["not_significant"],
        "low_signal_count": counts["low_signal"],
        "verdict": verdict,
    }
