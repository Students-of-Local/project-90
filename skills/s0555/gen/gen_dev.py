import argparse
import hashlib
import json
import datetime
import sys

FIXES = ["rtk_fixed", "dgps", "autonomous", "float", "unknown"]
DATUMS = ["WGS84", "NAD83", "ETRS89", "OTHER"]
FIXP = {
    "rtk_fixed": ["RTK fixed", "fixed"],
    "dgps": ["DGPS", "differential"],
    "autonomous": ["autonomous", "single"],
    "float": ["float", "RTK float"],
    "unknown": ["unknown", "n/a"],
}
DATUMP = {
    "WGS84": ["WGS84", "WGS 84"],
    "NAD83": ["NAD83", "NAD 83"],
    "ETRS89": ["ETRS89"],
}
OTHER_NAMES = ["Arc 1960", "Pulkovo 1942", "Tokyo", "SAD69", "NAD27", "Hartebeesthoek94", "Indian 1975"]
FMTP = {
    "decimal_degrees": ["decimal degrees", "DD", "decimal"],
    "dms": ["degrees minutes seconds", "DMS", "deg min sec"],
}
WORD = {"N": "north", "S": "south", "E": "east", "W": "west"}

LAT_LABS = ["Lat", "Latitude", "Lat."]
LON_LABS = ["Lon", "Longitude", "Long"]
ALT_LABS = ["Alt", "Elevation", "Elev", "Height", "Ellipsoidal height"]
FIX_LABS = ["Fix", "Fix type", "Solution", "Position fix", "Fix status"]
ID_LABS = ["Point ID", "Pt", "Site", "Waypoint", "Sample point"]
FMT_LABS = ["Format", "Coord format", "Coord type"]
DATUM_LABS = ["Datum", "Ref frame", "Geodetic reference", "CRS"]
FIELDS = ["Hollow Creek", "Maple Ridge", "Dry Fork", "Cedar Flats", "Long Meadow", "Quarry Bend", "Willow Bottom", "Stone Gate"]
CROPS = ["maize", "winter wheat", "soybean", "canola", "barley", "sorghum", "sunflower"]
CREW = ["R. Okafor", "T. Lindqvist", "M. Duarte", "A. Petrov", "J. Nakamura", "L. Haddad", "K. Brandt"]
SENSORS = ["Sentinel-2", "Landsat 9", "PlanetScope", "drone orthomosaic"]
RECEIVERS = ["Model GX-200", "R-4 rover", "Geo7 handheld", "unit AG-31", "Model TR-90"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
TITLES = ["Field survey register", "GPS point log", "Sampling point register", "Precision ag scouting sheet"]


def H(seed, n, tag):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(d[:12], 16)


def fmt_coord(val, letter, style, dms):
    word = WORD[letter]
    if dms:
        s = style % 4
        if s == 2:
            body = f"{val} deg 00 min 00.0 sec"
        else:
            body = f"{val}\u00b0 00' 00.0\""
        if s == 1:
            return f"{letter} {body}"
        if s == 3:
            return f"{body} {word}"
        return f"{body} {letter}"
    s = style % 5
    if s == 0:
        return f"{val} {letter}"
    if s == 1:
        return f"{letter} {val}"
    if s == 2:
        return f"{val}\u00b0 {letter}"
    if s == 3:
        return f"{val} degrees {word}"
    return f"{val} {word}"


def build(seed, n, N):
    g = lambda tag: H(seed, n, tag)
    pk = lambda tag, seq: seq[g(tag) % len(seq)]

    fix = FIXES[(n + seed * 2) % 5]
    datum = DATUMS[(n + n // 4 + seed) % 4]
    dms = ((n + seed) % 5) in (1, 3)
    layout = (n + seed) % 3
    fmt = "dms" if dms else "decimal_degrees"
    ns = "N" if g("ns") % 2 == 0 else "S"
    ew = "E" if g("ew") % 2 == 0 else "W"

    # point id
    kind = g("pk") % 6
    num = g("pn")
    if kind == 0:
        pid = f"FP-{num % 9000 + 100:04d}"
    elif kind == 1:
        pid = f"GCP-{num % 90 + 1:02d}"
    elif kind == 2:
        pid = f"Plot {num % 40 + 1} {pk('corner', ['NE', 'NW', 'SE', 'SW'])} Corner"
    elif kind == 3:
        pid = f"Soil Core {num % 60 + 1}B"
    elif kind == 4:
        pid = f"Block {num % 30 + 1} Pivot Centre"
    else:
        pid = f"WP{num % 900 + 100}-A"

    # coordinates
    if dms:
        latd = 1 + g("lat") % 70
        if n % 7 == 3:
            latd = 1 + g("lat") % 3
        lond = 1 + g("lon") % 179
        if n % 4 == 2:
            lond = 1 + g("lon") % 9
        lat_s, lon_s = str(latd), str(lond)
        raw_lat, raw_lon = float(latd), float(lond)
    else:
        p = 4 + g("p") % 3
        sc = 10 ** p
        lu = 1 + g("lat") % (70 * sc)
        if n % 7 == 3:
            lu = 1 + g("lat") % (3 * sc)
        ou = 1 + g("lon") % (179 * sc)
        if n % 4 == 2:
            ou = 1 + g("lon") % (9 * sc)
        lat_s = f"{lu // sc}.{lu % sc:0{p}d}"
        lon_s = f"{ou // sc}.{ou % sc:0{p}d}"
        raw_lat, raw_lon = float(lat_s), float(lon_s)

    # altitude
    mode = g("am") % 6
    if mode == 0:
        t = -(1 + g("alt") % 600)
    elif mode <= 3:
        t = g("alt") % 9000
    else:
        t = 10000 + g("alt") % 19000
    if t == 0:
        t = 7
    a = abs(t)
    whole, frac = a // 10, a % 10
    plain = f"{whole}.{frac}"
    if whole >= 1000 and g("comma") % 2 == 0:
        alt_s = f"{whole:,}.{frac}"
    else:
        alt_s = plain
    if t < 0:
        alt_s = "-" + alt_s
        plain = "-" + plain
    alt_val = float(plain)
    alt_txt = f"{alt_s} m"

    # hemisphere text
    hs = g("hs")
    lat_txt = fmt_coord(lat_s, ns, hs, dms)
    lon_txt = fmt_coord(lon_s, ew, hs, dms)

    fixp = pk("fixp", FIXP[fix])
    fmtp = pk("fmtp", FMTP[fmt])
    if datum == "OTHER":
        oname = pk("oname", OTHER_NAMES)
        dlab, dv = "Datum", oname
        dphrase = f"the {oname} datum"
    else:
        dlab = pk("dlab", DATUM_LABS)
        dv = pk("dv", DATUMP[datum])
        dphrase = dv

    idlab = pk("idlab", ID_LABS)
    latlab = pk("latlab", LAT_LABS)
    lonlab = pk("lonlab", LON_LABS)
    altlab = pk("altlab", ALT_LABS)
    fixlab = pk("fixlab", FIX_LABS)
    fmtlab = pk("fmtlab", FMT_LABS)

    field = pk("field", FIELDS)
    crop = pk("crop", CROPS)
    crew = pk("crew", CREW)
    sensor = pk("sensor", SENSORS)
    rx = pk("rx", RECEIVERS)
    area = 8 + g("area") % 300
    sats = 6 + g("sats") % 19
    hdop = f"{0.5 + (g('hdop') % 20) / 10:.1f}"
    ndvi = f"0.{20 + g('ndvi') % 75}"
    px = pk("px", [3, 10, 20, 30])
    letters = "ABCDEFGHJKLMPQRTUVXYZ"
    tile = f"T{10 + g('tile') % 49}{letters[g('t1') % 21]}{letters[g('t2') % 21]}{letters[g('t3') % 21]}"
    d0 = datetime.date(2023, 4, 1) + datetime.timedelta(days=g("date") % 540)
    d1 = d0 - datetime.timedelta(days=1 + g("d2") % 6)
    date = f"{d0.day} {MONTHS[d0.month - 1]} {d0.year}"
    date2 = f"{d1.day} {MONTHS[d1.month - 1]} {d1.year}"
    ant = ""
    if g("ant") % 4 == 0:
        ant = f" Antenna pole length {1 + g('ant2') % 3}.{g('ant3') % 10} m."
    export_id = 10 + g("exp") % 90

    if layout == 0:
        text = render_table(g, pk, pid, idlab, latlab, lonlab, lat_txt, lon_txt, dlab, dv, fixlab, fixp,
                            altlab, alt_txt, fmtlab, fmtp, field, crop, area, crew, date, sats, hdop,
                            rx, sensor, tile, date2, ant)
    elif layout == 1:
        text = render_prose(g, pid, latlab, lonlab, lat_txt, lon_txt, fmtp, altlab, alt_txt, dphrase,
                            fixlab, fixp, field, crop, area, date, date2, sats, hdop, sensor, tile,
                            ndvi, ant)
    else:
        text = render_packet(g, pk, pid, latlab, lonlab, lat_txt, lon_txt, fmtlab, fmtp, altlab, alt_txt,
                             dlab, dv, fixlab, fixp, field, crop, area, crew, date, date2, sats, hdop,
                             sensor, tile, ndvi, px, ant, export_id)

    facts = {
        "point_id": pid,
        "coordinate_format": fmt,
        "raw_latitude": raw_lat,
        "raw_longitude": raw_lon,
        "hemisphere_ns": ns,
        "hemisphere_ew": ew,
        "datum": datum,
        "fix_quality": fix,
        "altitude_m": alt_val,
    }
    return {"id": f"d-s{seed}-t555-{n:02d}", "sample_no": 555, "input": text, "facts": facts}


def render_table(g, pk, pid, idlab, latlab, lonlab, lat_txt, lon_txt, dlab, dv, fixlab, fixp, altlab,
                 alt_txt, fmtlab, fmtp, field, crop, area, crew, date, sats, hdop, rx, sensor, tile,
                 date2, ant):
    cols = [(idlab, pid), (latlab, lat_txt), (lonlab, lon_txt), (dlab, dv), (fixlab, fixp),
            (altlab, alt_txt), (fmtlab, fmtp)]
    extras = [("Date", date), ("Sats", str(sats)), ("HDOP", hdop), ("Crew", crew), ("Field", field),
              ("Crop", crop)]
    extras.sort(key=lambda c: g("ex" + c[0]))
    cols += extras[: 2 + g("nex") % 3]
    cols.sort(key=lambda c: g("ord" + c[0]))
    sep = pk("sep", [" | ", "\t", " | "])
    head = sep.join(c[0] for c in cols)
    row = sep.join(c[1] for c in cols)
    title = f"{pk('title', TITLES)}: {field}, {crop}, {area} ha"
    foot = f"Receiver {rx}; imagery source {sensor} {tile}, acquired {date2}.{ant}"
    return "\n".join([title, head, "-" * 24, row, foot])


def render_prose(g, pid, latlab, lonlab, lat_txt, lon_txt, fmtp, altlab, alt_txt, dphrase, fixlab, fixp,
                 field, crop, area, date, date2, sats, hdop, sensor, tile, ndvi, ant):
    iv = g("iv") % 3
    if iv == 0:
        intro = f"{pid} was occupied on {date} during the {crop} scouting pass over {field} ({area} ha)."
    elif iv == 1:
        intro = (f"On {date} the {crop} crew at {field} ({area} ha) occupied the staking point {pid} "
                 f"for the sampling grid.")
    else:
        intro = (f"Scouting note, {field} ({area} ha), {date}: the point to be located is {pid}, "
                 f"picked from the {crop} yield map.")
    cv = g("cv") % 3
    if cv == 0:
        coords = f"The handheld receiver logged {latlab} {lat_txt} and {lonlab} {lon_txt}, coordinate format {fmtp}."
    elif cv == 1:
        coords = f"Position as logged (coordinate format {fmtp}): {latlab} {lat_txt}, {lonlab} {lon_txt}."
    else:
        coords = f"Coordinate format {fmtp}. The receiver screen showed {lat_txt} for {latlab.lower()} and {lon_txt} for {lonlab.lower()}."
    third = f"It read {altlab.lower()} {alt_txt} on {dphrase}, with {fixlab.lower()} {fixp}."
    if g("fourth") % 2 == 0:
        fourth = f"{sats} satellites in view, HDOP {hdop}."
    else:
        fourth = (f"The {sensor} scene ({tile}, acquired {date2}) was used to check the stake against the "
                  f"field boundary; NDVI near the point was {ndvi}.")
    return " ".join([intro, coords, third, fourth]) + ant


def render_packet(g, pk, pid, latlab, lonlab, lat_txt, lon_txt, fmtlab, fmtp, altlab, alt_txt, dlab, dv,
                  fixlab, fixp, field, crop, area, crew, date, date2, sats, hdop, sensor, tile, ndvi,
                  px, ant, export_id):
    if g("d1") % 2 == 0:
        d1 = f"{pid} - field log, {date}. Staked by {crew} in {field} ({area} ha, {crop}).{ant}"
    else:
        d1 = f"[Field log] {date}, {crew}: staked {pid} in {field} ({area} ha, {crop}) for the sampling grid.{ant}"
    items = [f"{latlab} {lat_txt}", f"{lonlab} {lon_txt}", f"{altlab} {alt_txt}", f"{dlab} {dv}",
             f"{fixlab} {fixp}", f"{fmtlab} {fmtp}", f"Sats {sats}", f"HDOP {hdop}"]
    items.sort(key=lambda s: g("it" + s[:3] + s[-2:]))
    sep = pk("psep", ["; ", " | ", ", "])
    d2 = f"[Receiver export {export_id}] " + sep.join(items)
    d3 = (f"[Imagery note] {sensor} scene {tile}, acquired {date2}; pixel size {px} m. NDVI at the point "
          f"{ndvi}; the image check put the stake inside the {crop} stand.")
    docs = [d1, d2, d3]
    if g("shuf") % 2 == 0 and not d1.startswith(pid):
        docs = [d2, d1, d3]
    return "\n---\n".join(docs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        r = build(a.seed, n, a.per_task)
        key = " ".join(r["input"].lower().split())
        if key in seen:
            r["input"] += " Ref " + str(n)
        seen.add(key)
        sys.stdout.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
