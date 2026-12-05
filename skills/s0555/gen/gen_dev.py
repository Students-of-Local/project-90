import argparse
import hashlib
import json

SAMPLE_NO = 555

REGIONS = [
    (41.5, -93.6, ["NAD83", "WGS84"]),
    (40.8, -96.7, ["NAD83", "WGS84"]),
    (36.7, -119.8, ["NAD83", "WGS84"]),
    (30.4, -91.2, ["NAD83", "WGS84"]),
    (-33.9, 148.2, ["GDA2020", "WGS84"]),
    (-31.6, 116.9, ["GDA2020", "WGS84"]),
    (-23.5, -47.1, ["SIRGAS2000", "WGS84"]),
    (-15.8, -48.0, ["SIRGAS2000", "WGS84"]),
    (52.1, 5.4, ["ETRS89", "WGS84"]),
    (48.9, 2.1, ["ETRS89", "WGS84"]),
    (-26.2, 28.1, ["WGS84"]),
]

FIRST = ["Harbor", "Willow", "Cedar", "Maple", "Stone", "Fox", "Birch", "Amber",
         "Copper", "Eagle", "North", "Juniper", "Prairie", "Mill", "Clover",
         "Hazel", "Granite", "Lark", "Sable", "Tamarack"]
SECOND = ["Ridge", "Bend", "Hollow", "Creek", "Meadow", "Crossing", "Flats",
          "Terrace", "Bottom", "Rise", "Point", "Run", "Vale", "Bluff"]
SUFFIX = ["Field", "Field", "Field", "Block", "Farm"]
RECEIVERS = ["Geo-7 Rover", "SurveyMate X4", "Terra R10", "AgriLink 300", "FieldNav GX"]
PREFIXES = ["P", "Z", "PT", "S", "GCP"]
SCENE_PRE = ["SCN", "IMG", "ORT", "SC"]

CUES = {
    "rtk_fixed": ["RTK fixed", "fixed solution"],
    "dgps": ["DGPS", "differential"],
    "autonomous": ["autonomous", "standalone"],
}
SRC_CUES = {
    "satellite": ["satellite scene"],
    "drone": ["UAS", "drone"],
    "aerial": ["aerial flight"],
}
DISTRACTOR_MODES = ["float", "SBAS", "PPP", "RTK float"]
DATUM_LABELS = ["Datum", "Horizontal datum", "Geodetic datum", "Ref datum"]


def fmt(i):
    sign = "-" if i < 0 else ""
    a = abs(i)
    return sign + str(a // 100000) + "." + str(a % 100000).zfill(5)


def nz(i):
    while i % 10 == 0:
        i += 1
    return i


def build(seed, n):
    def r(tag, m):
        h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
        return int(h, 16) % m

    reg = REGIONS[r("reg", len(REGIONS))]
    lat_i = nz(int(round(reg[0] * 100000)) + r("lat", 40000) - 20000)
    lon_i = nz(int(round(reg[1] * 100000)) + r("lon", 40000) - 20000)
    datum = reg[2][r("datum", len(reg[2]))]
    site = FIRST[r("f1", len(FIRST))] + " " + SECOND[r("f2", len(SECOND))] + " " + SUFFIX[r("sf", len(SUFFIX))]
    rx = RECEIVERS[r("rx", len(RECEIVERS))]

    fq = ["rtk_fixed", "dgps", "autonomous"][(n + seed) % 3]
    src = ["satellite", "drone", "aerial"][(n + 2 * seed + n // 3) % 3]
    layout = n % 3
    fix_cue = CUES[fq][r("fc", len(CUES[fq]))]
    src_cue = SRC_CUES[src][r("sc", len(SRC_CUES[src]))]
    sats = 4 + r("sats", 21)

    prefix = PREFIXES[r("pre", len(PREFIXES))]
    width = 3 if prefix in ("PT", "GCP") else 2
    tnum = 2 + r("tn", 58)
    cand = [tnum + d for d in (-4, -3, -2, -1, 1, 2, 3, 4) if tnum + d >= 1]
    cand.sort(key=lambda x: hashlib.sha256(f"{seed}-{n}-c{x}".encode()).hexdigest())
    k = {0: 4 + r("k", 2), 1: 2, 2: 3}[layout]
    chosen = sorted(cand[:k] + [tnum])
    base_min = (6 + r("h", 9)) * 60 + r("m", 50)
    step = 7 + r("step", 8)
    items = []
    for idx, num in enumerate(chosen):
        pid = prefix + "-" + str(num).zfill(width)
        t = base_min + idx * step
        utc = "%02d:%02d:%02d" % (t // 60, t % 60, r(f"sec{num}", 60))
        hd = "%.1f" % (0.6 + r(f"hd{num}", 15) / 10.0)
        if num == tnum:
            items.append(dict(pt=pid, utc=utc, lat=fmt(lat_i), lon=fmt(lon_i), sats=str(sats),
                              hdop=hd, mode=fix_cue, target=True))
        else:
            dl = (30 + r(f"dl{num}", 370)) * (1 if r(f"dls{num}", 2) else -1)
            do = (30 + r(f"do{num}", 370)) * (1 if r(f"dos{num}", 2) else -1)
            items.append(dict(pt=pid, utc=utc, lat=fmt(nz(lat_i + dl)), lon=fmt(nz(lon_i + do)),
                              sats=str(5 + r(f"ds{num}", 18)), hdop=hd,
                              mode=DISTRACTOR_MODES[r(f"dm{num}", 4)], target=False))
    pt = prefix + "-" + str(tnum).zfill(width)

    sid = SCENE_PRE[r("sp", 4)] + "-" + str(1000 + r("sid", 9000))
    rid = SCENE_PRE[r("rp", 4)] + "-" + str(1000 + r("rid", 9000))
    if rid == sid:
        rid = rid[:-1] + str((int(rid[-1]) + 1) % 10)
    if rid == sid:
        rid = "IMG-1234" if sid != "IMG-1234" else "IMG-4321"

    pbit = r("pbit", 2)

    def pct(v):
        return f"{v}%" if pbit == 0 else f"{v} percent"

    cloud = pct(1 + r("cl", 14))
    rcloud = pct(55 + r("rc", 40))
    if src == "drone":
        gsd = f"{2 + r('g', 5)} cm"
    elif src == "aerial":
        gsd = f"{15 + r('g', 26)} cm"
    else:
        gsd = f"{3 + r('g', 28)} m"
    yr = 2023 + r("y", 3)
    mo = 1 + r("mo", 12)
    date1 = "%d-%02d-%02d" % (yr, mo, 1 + r("d", 28))
    date2 = "%d-%02d-%02d" % (yr, mo, 1 + r("d2", 28))
    area = 320 + r("area", 2100)
    area_s = f"{area:,}" if (r("com", 2) and area >= 1000) else str(area)
    dlabel = DATUM_LABELS[r("dl", 4)]
    rq = r("rq", 4)
    request = [
        f"Request: report the coordinates of {pt} with datum, fix quality and scene ID.",
        f"Please identify the spatial coordinates of {pt}.",
        f"Which latitude and longitude should go on the map for {pt}?",
        f"Task: locate {pt} and give its position, datum, fix type and source scene.",
    ][rq]
    first = r("first", 2) == 0
    tgt = [it for it in items if it["target"]][0]
    others = [it for it in items if not it["target"]]

    lines = []
    if layout == 0:
        title = f"{site} - GPS session log" if first else f"GPS session log for {site}"
        lines.append(title)
        lines.append(f"Receiver: {rx} | {dlabel}: {datum} | Surveyed {date1} | Area {area_s} acres")
        lines.append("")
        v = r("cv", 2)
        if v == 0:
            names = dict(pt="Pt", utc="UTC", lat="Lat", lon="Lon", sats="Sats", hdop="HDOP", mode="Mode")
            order = ["pt", "utc", "lat", "lon", "sats", "hdop", "mode"]
        else:
            names = dict(pt="Point", utc="UTC", lat="Latitude", lon="Longitude",
                         sats="Satellites used", hdop="HDOP", mode="Fix type")
            order = ["pt", "mode", "lat", "lon", "sats", "utc", "hdop"]
        lines.append(" | ".join(names[c] for c in order))
        for it in items:
            lines.append(" | ".join(it[c] for c in order))
        lines.append("")
        lines.append("Imagery index:")
        lines.append("Scene ID | Platform | Acquired | GSD | Cloud cover | Status")
        lines.append(f"{sid} | {src_cue} | {date2} | {gsd} | {cloud} | covers survey area")
        lines.append(f"{rid} | - | {date2} | - | {rcloud} | rejected")
        lines.append("")
        lines.append(request)
    elif layout == 1:
        sat_txt = (lambda s: f"{s} satellites in use") if r("st", 2) == 0 else (lambda s: f"{s} sats")
        if first:
            p1 = f"{site} ({area_s} acres) was walked on {date1} with a {rx} rover, all positions logged on {datum}."
        else:
            p1 = f"On {date1} the crew walked {site} ({area_s} acres) with a {rx} rover, all positions referenced to {datum}."
        lines.append(p1)
        prev = "; ".join(
            f"{o['pt']} came in at lat {o['lat']}, lon {o['lon']} with {sat_txt(o['sats'])}" for o in others)
        lines.append(f"Other stops that day: {prev}.")
        if r("sol", 2) == 0:
            lines.append(f"At {pt} the receiver reported latitude {tgt['lat']} and longitude {tgt['lon']}, "
                         f"using {sat_txt(tgt['sats'])}; the solution type was {fix_cue}.")
        else:
            lines.append(f"The reading at {pt} was lat {tgt['lat']}, lon {tgt['lon']} ({sat_txt(tgt['sats'])}), "
                         f"fix status {fix_cue}.")
        if src == "satellite":
            sp = f"a {src_cue} tagged {sid}"
        elif src == "drone":
            sp = f"a {src_cue} orthomosaic tagged {sid}"
        else:
            sp = f"an {src_cue} mosaic tagged {sid}"
        lines.append(f"Coverage imagery is {sp}, acquired {date2} at {gsd} resolution with cloud cover {cloud}. "
                     f"Scene {rid} was dropped ({rcloud} cloud cover).")
        lines.append(request)
    else:
        sepv = r("sep", 3)
        sep = [lambda t: f"=== {t} ===", lambda t: f"--- {t} ---", lambda t: f"[{t}]"][sepv]
        wo = 1000 + r("wo", 9000)
        if first:
            lines.append(f"{site} - survey packet WO-{wo}")
            lines.append(sep("WORK ORDER"))
        else:
            lines.append(sep(f"WORK ORDER WO-{wo}"))
            lines.append(f"Site: {site}")
        lines.append(f"Job: {request}")
        lines.append(f"Area: {area_s} acres. Requested by agronomy desk.")
        lines.append("")
        lines.append(sep(f"GPS EXPORT {date1}"))
        lines.append(f"{dlabel.lower()}: {datum}; receiver {rx}")
        if r("cv", 2) == 0:
            lk, ok, sk, fk = "lat", "lon", "nsat", "fix"
        else:
            lk, ok, sk, fk = "latitude", "longitude", "sats", "mode"
        for it in items:
            lines.append(f"pt={it['pt']} t={it['utc']} {lk}={it['lat']} {ok}={it['lon']} "
                         f"{sk}={it['sats']} hdop={it['hdop']} {fk}={it['mode']}")
        lines.append("")
        lines.append(sep("IMAGERY METADATA"))
        lines.append(f"scene {sid}, platform {src_cue}, acquired {date2}, GSD {gsd}, cloud cover {cloud}.")
        lines.append(f"scene {rid} rejected (cloud cover {rcloud}).")
    text = "\n".join(lines)

    facts = {
        "site_name": site,
        "target_point": pt,
        "datum": datum,
        "fix_latitude": float(fmt(lat_i)),
        "fix_longitude": float(fmt(lon_i)),
        "fix_quality": fq,
        "satellites_used": sats,
        "scene_id": sid,
        "scene_source": src,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO,
               "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
