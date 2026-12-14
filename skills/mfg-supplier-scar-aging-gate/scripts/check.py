import argparse
import hashlib
import json
import math
import re
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path


def require(ok):
    if not ok:
        raise ValueError("invalid brief")


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def decimalize(x):
    if isinstance(x, D):
        return format(x.quantize(D(".000001"), rounding=ROUND_HALF_UP), "f")
    if isinstance(x, dict):
        return {k: decimalize(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [decimalize(v) for v in x]
    return x


def value(s):
    if s.isalpha():
        return s
    require(re.fullmatch(r"-?\d{1,9}(?:\.\d{1,8})?", s))
    return D(s)


def _solve_scar(day, rows, contain, cause, verify):
    """Age and completed milestone offsets are in days. Zero means still open."""
    result = {}
    for key, risk, age, c, r, v in rows:
        require(
            risk in ("critical", "normal")
            and 0 < contain < cause < verify
            and 0 <= max(c, r, v) <= age
        )
        require((not v or 0 < r <= v) and (not r or 0 < c <= r))
        opened = day - timedelta(days=int(age))
        stages = {}
        for label, limit, actual in zip(
            ("contain", "cause", "verify"), (contain, cause, verify), (c, r, v)
        ):
            stages[label] = dict(
                due=str(opened + timedelta(days=int(limit))),
                completed=str(opened + timedelta(days=int(actual))) if actual else None,
                late=max(0, (actual or age) - limit),
            )
        hold = risk == "critical" and any(
            s["late"] and not s["completed"] for s in stages.values()
        )
        result[key] = dict(
            opened=str(opened), stages=stages, po_hold=hold, payment_hold=hold
        )
    return result


def _solve_finish(day, rows, rzfactor, tolerance):
    grades = list(map(D, "0.025 0.05 0.1 0.2 0.4 0.8 1.6 3.2 6.3 12.5 25 50".split()))
    out = {}
    for k, unit, x, cap in rows:
        require(unit in ("N", "uin", "um", "Rz") and (unit != "N" or x in range(1, 13)))
        ra = (
            grades[int(x) - 1]
            if unit == "N"
            else x * D(".0254")
            if unit == "uin"
            else x / rzfactor
            if unit == "Rz"
            else x
        )
        out[k] = dict(
            um=ra,
            uin=ra / D(".0254"),
            grade=next((i for i, g in enumerate(grades, 1) if g >= ra), None),
            rz=ra * rzfactor,
            tight=cap > ra + tolerance,
        )
    return out


def _solve_barn(day, rows, cutkg, weather):
    """House targets in g SID lysine per Mcal and CFM per head."""
    out = {}
    for k, kg, lys, me, heads, fan in rows:
        grow = kg < cutkg
        target = D("2.9" if grow else "2.2")
        minimum = dict(cold=(7, 10), mild=(24, 35), hot=(75, 120))[weather][
            int(not grow)
        ]
        out[k] = dict(
            phase="grower" if grow else "finisher",
            ratio=lys / me,
            cfm=fan / heads,
            required=minimum,
            feed_ok=lys >= target * me,
            fan_ok=fan >= minimum * heads,
        )
    return out


def _solve_storm(day, rows, days, rain):
    return {
        k: dict(
            trigger=x >= rain,
            storm_ok=x < rain or 0 <= hours <= 24,
            periodic_ok=gap <= days,
            closed=pending == 0,
        )
        for k, x, hours, gap, pending in rows
    }


def _solve_takt(day, rows, seconds, demand):
    takt = seconds / demand
    stations = {}
    assigned = {k: s for k, t, s, p in rows}
    deps = {k: p for k, t, s, p in rows}
    for k, t, s, p in rows:
        require(s >= 1 and s == int(s) and t > 0)
        seen = set()
        while p != "none":
            require(p not in seen)
            seen.add(p)
            p = deps[p]
        stations[str(s)] = stations.get(str(s), 0) + t
    return dict(
        takt=takt,
        cycles=stations,
        capacity_ok=max(stations.values()) <= takt,
        precedence={k: p == "none" or assigned[p] <= s for k, t, s, p in rows},
        efficiency=100
        * sum(stations.values())
        / (max(stations.values()) * len(stations)),
    )


def _solve_roof(day, rows, slope, base, rpi, min, avg):
    counts = {}
    area = volume = 0
    for k, length, width in rows:
        area += length * width
        volume += length * width * (base + slope * length / 2)
        for i in range(math.ceil(length / 4)):
            require(i < 26)
            code = chr(65 + i)
            counts[code] = counts.get(code, 0) + math.ceil(width / 4)
    return dict(
        panels=counts,
        steps={c: base + (ord(c) - 65) * 4 * slope for c in counts},
        min_r=base * rpi,
        avg_r=volume * rpi / area,
        ok=base * rpi >= min and volume * rpi >= avg * area,
    )


def _solve_fleet(day, rows, gph, miles):
    scores = {}
    for k, m, sec, speed, brake in rows:
        scores[k] = dict(
            speed_rate=1000 * speed / m,
            brake_rate=1000 * brake / m,
            idle_gal=sec * gph / 3600,
            score=max(0, 100 - (3 * speed + 2 * brake) * 1000 / m),
        )
    return dict(drivers=scores, variance=sum(r[1] for r in rows) - miles)


def _solve_pour(day, rows, coverage, kitgal, lbft):
    """Coverage in sqft/gal at 3/8 inch. Last column is marble percent."""
    strips = {}
    marble = glass = gallons = 0
    for k, area, metal, gauge, length, pct in rows:
        require(0 <= pct <= 100)
        code = metal + str(gauge)
        strips[code] = strips.get(code, 0) + length
        gallons += area / coverage
        marble += area * lbft * pct / 100
        glass += area * lbft * (100 - pct) / 100
    return dict(
        dividers=strips,
        gallons=gallons,
        kits=math.ceil(gallons / kitgal),
        marble_lb=marble,
        glass_lb=glass,
    )


def _solve_bearing(day, rows, c, phi, gamma, water, fs):
    """Meyerhof vertical load, saturated unit weight approximated by bulk gamma."""
    require(10 < phi < 50 and fs > 0 and gamma > D("9.81") and water >= 0)
    rad = math.radians(phi)
    kp = D(str(math.tan(math.pi / 4 + rad / 2) ** 2))
    nq = kp * D(str(math.exp(math.pi * math.tan(rad))))
    nc = (nq - 1) / D(str(math.tan(rad)))
    ng = (nq - 1) * D(str(math.tan(1.4 * rad)))
    out = {}
    for k, b, l, d in rows:
        require(0 < b <= l and d >= 0)
        q = gamma * d - D("9.81") * max(0, d - water)
        effective = gamma - D("9.81") * min(1, max(0, (d + b - water) / b))
        shape = kp * b / l / 10
        depth = kp.sqrt() * d / b / 10
        ult = c * nc * (1 + 2 * shape) * (1 + 2 * depth) + (
            q * nq + effective * b * ng / 2
        ) * (1 + shape) * (1 + depth)
        out[k] = dict(
            surcharge=q,
            effective=effective,
            shape_q=1 + shape,
            depth_q=1 + depth,
            ultimate=ult,
            allowable=ult / fs,
        )
    return dict(nc=nc, nq=nq, ngamma=ng, fs_ok=fs >= 3, footings=out)


def _solve_bridge(day, rows, area, resistance):
    loss = {k: psi * length + chi * n for k, psi, length, chi, n in rows}
    ua = area / resistance + sum(loss.values())
    return dict(bridges=loss, ua=ua, u_eff=ua / area)


def _solve_shipper(day, rows, area, resistance, target, kj):
    used = elapsed = 0
    failure = None
    loads = {}
    for k, temp, h in rows:
        rate = max(0, temp - target) * area / resistance * D("3.6")
        loads[k] = h * rate
        if failure is None and used + loads[k] > kj:
            failure = elapsed + (kj - used) / rate
        used += loads[k]
        elapsed += h
    return dict(
        heat=loads,
        total=used,
        transit=elapsed,
        hold=elapsed if failure is None else failure,
        ok=used <= kj,
    )


def _solve_draw(day, rows, gauge, min, corner):
    out = {}
    for k, l, w, d in rows:
        ratio = 1 + 2 * d * (l + w) / (l * w)
        out[k] = dict(
            draw=ratio, wall=gauge * corner / ratio, ok=gauge * corner >= min * ratio
        )
    return out


def _solve_infrared(day, rows, monitor, repair, inspect):
    out = {}
    for k, spot, ref, load, mode in rows:
        require(0 < load <= 100 and mode in ("air", "peer"))
        delta = (spot - ref) * 10000 / load**2
        air = mode == "air"
        tier = (
            1
            if delta > (40 if air else 15)
            else 2
            if air and delta > 20
            else 3
            if delta > (10 if air else 3)
            else 4
            if delta >= 1
            else 0
        )
        out[k] = dict(
            delta=delta,
            priority=tier,
            due=str(day + timedelta(days=int([0, 0, monitor, repair, inspect][tier])))
            if tier
            else None,
        )
    return out


def _solve_nitrate(day, rows, acres, hours):
    """Equal time steps. Interpolate missing concentrations then integrate flux."""
    samples = [c for k, q, c in rows]
    flows = [q for k, q, c in rows]
    for i, c in enumerate(samples):
        if c == "na":
            require(i > 0)
            j = next(j for j in range(i + 1, len(rows)) if samples[j] != "na")
            samples[i] = samples[i - 1] + (samples[j] - samples[i - 1]) / (j - i + 1)
    weights = [1] + [2] * (len(rows) - 2) + [1]
    liters = sum(q * w for q, w in zip(flows, weights)) * hours * 1800
    mg = sum(q * w * c for q, w, c in zip(flows, weights, samples)) * hours * 1800
    return dict(
        samples=samples,
        liters=liters,
        mg_l=mg / liters,
        lb_acre=mg / D("453592.37") / acres,
    )


def _solve_tile(day, rows, joint, notch, bag, roll):
    coverage = {D(".25"): 90, D(".375"): 65, D(".5"): 45}[notch]
    area = sum(r[1] for r in rows)
    grout = sum(a * (l + w) / (l * w) * joint * t * D("12.5") for k, a, l, w, t in rows)
    return dict(
        grout_lb=grout,
        grout_bags=math.ceil(grout / bag),
        thinset=math.ceil(area / coverage),
        rolls=math.ceil(area / roll),
    )


def _solve_lift(day, rows, angle, legs, limit, psf, brace):
    """Horizontal sling angle. Concrete density 150 pcf, capacities in short tons and kips."""
    require(0 < angle <= 90 and legs > 0)
    out = {}
    for k, w, h, t, opening in rows:
        net = w * h - opening
        require(net > 0)
        tons = net * t * 150 / 12 / 2000
        tension = tons / (
            legs * (D("0.5") if angle == 30 else D(str(math.sin(math.radians(angle)))))
        )
        out[k] = dict(
            net=net,
            tons=tons,
            tension=tension,
            ok=tension <= limit,
            braces=math.ceil(net * psf / (1000 * brace)),
        )
    return out


def _solve_cruise(day, rows, baf, acres):
    """One tally tree per plot, representative small-end diameter per 16 ft log."""
    plots = {}
    for k, dbh, d, n in rows:
        ba = D("0.005454154") * dbh**2
        f = baf / ba if baf else 1 / acres
        intl = sum(
            D(".199") * (d + D(".5") * i) ** 2 - D(".642") * (d + D(".5") * i)
            for i in range(4)
        )
        plots[k] = dict(
            expansion=f,
            basal=ba * f,
            doyle=(d - 4) ** 2 * n * f,
            scribner=(D(".79") * d**2 - 2 * d - 4) * n * f,
            international=intl * n * f,
        )
    count = len(rows)
    means = {
        name: sum(p[name] for p in plots.values()) / count
        for name in ("basal", "doyle", "scribner", "international")
    }
    mean = means["scribner"]
    se = (
        sum((p["scribner"] - mean) ** 2 for p in plots.values()) / (count * (count - 1))
    ).sqrt()
    return dict(plots=plots, per_acre=means, se_pct=100 * se / mean)


def _solve_wall(day, rows, height, aspect, nails):
    """Project schedule in plf for thin and thick sheathing by nail spacing."""
    out = {}
    require(aspect in (2, D("3.5")))
    for k, w, force, panel in rows:
        cap = {6: (230, 280), 4: (350, 430), 3: (450, 550)}[nails][
            int(panel == "thick")
        ]
        ratio = height / w
        adjusted = cap * min(1, 2 / ratio)
        chord = force * ratio / 1000
        out[k] = dict(
            aspect=ratio,
            allowed=adjusted,
            plf=force / w,
            chord=chord,
            holdown=chord,
            ok=ratio <= aspect and force <= adjusted * w,
        )
    return out


def _solve_sidewalk(day, rows, width, pond):
    out = {}
    for k, dx, dy, rise, edge, mode in rows:
        grade = 100 * abs(rise) / (dx**2 + dy**2).sqrt()
        cross = 100 * abs(edge) / width
        out[k] = dict(
            grade=grade,
            cross=cross,
            ponding=max(grade, cross) < pond,
            ok=grade <= (D("8.33") if mode == "ramp" else 5)
            and cross <= 2
            and max(grade, cross) >= pond,
        )
    return out


def _solve_tire(day, rows, tolerance, inbound):
    residuals = {
        k: tons - fine - coarse - steel - fiber - dust
        for k, tons, fine, coarse, steel, fiber, dust in rows
    }
    totals = [sum(col) for col in zip(*(r[1:] for r in rows))]
    variance = inbound - sum(totals[1:])
    return dict(
        totals=totals,
        residuals=residuals,
        variance=variance,
        ok=abs(variance) <= tolerance
        and abs(inbound - totals[0]) <= tolerance
        and all(abs(r) <= tolerance for r in residuals.values()),
    )


def compute(task, entity, stamp, params, data):
    today = date.fromisoformat(stamp)
    require(entity and today.isoformat() == stamp)
    pairs = [s.strip().split("=", 1) for s in params.strip(" ;,").split(";")]
    args = {k.strip(): v.strip() for k, v in pairs}
    require(len(args) == len(pairs))
    records = [
        [s.strip() for s in row.split("|")] for row in data.strip(" ;,").split(";")
    ]
    require(len({r[0] for r in records}) == len(records) and all(r[0] for r in records))
    rows = [[k, *map(value, fields)] for k, *fields in records]
    result = SOLVERS[task](today, rows, **{k: value(v) for k, v in args.items()})
    payload = decimalize(
        dict(
            task_id=task,
            entity=entity,
            date=stamp,
            params=args,
            records=records,
            result=result,
        )
    )
    proof = hashlib.sha256(compact(payload).encode()).hexdigest()[:16]
    return dict(
        task_id=task,
        lines=[
            "Entity: " + entity,
            "Date: " + stamp,
            *["Record: " + "|".join(r) for r in records],
            "Result: " + compact(payload["result"]),
            "proof: " + proof,
        ],
    )


ROUTES = {
    "mfg-supplier-scar-aging-gate": ("supplier response aging", "Response", "Scars"),
    "mfg-surface-roughness-ra-rz": ("surface finish parity", "Finish", "Surfaces"),
    "mfg-swine-phase-lysine-vent-cfm": ("swine phase ventilation", "Barn", "Pens"),
    "mfg-swppp-rain-event-log-audit": ("storm inspection audit", "Schedule", "Storms"),
    "mfg-takt-line-balance-yamazumi": ("takt station balance", "Shift", "Elements"),
    "mfg-tapered-polyiso-cricket-qty": ("roof cricket panels", "Roof", "Runs"),
    "mfg-telematics-driver-safety": ("driver safety score", "Fleet", "Drivers"),
    "mfg-terrazzo-divider-epoxy-qty": ("terrazzo material takeoff", "Pour", "Zones"),
    "mfg-terzaghi-meyerhof-bearing": ("footing bearing capacity", "Soil", "Footings"),
    "mfg-thermal-bridge-psi-effective": ("thermal bridge losses", "Envelope", "Edges"),
    "mfg-thermal-shipper-packout": ("shipper pack duration", "Cooler", "Intervals"),
    "mfg-thermoform-draw-ratio-calc": ("thermoform corner thickness", "Sheet", "Molds"),
    "mfg-thermography-neta-mts-qa": ("infrared panel priority", "Survey", "Spots"),
    "mfg-tile-nitrate-leach-load-bal": (
        "nitrate drainage loss",
        "Catchment",
        "Samples",
    ),
    "mfg-tile-thinset-grout-schluter": ("tile setting quantities", "Mortar", "Rooms"),
    "mfg-tiltup-panel-rigging-brace": ("panel lift checks", "Lift", "Panels"),
    "mfg-timber-cruise-prism-bf-calc": ("timber cruise volumes", "Plot", "Trees"),
    "mfg-timber-shearwall-holdown": ("shear wall anchors", "Wall", "Segments"),
    "mfg-tin-grade-ada-cross-slope": ("sidewalk slope audit", "Walk", "Grades"),
    "mfg-tire-crumb-steel-recovery": ("tire recovery balance", "Scale", "Batches"),
}
SOLVERS = {
    "mfg-supplier-scar-aging-gate": _solve_scar,
    "mfg-surface-roughness-ra-rz": _solve_finish,
    "mfg-swine-phase-lysine-vent-cfm": _solve_barn,
    "mfg-swppp-rain-event-log-audit": _solve_storm,
    "mfg-takt-line-balance-yamazumi": _solve_takt,
    "mfg-tapered-polyiso-cricket-qty": _solve_roof,
    "mfg-telematics-driver-safety": _solve_fleet,
    "mfg-terrazzo-divider-epoxy-qty": _solve_pour,
    "mfg-terzaghi-meyerhof-bearing": _solve_bearing,
    "mfg-thermal-bridge-psi-effective": _solve_bridge,
    "mfg-thermal-shipper-packout": _solve_shipper,
    "mfg-thermoform-draw-ratio-calc": _solve_draw,
    "mfg-thermography-neta-mts-qa": _solve_infrared,
    "mfg-tile-nitrate-leach-load-bal": _solve_nitrate,
    "mfg-tile-thinset-grout-schluter": _solve_tile,
    "mfg-tiltup-panel-rigging-brace": _solve_lift,
    "mfg-timber-cruise-prism-bf-calc": _solve_cruise,
    "mfg-timber-shearwall-holdown": _solve_wall,
    "mfg-tin-grade-ada-cross-slope": _solve_sidewalk,
    "mfg-tire-crumb-steel-recovery": _solve_tire,
}


def close(a, b, scale=1):
    return abs(a - b) <= D("0.000001") * scale


def _grade_scar(r, p, rows):
    return all(
        r[k]["po_hold"]
        == r[k]["payment_hold"]
        == (
            risk == "critical"
            and any(
                not done and age > p[s]
                for done, s in zip((c, a, v), ("contain", "cause", "verify"))
            )
        )
        for k, risk, age, c, a, v in rows
    )


def _grade_finish(r, p, rows):
    return all(close(D(r[k]["uin"]) * D(".0254"), D(r[k]["um"])) for k, *_ in rows)


def _grade_barn(r, p, rows):
    return all(
        close(D(r[k]["cfm"]) * heads, fan, heads) for k, kg, lys, me, heads, fan in rows
    )


def _grade_storm(r, p, rows):
    return all(
        r[k]["storm_ok"] == (rain < p["rain"] or 0 <= delay <= 24)
        for k, rain, delay, gap, n in rows
    )


def _grade_takt(r, p, rows):
    return sum(map(D, r["cycles"].values())) == sum(t for k, t, s, pred in rows)


def _grade_roof(r, p, rows):
    return sum(r["panels"].values()) == sum(
        math.ceil(l / 4) * math.ceil(w / 4) for k, l, w in rows
    )


def _grade_fleet(r, p, rows):
    return D(r["variance"]) + p["miles"] == sum(row[1] for row in rows)


def _grade_pour(r, p, rows):
    return (
        D(r["glass_lb"]) + D(r["marble_lb"]) == sum(row[1] for row in rows) * p["lbft"]
    )


def _grade_bearing(r, p, rows):
    return all(
        close(D(f["allowable"]) * p["fs"], D(f["ultimate"]), p["fs"] + 1)
        for f in r["footings"].values()
    )


def _grade_bridge(r, p, rows):
    return close(D(r["u_eff"]) * p["area"], D(r["ua"]), p["area"] + 1)


def _grade_shipper(r, p, rows):
    return r["ok"] == (D(r["total"]) <= p["kj"]) and D(r["hold"]) <= D(r["transit"])


def _grade_draw(r, p, rows):
    return all(
        close(
            D(item["wall"]) * D(item["draw"]),
            p["corner"] * p["gauge"],
            D(item["draw"]) + D(item["wall"]) + 1,
        )
        for item in r.values()
    )


def _grade_infrared(r, p, rows):
    return all(
        close(D(r[k]["delta"]) * (load / 100) ** 2, spot - ref)
        for k, spot, ref, load, mode in rows
    )


def _grade_nitrate(r, p, rows):
    return close(
        D(r["lb_acre"]) * p["acres"] * D("453592.37"),
        D(r["liters"]) * D(r["mg_l"]),
        D(r["liters"]) + p["acres"] * D("453592.37"),
    )


def _grade_tile(r, p, rows):
    return (
        (r["rolls"] - 1) * p["roll"]
        < sum(row[1] for row in rows)
        <= r["rolls"] * p["roll"]
    )


def _grade_lift(r, p, rows):
    return all(
        D(r[k]["tons"]) * 160 == t * (w * h - opening) for k, w, h, t, opening in rows
    )


def _grade_cruise(r, p, rows):
    return close(
        D(r["per_acre"]["scribner"]) * len(rows),
        sum(D(x["scribner"]) for x in r["plots"].values()),
        2 * len(rows),
    )


def _grade_wall(r, p, rows):
    return all(
        close(D(r[k]["holdown"]) * w, force * p["height"] / 1000, w)
        for k, w, force, panel in rows
    )


def _grade_sidewalk(r, p, rows):
    return all(
        close(D(r[k]["cross"]) * p["width"], 100 * abs(edge), p["width"])
        for k, dx, dy, rise, edge, mode in rows
    )


def _grade_tire(r, p, rows):
    return D(r["variance"]) == p["inbound"] - sum(map(D, r["totals"][1:]))


GRADERS = {
    "mfg-supplier-scar-aging-gate": _grade_scar,
    "mfg-surface-roughness-ra-rz": _grade_finish,
    "mfg-swine-phase-lysine-vent-cfm": _grade_barn,
    "mfg-swppp-rain-event-log-audit": _grade_storm,
    "mfg-takt-line-balance-yamazumi": _grade_takt,
    "mfg-tapered-polyiso-cricket-qty": _grade_roof,
    "mfg-telematics-driver-safety": _grade_fleet,
    "mfg-terrazzo-divider-epoxy-qty": _grade_pour,
    "mfg-terzaghi-meyerhof-bearing": _grade_bearing,
    "mfg-thermal-bridge-psi-effective": _grade_bridge,
    "mfg-thermal-shipper-packout": _grade_shipper,
    "mfg-thermoform-draw-ratio-calc": _grade_draw,
    "mfg-thermography-neta-mts-qa": _grade_infrared,
    "mfg-tile-nitrate-leach-load-bal": _grade_nitrate,
    "mfg-tile-thinset-grout-schluter": _grade_tile,
    "mfg-tiltup-panel-rigging-brace": _grade_lift,
    "mfg-timber-cruise-prism-bf-calc": _grade_cruise,
    "mfg-timber-shearwall-holdown": _grade_wall,
    "mfg-tin-grade-ada-cross-slope": _grade_sidewalk,
    "mfg-tire-crumb-steel-recovery": _grade_tire,
}


def unpack(brief):
    cue, header, params, data = brief.splitlines()
    entity, stamp = header.split(" | Date: ")
    a, p = params.split(": ", 1)
    b, d = data.split(": ", 1)
    task = next(
        t for t, (c, x, y) in ROUTES.items() if (a, b) == (x, y) and cue == "Task: " + c
    )
    require(entity.startswith("Entity: "))
    return task, entity[8:], stamp, p, d


def runtime(brief, raw):
    task, entity, stamp, p, d = unpack(brief)
    obj = json.loads(raw)
    require(obj == compute(task, entity, stamp, p, d))
    return obj


def grade(case, obj):
    require(obj == case["expected"])
    task, entity, stamp, p, d = unpack(case["input"])
    params = {k: value(v) for k, v in (pair.split("=") for pair in p.split("; "))}
    rows = [
        [k, *map(value, fields)]
        for k, *fields in (row.split("|") for row in d.split("; "))
    ]
    result = json.loads(obj["lines"][-2][8:])
    require(GRADERS[task](result, params, rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    opts = parser.parse_args()
    try:
        phase = opts.phase or opts.mode
        require(phase in ("runtime", "grade") and (not opts.mode or opts.mode == phase))
        case = json.loads(Path(opts.case).read_text())
        obj = runtime(case["input"], Path(opts.output).read_text())
    except Exception:
        print(
            "FIX: preserve the brief labels, entity, date and all records in order and recompute the result and proof"
        )
        raise SystemExit(1)
    if phase == "grade":
        try:
            grade(case, obj)
        except Exception:
            print("FAIL: domain reconciliation or expected payload mismatch")
            raise SystemExit(1)
    print("PASS")
