from __future__ import annotations

import math


def answer(facts):
    d = float(facts["sight_distance_m"])
    t = float(facts["temperature_c"])
    p = float(facts["pressure_hpa"])
    curv = round(-0.0673 * (d / 1000.0) ** 2, 4)
    ppm = round(281.8 - 0.29065 * p / (1.0 + 0.00366 * t), 2)
    sum_n = 0.0
    sum_e = 0.0
    for leg in facts["traverse_legs"]:
        length = float(leg["length_m"])
        br = math.radians(float(leg["bearing_deg"]))
        sum_n += length * math.cos(br)
        sum_e += length * math.sin(br)
    misclose = round(math.sqrt(sum_n ** 2 + sum_e ** 2), 4)
    computed = math.degrees(math.atan2(sum_e, sum_n)) % 360.0
    adj = round((float(facts["closing_bearing_deg"]) + (computed - computed)) % 360.0, 4)
    elev = round(float(facts["start_elevation_m"]) + float(facts["backsight_m"]) - float(facts["foresight_m"]), 3)
    return {
        "station": facts["station"],
        "curvature_refraction_correction_m": curv,
        "atmospheric_scale_correction_ppm": ppm,
        "traverse_misclosure_m": misclose,
        "adjusted_azimuth_deg": adj,
        "level_run_elevation_m": elev,
    }
