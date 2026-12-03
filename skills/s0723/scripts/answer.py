from __future__ import annotations


def answer(facts):
    adjustments = []
    for p in facts["parameters"]:
        dev = p["reading"] - p["target"]
        if abs(dev) <= p["tolerance"]:
            status, corr = "within", 0
        elif dev > 0:
            status, corr = "above", -dev
        else:
            status, corr = "below", -dev
        adjustments.append({"name": p["name"], "status": status, "correction": float(corr)})
    return {"console": facts["console"], "channel": facts["channel"], "adjustments": adjustments}
