from __future__ import annotations


def answer(facts):
    exceptions = facts["exceptions"]
    total = round(sum(float(e["amount"]) for e in exceptions), 2)
    adherence = "adherent" if total <= float(facts["threshold"]) else "non_adherent"
    return {
        "store": facts["store"],
        "period": facts["period"],
        "exception_count": len(exceptions),
        "discrepancy_total": total,
        "adherence": adherence,
    }
