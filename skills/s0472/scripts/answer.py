from __future__ import annotations


def answer(facts: dict) -> dict:
    readings = [float(x) for x in facts["readings"]]
    count = len(readings)
    mean = sum(readings) / count
    return {
        "measurement_set": facts["measurement_set"],
        "unit": facts["unit"],
        "reporting_date": facts["reporting_date"],
        "count": count,
        "mean": mean,
        "minimum": min(readings),
        "maximum": max(readings),
        "chart": {
            "type": "bar",
            "x_label": "Reading index",
            "y_label": facts["unit"],
            "values": readings,
        },
    }
