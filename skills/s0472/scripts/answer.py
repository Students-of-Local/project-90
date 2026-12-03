from __future__ import annotations


def answer(facts):
    series = facts["series"]
    values = [row["value"] for row in series]
    labels = [row["label"] for row in series]
    count = len(series)
    mean = sum(values) / count if count else 0.0
    return {
        "report_title": facts["report_title"],
        "sample_count": count,
        "mean": mean,
        "chart": {"chart_type": "bar", "labels": labels, "values": values},
    }
