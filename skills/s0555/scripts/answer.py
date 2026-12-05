from __future__ import annotations


def _dd(deg: int, minute: int, sec: float, hemi: str, neg: str) -> float:
    value = deg + minute / 60.0 + sec / 3600.0
    if hemi == neg:
        value = -value
    return round(value, 6)


def answer(facts: dict) -> dict:
    out = []
    for p in facts["points"]:
        out.append({
            "point_id": p["point_id"],
            "latitude": _dd(p["lat_deg"], p["lat_min"], p["lat_sec"], p["lat_hemisphere"], "S"),
            "longitude": _dd(p["lon_deg"], p["lon_min"], p["lon_sec"], p["lon_hemisphere"], "W"),
            "datum": p["datum"],
            "scene_id": p["scene_id"],
        })
    return {"points": out}
