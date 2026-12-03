"""Reference answer for family s0511 (map production job sheet)."""
from __future__ import annotations

import math
from fractions import Fraction

SCALES = [5000, 10000, 25000, 50000, 100000, 250000, 500000, 1000000]
INTERVALS = [5, 10, 20, 50, 100, 200, 500]
LAYOUTS = {
    "thematic_map": "map_sheet",
    "profile_graph": "profile_chart",
    "schematic_diagram": "schematic_sheet",
}
ACTIONS = {
    "new": "add_to_map",
    "revise": "update_on_map",
    "remove": "delete_from_map",
}


def _fr(x):
    return Fraction(str(x))


def _r4(fr):
    n = math.floor(abs(fr) * 10000 + Fraction(1, 2))
    v = n / 10000
    if fr < 0 and n != 0:
        return -v
    return v


def _dd(d, m, s, hem, neg):
    val = _fr(d) + _fr(m) / 60 + _fr(s) / 3600
    if hem == neg:
        val = -val
    return val


def answer(facts):
    product = facts["product"]
    layout = LAYOUTS[product]
    out_points = []
    kept = []
    for p in facts["points"]:
        lon = _dd(p["lon_deg"], p["lon_min"], p["lon_sec"], p["lon_hem"], "west")
        lat = _dd(p["lat_deg"], p["lat_min"], p["lat_sec"], p["lat_hem"], "south")
        zone = min(60, max(1, math.floor((lon + 180) / 6) + 1))
        out_points.append({
            "name": p["name"],
            "longitude_dd": _r4(lon),
            "latitude_dd": _r4(lat),
            "utm_zone": zone,
            "action": ACTIONS[p["edit"]],
        })
        if p["edit"] != "remove":
            kept.append(_fr(p["elevation_m"]))
    if product == "schematic_diagram":
        scale = 0
        bar = 0.0
        contour = 0
    else:
        need = _fr(facts["ground_width_km"]) * 100000 / _fr(facts["paper_width_cm"])
        scale = SCALES[-1]
        for s in SCALES:
            if s >= need:
                scale = s
                break
        bar = _r4(Fraction(100000, scale))
        relief = (max(kept) - min(kept)) if kept else Fraction(0)
        contour = INTERVALS[-1]
        for iv in INTERVALS:
            if relief <= 20 * iv:
                contour = iv
                break
    return {
        "map_title": facts["map_title"],
        "layout": layout,
        "scale_denominator": scale,
        "scale_bar_1km_cm": bar,
        "contour_interval_m": contour,
        "points": out_points,
    }
