from __future__ import annotations


def answer(facts):
    total = facts["items_total"]
    done = facts["items_completed"]
    on_time = facts["items_on_time"]
    rate = round(100.0 * on_time / done, 1) if done else 0.0
    return {
        "study": facts["study"],
        "items_completed": done,
        "items_total": total,
        "on_time_rate_pct": rate,
        "queries_open": facts["queries_open"],
        "quality_status": facts["quality_status"],
        "productivity_status": "compliant" if rate >= facts["on_time_target_pct"] else "non_compliant",
    }
