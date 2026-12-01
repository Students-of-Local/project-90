from __future__ import annotations


def answer(facts):
    points = []
    for p in facts["points"]:
        points.append({
            "label": p["label"],
            "latitude": round(float(p["latitude"]), 6),
            "longitude": round(float(p["longitude"]), 6),
            "source": p["source"],
        })
    return {"points": points, "datum": "WGS84"}
