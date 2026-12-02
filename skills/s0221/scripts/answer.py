"""Answer key for family s0221: audit findings report."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

RECOMMENDATION = {
    "none": "none",
    "no_support": "obtain_support",
    "wrong_period": "correct_cutoff",
    "amount_mismatch": "correct_amount",
    "no_approval": "enforce_approval",
    "duplicate": "reverse_duplicate",
}


def answer(facts):
    m = facts["materiality"]
    results = []
    over = 0
    under = 0
    exc = 0
    for it in facts["items"]:
        cond = it["condition"]
        if cond == "none":
            results.append({
                "ref": it["ref"], "condition": "none", "direction": "none",
                "misstatement": 0, "significance": "none", "recommendation": "none",
            })
            continue
        exc += 1
        diff = it["recorded"] - it["audited"]
        if diff > 0:
            direction = "overstated"
            over += diff
        elif diff < 0:
            direction = "understated"
            under += -diff
        else:
            direction = "none"
        mis = abs(diff)
        if mis >= m:
            sig = "material"
        elif mis * 2 >= m:
            sig = "notable"
        else:
            sig = "minor"
        results.append({
            "ref": it["ref"], "condition": cond, "direction": direction,
            "misstatement": mis, "significance": sig,
            "recommendation": RECOMMENDATION[cond],
        })
    n = len(facts["items"])
    if n:
        rate = float((Decimal(exc * 100) / Decimal(n)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    else:
        rate = 0.0
    if exc == 0:
        concl = "no_exceptions"
    elif over + under >= m:
        concl = "misstatement_material"
    else:
        concl = "exceptions_immaterial"
    return {
        "client": facts["client"],
        "period": facts["period"],
        "area": facts["area"],
        "materiality": m,
        "items_tested": n,
        "exception_count": exc,
        "exception_rate_pct": rate,
        "total_overstatement": over,
        "total_understatement": under,
        "conclusion": concl,
        "item_results": results,
    }
