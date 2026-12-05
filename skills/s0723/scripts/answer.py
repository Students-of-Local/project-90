"""Answer key for s0723: video console regulation of brightness, contrast, fidelity."""
from __future__ import annotations

from decimal import Decimal

BRIGHTNESS = ("7.5", "1.5")   # black level target, tolerance
CONTRAST = ("100", "3")       # peak white target, tolerance
FIDELITY = ("100", "5")       # chroma target, tolerance


def _control(reading, spec):
    target = Decimal(spec[0])
    tol = Decimal(spec[1])
    diff = target - Decimal(str(reading))
    if abs(diff) <= tol:
        return "hold", 0.0
    action = "raise" if diff > 0 else "lower"
    return action, float(abs(diff))


def answer(facts):
    out = []
    for feed in facts["feeds"]:
        b_act, b_amt = _control(feed["black_level"], BRIGHTNESS)
        c_act, c_amt = _control(feed["white_level"], CONTRAST)
        f_act, f_amt = _control(feed["chroma_level"], FIDELITY)
        status = "on_spec" if (b_act == c_act == f_act == "hold") else "adjust"
        out.append({
            "feed_name": feed["feed_name"],
            "brightness_action": b_act,
            "brightness_amount": b_amt,
            "contrast_action": c_act,
            "contrast_amount": c_amt,
            "fidelity_action": f_act,
            "fidelity_amount": f_amt,
            "status": status,
        })
    return {"feeds": out}
