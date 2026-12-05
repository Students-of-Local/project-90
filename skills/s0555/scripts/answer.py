from __future__ import annotations


def _datum(value: str) -> str:
    return value


def answer(facts: dict) -> dict:
    fmt = facts["coordinate_format"]
    lat = float(facts["raw_latitude"])
    lon = float(facts["raw_longitude"])
    if facts["hemisphere_ns"] == "S":
        lat = -abs(lat)
    else:
        lat = abs(lat)
    if facts["hemisphere_ew"] == "W":
        lon = -abs(lon)
    else:
        lon = abs(lon)
    return {
        "point_id": facts["point_id"],
        "latitude": round(lat, 6),
        "longitude": round(lon, 6),
        "datum": facts["datum"],
        "fix_quality": facts["fix_quality"],
        "altitude_m": float(facts["altitude_m"]),
    }
