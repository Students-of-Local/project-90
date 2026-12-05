"""Reference answer for s0723: regulate fidelity, brightness and contrast."""
from __future__ import annotations

from decimal import Decimal

PARAMS = ["fidelity", "brightness", "contrast"]


def _d(value):
    return Decimal(str(value))


def _num(d):
    if d == d.to_integral_value():
        return int(d)
    return float(d)


def answer(facts):
    controls = []
    count = 0
    for p in PARAMS:
        reading = _d(facts[p + "_reading"])
        target = _d(facts[p + "_target"])
        tol = _d(facts[p + "_tolerance"])
        setting = _d(facts[p + "_setting"])
        err = reading - target
        if abs(err) <= tol:
            action = "hold"
            new = setting
        else:
            action = "raise" if err < 0 else "lower"
            new = setting - err
            count += 1
        controls.append({
            "parameter": p,
            "error": _num(err),
            "action": action,
            "new_setting": _num(new),
        })
    return {
        "channel": facts["channel"],
        "controls": controls,
        "adjustments_needed": count,
        "status": "ready" if count == 0 else "adjust",
    }
