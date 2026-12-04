"""Reference answer for family s0392: slab plan and spec takeoff."""
from __future__ import annotations

import math
from fractions import Fraction

WEIGHT_MILLI = {"#3": 376, "#4": 668, "#5": 1043, "#6": 1502}


def _pct(value):
    w = Fraction(str(value))
    if 0 < w < 1:
        w = w * 100
    return w


def answer(facts):
    t1 = sum(int(x) for x in facts["direction_1_bays_ft"])
    t2 = sum(int(x) for x in facts["direction_2_bays_ft"])
    long_ft = max(t1, t2)
    short_ft = min(t1, t2)
    area = long_ft * short_ft
    thk = int(facts["thickness_in"])
    strength = max(int(facts["notes_strength_psi"]), int(facts["spec_strength_psi"]))
    w = _pct(facts["waste_pct"])
    cuyd = math.ceil(Fraction(area * thk) * (100 + w) / 32400)
    bar = facts["bar_size"]
    sp = int(facts["bar_spacing_in"])
    n_long = (short_ft * 12) // sp + 1
    n_short = (long_ft * 12) // sp + 1
    lf = n_long * long_ft + n_short * short_ft
    lb = math.ceil(Fraction(lf * WEIGHT_MILLI[bar], 1000))
    wp = int(w) if w.denominator == 1 else float(w)
    return {
        "project_name": facts["project_name"],
        "long_side_ft": long_ft,
        "short_side_ft": short_ft,
        "area_sqft": area,
        "thickness_in": thk,
        "strength_psi": strength,
        "waste_pct": wp,
        "concrete_cuyd": cuyd,
        "bar_size": bar,
        "bar_spacing_in": sp,
        "bars_parallel_long": n_long,
        "bars_parallel_short": n_short,
        "rebar_lf": lf,
        "rebar_lb": lb,
    }
