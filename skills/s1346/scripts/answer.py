"""Reference answer for s1346: locate each work order's tower site in the mapping export."""
from __future__ import annotations


def _key(text):
    return str(text).strip().upper()


def answer(facts):
    index = {}
    for site in facts["sites"]:
        index.setdefault(_key(site["site_id"]), site)
    results = []
    for wo in facts["work_orders"]:
        site = index.get(_key(wo["site_id"]))
        if site is None:
            results.append({
                "work_order_no": wo["work_order_no"],
                "match": "not_in_map",
                "latitude": 0.0,
                "longitude": 0.0,
                "record_state": "not_found",
                "access": "not_found",
            })
        else:
            results.append({
                "work_order_no": wo["work_order_no"],
                "match": "found",
                "latitude": float(site["latitude"]),
                "longitude": float(site["longitude"]),
                "record_state": site["record_state"],
                "access": site["access"],
            })
    return {"results": results}
