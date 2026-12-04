import argparse
import hashlib
import json
import sys

FAMILY = "s1346"
SAMPLE_NO = 1346
TASK_ID = "19413"

SITE_NAMES = [
    "Harbor Ridge Tower", "Pine Gap Tower", "Mill Creek Tower", "Ash Hollow Tower",
    "Red Mesa Tower", "Lone Oak Tower", "Cedar Bluff Tower", "Stone Fork Tower",
    "Willow Run Tower", "Granite Knoll Tower", "Elm Terrace Tower", "Quarry Point Tower",
]
COUNTIES = [
    "Calloway County", "Dent County", "Pike County", "Marlow County", "Fenn County", "Ostrand County",
]
STATUS_CUES = {
    "active": ["Active", "In service"],
    "decommissioned": ["Decommissioned", "Dismantled"],
    "planned": ["Planned", "Not yet built"],
}
STATUSES = ["active", "decommissioned", "planned"]


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def fmt_coord(v):
    return f"{v:.3f}"


def build(seed, n):
    split_lat = round(40.5 + (h(seed, n, "slat") % 2000) / 1000.0, 3)
    split_lon = round(-(89.0 + (h(seed, n, "slon") % 1800) / 1000.0), 3)
    n_sites = 3 + (h(seed, n, "nsites") % 3)
    sites = []
    used = set()
    for i in range(n_sites):
        name = pick(SITE_NAMES, seed, n, f"sname{i}")
        county = pick(COUNTIES, seed, n, f"scounty{i}")
        key = (name, county)
        if key in used:
            county = COUNTIES[(COUNTIES.index(county) + 1 + i) % len(COUNTIES)]
            key = (name, county)
        used.add(key)
        lat = round(split_lat + ((h(seed, n, f"slatd{i}") % 600) - 300) / 1000.0, 3)
        lon = round(split_lon + ((h(seed, n, f"slond{i}") % 600) - 300) / 1000.0, 3)
        status = STATUSES[h(seed, n, f"sstat{i}") % 3]
        sites.append({
            "site_id": f"TWR-{seed}{n:02d}{i}",
            "site_name": name,
            "county": county,
            "latitude": lat,
            "longitude": lon,
            "status": status,
        })
    n_orders = 2 + (h(seed, n, "nord") % 3)
    orders = []
    for j in range(n_orders):
        if j < len(sites) and h(seed, n, f"match{j}") % 4 != 0:
            s = sites[j % len(sites)]
            name, county = s["site_name"], s["county"]
        else:
            name = pick(SITE_NAMES, seed, n, f"oname{j}")
            county = pick(COUNTIES, seed, n, f"ocounty{j}")
        orders.append({
            "order_no": f"WO-{seed}{n:02d}{j}",
            "tower_name": name,
            "county": county,
        })
    return {
        "zone_split_lat": split_lat,
        "zone_split_lon": split_lon,
        "work_orders": orders,
        "sites": sites,
    }


def render(facts, seed, n):
    layout = h(seed, n, "layout") % 3
    lines = []
    style = h(seed, n, "style") % 2
    lat_word = "split latitude" if style == 0 else "north/south line"
    lon_word = "split longitude" if style == 0 else "east/west line"
    lines.append("DISPATCH PACKET")
    lines.append(f"Map export header: {lat_word} {fmt_coord(facts['zone_split_lat'])}; {lon_word} {fmt_coord(facts['zone_split_lon'])}")
    lines.append("")
    lines.append("Work orders:")
    for idx, w in enumerate(facts["work_orders"], start=1):
        if layout == 0:
            lines.append(f"  {idx}. {w['order_no']} | tower {w['tower_name']} | {w['county']}")
        elif layout == 1:
            lines.append(f"Line {idx} is order {w['order_no']} for {w['tower_name']} in {w['county']}.")
        else:
            lines.append(f"[WO {idx}] {w['order_no']}: {w['tower_name']}, {w['county']}")
    lines.append("")
    lines.append("Mapping-software site export:")
    for s in facts["sites"]:
        cue = pick(STATUS_CUES[s["status"]], seed, n, f"cue{s['site_id']}")
        lat = fmt_coord(s["latitude"])
        lon = fmt_coord(s["longitude"])
        if layout == 0:
            lines.append(f"  {s['site_id']} | {s['site_name']} | {s['county']} | lat {lat} | lon {lon} | {cue}")
        elif layout == 1:
            lines.append(f"Site {s['site_id']} is {s['site_name']} in {s['county']} at {lat}, {lon}; status {cue}.")
        else:
            lines.append(f"{s['site_id']}: {s['site_name']} ({s['county']}), latitude {lat} longitude {lon}, {cue}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        facts = build(args.seed, n)
        text = render(facts, args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
