#!/usr/bin/env python3
"""Development case generator for family s1346: locate tower site using mapping software."""
import argparse
import hashlib
import json
import math

SITE_PREFIXES = ["TX", "OK", "NM", "KS", "LA", "AR"]
LOC_NAMES = ["Harbor Supply Co", "Riverside Depot", "Millbrook Yard", "North Gate Works",
             "Cedar Field Office", "Lakeview Annex", "Pine Hollow Store", "Westfork Plant"]
SOFTWARE = ["GeoRoute", "MapTrace", "TowerMap Pro", "RouteLens"]
STATUSES = ["active", "decommissioned", "planned"]
STATUS_CUES = {
    "active": ["in service", "active"],
    "decommissioned": ["decommissioned", "removed"],
    "planned": ["planned", "proposed"],
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def fmt_coord(v):
    return f"{v:.4f}"


def build(seed, n):
    site_id = f"{pick(SITE_PREFIXES, seed, n, 'p')}-{1000 + h(seed, n, 'id') % 8999}"
    slat = round(25 + (h(seed, n, 'slat') % 2000) / 100.0, 4)
    slon = round(-120 + (h(seed, n, 'slon') % 3000) / 100.0, 4)
    dlat = ((h(seed, n, 'dlat') % 200) - 100) / 10000.0
    dlon = ((h(seed, n, 'dlon') % 200) - 100) / 10000.0
    wlat = round(slat + dlat, 4)
    wlon = round(slon + dlon, 4)
    status = STATUSES[h(seed, n, 'st') % 3]
    name = pick(LOC_NAMES, seed, n, 'loc')
    software = pick(SOFTWARE, seed, n, 'sw')
    dist = round(haversine_km(slat, slon, wlat, wlon), 2)
    return {
        "site": {"site_id": site_id, "latitude": slat, "longitude": slon, "status": status},
        "work_location": {"name": name, "latitude": wlat, "longitude": wlon},
        "mapping": {"software": software, "distance_km": dist},
    }


def render(f, seed, n):
    s, w, m = f["site"], f["work_location"], f["mapping"]
    cue = STATUS_CUES[s["status"]][h(seed, n, 'cue') % len(STATUS_CUES[s["status"]])]
    slat, slon = fmt_coord(s["latitude"]), fmt_coord(s["longitude"])
    wlat, wlon = fmt_coord(w["latitude"]), fmt_coord(w["longitude"])
    style = h(seed, n, 'style') % 3
    lines = []
    if style == 0:
        lines.append(f"{w['name']} requires a tower visit. Work order references site {s['site_id']}.")
    elif style == 1:
        lines.append("Work order packet.")
        lines.append(f"Tower site {s['site_id']} is the target for this visit.")
        lines.append(f"Access point is at {w['name']}.")
    else:
        lines.append(f"Dispatch note: crew to attend {s['site_id']}, access from {w['name']}.")
    lines.append(f"Registry entry for {s['site_id']}: coordinates {slat}, {slon} (decimal degrees); status {cue}.")
    lines.append(f"Work location {w['name']} sits at {wlat}, {wlon} (decimal degrees).")
    lines.append(f"Mapping export from {m['software']}: distance {m['distance_km']:.2f} km from access point to site.")
    if h(seed, n, 'extra') % 2:
        lines.append("Verify the export before dispatch.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for i in range(args.per_task):
        f = build(args.seed, i)
        row = {
            "id": f"d-s{args.seed}-s1346-{i:02d}",
            "sample_no": 1346,
            "input": render(f, args.seed, i),
            "facts": f,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
