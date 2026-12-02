from __future__ import annotations


def answer(facts):
    vals = facts["values"]
    label = facts["statistic_label"]
    if label == "mean":
        v = sum(vals) / len(vals)
    elif label == "total":
        v = sum(vals)
    else:
        v = max(vals)
    return {
        "report_title": facts["report_title"],
        "summary_statistic": {"label": label, "value": float(v)},
        "chart": {
            "chart_type": facts["chart_type"],
            "x_label": facts["x_label"],
            "y_label": facts["y_label"],
        },
    }
