from __future__ import annotations


def answer(facts):
    site = facts["site"]
    loc = facts["work_location"]
    return {
        "site_id": site["site_id"],
        "latitude": site["latitude"],
        "longitude": site["longitude"],
        "status": site["status"],
        "work_location": loc["name"],
        "distance_km": round(float(facts["mapping"]["distance_km"]), 2),
    }
