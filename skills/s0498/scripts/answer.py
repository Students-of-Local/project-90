"""Deterministic answer for s0498: survey field-notes calculations."""
from __future__ import annotations

import math


def answer(facts: dict) -> dict:
    proj = facts["project"]
    inst = facts["instrument"]
    atm = facts["atmosphere"]
    trav = facts["traverse"]
    lvl = facts["level_run"]
    markers = facts["markers"]

    R = float(inst["earth_radius_m"])
    d = float(atm["mean_slope_distance_m"])
    k = float(atm["refraction_coefficient"])

    curv = d * d / (2.0 * R)
    refr = k * d * d / (2.0 * R)

    dn = 0.0
    de = 0.0
    azimuths = []
    for leg in trav["legs"]:
        b = float(leg["bearing_deg"])
        dist = float(leg["distance_m"])
        rad = math.radians(b)
        dn += dist * math.cos(rad)
        de += dist * math.sin(rad)
        azimuths.append(round(b % 360.0, 6))
    misclosure = math.sqrt(dn * dn + de * de)
    tol = float(trav["closure_tolerance_m"])
    trav_ok = misclosure <= tol

    fore = sum(float(x) for x in lvl["foresights_m"])
    back = sum(float(x) for x in lvl["backsights_m"])
    computed_end = float(lvl["start_elev_m"]) + back - fore
    lvl_mis = computed_end - float(lvl["known_end_elev_m"])
    lvl_ok = abs(lvl_mis) <= 0.020

    residuals = [float(m["measured_offset_m"]) - float(m["design_offset_m"]) for m in markers]

    return {
        "project_name": proj["name"],
        "earth_curvature_correction_m": round(curv, 6),
        "atmospheric_refraction_correction_m": round(refr, 6),
        "traverse_linear_misclosure_m": round(misclosure, 6),
        "traverse_within_tolerance": bool(trav_ok),
        "azimuths_deg": azimuths,
        "level_run_misclosure_m": round(lvl_mis, 6),
        "level_run_within_tolerance": bool(lvl_ok),
        "marker_offset_residuals_m": [round(r, 6) for r in residuals],
    }
