from __future__ import annotations


def _status(reading, limit):
    if reading == limit:
        return "within"
    if reading > limit:
        return "above"
    return "below"


def answer(facts):
    p = facts["parameters"]
    fs = _status(p["fidelity"]["reading"], p["fidelity"]["limit"])
    bs = _status(p["brightness"]["reading"], p["brightness"]["limit"])
    cs = _status(p["contrast"]["reading"], p["contrast"]["limit"])
    outcome = "regulated" if fs == bs == cs == "within" else "adjust_required"
    return {
        "transmission_id": facts["transmission_id"],
        "channel": facts["channel"],
        "fidelity_status": fs,
        "brightness_status": bs,
        "contrast_status": cs,
        "regulation_outcome": outcome,
    }
