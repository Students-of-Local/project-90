from __future__ import annotations


def answer(facts):
    lat = round(float(facts["fix_latitude"]), 5)
    lon = round(float(facts["fix_longitude"]), 5)
    return {
        "point": facts["target_point"],
        "latitude": lat,
        "longitude": lon,
        "datum": facts["datum"],
        "fix_quality": facts["fix_quality"],
        "scene_id": facts["scene_id"],
    }
