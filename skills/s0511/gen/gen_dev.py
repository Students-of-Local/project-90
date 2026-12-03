import argparse
import hashlib
import json
import math

TITLES = [
    "Cedar Ridge Trail Survey",
    "Harbor Supply Co Site Diagram",
    "Willow Creek Watershed Map",
    "Pine Hollow Elevation Profile",
    "North Basin Access Plan",
    "Granite Pass Route Sheet",
    "Lakeshore Utility Corridor",
    "Sandstone Mesa Relief Study",
]

NAMES = [
    "Ridge Gate", "Mill Spring", "Old Quarry", "Tank Farm", "Gate A",
    "Summit Cairn", "Bridge Head", "Well House", "Signal Post", "CP-4 Culvert",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_num(v, commas, decimals=None):
    if decimals is not None:
        s = f"{v:.{decimals}f}"
    else:
        s = str(v)
    if commas and isinstance(v, int) and abs(v) >= 1000:
        s = f"{v:,}"
    return s


def build(seed, n):
    k = h(seed, n)
    title = TITLES[k % len(TITLES)]
    product_choice = ["thematic_map", "profile_graph", "schematic_diagram"][(k // 7) % 3]
    cue_map = {
        "thematic_map": "thematic map",
        "profile_graph": "profile graph",
        "schematic_diagram": "schematic diagram",
    }
    paper_w = [14, 16, 18, 20, 24, 12][(k // 11) % 6]
    ground_w = [1.5, 2.4, 3.0, 4.2, 6.0, 8.5][(k // 13) % 6]
    npts = 2 + (k // 17) % 3
    names = []
    start = (k // 19) % len(NAMES)
    for i in range(npts):
        names.append(NAMES[(start + i) % len(NAMES)])
    edits = ["new", "revise", "remove"]
    points = []
    for i in range(npts):
        j = h(seed, n, f"p{i}")
        lon_deg = 10 + j % 100
        lon_min = (j // 3) % 60
        lon_sec = round(((j // 7) % 600) / 10.0, 1)
        lat_deg = 20 + (j // 11) % 40
        lat_min = (j // 13) % 60
        lat_sec = round(((j // 17) % 600) / 10.0, 1)
        lon_hem = ["east", "west"][(j // 19) % 2]
        lat_hem = ["north", "south"][(j // 23) % 2]
        elev = (j // 29) % 900 - 50
        edit = edits[(j // 31 + i) % 3]
        points.append({
            "name": names[i],
            "lon_deg": lon_deg, "lon_min": lon_min, "lon_sec": lon_sec,
            "lon_hem": lon_hem,
            "lat_deg": lat_deg, "lat_min": lat_min, "lat_sec": lat_sec,
            "lat_hem": lat_hem,
            "elevation_m": elev,
            "edit": edit,
        })
    if all(p["edit"] == "remove" for p in points):
        points[0]["edit"] = "new"
    if points and all(p["edit"] != "new" for p in points):
        points[-1]["edit"] = "new"

    commas = (k // 37) % 2 == 0
    abbrev = (k // 41) % 2 == 0
    lead_name = (k // 43) % 2 == 0
    facts = {
        "map_title": title,
        "product": product_choice,
        "paper_width_cm": paper_w,
        "ground_width_km": ground_w,
        "points": points,
    }

    lines = []
    lines.append(f"Map production job sheet. Title: {title}.")
    lines.append(f"Deliverable: {cue_map[product_choice]}.")
    if abbrev:
        lines.append(f"Frame width on sheet: {paper_w} cm; ground width to cover: {ground_w} km.")
    else:
        lines.append(f"The map frame is {paper_w} cm wide on the sheet and must cover {ground_w} km of ground.")
    lines.append("Control point register:")
    for p in points:
        lh = "W" if p["lon_hem"] == "west" else "E"
        th = "N" if p["lat_hem"] == "north" else "S"
        elev_s = fmt_num(p["elevation_m"], commas)
        edit_phrase = {"new": "new point", "revise": "revise", "remove": "remove"}[p["edit"]]
        row = (f"{p['name']} at {p['lon_deg']} deg {p['lon_min']} min {p['lon_sec']} sec {lh}, "
               f"{p['lat_deg']} deg {p['lat_min']} min {p['lat_sec']} sec {th}, "
               f"elevation {elev_s} m, edit: {edit_phrase}.")
        if lead_name:
            row = row
        lines.append(row)
    text = "\n".join(lines)
    return {"id": f"d-s{seed}-t511-{n:02d}", "sample_no": 511, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n), ensure_ascii=False))


if __name__ == "__main__":
    main()
