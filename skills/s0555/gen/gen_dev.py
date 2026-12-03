import argparse
import hashlib
import json

FIRST = ["Harbor", "Cedar", "Willow", "Stone", "Maple", "Red Fox", "Sunset", "North", "Prairie", "Larkspur",
         "Amber", "Birch", "Copper", "Dry Creek", "Elm", "Falcon", "Granite", "Hawthorn", "Iron Gate", "Juniper"]
SECOND = ["Ridge", "Bend", "Hollow", "Flats", "Meadow", "Terrace", "Creek", "Bottoms", "Rise", "Crossing", "Basin"]
SUFFIX = ["Field", "Field", "Field", "Block", "Farm"]
DATUMS = ["WGS84", "NAD83", "ETRS89", "GDA2020", "WGS84", "NAD83"]
PREFIX = ["P", "SP", "GCP", "Z", "PT"]
SCN_PREFIX = ["SCN", "IMG", "RS"]
CREW = ["Dana", "Marcus", "Priya", "Tomas", "Elena", "Kwame", "Ingrid", "Rafael"]
QUAL = ["rtk_fixed", "dgps", "autonomous"]
SRC = ["satellite", "drone", "aerial"]
QCUES = {
    "rtk_fixed": ["RTK fixed", "fixed solution"],
    "dgps": ["DGPS", "differential"],
    "autonomous": ["autonomous", "standalone"],
}
SCUES = {
    "satellite": ["satellite scene"],
    "drone": ["UAS", "drone"],
    "aerial": ["aerial flight"],
}
OTHERQ = ["float", "SBAS", "PPP", "single"]
REQ = [
    "Request: identify the spatial coordinates of {tp} (latitude, longitude, datum, source scene).",
    "Please report where {tp} sits - latitude and longitude with the datum and the scene used.",
    "Task: locate {tp} and report its coordinates for the precision ag file.",
    "Need the position of {tp} from this packet, with datum and fix type.",
]


class R:
    def __init__(self, seed, n):
        self.s = f"{seed}-{n}"
        self.c = 0

    def next(self, m):
        d = hashlib.sha256(f"{self.s}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big") % m

    def pick(self, lst):
        return lst[self.next(len(lst))]


def fmt(sign, a):
    if a % 10 == 0:
        a += 1
    s = "-" if sign < 0 else ""
    return f"{s}{a // 100000}.{a % 100000:05d}"


def date(r):
    return f"{2023 + r.next(3)}-{1 + r.next(12):02d}-{1 + r.next(28):02d}"


def num(r, v):
    return f"{v:,}" if r.next(2) else str(v)


def build(seed, n):
    r = R(seed, n)
    site = f"{r.pick(FIRST)} {r.pick(SECOND)} {r.pick(SUFFIX)}"
    pre = r.pick(PREFIX)
    tnum = 1 + r.next(40)
    tp = f"{pre}-{tnum:02d}"
    datum = r.pick(DATUMS)
    q = QUAL[(n + seed) % 3]
    src = SRC[(n + n // 3 + seed) % 3]
    qcue = r.pick(QCUES[q])
    scue = r.pick(SCUES[src])
    sats = 5 + r.next(20)
    crew = r.pick(CREW)
    d0 = date(r)
    d1 = date(r)
    ep = 600 + r.next(8400)

    lsign = 1 if r.next(2) else -1
    osign = 1 if r.next(2) else -1
    la = 500000 + r.next(5500000)
    lo = 500000 + r.next(17000000)
    lat_s = fmt(lsign, la)
    lon_s = fmt(osign, lo)
    used = {lat_s, lon_s}

    # distractor points
    nd = 2 + r.next(3)
    nums = {tnum}
    pts = []
    for _ in range(nd):
        k = 1 + r.next(40)
        while k in nums:
            k = 1 + r.next(40)
        nums.add(k)
        dl = r.next(801) - 400
        do = r.next(801) - 400
        ls = fmt(lsign, la + dl)
        os_ = fmt(osign, lo + do)
        while ls in used:
            dl += 7
            ls = fmt(lsign, la + dl)
        while os_ in used:
            do += 7
            os_ = fmt(osign, lo + do)
        used.add(ls)
        used.add(os_)
        pts.append((f"{pre}-{k:02d}", ls, os_, 4 + r.next(20), r.pick(OTHERQ)))
    pts.sort()
    pos = r.next(nd + 1)
    rows = pts[:pos] + [(tp, lat_s, lon_s, sats, qcue)] + pts[pos:]

    # scenes
    sp = r.pick(SCN_PREFIX)
    scene_id = f"{sp}-{1000 + r.next(9000)}"
    ns = 1 + r.next(3)
    sc_used = {scene_id}
    scenes_d = []
    for _ in range(ns):
        sid = f"{sp}-{1000 + r.next(9000)}"
        while sid in sc_used:
            sid = f"{sp}-{1000 + r.next(9000)}"
        sc_used.add(sid)
        scenes_d.append((sid, date(r), r.next(60), 1 + r.next(30)))
    spos = r.next(ns + 1)

    request = r.pick(REQ).format(tp=tp)
    t = (n + seed) % 4
    lines = []
    if t == 0:
        satw = r.pick(["sats", "satellites used", "SVs"])
        lines.append(f"{site} - GPS fix log and imagery index")
        lines.append(f"Crew {crew}, session {d0}, datum {datum}, {num(r, ep)} epochs logged per occupation.")
        lines.append(f"pt | lat | lon | {satw} | fix")
        for p, a, b, s, ql in rows:
            lines.append(f"{p} | {a} | {b} | {s} | {ql}")
        lines.append("Imagery index:")
        items = [f"{sid} | {dt} | cloud {cl}% | GSD {g} cm" for sid, dt, cl, g in scenes_d]
        items.insert(spos, f"{scene_id} | {d1} | {scue} | covers {site}")
        lines.extend(items)
        lines.append(request)
    elif t == 1:
        lines.append(f"Hi {crew}, notes from the visit to {site} on {d0}. The receiver was set to {datum} and logged {num(r, ep)} epochs per point.")
        for p, a, b, s, ql in rows:
            if p == tp:
                lines.append(f"{p}: lat {a}, lon {b}, {s} satellites used, solution type {ql}.")
            else:
                lines.append(f"{p} came in at lat {a}, lon {b} with {s} sats ({ql}).")
        old = "; ".join(f"{sid} from {dt} (cloud {cl}%)" for sid, dt, cl, g in scenes_d)
        lines.append(f"Imagery on file for this site: {scene_id} ({scue}), captured {d1}. Older scenes of neighbouring ground: {old}.")
        lines.append(request)
    elif t == 2:
        lines.append(f"Survey packet for {site}, session {d0}, crew {crew}.")
        lines.append(f"codebook: pt = point id; lat and lon = decimal degrees in {datum}; ns = satellites used; q = fix solution; {num(r, ep)} epochs per point")
        lines.append("pt, lat, lon, ns, q")
        for p, a, b, s, ql in rows:
            lines.append(f"{p}, {a}, {b}, {s}, {ql}")
        lines.append("scene metadata")
        lines.append("scene_id, acquired, status, platform")
        items = [f"{sid}, {dt}, superseded, -" for sid, dt, cl, g in scenes_d]
        items.insert(spos, f"{scene_id}, {d1}, current, {scue}")
        lines.extend(items)
        lines.append(request)
    else:
        lines.append(f"{site} receiver event log (datum {datum}, {num(r, ep)} epochs per occupation)")
        hh = 7 + r.next(3)
        mm = r.next(30)
        for i, (p, a, b, s, ql) in enumerate(rows):
            ts = f"[{hh:02d}:{mm + i * 7 % 30:02d}:{10 + i * 11 % 50:02d}]"
            if p == tp:
                lines.append(f"{ts} {p} occupied: lat {a} lon {b}, SVs used {s}, {ql}")
            else:
                lines.append(f"{ts} {p} occupied: lat {a} lon {b}, SVs {s}, {ql}")
        lines.append("Scene log:")
        items = [f"{sid} acquired {dt}, cloud {cl}%, other site" for sid, dt, cl, g in scenes_d]
        items.insert(spos, f"{scene_id} acquired {d1}, {scue}, tied to this site")
        lines.extend(items)
        lines.append(request)

    facts = {
        "site_name": site,
        "target_point": tp,
        "datum": datum,
        "fix_latitude": float(lat_s),
        "fix_longitude": float(lon_s),
        "fix_quality": q,
        "satellites_used": sats,
        "scene_id": scene_id,
        "scene_source": src,
    }
    return "\n".join(lines), facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        print(json.dumps({"id": f"d-s{a.seed}-t555-{n:02d}", "sample_no": 555,
                          "input": text, "facts": facts}))


if __name__ == "__main__":
    main()
