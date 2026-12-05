import argparse
import hashlib
import json
import sys

P1 = ["Alder Creek", "Kestrel Bay", "Fern Hollow", "Granite Basin", "Willow Bend", "Copper Mesa",
      "Marsh Landing", "Cedar Gap", "Silver Fork", "Harbor Point", "Juniper Flats", "Raven Lake",
      "Stone Mill", "Birch Run", "Tamarack Ridge", "Otter Cove", "Hazel Glen", "Basalt Canyon"]
P2 = ["Trail Map", "Survey Sheet", "Topographic Sheet", "Access Road Plan", "Watershed Map",
      "Field Route Map", "Hazard Overview Map", "Parcel Index Map", "Recreation Map", "Utility Corridor Sheet"]
N1 = ["Camp", "Alder", "Pine", "Pier", "Cliff", "Quarry", "Mill", "Heron", "Basalt", "Sandy", "Lone",
      "Cobble", "Fox", "Spruce", "Tern", "Flint", "Moss", "Elk"]
N2 = ["Ridge Gauge", "Ford", "Saddle", "Marker", "Beacon", "Gate", "Bridge", "Spring", "Benchmark",
      "Overlook", "Weir", "Hut", "Crossing", "Cairn"]
DEPTS = ["the Planning Office", "the Parks Division", "the Water Resources Unit", "the County Roads Desk",
         "the Forestry Section", "the Land Records Group"]
SCALES = [2000, 5000, 10000, 12000, 20000, 24000, 25000, 50000, 62500, 100000, 125000, 250000, 500000]
KINDS = ["enlarge", "reduce", "same", "reduce", "enlarge", "reduce", "enlarge", "same", "reduce", "enlarge"]
HEM = {"east": ("East", "E"), "west": ("West", "W"), "north": ("North", "N"), "south": ("South", "S")}


class Rng:
    def __init__(self, seed, n, attempt):
        self.base = f"{seed}-{n}-{attempt}"
        self.k = 0

    def raw(self):
        self.k += 1
        return int(hashlib.sha256(f"{self.base}-{self.k}".encode()).hexdigest(), 16)

    def int(self, a, b):
        return a + self.raw() % (b - a + 1)

    def pick(self, seq):
        return seq[self.raw() % len(seq)]

    def shuffle(self, seq):
        seq = list(seq)
        for i in range(len(seq) - 1, 0, -1):
            j = self.raw() % (i + 1)
            seq[i], seq[j] = seq[j], seq[i]
        return seq


def split_total(total):
    return divmod(total, 60)


def make_facts(r, seed, n):
    kind = KINDS[(n + 3 * seed) % 10]
    if kind == "same":
        old = new = r.pick(SCALES)
    elif kind == "enlarge":
        i = r.int(1, len(SCALES) - 1)
        j = r.int(0, i - 1)
        old, new = SCALES[i], SCALES[j]
    else:
        i = r.int(0, len(SCALES) - 2)
        j = r.int(i + 1, len(SCALES) - 1)
        old, new = SCALES[i], SCALES[j]
    length = r.int(10, 900)
    ci = r.pick([5, 10, 20, 25, 40, 50, 100])
    title = r.pick(P1) + " " + r.pick(P2)
    nst = r.int(3, 6)
    lonh = "east" if (n + seed) % 2 == 0 else "west"
    if r.int(0, 3) == 0:
        lonh = "west" if lonh == "east" else "east"
    lath = "south" if r.int(0, 2) == 0 else "north"
    if n % 3 == 0:
        lon0 = 6 * r.int(1, 29) * 60 + r.int(1, 10)
    else:
        lon0 = r.int(2, 176) * 60 + r.int(1, 59)
    if n % 4 == 0:
        lat0 = 8 * r.int(1, 9) * 60 + r.int(1, 10)
    else:
        lat0 = r.int(1, 72) * 60 + r.int(1, 59)
    base = r.int(30, 3000)
    names = []
    stations = []
    for k in range(nst):
        while True:
            nm = r.pick(N1) + " " + r.pick(N2)
            if nm not in names:
                names.append(nm)
                break
        lon_t, lat_t = lon0, lat0
        if k > 0:
            lon_t = lon0 + r.int(-40, 40)
            lat_t = lat0 + r.int(-40, 40)
        lon_t = max(61, min(lon_t, 179 * 60 + 59))
        lat_t = max(61, min(lat_t, 79 * 60 + 59))
        if lon_t % 60 == 0:
            lon_t += 1
        if lat_t % 60 == 0:
            lat_t += 1
        ld, lm = split_total(lon_t)
        td, tm = split_total(lat_t)
        raw = max(5, base + r.int(-300, 300))
        mode = r.pick(["index", "inter", "between", "between", "inter"])
        if mode == "index":
            m = 5 * ci
            e = max(m, (raw + m // 2) // m * m)
        elif mode == "inter":
            e = max(ci, (raw + ci // 2) // ci * ci)
            if e % (5 * ci) == 0:
                e += ci
        else:
            e = raw
            if e % ci == 0:
                e += r.int(1, ci - 1)
        e = min(e, 4500)
        stations.append({"name": nm, "lon_deg": ld, "lon_min": lm, "lon_hemisphere": lonh,
                         "lat_deg": td, "lat_min": tm, "lat_hemisphere": lath, "elevation_m": e})
    return {"map_title": title, "original_scale_denominator": old, "new_scale_denominator": new,
            "route_length_mm": length, "contour_interval_m": ci, "stations": stations}


def coord(deg, mn, hem, style, abbr):
    h = HEM[hem][1 if abbr else 0]
    if style == 0:
        return f"{deg} deg {mn} min {h}"
    if style == 1:
        return f"{deg} degrees {mn} minutes {h}"
    return f"{deg} deg {mn} min {h}"


def build_text(r, facts, layout):
    title = facts["map_title"]
    old = facts["original_scale_denominator"]
    new = facts["new_scale_denominator"]
    L = facts["route_length_mm"]
    ci = facts["contour_interval_m"]
    sts = facts["stations"]
    job = r.int(1000, 9999)
    dept = r.pick(DEPTS)
    abbr = r.int(0, 1) == 1
    style = r.int(0, 1)
    elab = r.pick(["elev", "elevation", "elevation"])
    if layout == 0:
        lines = []
        tl = r.pick(["Map title", "Sheet title", "Title", "Map"])
        ol = r.pick(["Existing scale", "Current scale", "Old sheet scale", "Scale on file"])
        nl = r.pick(["Requested scale", "Reissue scale", "New scale", "Target scale"])
        rl = r.pick(["Route length measured on existing sheet", "Measured route (old sheet)",
                     "Route length on old sheet", "Traverse length on current sheet"])
        cl = r.pick(["Contour interval", "CI", "Contour int."])
        hdr = [f"{tl}: {title}", f"{ol}: 1:{old}", f"{nl}: 1:{new}", f"{rl}: {L} mm", f"{cl}: {ci} m"]
        first = hdr[0]
        rest = r.shuffle(hdr[1:])
        if r.int(0, 1) == 0:
            hdr = [first] + rest
        else:
            hdr = r.shuffle(hdr)
        lines.append(r.pick(["MAP REVISION JOB SHEET", "GIS revision job sheet", "Cartography job ticket"]) + f" | Job {job} | Requested by {dept} | Datum WGS 84")
        lines.extend(hdr)
        lines.append("")
        lines.append(r.pick(["Station register", "Survey stations (sheet order)", "Control point table"]))
        eh = r.pick(["Elev m", "Elevation (m)", "Elev (m)", "Elevation m"])
        if r.int(0, 1) == 0:
            lon_cols = ["Lon deg", "Lon min", "Lon hem"]
            lat_cols = ["Lat deg", "Lat min", "Lat hem"]
            groups = [("lon", lon_cols), ("lat", lat_cols), ("elev", [eh])]
            groups = r.shuffle(groups)
            heads = ["Station"]
            for g in groups:
                heads.extend(g[1])
            lines.append(" | ".join(heads))
            for s in sts:
                cells = [s["name"]]
                for g in groups:
                    if g[0] == "lon":
                        cells += [str(s["lon_deg"]), str(s["lon_min"]), HEM[s["lon_hemisphere"]][1 if abbr else 0]]
                    elif g[0] == "lat":
                        cells += [str(s["lat_deg"]), str(s["lat_min"]), HEM[s["lat_hemisphere"]][1 if abbr else 0]]
                    else:
                        cells += [str(s["elevation_m"])]
                lines.append(" | ".join(cells))
        else:
            groups = r.shuffle(["lon", "lat"])
            names_h = {"lon": "Longitude", "lat": "Latitude"}
            lines.append(" | ".join(["Station"] + [names_h[g] for g in groups] + [eh]))
            for s in sts:
                cells = [s["name"]]
                for g in groups:
                    if g == "lon":
                        cells.append(coord(s["lon_deg"], s["lon_min"], s["lon_hemisphere"], style, abbr))
                    else:
                        cells.append(coord(s["lat_deg"], s["lat_min"], s["lat_hemisphere"], style, abbr))
                cells.append(str(s["elevation_m"]))
                lines.append(" | ".join(cells))
        lines.append("")
        lines.append(r.pick(["Notes: redraw route in red, keep hillshade off.",
                             "Notes: drafting lead to sign off after plot check.",
                             "Notes: label every station; plot on the reissue grid."]))
        return "\n".join(lines)
    if layout == 1:
        parts = []
        for s in sts:
            lo = coord(s["lon_deg"], s["lon_min"], s["lon_hemisphere"], 1, abbr)
            la = coord(s["lat_deg"], s["lat_min"], s["lat_hemisphere"], 1, abbr)
            parts.append(f"{s['name']} at longitude {lo}, latitude {la}, {elab} {s['elevation_m']} m")
        stt = "; ".join(parts) + "."
        v = r.int(0, 2)
        if v == 0:
            return (f"{title} is due for reissue (job {job}). The sheet is currently drawn at 1:{old} and {dept} wants it "
                    f"redrawn at 1:{new}. On the old sheet the route was measured at {L} mm, and the contour interval is "
                    f"{ci} m. Field stations in sheet order: {stt}")
        if v == 1:
            return (f"{dept[0].upper() + dept[1:]} asked us to rework the {title} for job {job}. The existing sheet is at 1:{old}; "
                    f"the reissue should go out at 1:{new}. The route we measured on the old sheet is {L} mm long and "
                    f"the sheet uses a {ci} m contour interval. Stations in table order: {stt}")
        return (f"Job {job} note: new edition of {title}. Existing scale 1:{old}, requested scale 1:{new}. "
                f"Route measured on the existing sheet: {L} mm; CI {ci} m. Stations as surveyed: {stt}")
    lines = []
    head_first = r.int(0, 1) == 0
    if head_first:
        lines.append(title)
        lines.append(f"Reissue request from {dept}, job {job}.")
    else:
        lines.append(f"MEMO 1 - Request from {dept}")
        lines.append(f"Job {job}. Please reissue the {title} at 1:{new}. The sheet on file is 1:{old}.")
    if head_first:
        lines.append(f"Scale note: file copy 1:{old}, reissue 1:{new}.")
    lines.append("")
    lines.append("MEMO 2 - Drafting note")
    lines.append(f"Route length measured on the old sheet: {L} mm. Contour interval on the sheet: {ci} m.")
    lines.append("")
    lines.append("MEMO 3 - Field station log (datum WGS 84)")
    for s in sts:
        lo = coord(s["lon_deg"], s["lon_min"], s["lon_hemisphere"], 0, abbr)
        la = coord(s["lat_deg"], s["lat_min"], s["lat_hemisphere"], 0, abbr)
        lines.append(f"- {s['name']}: lon {lo}; lat {la}; {elab} {s['elevation_m']} m")
    return "\n".join(lines)


def digit_runs(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            j = i
            while j < n and text[j].isdigit():
                j += 1
            prev = text[i - 1] if i > 0 else " "
            nxt = text[j] if j < n else " "
            out.append((text[i:j], prev, nxt))
            i = j
        else:
            i += 1
    return out


def words(text):
    t = "".join(c if c.isalnum() else " " for c in text)
    return t.split()


def has_num(runs, v):
    s = str(v)
    for run, prev, nxt in runs:
        if run == s and not prev.isalnum() and prev not in ".,-" and not nxt.isalnum():
            return True
    return False


def verify(text, facts):
    if facts["map_title"] not in text:
        return False
    runs = digit_runs(text)
    for k in ("original_scale_denominator", "new_scale_denominator", "route_length_mm", "contour_interval_m"):
        if not has_num(runs, facts[k]):
            return False
    ws = set(words(text))
    for s in facts["stations"]:
        if s["name"] not in text:
            return False
        for k in ("lon_deg", "lon_min", "lat_deg", "lat_min", "elevation_m"):
            if not has_num(runs, s[k]):
                return False
        if not (set(HEM[s["lon_hemisphere"]]) & ws):
            return False
        if not (set(HEM[s["lat_hemisphere"]]) & ws):
            return False
    return True


def gen_row(seed, n):
    for attempt in range(50):
        r = Rng(seed, n, attempt)
        facts = make_facts(r, seed, n)
        layout = (n + seed) % 3
        text = build_text(r, facts, layout)
        if verify(text, facts):
            return {"id": f"d-s{seed}-t511-{n:02d}", "sample_no": 511, "input": text, "facts": facts}
    raise SystemExit("could not build a valid row")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = gen_row(a.seed, n)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row = gen_row(a.seed, n + 1000)
            row["id"] = f"d-s{a.seed}-t511-{n:02d}"
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
