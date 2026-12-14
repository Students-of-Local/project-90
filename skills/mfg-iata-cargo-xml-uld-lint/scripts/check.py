"""Bounded engineering profiles for four-line extracts. All lengths and loads use the task's stated units."""

import argparse
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP, ROUND_CEILING
from pathlib import Path


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def ceil(x):
    return int(D(x).to_integral_value(rounding=ROUND_CEILING))


def fmt(x):
    return str(D(x).quantize(D(".000001"), rounding=ROUND_HALF_UP))


def _solve_cargo(p, r, day):
    # Extracted message type, piece count, gross kg and per-ULD unit weights.
    missing = []
    bad = []
    pcs = 0
    kg = D(0)
    for i, u, a, n, w in r:
        if any(x in ("", "NA") for x in (u, a, n, w)):
            missing.append(i)
        if (
            not re.fullmatch("[A-Z]{3}", u)
            or u not in "AKE AKH PMC PAG AAP AMA AMJ AAY AAU PLA".split()
            or not re.fullmatch("[A-Z]{3}", a)
        ):
            bad.append(i)
        if n not in ("", "NA") and w not in ("", "NA"):
            pcs += int(n)
            kg += int(n) * D(w)
            if int(n) <= 0 or D(w) <= 0:
                bad.append(i)
    schema = (
        p.get("msg") in ("XFWB", "XFFM")
        and not missing
        and all(p.get(k) for k in ("pcs", "kg"))
    )
    return dict(
        schema=bool(schema),
        missing=missing,
        invalid=sorted(set(bad)),
        pieces=pcs,
        kg=fmt(kg),
        ok=bool(schema and not bad and pcs == int(p["pcs"]) and kg == D(p["kg"])),
    )


def _solve_qvalue(p, r, day):
    num = 0
    den = 1
    classes = set()
    for i, c, n, m in r:
        classes.add(c)
        if D(m) <= 0 or D(n) < 0:
            raise ValueError
        num = num * D(m) + D(n) * den
        den *= D(m)
    q = (D(ceil(10 * num / den)) / 10).quantize(D("0.1"))
    conflict = set(p["ban"].split("-")) <= classes
    return dict(
        q=str(q), conflict=conflict, ok=not conflict and q <= min(1, D(p["cap"]))
    )


def _solve_lithium(p, r, day):
    # PI965 standalone; limit is an additional local small-package mass cap.
    pi = int(p["pi"])
    out = {}
    if pi not in (965, 966, 967):
        raise ValueError
    for i, wh, cells, kg in r:
        small = D(wh) <= (20 if int(cells) == 1 else 100)
        reduced = small and D(kg) <= min(D(p["limit"]), 10 if pi == 965 else 5)
        section = (
            ("IB" if reduced else "IA") if pi == 965 else ("II" if reduced else "I")
        )
        out[i] = dict(
            section=section,
            cao=pi == 965 or D(kg) > 5,
            ok=0 < D(kg) <= 35,
            un=3480 if pi == 965 else 3481,
        )
    return out


def _solve_occupants(p, r, day):
    floors = {}
    rooms = {}
    for i, f, use, s in r:
        rooms[i] = ceil(D(s) / D(p[use]))
        floors[f] = floors.get(f, 0) + rooms[i]
    return dict(rooms=rooms, floors=floors, total=sum(floors.values()))


def _solve_fixtures(p, r, day):
    # Single occupancy ratio schedule per brief, requested urinal substitutions per floor.
    out = {}
    for i, m, f, u in r:
        m, f = int(m), int(f)

        def split(key):
            return ceil(m / D(p[key])) + ceil(f / D(p[key])) if D(p[key]) else 0

        cap = ceil(m / D(p["wc"])) * 67 // 100
        used = min(int(u), cap)
        out[i] = dict(
            wc=split("wc") - used,
            urinals=used,
            over=int(u) > cap,
            lav=split("lav"),
            showers=split("shower"),
            fountains=ceil((m + f) / D(p["drink"])),
        )
    return out


def _solve_area(p, r, day):
    base, stories, height = {("B", "IIB"): (23000, 3, 55), ("B", "VB"): (9000, 2, 40)}[
        p["use"], p["type"]
    ]
    spr = int(p["spr"])
    out = {}
    for i, *fields in r:
        front, per, width, n, h, a = map(D, fields)
        increase = (
            max(0, front / per - D(".25")) * min(width, 30) / 30
            if width >= 20
            else D(0)
        )
        limit = base * (1 + spr * (3 if n == 1 else 2) + increase)
        ns = stories + spr
        ht = height + 20 * spr
        out[i] = dict(
            frontPct=fmt(increase * 100),
            stories=ns,
            height=ht,
            area=fmt(limit),
            ratio=fmt(a / limit),
            ok=n <= ns and h <= ht and a <= limit,
        )
    return out


def _solve_egress(p, r, day):
    spr = int(p["spr"])
    out = {}
    for i, n, s, d, e, g in r:
        stair = D(n) * D(".2" if spr else ".3")
        door = D(n) * D(".15" if spr else ".2")
        exits = 2 + (int(n) > 500) + (int(n) > 1000)
        out[i] = dict(
            stair=str(stair),
            door=str(door),
            exits=exits,
            gap=fmt(D(p["diag"]) / (2 + spr)),
            ok=D(s) >= stair
            and D(d) >= door
            and int(e) >= exits
            and D(g) * (2 + spr) >= D(p["diag"]),
        )
    return out


def _solve_fire(p, r, day):
    out = {}
    for i, h, k, rating, smoke in r:
        need = {"3": 180, "2": 90, "1": 90 if k == "F" else int(p["door"])}[h]
        out[i] = dict(
            minutes=need, ok=int(rating) >= need and int(smoke) >= int(p["smoke"])
        )
    return out


def due(start, months):
    dt = date.fromisoformat(start)
    y, m = divmod(dt.month - 1 + int(months), 12)
    first = date(dt.year + y, m + 1, 1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return first.replace(day=min(dt.day, last.day)).isoformat()


def _solve_expiry(p, r, day):
    out = {}
    for i, leak_start, h in r:
        leak = due(leak_start, p["leak"])
        hydro = due(h, p["hydro"])
        out[i] = dict(leak=leak, hydro=hydro, overdue=min(leak, hydro) < day)
    return out


def _solve_travel(p, r, day):
    # Directed corridor branches terminate at X or Y. Common path ends at first split.
    edges = {}
    for i, a, b, n in r:
        edges.setdefault(a, []).append((b, D(n)))
    dist = {"X": 0, "Y": 0}
    for _ in edges:
        for a, links in edges.items():
            for b, w in links:
                if b in dist and (a not in dist or dist[a] > dist[b] + w):
                    dist[a] = dist[b] + w
    out = {}
    spr = int(p["spr"])
    for room in edges:
        a = room
        common = 0
        seen = set()
        while len(edges.get(a, [])) == 1 and a not in seen:
            seen.add(a)
            a, w = edges[a][0]
            common += w
        dead = common if a in edges else 0
        out[room] = dict(
            distance=str(dist.get(room, "unreachable")),
            common=str(common),
            dead=str(dead),
            ok=room in dist
            and dist[room] <= D(p["max"])
            and common <= 75 + 25 * spr
            and dead <= 20 + 30 * spr,
        )
    return out


def _solve_probe(p, r, day):
    hits = set()
    high = set()
    nets = set()
    access = set()
    for i, n, x, y, h in r:
        nets.add(n)
        if D(h) > D(p["height"]):
            high.add(i)
        for j, _, a, b, _ in r:
            if i != j and (D(x) - D(a)) ** 2 + (D(y) - D(b)) ** 2 < D(p["pitch"]) ** 2:
                hits.add(i)
        if i not in hits | high:
            access.add(n)
    return dict(
        collisions=sorted(hits),
        keepouts=sorted(high),
        accessible=sorted(access),
        coverage=fmt(D(100) * len(access) / len(nets)),
    )


def _solve_lighting(p, r, day):
    watts = sum(D(w) * int(n) for i, w, n in r)
    return dict(
        watts=str(watts),
        lpd=fmt(watts / D(p["area"])),
        ok=watts <= D(p["area"]) * D(p["cap"]),
    )


def _solve_pipe(p, r, day):
    temp = int(p["temp"])
    base = next(
        t
        for low, hi, t in [
            (40, 60, "0.5"),
            (105, 140, "1"),
            (141, 200, "1.5"),
            (201, 250, "2.5"),
        ]
        if low <= temp <= hi
    )
    lengths = {}
    jackets = 0
    for i, size, lf, n in r:
        wall = str(D(base) + (D(".5") if D(size) >= 1.5 else 0))
        lengths[wall] = lengths.get(wall, 0) + int(lf)
        jackets += int(n)
    return dict(material=p["mat"], feet=lengths, jackets=jackets)


def _solve_envelope(p, r, day):
    ua = sum(D(a) * (1 / D(u) if p["mode"] == "R" else D(u)) for i, a, u, b in r)
    ref = sum(D(a) * D(b) for i, a, u, b in r)
    return dict(zone=p["zone"], proposed=fmt(ua), baseline=fmt(ref), ok=ua <= ref)


def _solve_inverter(p, r, day):
    s = D(p["kva"])
    kw = D(p["kw"])
    out = {}
    for i, v, f in r:
        delta = D(1) - D(v)
        request = (
            min(1, max(0, (abs(delta) - D(".02")) / D(".06")))
            * D(".44")
            * s
            * (-1 if delta < 0 else 1)
        )
        active = min(s, max(0, kw * (1 - max(D(0), D(f) - D("60.036")) / 3)))
        cap = (s * s - active * active).sqrt()
        out[i] = dict(
            kw=fmt(active),
            request=fmt(request),
            kvar=fmt(max(-cap, min(cap, request))),
            limited=abs(request) > cap,
        )
    return out


def _solve_harmonic(p, r, day):
    il = D(p["il"])
    ratio = D(p["isc"]) / il
    limits = [
        (4, 2, "1.5", "0.6", "0.3", 5),
        (7, "3.5", "2.5", 1, "0.5", 8),
        (10, "4.5", 4, "1.5", "0.7", 12),
        (12, "5.5", 5, 2, 1, 15),
        (15, 7, 6, "2.5", "1.4", 20),
    ][sum(ratio >= b for b in (20, 50, 100, 1000))]
    total = dist = weighted = D(0)
    bad = []
    for i, h, a in r:
        h = int(h)
        sq = D(a) ** 2
        total += sq
        weighted += sq * h * h
        if h != 1:
            dist += sq
            limit = D(limits[sum(h >= k for k in (11, 17, 23, 35))]) / (
                4 if h % 2 == 0 else 1
            )
            if D(a) * 100 > il * limit:
                bad.append(i)
    tdd = 100 * dist.sqrt() / il
    return dict(
        tdd=fmt(tdd),
        limit=limits[-1],
        violations=bad,
        k=fmt(weighted / total),
        ok=not bad and tdd <= limits[-1],
    )


def _solve_ground(p, r, day):
    # Uniform soil, 5 m grid pitch, 0.5 m burial, 10 mm conductor, perimeter rods 3 m.
    rho = D(p["rho"])
    body = D(".116") / D(p["sec"]).sqrt()
    touch = body * (1000 + D("1.5") * rho)
    step = body * (1000 + 6 * rho)
    out = {}
    pi = D("3.14159265358979323846")
    for i, length, w, rods, current in r:
        length, w, amps = map(D, (length, w, current))
        area = length * w
        lr = 3 * D(rods)
        lc = length + w + 2 * area / 5
        rg = rho * (
            1 / (lc + lr)
            + (1 + 1 / (1 + D(".5") * (20 / area).sqrt())) / (20 * area).sqrt()
        )
        n = lc / (length + w) * ((length + w) / (2 * area.sqrt())).sqrt()
        ki = D(".644") + D(".148") * n
        km = (
            (D(25) / D(".08") + D(36) / D(".4") - D(25)).ln()
            + (8 / (pi * (2 * n - 1))).ln() / D("1.5").sqrt()
        ) / (2 * pi)
        ks = (1 + 1 / D("5.5") + (1 - D(".5") ** (n - 2)) / 5) / pi
        em = (
            rho
            * km
            * ki
            * amps
            / (lc + (D("1.55") + D("1.22") * 3 / (length * length + w * w).sqrt()) * lr)
        )
        es = rho * ks * ki * amps / (D(".75") * lc + D(".85") * lr)
        out[i] = dict(
            touch=fmt(touch),
            step=fmt(step),
            rg=fmt(rg),
            gpr=fmt(rg * amps),
            em=fmt(em),
            es=fmt(es),
            ok=em < touch and es < step,
        )
    return out


def _solve_lumen(p, r, day):
    # Reflectance-specific CU percentages at RCR 0 and 10.
    a, b = map(D, p["cu"].split("-"))
    out = {}
    for i, length, w, h, fc in r:
        length, w, h = map(D, (length, w, h))
        ratio = 5 * h * (length + w) / (length * w)
        cu = (a + (b - a) * min(10, ratio) / 10) / 100
        out[i] = dict(
            rcr=fmt(ratio),
            cu=fmt(cu),
            count=ceil(D(fc) * length * w / (D(p["lm"]) * D(p["llf"]) * cu)),
        )
    return out


def _solve_spatial(p, r, day):
    root = p["root"]
    scale = {"m": 1, "mm": 1000, "cm": 100}[p["unit"]]
    parents = {i: a for i, a, k, g, z in r}
    kinds = {i: k for i, a, k, g, z in r}
    kinds[root] = "P"
    seen = set()
    bad = []
    elevations = {}
    for i, a, k, g, z in r:
        chain = set()
        node = i
        while node in parents and node not in chain:
            chain.add(node)
            node = parents[node]
        elevations[i] = fmt(D(z) / scale)
        if (
            node != root
            or node in parents
            or not g
            or g in seen
            or kinds.get(a) != {"B": "P", "T": "B", "S": "T"}[k]
            or (k == "S" and not D(z))
        ):
            bad.append(i)
        seen.add(g)
    return dict(meters=elevations, invalid=bad, ok=not bad and root not in parents)


def _solve_gas(p, r, day):
    # The supplied material schedule gives length in ft and three capacity columns in CFH.
    edges = {i: (a, int(length)) for i, a, length, load in r}
    flow = dict.fromkeys(edges, 0)
    longest = 0
    for i, a, length, load in r:
        node = i
        path = set()
        length = 0
        while node != "M":
            if node in path or node not in edges:
                raise ValueError
            path.add(node)
            flow[node] += int(load)
            node, w = edges[node]
            length += w
        longest = max(longest, length)
    schedule = sorted(tuple(map(int, row.split("-"))) for row in p["caps"].split("/"))
    bound, *caps = next((row for row in schedule if row[0] >= longest), schedule[-1])
    if len(caps) != 3 or caps != sorted(caps):
        raise ValueError
    sizes = {"iron": ["1/2", "3/4", "1"], "csst": ["EHD13", "EHD18", "EHD23"]}[p["mat"]]
    chosen = {
        i: next(
            (s for s, c in zip(sizes, caps) if longest <= bound and n <= c),
            "out-of-range",
        )
        for i, n in flow.items()
    }
    return dict(longest=longest, cfh=flow, sizes=chosen)


ROUTES = {
    "mfg-iata-cargo-xml-uld-lint": ("cargo uld lint", "Waybill", "Loads", _solve_cargo),
    "mfg-iata-dgd-qvalue-math": (
        "mixed box qvalue",
        "Mixing",
        "Packages",
        _solve_qvalue,
    ),
    "mfg-iata-lithium-pi965-audit": (
        "lithium packing audit",
        "Battery",
        "Cells",
        _solve_lithium,
    ),
    "mfg-ibc-ch10-occupant-load": (
        "occupant load count",
        "Factors",
        "Spaces",
        _solve_occupants,
    ),
    "mfg-ibc-ch29-plumbing-fixtures": (
        "plumbing fixture count",
        "Ratios",
        "Floors",
        _solve_fixtures,
    ),
    "mfg-ibc-ch5-allowable-height-area": (
        "allowable height area",
        "Frontage",
        "Buildings",
        _solve_area,
    ),
    "mfg-ibc-egress-width-exit-sep": (
        "egress width separation",
        "Escape",
        "Exits",
        _solve_egress,
    ),
    "mfg-ibc-fire-barrier-opening-qa": (
        "fire opening ratings",
        "Barrier",
        "Openings",
        _solve_fire,
    ),
    "mfg-ibc-tank-hydrotest-expiry": (
        "tank inspection expiry",
        "Intervals",
        "Vessels",
        _solve_expiry,
    ),
    "mfg-ibc-travel-deadend-path-qa": (
        "travel deadend paths",
        "Paths",
        "Corridors",
        _solve_travel,
    ),
    "mfg-ict-flying-probe-coverage": (
        "probe net coverage",
        "Fixture",
        "Pads",
        _solve_probe,
    ),
    "mfg-iecc-lighting-lpd-watt-qa": (
        "lighting power density",
        "Allowance",
        "Lamps",
        _solve_lighting,
    ),
    "mfg-iecc-pipe-insulation-takeoff": (
        "pipe insulation takeoff",
        "Fluid",
        "Runs",
        _solve_pipe,
    ),
    "mfg-iecc-ua-envelope-tradeoff": (
        "envelope ua tradeoff",
        "Climate",
        "Assemblies",
        _solve_envelope,
    ),
    "mfg-ieee1547-volt-var-q-curve": (
        "inverter volt var",
        "Rating",
        "Samples",
        _solve_inverter,
    ),
    "mfg-ieee519-harmonic-tdd-kfactor": (
        "harmonic demand distortion",
        "Demand",
        "Spectrum",
        _solve_harmonic,
    ),
    "mfg-ieee80-substation-step-touch": (
        "ground step touch",
        "Soil",
        "Grids",
        _solve_ground,
    ),
    "mfg-ies-lumen-method-rcr-fc": (
        "lumen cavity method",
        "Optics",
        "Rooms",
        _solve_lumen,
    ),
    "mfg-ifc4-spatial-hierarchy-qa": (
        "spatial hierarchy audit",
        "Units",
        "Nodes",
        _solve_spatial,
    ),
    "mfg-ifgc-gas-pipe-longest-len": (
        "gas longest length",
        "Sizing",
        "Branches",
        _solve_gas,
    ),
}


class Misroute(ValueError):
    pass


def unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError
    return obj


def parse(lines, task=None):
    fields = {}
    name = day = ""
    last = None
    known = {
        key.lower(): (tid, kind)
        for tid, (cue, a, b, fn) in ROUTES.items()
        for key, kind in [(a, "params"), (b, "records")]
    }
    if task is None:
        matches = {
            known[k.lower()][0]
            for k in re.findall(r"(?m)^([A-Za-z]+)\s*[:=]", "\n".join(lines))
            if k.lower() in known
        }
        if len(matches) != 1:
            raise ValueError
        task = matches.pop()
    if task not in ROUTES:
        raise ValueError

    def put(kind, value):
        if kind in fields:
            raise ValueError
        fields[kind] = value

    raw = "\n".join(lines).replace("\\n", "\n").replace("\\r", "\n")
    if "<" in raw or ">" in raw:
        raise ValueError
    for line in raw.splitlines():
        s = re.sub(r"^(?:[-*\u2022]\s+|#+\s*)", "", line.strip()).strip()
        if not s:
            continue
        pair = re.fullmatch(r"([\w ]+?)\s*[:=]\s*(.*)", s)
        key, val = (pair[1].lower(), pair[2]) if pair else ("", s)
        if key in known:
            owner, last = known[key]
            if owner != task:
                raise Misroute(owner)
            put(last, val)
            continue
        if key == "task" or (not pair and "|" not in s and "=" not in s):
            normalized = re.sub(r"[-_ ]+", " ", val.lower())
            for tid, (cue, _, _, _) in ROUTES.items():
                if tid != task and (
                    normalized in (cue, tid.replace("-", " "))
                    or tid in val.lower()
                    or re.search(r"\b" + cue + r"\b", normalized)
                ):
                    raise Misroute(tid)
            continue
        header = re.fullmatch(
            r"(.+?)\s*\|\s*(?:(?:release )?date\s*[:=]\s*)?(\d{4}-\d\d-\d\d)",
            val if key == "entity" else s,
            re.I,
        )
        if header and s.count("|") == 1:
            name, day = header.groups()
            last = None
        elif key == "entity":
            name = val
        elif key in ("date", "release date"):
            day = val
        elif (last == "params" and "=" in s and "|" not in s) or (
            last == "records" and "|" in s
        ):
            fields[last] += ("" if fields[last].endswith((";", ",")) else ";") + s
        elif "|" in s:
            last = "records"
            put(last, s)
        elif "=" in s:
            last = "params"
            put(last, s)
    if not name or date.fromisoformat(day).isoformat() != day:
        raise ValueError

    def parts(k):
        return [item.strip() for item in re.split("[;,]", fields[k]) if item.strip()]

    params = unique([tuple(map(str.strip, x.split("=", 1))) for x in parts("params")])
    rows = [[x.strip() for x in row.split("|")] for row in parts("records")]
    ids = [row[0] for row in rows]
    if not params or not ids or not all(ids) or len(set(ids)) != len(ids):
        raise ValueError
    return task, name.strip(), day, params, rows


def compute(doc):
    task, name, day, p, r = doc
    answer = ROUTES[task][3](p, r, day)
    proof = hashlib.sha256(compact([doc, answer]).encode()).hexdigest()[:16]
    return dict(
        task_id=task,
        lines=[
            "Entity: " + name,
            "Date: " + day,
            "IDs: " + "|".join(row[0] for row in r),
            "result: " + compact(answer),
            "proof: " + proof,
        ],
    )


def _grade_cargo(p, r, d, a):
    return a["pieces"] == sum(
        int(n) for i, u, c, n, w in r if n not in ("", "NA") and w not in ("", "NA")
    ) and (not a["ok"] or a["schema"] and not a["invalid"])


def _grade_qvalue(p, r, d, a):
    q = D(a["q"])
    exact = sum(D(n) / D(m) for i, c, n, m in r)
    if abs(exact - q) < D("1e-24"):
        exact = q
    return q - D(".1") < exact <= q and a["ok"] == (
        q <= min(1, D(p["cap"])) and not a["conflict"]
    )


def _grade_lithium(p, r, d, a):
    return all(
        a[i]["cao"] == (p["pi"] == "965" or D(kg) > 5)
        and a[i]["ok"] == (0 < D(kg) <= 35)
        for i, w, c, kg in r
    )


def _grade_occupants(p, r, d, a):
    return sum(a["rooms"].values()) == a["total"] == sum(a["floors"].values()) and all(
        0 <= a["rooms"][i] * D(p[k]) - D(s) < D(p[k]) for i, f, k, s in r
    )


def _grade_fixtures(p, r, d, a):
    return all(
        a[i]["wc"] + a[i]["urinals"]
        == ceil(D(m) / D(p["wc"])) + ceil(D(f) / D(p["wc"]))
        for i, m, f, u in r
    )


def _grade_area(p, r, d, a):
    return all(
        not a[i]["ok"]
        or (
            D(n) <= a[i]["stories"] and D(h) <= a[i]["height"] and D(a[i]["ratio"]) <= 1
        )
        for i, x, y, z, n, h, s in r
    )


def _grade_egress(p, r, d, a):
    return all(
        a[i]["exits"] == (4 if int(n) > 1000 else 3 if int(n) > 500 else 2)
        and (not a[i]["ok"] or int(e) >= a[i]["exits"])
        for i, n, s, w, e, g in r
    )


def _grade_fire(p, r, d, a):
    return all(
        a[i]["ok"] == (int(m) >= a[i]["minutes"] and int(s) >= int(p["smoke"]))
        for i, h, k, m, s in r
    )


def _grade_expiry(p, r, d, a):
    return all(x["overdue"] == (x["leak"] < d or x["hydro"] < d) for x in a.values())


def _grade_travel(p, r, d, a):
    return all(
        x["distance"] == "unreachable"
        or D(x["distance"])
        == min(
            D(w) + (0 if b in ("X", "Y") else D(a[b]["distance"]))
            for i, u, b, w in r
            if u == room
            and (b in ("X", "Y") or b in a and a[b]["distance"] != "unreachable")
        )
        for room, x in a.items()
    )


def _grade_probe(p, r, d, a):
    return set(a["accessible"]) == {
        row[1] for row in r if row[0] not in a["collisions"] + a["keepouts"]
    }


def _grade_lighting(p, r, d, a):
    return D(a["watts"]) == sum(D(w) * D(n) for i, w, n in r) and a["ok"] == (
        D(a["watts"]) <= D(p["area"]) * D(p["cap"])
    )


def _grade_pipe(p, r, d, a):
    return sum(a["feet"].values()) == sum(int(x[2]) for x in r) and a["jackets"] == sum(
        int(x[3]) for x in r
    )


def _grade_envelope(p, r, d, a):
    return a["baseline"] == fmt(sum(D(x[1]) * D(x[3]) for x in r)) and (
        D(a["proposed"]) <= D(a["baseline"])
        if a["ok"]
        else D(a["proposed"]) >= D(a["baseline"])
    )


def _grade_inverter(p, r, d, a):
    return all(
        (D(x["kw"]) ** 2 + D(x["kvar"]) ** 2).sqrt() <= D(p["kva"]) + D(".000001")
        and abs(D(x["kvar"])) <= abs(D(x["request"]))
        for x in a.values()
    )


def _grade_harmonic(p, r, d, a):
    return D(a["k"]) >= 1 and a["tdd"] == fmt(
        sum((D(v) ** 2 for i, h, v in r if int(h) > 1), D(0)).sqrt() * 100 / D(p["il"])
    )


def _grade_ground(p, r, d, a):
    return all(
        abs(D(a[i]["rg"]) * D(current) - D(a[i]["gpr"]))
        <= (D(current) + 1) * D(".0000005")
        for i, length, w, rods, current in r
    )


def _grade_lumen(p, r, d, a):
    return all(
        a[i]["rcr"] == fmt(5 * D(h) * (D(length) + D(w)) / (D(length) * D(w)))
        and a[i]["count"] > 0
        for i, length, w, h, fc in r
    )


def _grade_spatial(p, r, d, a):
    return set(a["meters"]) == {x[0] for x in r} and (
        not a["ok"] or len({x[3] for x in r}) == len(r) and not a["invalid"]
    )


def _grade_gas(p, r, d, a):
    return all(
        a["cfh"][i]
        == int(load) + sum(a["cfh"][j] for j, parent, w, x in r if parent == i)
        for i, k, length, load in r
    )


GRADERS = {
    "mfg-iata-cargo-xml-uld-lint": _grade_cargo,
    "mfg-iata-dgd-qvalue-math": _grade_qvalue,
    "mfg-iata-lithium-pi965-audit": _grade_lithium,
    "mfg-ibc-ch10-occupant-load": _grade_occupants,
    "mfg-ibc-ch29-plumbing-fixtures": _grade_fixtures,
    "mfg-ibc-ch5-allowable-height-area": _grade_area,
    "mfg-ibc-egress-width-exit-sep": _grade_egress,
    "mfg-ibc-fire-barrier-opening-qa": _grade_fire,
    "mfg-ibc-tank-hydrotest-expiry": _grade_expiry,
    "mfg-ibc-travel-deadend-path-qa": _grade_travel,
    "mfg-ict-flying-probe-coverage": _grade_probe,
    "mfg-iecc-lighting-lpd-watt-qa": _grade_lighting,
    "mfg-iecc-pipe-insulation-takeoff": _grade_pipe,
    "mfg-iecc-ua-envelope-tradeoff": _grade_envelope,
    "mfg-ieee1547-volt-var-q-curve": _grade_inverter,
    "mfg-ieee519-harmonic-tdd-kfactor": _grade_harmonic,
    "mfg-ieee80-substation-step-touch": _grade_ground,
    "mfg-ies-lumen-method-rcr-fc": _grade_lumen,
    "mfg-ifc4-spatial-hierarchy-qa": _grade_spatial,
    "mfg-ifgc-gas-pipe-longest-len": _grade_gas,
}


def check_runtime(case_input, output):
    try:
        doc = parse(case_input.splitlines())
        if compact(json.loads(output, object_pairs_hook=unique)) == compact(
            compute(doc)
        ):
            return []
    except Exception:
        pass
    return [
        "FIX: preserve every source line, identifier, case and value for recomputation"
    ]


def check_grade(case, output):
    try:
        issues = check_runtime(case["input"], output)
        if issues:
            return issues
        task, _, day, p, r = parse(case["input"].splitlines())
        result = json.loads(json.loads(output)["lines"][3].split(": ", 1)[1])
        if compact(json.loads(output, object_pairs_hook=unique)) == compact(
            case["expected"]
        ) and GRADERS[task](p, r, day, result):
            return []
    except Exception:
        pass
    return ["FAIL: domain reconciliation or exact comparison failed"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        mode = args.mode or args.phase
        if mode not in ("runtime", "grade") or (args.phase and args.phase != mode):
            raise ValueError
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
        issues = (
            check_runtime(case["input"], output)
            if mode == "runtime"
            else check_grade(case, output)
        )
    except Exception:
        issues = ["FIX: supply a valid phase, brief and output"]
    if issues:
        print(*issues, sep="\n")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
