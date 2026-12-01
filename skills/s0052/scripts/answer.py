from __future__ import annotations

ORDER = ["personnel", "supplies", "travel", "overhead"]


def answer(facts):
    budgeted = {c: 0.0 for c in ORDER}
    disbursed = {c: 0.0 for c in ORDER}
    for line in facts["lines"]:
        budgeted[line["category"]] += float(line["budgeted"])
    for d in facts["disbursements"]:
        disbursed[d["category"]] += float(d["amount"])
    present = [c for c in ORDER if budgeted[c] or disbursed[c] or any(l["category"] == c for l in facts["lines"])]
    cats = []
    for c in present:
        b = budgeted[c]
        d = disbursed[c]
        pct = round(d / b * 100, 2) if b else 0.0
        cats.append({"category": c, "budgeted": b, "disbursed": d, "percent_used": pct})
    tb = sum(budgeted.values())
    td = sum(disbursed.values())
    return {
        "study": facts["study"],
        "total_budget": tb,
        "total_disbursed": td,
        "remaining": tb - td,
        "categories": cats,
    }
