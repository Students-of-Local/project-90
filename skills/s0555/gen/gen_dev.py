import argparse
import datetime
import hashlib
import json

DEG = "\u00b0"
HW = {"N": "north", "S": "south", "E": "east", "W": "west"}

# (lat hemisphere, lon hemisphere, lat range deg, lon range deg, north-american)
REGIONS = [
    ("N", "W", (40, 42), (95, 100), True),
    ("S", "W", (12, 15), (54, 57), False),
    ("S", "E", (31, 35), (146, 150), False),
    ("S", "E", (5, 8), (34, 37), False),
    ("N", "E", (50, 52), (8, 12), False),
    ("N", "E", (30, 31), (74, 76), False),
    ("N", "W", (51, 53), (105, 108), True),
    ("S", "W", (33, 36), (60, 64), False),
    ("N", "W", (43, 45), (93, 96), True),
    ("N", "E", (48, 50), (30, 34), False),
]

FARM_A = ["Harlow", "Cedar", "Brindle", "Quarry", "Willow", "Tamsin", "Oakridge", "Ferrin", "Marlow", "Sable"]
FARM_B = ["Creek Farm", "Ridge Ag", "Bottoms", "Acres", "Co-op Fields", "Station", "Estate"]
TECHS = ["A. Okonkwo", "L. Brandt", "M. Ibarra", "S. Nakamura", "T. Haldane", "R. Pereira", "J. Lindqvist", "D. Mwangi"]
RECEIVERS = ["GeoTrack R4", "FieldNav 200", "SurveyPoint X2", "TerraFix H5", "AgroNav Pro"]
PARCELS = ["North Pivot", "Home Quarter", "Creek Block", "Lower Bottom", "Hill Section", "East Strip", "Orchard Block", "Shelterbelt Block", "Mill Paddock", "Terrace Plot"]
CROPS = ["corn", "soybean", "wheat", "sorghum", "canola", "cotton", "barley", "sunflower"]
PURPOSES = ["soil core", "NDVI ground-truth", "yield monitor check", "tile outlet", "irrigation valve", "weather station", "drone GCP", "moisture probe"]
SENSORS = ["Sentinel-2 L2A", "Landsat 9 OLI", "PlanetScope", "SkySat", "Landsat 8 OLI", "Sentinel-2 L1C"]


class Rng:
    def __init__(self, tag):
        self.tag = tag
        self.c = 0

    def n(self, m):
        d = hashlib.sha256(f"{self.tag}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big") % m

    def ch(self, seq):
        return seq[self.n(len(seq))]

    def rng(self, a, b):
        return a + self.n(b - a + 1)

    def flag(self):
        return self.n(2) == 0

    def shuffle(self, seq):
        for i in range(len(seq) - 1, 0, -1):
            j = self.n(i + 1)
            seq[i], seq[j] = seq[j], seq[i]


def sfmt(c):
    s = "-" if c < 0 else ""
    c = abs(c)
    return f"{s}{c // 100}.{c % 100:02d}00"


def dms(h):
    deg = h // 360000
    rem = h % 360000
    mn = rem // 6000
    sh = rem % 6000
    return deg, mn, sh / 100


def coord(d, m, s, h, style, hw):
    ht = HW[h] if hw else h
    if style == 0:
        return str(d) + DEG + " " + str(m) + "' " + str(s) + '" ' + ht
    if style == 1:
        return ht + " " + f"{d} {m} {s}"
    if style == 2:
        return f"{d} deg {m} min {s} sec {ht}"
    return f"{d} degrees {m} minutes {s} seconds {ht}"


def dtxt(d, spaced):
    if spaced:
        return d[:3] + " " + d[3:]
    return d


def tbl(sep, headers, rows):
    lines = [sep.join(headers)]
    for row in rows:
        lines.append(sep.join(row))
    return "\n".join(lines)


def make_case(seed, k):
    r = Rng(f"{seed}-{k}")
    layout = (k + seed) % 3
    latH, lonH, latr, lonr, na = REGIONS[(k + 3 * seed) % len(REGIONS)]
    base_lat = r.rng(latr[0] * 100, latr[1] * 100)
    base_lon = r.rng(lonr[0] * 100, lonr[1] * 100)
    DLAT, DLON = 8, 10
    tiles = [(0, 0), (0, 1), (1, 0), (1, 1)]
    r.shuffle(tiles)
    n_sc = r.rng(2, 4)
    used = tiles[:n_sc]

    survey_date = datetime.date(2022, 3, 1) + datetime.timedelta(days=r.n(1100))
    iso = r.flag()
    sid_style = r.n(4)
    used_ids = set()

    def newid():
        while True:
            if sid_style == 0:
                x = "SCN-%04d" % r.rng(1000, 9999)
            elif sid_style == 1:
                x = "LC09-%03d%03d" % (r.rng(10, 60), r.rng(10, 60))
            elif sid_style == 2:
                x = "PS-%05d" % r.rng(10000, 99999)
            else:
                x = "S2A-%03d%s" % (r.rng(100, 999), r.ch("ABCDEFGH"))
            if x not in used_ids:
                used_ids.add(x)
                return x

    scenes = []
    for (tr, tc) in used:
        scenes.append({"id": newid(), "lat": (base_lat + tr * DLAT, base_lat + (tr + 1) * DLAT),
                       "lon": (base_lon + tc * DLON, base_lon + (tc + 1) * DLON), "used": True})
    decoys = [
        {"lat": (base_lat, base_lat + DLAT), "lon": (base_lon + 60, base_lon + 70)},
        {"lat": (base_lat + 40, base_lat + 48), "lon": (base_lon, base_lon + 10)},
    ]
    r.shuffle(decoys)
    for d in decoys[:r.rng(1, 2)]:
        d["id"] = newid()
        d["used"] = False
        scenes.append(d)
    r.shuffle(scenes)
    for s in scenes:
        s["sensor"] = r.ch(SENSORS)
        s["date"] = survey_date - datetime.timedelta(days=r.rng(1, 20))
        s["cloud"] = r.rng(0, 18)
        s["res"] = r.ch(["10", "30", "3", "0.5", "20"])
        la_lo, la_hi = s["lat"]
        lo_lo, lo_hi = s["lon"]
        s["slat"] = (-la_hi, -la_lo) if latH == "S" else (la_lo, la_hi)
        s["slon"] = (-lo_hi, -lo_lo) if lonH == "W" else (lo_lo, lo_hi)

    used_sc = [s for s in scenes if s["used"]]
    n = r.rng(2, 6)
    assign = [used_sc[i % len(used_sc)] if i < len(used_sc) else r.ch(used_sc) for i in range(n)]
    r.shuffle(assign)

    hdr_datum = r.flag()
    hdr_val = r.ch(["WGS84", "NAD83"]) if na else "WGS84"
    spaced = r.flag()
    pid_style = r.n(4)
    num = r.rng(1, 30)
    pts = []
    parcels = PARCELS[:]
    r.shuffle(parcels)
    fix_order = list(range(n))
    r.shuffle(fix_order)
    t0 = r.rng(7, 11) * 60 + r.rng(0, 40)
    times = {}
    for pos, idx in enumerate(fix_order):
        t0 += r.rng(3, 25)
        times[idx] = "%02d:%02d:%02d" % (t0 // 60, t0 % 60, r.rng(0, 59))
    for i in range(n):
        num += r.rng(1, 4)
        if pid_style == 0:
            pid = "PT-%02d" % num
        elif pid_style == 1:
            pid = "P%03d" % num
        elif pid_style == 2:
            pid = "FP-%04d" % (num * 7)
        else:
            pid = "SP-%d" % num
        sc = assign[i]

        def pos(lo, hi):
            h = r.rng(lo * 3600 + 1800, hi * 3600 - 1800)
            if r.flag():
                t = h // 10
                if t % 10 == 0:
                    t += 1
                h = t * 10
            elif h % 10 == 0:
                h += 1
            return dms(h)

        la = pos(*sc["lat"])
        lo = pos(*sc["lon"])
        if hdr_datum:
            dm = hdr_val
        else:
            dm = r.ch(["WGS84", "NAD83"]) if na else "WGS84"
        alt = r.rng(60, 1700)
        alt_s = f"{alt:,}" if (alt >= 1000 and r.flag()) else str(alt)
        pts.append({
            "pid": pid, "scene": sc["id"], "la": la, "lo": lo, "datum": dm,
            "parcel": parcels[i % len(parcels)], "crop": r.ch(CROPS), "purpose": r.ch(PURPOSES),
            "area": f"{r.rng(20, 900) / 10:.1f}", "time": times[i], "hdop": f"{r.rng(6, 25) / 10:.1f}",
            "sats": str(r.rng(7, 14)), "alt": alt_s,
        })

    ctx = {
        "r": r, "pts": pts, "scenes": scenes, "latH": latH, "lonH": lonH,
        "hdr_datum": hdr_datum, "hdr_val": hdr_val, "spaced": spaced, "hw": r.flag(),
        "farm": r.ch(FARM_A) + " " + r.ch(FARM_B), "tech": r.ch(TECHS), "tech2": r.ch(TECHS),
        "rx": r.ch(RECEIVERS), "date": survey_date, "iso": iso, "fix_order": fix_order,
    }
    if layout == 0:
        text = layout0(ctx)
    elif layout == 1:
        text = layout1(ctx)
    else:
        text = layout2(ctx)

    facts_pts = []
    for p in pts:
        facts_pts.append({
            "point_id": p["pid"], "scene_id": p["scene"],
            "lat_deg": p["la"][0], "lat_min": p["la"][1], "lat_sec": p["la"][2], "lat_hemisphere": latH,
            "lon_deg": p["lo"][0], "lon_min": p["lo"][1], "lon_sec": p["lo"][2], "lon_hemisphere": lonH,
            "datum": p["datum"],
        })
    return {"id": f"d-s{seed}-t555-{k:02d}", "sample_no": 555, "input": text, "facts": {"points": facts_pts}}


def dfmt(c, d):
    return d.isoformat() if c["iso"] else d.strftime("%d %b %Y")


def scene_rows_bounds(c, s):
    return sfmt(s["slat"][0]), sfmt(s["slat"][1]), sfmt(s["slon"][0]), sfmt(s["slon"][1])


def layout0(c):
    r = c["r"]
    pts = c["pts"]
    sep = r.ch([" | ", "\t", "  |  "])
    pt_lab = r.ch(["Point", "Pt ID", "Site ID", "Stake", "Waypoint"])
    lat_lab = r.ch(["Latitude", "Lat", "Lat DMS"])
    lon_lab = r.ch(["Longitude", "Lon", "Long", "Lon DMS"])
    sc_lab = r.ch(["Scene", "Scene ID", "Product ID", "Tile"])
    dat_lab = r.ch(["Datum", "Ref datum", "Horiz. datum"])
    hd_lab = r.ch(["HDOP", "Horizontal dilution"])
    sat_lab = r.ch(["Sats", "Satellites"])
    res_lab = r.ch(["Res (m)", "Pixel size (m)"])
    cl_lab = r.ch(["Cloud %", "Cloud cover"])
    gstyle = r.ch(["sym", "cols", "pre", "words"])
    hw = c["hw"]
    lines = []
    title = r.ch(["ground-truth survey packet", "precision ag field survey", "soil sampling and NDVI calibration visit"])
    lines.append(f"{c['farm']} - {title} - {dfmt(c, c['date'])}")
    lines.append(f"Crew: {c['tech']} / {c['tech2']}   Receiver: {c['rx']}")
    if c["hdr_datum"]:
        lines.append(r.ch(["Receiver datum", "Datum setting", "Horizontal datum"]) + ": " + dtxt(c["hdr_val"], c["spaced"]))
    lines.append(r.ch(["Scene bounds are signed decimal degrees (S and W negative).", "Footprint limits below are in signed decimal degrees."]))
    header = "\n".join(lines)

    # site table
    area_lab = r.ch(["Area (ha)", "Size ha"])
    site = tbl(sep, [pt_lab, "Parcel", "Crop", "Purpose", area_lab],
               [[p["pid"], p["parcel"], p["crop"], p["purpose"], p["area"]] for p in pts])
    site = r.ch(["SITE TABLE", "Sampling sites", "Site list"]) + "\n" + site

    # gps log
    order = c["fix_order"]
    log_pts = [None] * len(pts)
    for pos, idx in enumerate(order):
        log_pts[pos] = pts[idx]
    log_pts.sort(key=lambda p: p["time"])
    rows = []
    if gstyle == "cols":
        heads = [pt_lab, "Lat deg", "Lat min", "Lat sec", "N/S", "Lon deg", "Lon min", "Lon sec", "E/W"]
        if not c["hdr_datum"]:
            heads.append(dat_lab)
        heads += ["UTC", hd_lab, sat_lab, "Alt (m)"]
        for p in log_pts:
            la, lo = p["la"], p["lo"]
            row = [p["pid"], str(la[0]), str(la[1]), str(la[2]), HW[c["latH"]] if hw else c["latH"],
                   str(lo[0]), str(lo[1]), str(lo[2]), HW[c["lonH"]] if hw else c["lonH"]]
            if not c["hdr_datum"]:
                row.append(dtxt(p["datum"], c["spaced"]))
            row += [p["time"], p["hdop"], p["sats"], p["alt"]]
            rows.append(row)
    else:
        st = {"sym": 0, "pre": 1, "words": 2}.get(gstyle, 0)
        heads = [pt_lab, "UTC", lat_lab, lon_lab]
        if not c["hdr_datum"]:
            heads.append(dat_lab)
        heads += [hd_lab, sat_lab, "Alt (m)"]
        for p in log_pts:
            la, lo = p["la"], p["lo"]
            row = [p["pid"], p["time"], coord(la[0], la[1], la[2], c["latH"], st, hw),
                   coord(lo[0], lo[1], lo[2], c["lonH"], st, hw)]
            if not c["hdr_datum"]:
                row.append(dtxt(p["datum"], c["spaced"]))
            row += [p["hdop"], p["sats"], p["alt"]]
            rows.append(row)
    gps = r.ch(["GPS FIX LOG", "GNSS fix log", "Handheld receiver log"]) + "\n" + tbl(sep, heads, rows)

    # scenes
    if r.flag():
        sheads = [sc_lab, "Sensor", "Acquired", cl_lab, res_lab, "Lat min", "Lat max", "Lon min", "Lon max"]
        if r.flag():
            sheads[5:9] = ["South edge", "North edge", "West edge", "East edge"]
        srows = []
        for s in c["scenes"]:
            a, b, x, y = scene_rows_bounds(c, s)
            srows.append([s["id"], s["sensor"], dfmt(c, s["date"]), str(s["cloud"]) + "%", s["res"], a, b, x, y])
    else:
        sheads = [sc_lab, "Sensor", "Acquired", cl_lab, res_lab, "Lat range", "Lon range"]
        srows = []
        for s in c["scenes"]:
            a, b, x, y = scene_rows_bounds(c, s)
            srows.append([s["id"], s["sensor"], dfmt(c, s["date"]), str(s["cloud"]) + "%", s["res"], f"{a} to {b}", f"{x} to {y}"])
    scn = r.ch(["REMOTE SENSING SCENES", "Imagery index", "Scene metadata"]) + "\n" + tbl(sep, sheads, srows)

    secs = [site, gps, scn]
    r.shuffle(secs)
    out = header + "\n\n" + "\n\n".join(secs)
    close = r.ch(["", "\n\nNeed: decimal-degree position and datum for each point, plus the scene that covers it.",
                  "\n\nNote: use the imagery that actually contains each point.", "\n\nPlease turn the DMS fixes into map coordinates for the GIS layer."])
    return out + close


def layout1(c):
    r = c["r"]
    pts = c["pts"]
    hw = c["hw"]
    st = r.ch([0, 1, 2, 3])
    start_pt = r.flag()
    sents = []
    if not start_pt:
        sents.append(f"Field notes - {c['farm']}, {dfmt(c, c['date'])}. {c['tech']} worked {len(pts)} stakes with the {c['rx']}.")
    for i, p in enumerate(pts):
        la, lo = p["la"], p["lo"]
        lat = coord(la[0], la[1], la[2], c["latH"], st, hw)
        lon = coord(lo[0], lo[1], lo[2], c["lonH"], st, hw)
        if c["hdr_datum"]:
            dat = ""
        else:
            dt = dtxt(p["datum"], c["spaced"])
            dat = r.ch([f" on {dt}", f" ({dt})", f", datum {dt}"])
        if i == 0 and start_pt:
            t = r.n(2)
            if t == 0:
                s = f"{p['pid']} ({p['parcel']}, {p['crop']}) read {lat} and {lon}{dat}, HDOP {p['hdop']}, {p['sats']} satellites."
            else:
                s = f"{p['pid']} was the {p['purpose']} stop at {p['parcel']}: latitude {lat}, longitude {lon}{dat}."
        else:
            t = r.n(3)
            if t == 0:
                s = f"Next, the {p['purpose']} point {p['pid']} at {p['parcel']} logged {lat} / {lon}{dat} with {p['sats']} sats."
            elif t == 1:
                s = f"At {p['parcel']} ({p['crop']}) the fix for {p['pid']} came in at latitude {lat} and longitude {lon}{dat}."
            else:
                s = f"{p['pid']} - {p['purpose']}: lat {lat}; lon {lon}{dat}; HDOP {p['hdop']}."
        sents.append(s)
    if c["hdr_datum"]:
        sents.append(f"The receiver was set to {dtxt(c['hdr_val'], c['spaced'])} for the whole visit.")
    para1 = " ".join(sents)
    ss = []
    for s in c["scenes"]:
        a, b, x, y = scene_rows_bounds(c, s)
        if r.flag():
            ss.append(f"{s['id']} is a {s['sensor']} product acquired {dfmt(c, s['date'])} ({s['cloud']}% cloud, {s['res']} m pixels) whose footprint runs from {a} to {b} in latitude and {x} to {y} in longitude.")
        else:
            ss.append(f"Scene {s['id']} ({s['sensor']}, {dfmt(c, s['date'])}) covers latitudes {a} to {b} and longitudes {x} to {y}, with {s['cloud']}% cloud cover.")
    para2 = r.ch(["Imagery on file: ", "Remote sensing scenes available: ", ""]) + " ".join(ss) + " Footprint limits are signed decimal degrees."
    ask = r.ch(["For each stake, give me the decimal-degree position, its datum and the scene that covers it.",
                "Please work out which scene footprint contains each fix and write the coordinates in decimal degrees.",
                "I need the survey positions converted for the GIS import, with the covering scene for each."])
    return para1 + "\n\n" + para2 + "\n\n" + ask


def layout2(c):
    r = c["r"]
    pts = c["pts"]
    hw = c["hw"]
    wo = "WO-%04d" % r.rng(1000, 9999)
    docA = [f"=== DOC 1: work order {wo} - {c['farm']} ===",
            f"Requested by {c['tech2']}; field crew {c['tech']}; visit date {dfmt(c, c['date'])}.",
            f"Scope: ground-truth survey of {len(pts)} points."]
    for p in pts:
        docA.append(f"- {p['pid']}: {p['parcel']}, {p['crop']}, {p['purpose']}, {p['area']} ha")
    ptn = r.ch(["point", "pt_id", "site", "wpt"])
    names_lat = r.ch([("lat_d", "lat_m", "lat_s", "lat_h"), ("latdeg", "latmin", "latsec", "lathem")])
    names_lon = tuple(x.replace("lat", "lon") for x in names_lat)
    lat_first = r.flag()
    heads = [ptn]
    heads += (list(names_lat) + list(names_lon)) if lat_first else (list(names_lon) + list(names_lat))
    if not c["hdr_datum"]:
        heads.append("datum")
    heads += ["utc", "hdop", "alt_m"]
    log_pts = sorted(pts, key=lambda p: p["time"])
    docB = [f"=== DOC 2: handheld GNSS export from the {c['rx']} (fields separated by semicolons) ==="]
    docB.append("# d = degrees, m = arc-minutes, s = arc-seconds, h = hemisphere")
    if c["hdr_datum"]:
        docB.append("# receiver datum: " + dtxt(c["hdr_val"], c["spaced"]))
    docB.append(";".join(heads))
    for p in log_pts:
        la, lo = p["la"], p["lo"]
        g1 = [str(la[0]), str(la[1]), str(la[2]), HW[c["latH"]] if hw else c["latH"]]
        g2 = [str(lo[0]), str(lo[1]), str(lo[2]), HW[c["lonH"]] if hw else c["lonH"]]
        row = [p["pid"]] + (g1 + g2 if lat_first else g2 + g1)
        if not c["hdr_datum"]:
            row.append(dtxt(p["datum"], c["spaced"]))
        row += [p["time"], p["hdop"], p["alt"]]
        docB.append(";".join(row))
    docC = ["=== DOC 3: scene index (signed decimal degrees) ==="]
    variant = r.flag()
    for s in c["scenes"]:
        a, b, x, y = scene_rows_bounds(c, s)
        if variant:
            docC.append(f"{s['id']} | {s['sensor']} | acquired {dfmt(c, s['date'])} | cloud {s['cloud']}% | bbox W {x} S {a} E {y} N {b}")
        else:
            docC.append(f"{s['id']} / {s['sensor']} / {dfmt(c, s['date'])} / {s['res']} m / bbox(minx miny maxx maxy): {x} {a} {y} {b}")
    docD = ["=== DOC 4: note from the agronomist ===",
            r.ch(["Please pair each GPS fix with the scene whose footprint contains it and give decimal degrees with the datum.",
                  "Can you resolve the fixes to map coordinates? Some scenes in the index are for neighbouring farms.",
                  "Need coordinates in decimal degrees for the GIS layer, plus the covering image for each point."])]
    docs = [docB, docC]
    r.shuffle(docs)
    allw = [docA] + docs + [docD]
    return "\n\n".join("\n".join(d) for d in allw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for k in range(a.per_task):
        print(json.dumps(make_case(a.seed, k)))


if __name__ == "__main__":
    main()
