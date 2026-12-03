from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "report_summary": facts["department"],
        "chart": {
            "kind": facts["chart_kind"],
            "title": facts["measure_name"],
            "x_label": "Sample",
            "y_label": facts["unit"],
            "series": [
                {"label": "mean", "value": facts["mean_value"]},
                {"label": "min", "value": facts["min_value"]},
                {"label": "max", "value": facts["max_value"]},
            ],
        },
    }
