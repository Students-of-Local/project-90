from __future__ import annotations


def answer(facts: dict) -> dict:
    readings = [float(x) for x in facts["readings"]]
    n = len(readings)
    mean = sum(readings) / n
    return {
        "report_title": facts["report_title"],
        "sample_count": n,
        "mean_value": round(mean, 4),
        "max_value": max(readings),
        "min_value": min(readings),
        "unit": facts["unit"],
        "chart_type": facts["chart_type"],
        "chart_series_label": facts["series_label"],
    }
