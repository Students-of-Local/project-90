from __future__ import annotations


def answer(facts: dict) -> dict:
    wo = facts["work_order"]
    site = facts["site"]
    return {
        "order_number": wo["order_number"],
        "site_id": site["site_id"],
        "latitude": float(site["latitude"]),
        "longitude": float(site["longitude"]),
        "tower_height_ft": int(site["tower_height_ft"]),
        "access_note": site["access_note"],
        "work_type": wo["work_type"],
    }
