from __future__ import annotations

def answer(facts):
    cats = {}
    order = []
    for row in facts["log"]:
        c = row["category"]
        if c not in cats:
            cats[c] = {"category": c, "checkouts": 0, "overdue": 0}
            order.append(c)
        cats[c]["checkouts"] += row["checkouts"]
        cats[c]["overdue"] += row["overdue"]
    total_co = sum(r["checkouts"] for r in facts["log"])
    total_od = sum(r["overdue"] for r in facts["log"])
    rate = round(100.0 * total_od / total_co, 1) if total_co else 0.0
    return {
        "library": facts["library"],
        "period": facts["period"],
        "categories": [cats[c] for c in order],
        "total_checkouts": total_co,
        "total_overdue": total_od,
        "overdue_rate_percent": rate,
    }
