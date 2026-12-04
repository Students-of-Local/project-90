"""Reference answer for family s1346: locate tower sites for work orders."""
from __future__ import annotations


def _norm(s):
    return " ".join(str(s).lower().split())


def answer(facts):
    orders = facts["work_orders"]
    sites = facts["sites"]
    split_lat = facts["zone_split_lat"]
    split_lon = facts["zone_split_lon"]
    out_sites = []
    for s in sites:
        line = 0
        for i, o in enumerate(orders, 1):
            if _norm(o["tower_name"]) == _norm(s["site_name"]) and _norm(o["county"]) == _norm(s["county"]):
                line = i
                break
        ns = "north" if s["latitude"] >= split_lat else "south"
        ew = "east" if s["longitude"] >= split_lon else "west"
        if line == 0:
            action = "no_order"
        elif s["status"] == "active":
            action = "dispatch"
        else:
            action = "hold_inactive"
        out_sites.append({
            "site_id": s["site_id"],
            "order_line": line,
            "zone": ns + ew,
            "action": action,
        })
    unlocated = 0
    for o in orders:
        found = False
        for s in sites:
            if _norm(o["tower_name"]) == _norm(s["site_name"]) and _norm(o["county"]) == _norm(s["county"]):
                found = True
                break
        if not found:
            unlocated += 1
    return {"sites": out_sites, "unlocated_orders": unlocated}
