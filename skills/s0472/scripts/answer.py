from __future__ import annotations

ORDER = ["ok", "fault", "pending"]


def answer(facts):
    counts = {}
    for item in facts["items"]:
        counts[item["category"]] = counts.get(item["category"], 0) + item["count"]
    total = sum(counts.values())
    chart = []
    for cat in ORDER:
        c = counts.get(cat, 0)
        if c == 0:
            continue
        pct = round(c * 100 / total, 2) if total else 0.0
        chart.append({"category": cat, "count": c, "percent": pct})
    return {"report_title": facts["report_title"], "total": total, "chart": chart}
