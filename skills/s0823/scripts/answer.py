from __future__ import annotations

import math


def _vertex(power: float, delta_mm: float) -> float:
    d = delta_mm / 1000.0
    if power == 0 or abs(1 - d * power) < 1e-12:
        return power
    return power / (1 - d * power)


def _round_quarter(x: float) -> float:
    return round(x * 4) / 4.0


def answer(facts: dict) -> dict:
    delta = facts["new_vertex_distance_mm"] - facts["vertex_distance_mm"]
    sphere = facts["sphere"]
    cyl = facts["cylinder"]
    meridian = sphere + cyl
    new_sphere = _vertex(sphere, delta)
    new_meridian = _vertex(meridian, delta)
    new_cyl = new_meridian - new_sphere
    return {
        "eye": facts["eye"],
        "sphere": _round_quarter(new_sphere),
        "cylinder": _round_quarter(new_cyl),
        "axis": int(facts["axis"]),
    }
