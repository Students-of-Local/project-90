from __future__ import annotations

ORDER = ["responded", "declined", "unreachable"]


def answer(facts):
    counts = {row["category"]: row["count"] for row in facts["outcomes"]}
    total = sum(counts.get(c, 0) for c in ORDER)
    table = []
    for c in ORDER:
        n = counts.get(c, 0)
        pct = round(n / total * 100, 1) if total else 0.0
        table.append({"category": c, "count": n, "percent": float(pct)})
    return {
        "title": facts["study"]["title"],
        "table": table,
        "summary": "Response rate was computed from the packet counts.",
    }
