"""Reference answer for s0392: concrete takeoff from a structural schedule."""
from __future__ import annotations

import math
from fractions import Fraction

MIXES = ["3000", "3500", "4000", "4500"]


def _hundredths(q: Fraction) -> int:
    """Round a non-negative Fraction to hundredths, half up."""
    return math.floor(q * 100 + Fraction(1, 2))


def answer(facts):
    waste = Fraction(str(facts["waste_pct"]))
    members = []
    vol_h = []
    for m in facts["members"]:
        length = m["length_ft"] * 12 + m["length_inch"]
        width = m["width_ft"] * 12 + m["width_inch"]
        depth = m["depth_in"]
        h = _hundredths(Fraction(m["quantity"] * length * width * depth, 1728))
        vol_h.append(h)
        members.append({
            "mark": m["mark"],
            "element": m["element"],
            "quantity": m["quantity"],
            "length_in": length,
            "width_in": width,
            "depth_in": depth,
            "mix_psi": m["mix_psi"],
            "volume_cf": h / 100,
        })
    total_h = sum(vol_h)
    orders = []
    order_total_h = 0
    for mix in MIXES:
        s = sum(h for h, m in zip(vol_h, facts["members"]) if m["mix_psi"] == mix)
        q = Fraction(s, 100) * (100 + waste) / 100 / 27
        oh = _hundredths(q)
        order_total_h += oh
        orders.append({"mix_psi": mix, "order_cy": oh / 100})
    return {
        "project": facts["project"],
        "members": members,
        "total_volume_cf": total_h / 100,
        "orders": orders,
        "total_order_cy": order_total_h / 100,
    }
