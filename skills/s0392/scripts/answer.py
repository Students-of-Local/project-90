"""Reference answer for s0392: concrete takeoff from drawing and spec facts."""
from fractions import Fraction
import math


def _fr(x):
    return Fraction(str(x))


def _r2(f):
    return Fraction(math.floor(f * 100 + Fraction(1, 2)), 100)


def answer(facts):
    waste = _fr(facts["waste_percent"]) / 100
    base_in = _fr(facts["base_in"])
    cap = _fr(facts["truck_capacity_cy"])
    rows = []
    total_area = Fraction(0)
    total_vol = Fraction(0)
    slab_area = Fraction(0)
    for e in facts["elements"]:
        length = _fr(e["length_ft"])
        width = _fr(e["width_ft"])
        thick = _fr(e["thickness_in"])
        qty = _fr(e["quantity"])
        area = _r2(length * width * qty)
        vol = _r2(length * width * thick / 12 * qty)
        total_area += area
        total_vol += vol
        if e["kind"] == "slab":
            slab_area += area
        rows.append({
            "mark": e["mark"],
            "kind": e["kind"],
            "area_sf": float(area),
            "volume_cf": float(vol),
        })
    order = _r2(total_vol * (1 + waste) / 27)
    base = _r2(slab_area * base_in / 12 / 27)
    trucks = int(math.ceil(order / cap))
    return {
        "project_name": facts["project_name"],
        "sheet_no": facts["sheet_no"],
        "mix_psi": facts["mix_psi"],
        "elements": rows,
        "total_area_sf": float(total_area),
        "total_volume_cf": float(total_vol),
        "order_cy": float(order),
        "base_stone_cy": float(base),
        "trucks": trucks,
    }
