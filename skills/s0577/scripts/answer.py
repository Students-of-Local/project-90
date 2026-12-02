from __future__ import annotations


def answer(facts):
    recs = facts["records"]
    values = [r["value"] for r in recs]
    mean = round(sum(values) / len(values), 2) if values else 0.0
    return {
        "customer": facts["customer"],
        "station": facts["station"],
        "request_type": facts["request_type"],
        "record_count": len(recs),
        "mean_value": mean,
    }
