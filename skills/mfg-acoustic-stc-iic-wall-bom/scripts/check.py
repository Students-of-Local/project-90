"""Bounded engineering calculations. Steel units are kip, inch, ksi unless indicated."""

import argparse
import hashlib
import json
import math
import re
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

E = 29000
PI = D("3.141592653589793238462643383")
ceil = math.ceil


def require(condition):
    if not condition:
        raise ValueError("invalid brief")


def fmt(x):
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, D):
        return format(x.quantize(D(".0001"), rounding=ROUND_HALF_UP), "f")
    return str(x)


def row(key, **fields):
    return "|".join([key] + [k + "=" + fmt(v) for k, v in fields.items()])


def _solve_wall(p, records):
    # Feet, one face, 12 ft sticks per course, no offcut credit, one pad per box.
    for key, (length, height, kind, boxes) in records:
        require(kind in (1, 2))
        count = ceil(height / 2) * ceil(length / 12)
        yield row(
            key,
            rc1=count if kind == 1 else 0,
            rc2=count if kind == 2 else 0,
            batts=ceil(length * height / p["batt"]),
            tubes=ceil(2 * (length + height) / p["tube"]),
            pads=int(boxes),
        )


def _solve_grid(p, records):
    # Edge-origin grid, runners along length, tile long side across width.
    t = p["tile"]
    require(t in (2, 4))
    for key, (length, width) in records:
        mains = ceil(width / 4) - 1
        tiles = ceil(length / 2) * ceil(width / t)
        yield row(
            key,
            main12=mains * ceil(length / 12),
            cross4=(ceil(length / 2) - 1) * (mains + 1),
            cross2=(ceil(width / 2) - 1 - mains) * ceil(length / 2) if t == 2 else 0,
            angleFt=2 * (length + width),
            wires=mains * ceil(length / 4),
            tiles=tiles,
            cartons=ceil(tiles / p["box"]),
        )


def _solve_sludge(p, records):
    # m3, mg/L, kg BOD/day, m3/day, mg/L, mL/L. Negligible effluent solids.
    for key, (mlss, bod, was, xw, settled) in records:
        mass = p["vol"] * mlss / 1000
        svi = 1000 * settled / mlss
        yield row(
            key,
            kg=mass,
            fm=bod / mass,
            srt=1000 * mass / (was * xw),
            svi=svi,
            bulking=svi > p["limit"],
        )


def _solve_seats(p, records):
    # ADA 221.2.1.1 and 219.3, amplified assembly spaces, optional full loop.
    for key, (n, aisles) in records:
        wc = next(
            (
                v
                for cap, v in [(25, 1), (50, 2), (150, 4), (300, 5), (500, 6)]
                if n <= cap
            ),
            6 + ceil((n - 500) / 150) if n <= 5000 else 36 + ceil((n - 5000) / 200),
        )
        rx = next(
            base + ceil(max(0, n - start) / step)
            for end, base, start, step in [
                (500, 2, 50, 25),
                (1000, 20, 500, 33),
                (2000, 35, 1000, 50),
                (D("Infinity"), 55, 2000, 100),
            ]
            if n <= end
        )
        yield row(
            key,
            wheel=wc,
            companion=wc,
            aislePct=p["aisle"],
            designated=ceil(aisles * p["aisle"] / 100),
            receivers=rx,
            compatible=0 if p["loop"] else max(2, ceil(rx / 4)),
        )


def _solve_parking(p, records):
    for key, (n, provided, vans, rise, run, turn) in records:
        spaces = next(
            (
                i
                for i, cap in enumerate([25, 50, 75, 100, 150, 200, 300, 400, 500], 1)
                if n <= cap
            ),
            ceil(n / 50) if n <= 1000 else 20 + ceil((n - 1000) / 100),
        )
        park = provided >= spaces and ceil(spaces / 6) <= vans <= provided
        ramp = run >= 12 * rise and rise <= p["rise"]
        yield row(
            key,
            spaces=spaces,
            vans=ceil(spaces / 6),
            parking=park,
            ramp=ramp,
            turning=turn >= p["turn"],
            ok=park and ramp and turn >= p["turn"],
        )


def minutes(hhmm):
    require(hhmm == int(hhmm) and 0 <= hhmm < 2400 and hhmm % 100 < 60)
    return hhmm // 100 * 60 + hhmm % 100


def _solve_epoxy(p, records):
    for key, (diam, length, mix, bond) in records:
        volume = PI * diam**2 * length / 4000
        age = (minutes(bond) - minutes(mix) + 1440) % 1440
        yield row(
            key,
            ml=volume,
            shots=int(p["ml"] // volume),
            minutes=int(age),
            expired=age > p["life"],
        )


def _solve_tunnel(p, records):
    # Packaged loads, single restriction codes. 1a denotes the 20-point subgroup.
    require(set(p["path"]) <= set("ABCDE"))
    points = [
        {"1": 50, "1a": 20, "2": 3, "3": 1}[cat] * D(qty)
        for _, (cat, qty, _) in records
    ]
    total = sum(points)
    for (key, (_, _, code)), score in zip(records, points):
        require(code in ("B", "C", "D", "E"))
        blocked = "".join(c for c in p["path"] if c >= code and total > p["cap"])
        yield row(
            key,
            points=score,
            total=total,
            exempt=total <= p["cap"],
            blocked=blocked or "none",
        )


def _solve_export(p, records):
    # One consignment, same origin class, no country exemption.
    totals = {}
    for _, (code, value) in records:
        require(re.fullmatch("[0-9]{10}", code))
        totals[code] = totals.get(code, 0) + D(value)
    file = bool(p["license"]) or max(totals.values()) > p["usd"]
    for key, (code, _) in records:
        yield row(
            key, code=code, group=totals[code], over=totals[code] > p["usd"], itn=file
        )


def _solve_gear(p, records):
    # kW, rpm, teeth, mm, HB, helix degrees, chart J in hundredths.
    # Grade 1 through-hardened steel, 20 degree normal pressure, unity life/temperature.
    for key, (kw, rpm, z, b, hb, helix, j100) in records:
        cos = D(str(math.cos(math.radians(helix))))
        m = p["mod"]
        dia = m * z / cos
        v = PI * dia * rpm / 60000
        ko = [D(1), D("1.25"), D("1.75")][int(p["shock"])]
        B = D(".25") * (12 - p["q"]) ** D("0.6666666666666666666666666667")
        a = 50 + 56 * (1 - B)
        kv = ((a + (200 * v).sqrt()) / a) ** B
        face = b / D("25.4")
        cpf = face / (10 * dia / D("25.4")) - (
            D(".025") if face <= 1 else D(".0375") - D(".0125") * face
        )
        km = 1 + max(0, cpf) + D(".127") + D(".0158") * face - D(".000093") * face**2
        ks = D(1)  # standard tooth sizes
        tan = D(str(math.tan(math.radians(20)))) / cos
        i = tan / (1 + tan**2) * p["ratio"] / (2 * (1 + p["ratio"]))
        j = j100 / 100
        load = 1000 * kw / v * ko * kv * ks * km / b
        bending = load / (m * j)
        contact = 191 * (load / (dia * i)).sqrt()
        sf = (D(".533") * hb + D("88.3")) / bending
        sh = (D("2.22") * hb + 200) / contact
        yield row(
            key,
            Ko=ko,
            Kv=kv,
            Ks=ks,
            Km=km,
            J=j,
            I=i,
            F=bending,
            H=contact,
            SF=sf,
            SH=sh,
            ok=min(sf, sh) >= 1,
        )


def _solve_alley(p, records):
    slope = D(str(math.tan(math.radians(p["alt"]))))
    for key, (height, trees, sole, crop, mono) in records:
        ler = trees / sole + crop / mono
        yield row(
            key,
            ler=ler,
            gain=ler > 1,
            shadePct=min(D(100), 100 * height / (slope * p["gap"])),
        )


def _solve_coil(p, records):
    for key, (cfm, tin, tout, hin, hout) in records:
        sens = D("1.08") * cfm * (tin - tout)
        total = D("4.5") * cfm * (hin - hout)
        require(total >= sens >= 0)
        yield row(
            key,
            sensible=sens,
            total=total,
            sensTons=sens / 12000,
            latentTons=(total - sens) / 12000,
            shr=sens / total,
            lbHr=(total - sens) / p["hfg"],
            gpm=total / (500 * p["dt"]),
        )


def _solve_risk(p, records):
    # AIAG/VDA 2019 AP: ascending S bands, O bands, then D bands.
    matrix = [
        ["LLLL"] * 5,
        ["LLLL"] * 4 + ["LLMM"],
        ["LLLL", "LLLL", "LLLM", "LMMM", "MMHH"],
        ["LLLL", "LLMM", "MMMH", "MHHH", "HHHH"],
        ["LLLL", "LLMH", "MHHH", "HHHH", "HHHH"],
    ]
    for key, (s, o, d) in records:
        require(all(p["min"] <= x <= p["max"] and int(x) == x for x in (s, o, d)))
        ap = matrix[sum(s > x for x in (1, 3, 6, 8))][sum(o > x for x in (1, 3, 5, 7))][
            sum(d > x for x in (1, 4, 6))
        ]
        yield row(key, rpn=int(s * o * d), priority=ap)


def _solve_freight(p, records):
    charges = [
        (p["flat"] + max(0, kg - p["kg"]) * p["rate"]).quantize(
            D(".01"), rounding=ROUND_HALF_UP
        )
        for _, (kg, _) in records
    ]
    delta = sum(charges) - sum(r[1] for _, r in records)
    for (key, (kg, billed)), due in zip(records, charges):
        yield row(
            key,
            overKg=max(0, kg - p["kg"]),
            due=due,
            variance=due - billed,
            invoice=sum(charges),
            balance=delta,
            matched=delta == 0,
        )


def _solve_plate(p, records):
    # Uniform compression and separate net uplift load case, equal anchor share.
    for key, (pu, b, h, a2, projection, uplift, anchors) in records:
        area = b * h
        require(a2 >= area)
        pp = D(".85") * p["fc"] * min(2, (a2 / area).sqrt())
        stress = pu / area
        yield row(
            key,
            pp=pp,
            bearing=stress,
            ok=stress <= D(".65") * pp,
            tp=projection * (2 * stress / (D(".9") * p["fy"])).sqrt(),
            anchor=uplift / anchors,
        )


def _solve_floor(p, records):
    # Span and effective width ft, slab inches, transformed I in4, girder deflection inches.
    for key, (span, width, slab, inertia, dg) in records:
        weight = span * width * (slab * 150 / 12 + 20)
        db = 5 * weight * (span * 12) ** 3 / (384 * E * 1000 * inertia)
        fn = D(".18") * (D("386.4") / (dg + db)).sqrt()
        pct = 650000 * (-D(".35") * fn).exp() / (weight * p["pct"])
        yield row(
            key,
            hz=fn,
            pctG=pct,
            freqOK=fn >= 3,
            accelOK=pct <= p["tol"],
            ok=fn >= 3 and pct <= p["tol"],
        )


def _solve_bolts(p, records):
    # Vertical shear on a group symmetric about horizontal centroid. 3/4 inch
    # bolts, 13/16 holes, 3/8 plate Fu 58, shear in kips. Solve moment residual.
    xy = [pair for _, pair in records]
    cx, cy = [sum(axis) / len(xy) for axis in zip(*xy)]
    pts = [(x - cx, y - cy) for x, y in xy]
    require(
        len(set(pts)) == len(pts)
        and set(pts) == {(x, -y) for x, y in pts}
        and p["e"] > 0
    )

    def balance(a):
        radii = [((a + x) ** 2 + y * y).sqrt() for x, y in pts]
        loads = [(1 - (-D("3.4") * r / max(radii)).exp()) ** D(".55") for r in radii]
        shear = sum(
            force * (a + x) / r for (x, y), r, force in zip(pts, radii, loads) if r
        )
        return (
            sum(r * f for r, f in zip(radii, loads)) - (p["e"] + a) * shear,
            shear,
            loads,
        )

    lo, hi = D(0), D(1)
    while balance(hi)[0] > 0 and hi < 100000:
        hi *= 2
    require(balance(lo)[0] >= 0 >= balance(hi)[0])
    for _ in range(80):
        a = (lo + hi) / 2
        residual, c, forces = balance(a)
        if residual > 0:
            lo = a
        else:
            hi = a
    require(abs(residual) < D(".000001"))
    capacity = D(".75") * p["rn"] * c
    for (key, pt), force in zip(records, forces):
        spacing = min(
            ((pt[0] - x) ** 2 + (pt[1] - y) ** 2).sqrt() for x, y in xy if (x, y) != pt
        )
        clear = min(p["edge"] - D(".40625"), spacing - D(".8125"))
        tear = D(".75") * min(D("1.2") * clear, D("1.8")) * D(".375") * 58
        demand = p["ru"] * force / c
        yield row(
            key,
            ic=cx - a,
            C=c,
            capacity=capacity,
            edgeOK=p["edge"] >= 1,
            spacingOK=spacing >= 2,
            tear=tear,
            demand=demand,
            ok=capacity >= p["ru"]
            and demand <= tear
            and spacing >= 2
            and p["edge"] >= 1,
        )


def _solve_beam(p, records):
    # F2/F3 doubly symmetric I, compact web and G2 shear yielding. Mu kip-ft.
    fy, s, rt = p["fy"], p["s"], p["rt"]
    k = p["j"] / (s * p["ho"])
    lp = D("1.76") * p["ry"] * (E / fy).sqrt()
    lr = (
        D("1.95")
        * rt
        * E
        / (D(".7") * fy)
        * (k + (k * k + D("6.76") * (D(".7") * fy / E) ** 2).sqrt()).sqrt()
    )
    mp = fy * p["z"]
    mr = D(".7") * fy * s
    limit = (E / fy).sqrt()
    for key, (lb, cb, lam, mu, vu) in records:
        require(lam <= limit and lp < lr)
        compact = lam <= D(".38") * limit
        local = mp if compact else mp - (mp - mr) * (lam / limit - D(".38")) / D(".62")
        if lb <= lp:
            zone, mn = 1, mp
        elif lb <= lr:
            zone, mn = 2, cb * (mp - (mp - mr) * (lb - lp) / (lr - lp))
        else:
            zone, mn = (
                3,
                cb
                * PI**2
                * E
                * s
                / (lb / rt) ** 2
                * (1 + D(".078") * k * (lb / rt) ** 2).sqrt(),
            )
        flex = D(".9") * min(local, mn) / 12
        shear = D(".6") * fy * p["aw"]
        yield row(
            key,
            compact=compact,
            Lp=lp,
            Lr=lr,
            zone=zone,
            phiMn=flex,
            phiVn=shear,
            mOK=mu <= flex,
            vOK=vu <= shear,
        )


def _solve_unity(p, records):
    for key, (pu, mx, my) in records:
        axial = pu / p["pc"]
        moment = mx / p["mx"] + my / p["my"]
        high = axial >= D(".2")
        unity = axial + 8 * moment / 9 if high else axial / 2 + moment
        yield row(key, branch="1a" if high else "1b", unity=unity, ok=unity <= 1)


def _solve_column(p, records):
    fy, e = p["fy"], p["e"]
    for key, (area, rx, ry, kx, ky, pu) in records:
        ratio = max(kx / rx, ky / ry)
        fe = PI**2 * e / ratio**2
        elastic = ratio > D("4.71") * (e / fy).sqrt()
        fcr = D(".877") * fe if elastic else fy * D(".658") ** (fy / fe)
        cap = D(".9") * area * fcr
        yield row(
            key,
            slender=ratio,
            lengthOK=ratio <= 200,
            elastic=elastic,
            Fe=fe,
            Fcr=fcr,
            phiPn=cap,
            loadOK=cap >= pu,
        )


def _solve_stud(p, records):
    # L, effective area, rx, gross S, Pu, Mu, reaction. Fixed profile family:
    # beta=.8, ry=.65rx, torsion stress 35+180000/L^2, inside radius 2t.
    # Stiffened flange (k=4), flange-only effective width adjustment to S.
    fy, t, h, b, n = [p[k] for k in ("fy", "t", "h", "b", "n")]
    require(h / t <= 200 and n / t <= 210 and n <= 2 * h)
    pn = (
        4
        * t
        * t
        * fy
        * (1 - D(".14") * D(2).sqrt())
        * (1 + D(".35") * (n / t).sqrt())
        * (1 - D(".02") * (h / t).sqrt())
    )
    lam = D("1.052") * b / t * (fy / (4 * E)).sqrt()
    rho = 1 if lam <= D(".673") else (1 - D(".22") / lam) / lam
    for key, (length, ae, rx, s, pu, mu, reaction) in records:
        fx = PI**2 * E * (rx / length) ** 2
        ft = 35 + 180000 / length**2
        coupled = (fx + ft - ((fx + ft) ** 2 - D("3.2") * fx * ft).sqrt()) / D("1.6")
        fe = min(coupled, fx * D(".65") ** 2)
        fn = fy * D(".658") ** (fy / fe) if fy / fe <= D("2.25") else D(".877") * fe
        pc = D(".85") * ae * fn
        mc = D(".9") * fy * (s - (1 - rho) * b * t * h / 2)
        require(mc > 0)
        unity = pu / pc + mu / mc
        yield row(
            key,
            Fet=coupled,
            pc=pc,
            be=rho * b,
            mc=mc,
            Pn=pn,
            unity=unity,
            webOK=reaction <= D(".85") * pn,
            ok=unity <= 1 and reaction <= D(".85") * pn,
        )


ROUTES = {
    "mfg-acoustic-stc-iic-wall-bom": (
        "acoustic partition takeoff",
        "Stock",
        "Walls",
        "batt tube",
        _solve_wall,
    ),
    "mfg-act-ceiling-grid-tile-qty": (
        "ceiling grid count",
        "Pack",
        "Rooms",
        "tile box",
        _solve_grid,
    ),
    "mfg-activated-sludge-fm-srt-svi": (
        "sludge retention check",
        "Basin",
        "Flows",
        "vol limit",
        _solve_sludge,
    ),
    "mfg-ada-assembly-seating-als": (
        "assembly seating count",
        "Access",
        "Halls",
        "aisle loop",
        _solve_seats,
    ),
    "mfg-ada-parking-ramp-turning-qa": (
        "parking ramp audit",
        "Limits",
        "Lots",
        "turn rise",
        _solve_parking,
    ),
    "mfg-adhesive-dispense-potlife": (
        "epoxy bead life",
        "Mix",
        "Parts",
        "ml life",
        _solve_epoxy,
    ),
    "mfg-adr-tunnel-lq-road-check": (
        "tunnel load points",
        "Route",
        "Loads",
        "path cap",
        _solve_tunnel,
    ),
    "mfg-aes-eei-schedule-b-check": (
        "export filing trigger",
        "Trade",
        "Goods",
        "usd license",
        _solve_export,
    ),
    "mfg-agma-gear-bending-pitting-sf": (
        "gear contact stress",
        "Drive",
        "Pinions",
        "mod ratio q shock",
        _solve_gear,
    ),
    "mfg-agroforestry-ler-alley-shade": (
        "alley crop shade",
        "Sun",
        "Rows",
        "alt gap",
        _solve_alley,
    ),
    "mfg-ahu-coil-sensible-latent-gpm": (
        "coil cooling load",
        "Water",
        "Units",
        "dt hfg",
        _solve_coil,
    ),
    "mfg-aiag-vda-pfmea-ap-score": (
        "failure action priority",
        "Scale",
        "Modes",
        "min max",
        _solve_risk,
    ),
    "mfg-air-uld-pivot-weight-calc": (
        "air pivot billing",
        "Tariff",
        "Pallets",
        "kg flat rate",
        _solve_freight,
    ),
    "mfg-aisc-dg1-baseplate-anchor": (
        "base plate bearing",
        "Steel",
        "Bases",
        "fc fy",
        _solve_plate,
    ),
    "mfg-aisc-dg11-floor-vibration": (
        "floor walking response",
        "Damping",
        "Bays",
        "pct tol",
        _solve_floor,
    ),
    "mfg-aisc-eccentric-bolt-ic-calc": (
        "eccentric bolt group",
        "Bracket",
        "Bolts",
        "e ru rn edge",
        _solve_bolts,
    ),
    "mfg-aisc360-beam-ltb-moment-mn": (
        "beam lateral buckling",
        "Section",
        "Beams",
        "fy z s ry rt j ho aw",
        _solve_beam,
    ),
    "mfg-aisc360-h1-biaxial-interact": (
        "biaxial unity check",
        "Capacity",
        "Members",
        "pc mx my",
        _solve_unity,
    ),
    "mfg-aisc360-steel-column-pn": (
        "column compression strength",
        "Metal",
        "Columns",
        "fy e",
        _solve_column,
    ),
    "mfg-aisi-s100-cfs-crippling-qa": (
        "stud web crippling",
        "Channel",
        "Studs",
        "fy t h b n",
        _solve_stud,
    ),
}


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def unique(items):
    result = dict(items)
    require(len(result) == len(items))
    return result


def calculate(task, entity, day, params, data):
    require(entity and date.fromisoformat(day).isoformat() == day)
    _, _, _, names, solver = ROUTES[task]
    pairs = [item.strip().split("=", 1) for item in params.split(";")]
    raw = unique([(k.strip(), v.strip()) for k, v in pairs])
    require(set(raw) == set(names.split()))
    p = {k: v if k == "path" else D(v) for k, v in raw.items()}
    rows = [tuple(part.strip() for part in item.split("|")) for item in data.split(";")]
    require(
        len({r[0] for r in rows}) == len(rows)
        and all(re.fullmatch("[A-Za-z0-9_-]+", r[0]) for r in rows)
    )
    records = [
        (
            r[0],
            r[1:] if solver in (_solve_tunnel, _solve_export) else tuple(map(D, r[1:])),
        )
        for r in rows
    ]
    lines = ["Entity: " + entity, "Date: " + day, *solver(p, records)]
    proof = hashlib.sha256(compact([task, raw, rows, lines]).encode()).hexdigest()[:16]
    return {"task_id": task, "lines": lines + ["proof=" + proof]}


def _grade_wall(p, r, f):
    return f["rc1"] + f["rc2"] == ceil(r[0] / 12) * ceil(r[1] / 2) and f["pads"] == r[3]


def _grade_grid(p, r, f):
    return (f["cartons"] - 1) * p["box"] < f["tiles"] <= f["cartons"] * p["box"]


def _grade_sludge(p, r, f):
    return (
        f["bulking"] == (1000 * r[4] > p["limit"] * r[0])
        and f["kg"] == p["vol"] * r[0] / 1000
    )


def _grade_seats(p, r, f):
    return (
        f["companion"] == f["wheel"]
        and f["compatible"] <= f["receivers"]
        and f["designated"] == ceil(r[1] * p["aisle"] / 100)
    )


def _grade_parking(p, r, f):
    return f["vans"] == ceil(f["spaces"] / 6) and f["ok"] == all(
        f[k] for k in ("parking", "ramp", "turning")
    )


def _grade_epoxy(p, r, f):
    ml = PI * r[0] ** 2 * r[1] / 4000
    return f["shots"] * ml <= p["ml"] < (f["shots"] + 1) * ml and f["expired"] == (
        f["minutes"] > p["life"]
    )


def _grade_tunnel(p, r, f):
    return (
        f["exempt"] == (f["total"] <= p["cap"])
        and f["points"] <= f["total"]
        and (not f["exempt"] or f["blocked"] == "none")
    )


def _grade_export(p, r, f):
    return (
        f["group"] >= r[1]
        and f["over"] == (f["group"] > p["usd"])
        and (not f["over"] or f["itn"])
    )


def _grade_gear(p, r, f):
    return (
        f["J"] * 100 == r[6]
        and f["Kv"] >= 1
        and f["Km"] >= 1
        and f["F"] > 0
        and f["H"] > 0
    )


def _grade_alley(p, r, f):
    return 0 <= f["shadePct"] <= 100 and f["gain"] == (
        r[1] * r[4] + r[3] * r[2] > r[2] * r[4]
    )


def _grade_coil(p, r, f):
    return 0 <= f["shr"] <= 1 and abs(
        f["sensTons"] + f["latentTons"] - f["total"] / 12000
    ) <= D(".0001")


def _grade_risk(p, r, f):
    return (
        f["rpn"] == math.prod(r)
        and f["priority"] in ("H", "M", "L")
        and (r[1] != 1 or f["priority"] == "L")
    )


def _grade_freight(p, r, f):
    return f["due"] - r[1] == f["variance"] and f["matched"] == (f["balance"] == 0)


def _grade_plate(p, r, f):
    return (
        f["pp"] <= D("1.7") * p["fc"]
        and abs(f["anchor"] * r[6] - r[5]) <= D(".00005") * r[6]
    )


def _grade_floor(p, r, f):
    return f["hz"] > 0 and f["pctG"] >= 0 and f["ok"] == (f["freqOK"] and f["accelOK"])


def _grade_bolts(p, r, f):
    return abs(f["capacity"] - D(".75") * p["rn"] * f["C"]) <= D(".00005") * (
        1 + p["rn"]
    ) and (not f["ok"] or f["demand"] <= f["tear"])


def _grade_beam(p, r, f):
    return (
        f["Lp"] < f["Lr"]
        and f["zone"] in (1, 2, 3)
        and f["phiMn"] <= D(".9") * p["z"] * p["fy"] / 12
        and f["vOK"] == (f["phiVn"] >= r[4])
    )


def _grade_unity(p, r, f):
    return (f["branch"] == "1a") == (5 * r[0] >= p["pc"]) and (
        f["unity"] == 1 or f["ok"] == (f["unity"] < 1)
    )


def _grade_column(p, r, f):
    return f["Fcr"] <= p["fy"] and f["lengthOK"] == (
        r[3] <= 200 * r[1] and r[4] <= 200 * r[2]
    )


def _grade_stud(p, r, f):
    return (
        0 < f["be"] <= p["b"]
        and f["pc"] > 0
        and f["Pn"] > 0
        and (not f["ok"] or f["webOK"])
    )


GRADERS = {
    "mfg-acoustic-stc-iic-wall-bom": _grade_wall,
    "mfg-act-ceiling-grid-tile-qty": _grade_grid,
    "mfg-activated-sludge-fm-srt-svi": _grade_sludge,
    "mfg-ada-assembly-seating-als": _grade_seats,
    "mfg-ada-parking-ramp-turning-qa": _grade_parking,
    "mfg-adhesive-dispense-potlife": _grade_epoxy,
    "mfg-adr-tunnel-lq-road-check": _grade_tunnel,
    "mfg-aes-eei-schedule-b-check": _grade_export,
    "mfg-agma-gear-bending-pitting-sf": _grade_gear,
    "mfg-agroforestry-ler-alley-shade": _grade_alley,
    "mfg-ahu-coil-sensible-latent-gpm": _grade_coil,
    "mfg-aiag-vda-pfmea-ap-score": _grade_risk,
    "mfg-air-uld-pivot-weight-calc": _grade_freight,
    "mfg-aisc-dg1-baseplate-anchor": _grade_plate,
    "mfg-aisc-dg11-floor-vibration": _grade_floor,
    "mfg-aisc-eccentric-bolt-ic-calc": _grade_bolts,
    "mfg-aisc360-beam-ltb-moment-mn": _grade_beam,
    "mfg-aisc360-h1-biaxial-interact": _grade_unity,
    "mfg-aisc360-steel-column-pn": _grade_column,
    "mfg-aisi-s100-cfs-crippling-qa": _grade_stud,
}


def unpack(brief):
    cue, header, params, data = brief.splitlines()
    pk, a = params.split(":", 1)
    dk, b = data.split(":", 1)
    (task,) = [tid for tid, route in ROUTES.items() if route[1:3] == (pk, dk)]
    require(cue == "Task: " + ROUTES[task][0] and header.startswith("Entity: "))
    entity, day = header[8:].split(" | Date: ")
    return task, entity, day, a, b


def verify(brief, answer):
    task, entity, day, a, b = unpack(brief)
    candidate = json.loads(answer, object_pairs_hook=unique)
    require(candidate == calculate(task, entity, day, a, b))
    return candidate


def field(v):
    if v in ("yes", "no"):
        return v == "yes"
    return D(v) if re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", v) else v


def grade(case, obj):
    require(obj == case["expected"])
    task, _, _, a, b = unpack(case["input"])
    p = {k: field(v) for k, v in (x.strip().split("=") for x in a.split(";"))}
    records = b.split(";")
    lines = obj["lines"][2:-1]
    require(len(records) == len(lines))
    for item, line in zip(records, lines):
        key, *values = item.strip().split("|")
        rid, *results = line.split("|")
        fields = {k: field(v) for k, v in (x.split("=") for x in results)}
        require(key == rid and GRADERS[task](p, list(map(field, values)), fields))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        phase = args.phase or args.mode
        require(phase in ("runtime", "grade") and (not args.mode or args.mode == phase))
        case = json.loads(Path(args.case).read_text())
        obj = verify(case["input"], Path(args.output).read_text())
    except (
        ArithmeticError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        OSError,
        AttributeError,
    ):
        print(
            "FIX: copy all four brief lines verbatim and preserve every identifier, result and proof"
        )
        return 1
    if phase == "grade":
        try:
            grade(case, obj)
        except (
            ArithmeticError,
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            AttributeError,
        ):
            print("FAIL: domain tie-out or expected payload mismatch")
            return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
