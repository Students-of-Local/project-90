import math

R = 6371000.0


def answer(facts):
    d = facts["sight_distance_m"]
    T = facts["temperature_c"]
    P = facts["pressure_hpa"]
    curv = -(d * d) / (2.0 * R)
    ppm = 281.8 - 0.29065 * P / (1.0 + 0.00366 * T)
    atm_m = ppm * d / 1e6
    legs = facts["traverse_legs"]
    sum_n = sum(l["delta_n_m"] for l in legs)
    sum_e = sum(l["delta_e_m"] for l in legs)
    misc = math.sqrt(sum_n * sum_n + sum_e * sum_e)
    perim = sum(l["distance_m"] for l in legs)
    ratio = 1.0 / (perim / misc) if misc > 0 else 0.0
    azimuths = [{"leg": l["leg"], "adjusted_azimuth_deg": l["measured_azimuth_deg"]} for l in legs]
    rows = facts["level_run_rows"]
    lr_misc = sum(r["backsight_m"] for r in rows) - sum(r["foresight_m"] for r in rows)
    lr_allow = facts["level_run_allowable_mm_per_sqrt_km"] * math.sqrt(facts["level_run_distance_km"]) / 1000.0
    status = "within" if abs(lr_misc) <= lr_allow else "exceeds"
    offsets = [{"marker": m["marker"], "offset_m": m["set_distance_m"] - m["design_distance_m"]} for m in facts["markers"]]
    return {
        "project": facts["project"],
        "curvature_correction_m": curv,
        "atmospheric_correction_ppm": ppm,
        "atmospheric_correction_m": atm_m,
        "traverse_misclosure_m": misc,
        "traverse_closure_ratio": ratio,
        "adjusted_azimuths": azimuths,
        "level_run_misclosure_m": lr_misc,
        "level_run_allowable_m": lr_allow,
        "level_run_status": status,
        "marker_offsets": offsets,
    }
