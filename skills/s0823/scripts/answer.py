from __future__ import annotations

import math


def _vertex(power: float, d_mm: float, d_to_mm: float) -> float:
    d_from = d_mm / 1000.0
    d_to = d_to_mm / 1000.0
    denom = 1.0 - d_from * power
    if denom == 0:
        raise ValueError("zero denominator")
    f_prime = power / denom
    return f_prime


def answer(facts: dict) -> dict:
    r = facts["refraction"]
    v = facts["vertex"]
    s = float(r["sphere"])
    c = float(r["cylinder"])
    axis = int(r["axis"])
    d_from = float(v["from_mm"])
    d_to = float(v["to_mm"])

    s_new = _vertex(s, d_from, d_to)
    sc_new = _vertex(s + c, d_from, d_to)
    c_new = sc_new - s_new

    def fmt(x: float) -> float:
        y = round(x, 2)
        if y == 0:
            y = 0.0
        return y

    return {
        "patient": facts["patient"],
        "eye": facts["eye"],
        "sphere": fmt(s_new),
        "cylinder": fmt(c_new),
        "axis": axis,
    }
