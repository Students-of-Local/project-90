"""Bounded field worksheets. Each solver returns record rows and summary measures."""

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

ROUTES = {
    "mfg-gdd-crop-phenology-tracker": ["crop heat stages", "Crop", "Weather"],
    "mfg-gdt-datum-dof-frame-lint": ["datum frame lint", "Frame", "Controls"],
    "mfg-gdt-mmc-bonus-tolerance": ["bonus tolerance", "Limit", "Offsets"],
    "mfg-gen-conditions-burn-tieout": ["conditions burn", "Budget", "Months"],
    "mfg-geothermal-bore-glycol-calc": ["bore glycol mix", "Loop", "Bores"],
    "mfg-gerber-rs274x-layer-audit": ["gerber layer audit", "Stack", "Files"],
    "mfg-glazing-condensation-crf-risk": ["glass condensation", "Window", "Days"],
    "mfg-grain-bin-cone-volume-shrink": ["grain bin shrink", "Stock", "Bins"],
    "mfg-grain-elevator-dockage-settle": ["elevator dockage", "Price", "Tickets"],
    "mfg-grassed-waterway-tractive-qa": ["waterway stress", "Channel", "Flows"],
    "mfg-greenhouse-dli-ppfd-hours": ["daily light integral", "Light", "Periods"],
    "mfg-greenhouse-vpd-kpa-bounds": ["leaf vapor deficit", "Climate", "Zones"],
    "mfg-gs1-128-zpl-label-lint": ["barcode expiry lint", "Label", "Fields"],
    "mfg-gs1-gtin-sscc-checkdigit": ["gs1 check digits", "Keys", "Codes"],
    "mfg-guardrail-handrail-ibc-ada": ["rail clearance", "Safety", "Rails"],
    "mfg-gusset-whitmore-block-shear": ["gusset block shear", "Steel", "Plates"],
    "mfg-gw-potentiometric-gradient": ["well gradient", "Survey", "Wells"],
    "mfg-gw-pump-treat-mass-removal": ["carbon mass removal", "Carbon", "Readings"],
    "mfg-h2s-perimeter-windrose-audit": ["wind sector audit", "Fence", "Samples"],
    "mfg-hardy-cross-pipe-network": ["pipe network balance", "Supply", "Pipes"],
}


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def require(ok):
    if not ok:
        raise ValueError("invalid worksheet")


def number(x):
    require(re.fullmatch(r"-?(?:\d+\.?\d*|\.\d+)", x) and len(x) <= 20)
    return D(x)


def fmt(x, places=4):
    return str(D(str(x)).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP))


def nums(row):
    return tuple(map(number, row))


def _solve_crop(p, rows, day):
    """Date is planting or window start. Prior GDD and illustrative corn thresholds."""
    base, cap, total = p
    require(cap > base and total >= 0)
    stages = [
        (0, "seed"),
        (100, "VE"),
        (200, "V2"),
        (475, "V6"),
        (1250, "R1"),
        (2700, "R6"),
    ]
    out = {}
    for i, (key, row) in enumerate(rows.items()):
        high, low = nums(row)
        require(high >= low)
        gain = sum(min(cap, max(base, t)) - base for t in (high, low)) / 2
        total += gain
        out[key] = dict(
            day=str(day + timedelta(days=i)),
            gdd=fmt(gain),
            running=fmt(total),
            stage=max(s for s in stages if s[0] <= total)[1],
        )
    return out, dict(total=fmt(total))


def _solve_frame(p, rows, day):
    """Planar 3-2-1 datum fixture. Material modifiers apply to features of size."""
    dof, per = p
    require(per == 321 and dof == 6)
    out = {}
    for k, (symbol, refs, mod) in rows.items():
        refs = "" if refs == "none" else refs
        valid = bool(re.fullmatch("[A-Z]{0,3}", refs)) and len(set(refs)) == len(refs)
        valid &= (symbol == "flat" and not refs and mod == "RFS") or (
            symbol == "pos" and bool(refs) and mod in ("MMC", "LMC", "RFS")
        )
        out[k] = dict(valid=valid, free=int(dof) - sum(map(int, str(per)[: len(refs)])))
    return out, dict(errors=sum(not v["valid"] for v in out.values()))


def _solve_limit(p, rows, day):
    mmc, tol = p
    require(mmc > 0 and tol >= 0)
    out = {}
    for k, (kind, *values) in rows.items():
        size, x, y = nums(values)
        require(size > 0)
        departure = (size - mmc) * {"hole": 1, "pin": -1}[kind]
        allowed = tol + max(0, departure)
        square = 4 * (x * x + y * y)
        out[k] = dict(
            bonus=fmt(max(0, departure)),
            allowed=fmt(allowed),
            position=fmt(square.sqrt()),
            ok=departure >= 0 and square <= allowed**2,
        )
    return out, dict(passed=sum(r["ok"] for r in out.values()))


def _solve_budget(p, rows, day):
    cap, weekly = p
    total = D(0)
    out = {}
    for k, row in rows.items():
        staff, weeks, trailer, fence, crane = nums(row)
        labor = staff * weekly * weeks
        burn = D(fmt(labor + trailer + fence + crane, 2))
        total += burn
        out[k] = dict(
            labor=fmt(labor, 2), burn=fmt(burn, 2), remaining=fmt(cap - total, 2)
        )
    return out, dict(total=fmt(total, 2), over=total > cap)


def _solve_loop(p, rows, day):
    """Design chart in C and vol %. Reference conductivity 1.0, equal U tubes.
    Last field is circuit resistance per 100 ft at one gpm, quadratic scaling.
    """
    freeze, ft = p
    chart = [(0, 0), (-3, 10), (-7, 20), (-12, 30), (-20, 40), (-33, 50), (-48, 60)]
    mix = next(percent for temp, percent in chart if temp <= freeze)
    out = {}
    for k, row in rows.items():
        tons, soil, circuits, gpm, r = nums(row)
        require(min(tons, soil, circuits, ft) > 0 and circuits == int(circuits))
        length = tons * ft / soil
        out[k] = dict(
            feet=fmt(length),
            per_ton=fmt(ft / soil),
            drop_psi=fmt(2 * length / circuits / 100 * r * (gpm / circuits) ** 2),
        )
    return out, dict(glycol_pct=mix)


def _solve_stack(p, rows, day):
    """T/B copper, M mask, S silk, O outline, D drill. Normalized headers."""
    need, units, zero, box = p
    seen = set()
    out = {}
    for k, (layers, u, z, b) in rows.items():
        out[k] = dict(
            duplicate=sorted(seen.intersection(layers)),
            units=u == units,
            zero=z == zero,
            bounds=b == box,
            extra=sorted(set(layers) - set(need)),
        )
        seen.update(layers)
    missing = sorted(set(need) - seen)
    return out, dict(
        missing=missing,
        ok=not missing
        and all(
            r["units"]
            and r["zero"]
            and r["bounds"]
            and not r["duplicate"]
            and not r["extra"]
            for r in out.values()
        ),
    )


def _solve_window(p, rows, day):
    inside, rh = map(float, p)
    require(0 < rh <= 100)
    g = math.log(rh / 100) + 17.62 * inside / (243.12 + inside)
    dew = 243.12 * g / (17.62 - g)
    out = {}
    for k, row in rows.items():
        outside, u, crf = map(float, nums(row))
        # Conservative minimum of film resistance estimate and CRF proxy, SI.
        surface = min(
            inside - 0.13 * u * (inside - outside),
            outside + crf / 100 * (inside - outside),
        )
        out[k] = dict(surface=fmt(surface), risk=surface <= dew)
    return out, dict(dew=fmt(dew))


def _solve_stock(p, rows, day):
    pack, target, standard = p
    out = {}
    for k, row in rows.items():
        diameter, height, angle, weight, moist = nums(row)
        require(0 <= angle < 90 and 0 <= moist < 100 and 0 <= target < 100)
        radius = diameter / 2
        peak = radius * D(str(math.tan(math.radians(angle))))
        volume = D(str(math.pi)) * radius**2 * (height + peak / 3)
        wet = volume * pack / D("1.2445") * weight / standard
        dry = wet * min(1, (100 - moist) / (100 - target))
        out[k] = dict(cuft=fmt(volume), wet=fmt(wet), dry=fmt(dry))
    return out, dict(bushels=fmt(sum(D(r["dry"]) for r in out.values())))


def _solve_price(p, rows, day):
    """56 lb bushel, 15% target, damage discounted proportionally from price."""
    future, basis, dry, store = p
    out = {}
    total = D(0)
    for k, row in rows.items():
        gross, tare, moist, fm, damage = nums(row)
        require(
            gross >= tare >= 0
            and min(fm, damage, moist) >= 0
            and max(fm, damage, moist) <= 100
        )
        wet = (gross - tare) * (100 - fm) / 5600
        points = max(0, moist - 15)
        sold = wet * (85 - points) / 85
        revenue = D(fmt(sold * (future + basis) * (100 - damage) / 100, 2))
        charges = D(fmt(wet * points * dry + sold * store, 2))
        total += revenue - charges
        out[k] = dict(
            bushels=fmt(sold),
            revenue=fmt(revenue, 2),
            fees=fmt(charges, 2),
            net=fmt(revenue - charges, 2),
        )
    return out, dict(check=fmt(total, 2))


def _solve_channel(p, rows, day):
    """SI trapezoid with class-specific design Manning n, mean boundary shear."""
    z, vmax, tau = map(float, p)
    out = {}
    for k, (bottom, slope, q, cls) in rows.items():
        b, s, flow = map(float, nums((bottom, slope, q)))
        require(min(b, s, flow) > 0 and z >= 0)
        n = dict(A=0.15, B=0.10, C=0.06, D=0.04, E=0.025)[cls]
        lo, hi = 0, 100
        for _ in range(80):
            y = (lo + hi) / 2
            area = y * (b + z * y)
            radius = area / (b + 2 * y * math.hypot(1, z))
            capacity = area * radius ** (2 / 3) * math.sqrt(s) / n
            if capacity < flow:
                lo = y
            else:
                hi = y
        require(math.isclose(capacity, flow))
        v = flow / area
        shear = 9810 * radius * s
        out[k] = dict(
            depth=fmt(y),
            velocity=fmt(v),
            shear=fmt(shear),
            ok=v <= vmax and shear <= tau,
        )
    return out, dict(passed=sum(r["ok"] for r in out.values()))


def _solve_light(p, rows, day):
    target, led = p
    out = {}
    total = D(0)
    sun_hours = led_hours = 0
    for k, row in rows.items():
        solar, hours, on = nums(row)
        require(min(led, solar, hours, on) >= 0)
        sun_hours += hours
        led_hours += on
        gain = (solar * hours + led * on) * D(".0036")
        total += gain
        out[k] = dict(mol=fmt(gain, 6))
    require(max(sun_hours, led_hours) <= 24)
    return out, dict(dli=fmt(total, 6), met=total >= target)


def _solve_climate(p, rows, day):
    low, high = map(float, p)

    def sat(t):
        return 0.6108 * math.exp(17.27 * t / (237.3 + t))

    out = {}
    for k, row in rows.items():
        air, leaf, rh = map(float, nums(row))
        require(0 <= rh <= 100 and low < high)
        v = sat(leaf) - sat(air) * rh / 100
        out[k] = dict(
            kpa=fmt(v), band="mold" if v < low else "stress" if v > high else "normal"
        )
    return out, dict(alerts=sum(r["band"] != "normal" for r in out.values()))


def _solve_label(p, rows, day):
    """One decoded ZPL field per row. Last bit denotes trailing FNC1."""
    limit, century = map(int, p)
    out = {}
    for i, (k, (ai, value, sep)) in enumerate(rows.items()):
        if ai in ("10", "21"):
            ok = (
                0 < len(value) <= min(20, limit)
                and value.isascii()
                and value.isprintable()
                and (i == len(rows) - 1 or sep == "1")
            )
        else:
            ok = value.isdigit() and len(value) == {"00": 18, "01": 14, "17": 6}.get(
                ai, -1
            )
            if ok and ai == "17":
                try:
                    date(century + int(value[:2]), int(value[2:4]), int(value[4:]))
                except ValueError:
                    ok = False
        out[k] = dict(ai=ai, valid=ok and sep in ("0", "1"))
    return out, dict(valid=all(r["valid"] for r in out.values()))


def _solve_keys(p, rows, day):
    base, weight = map(int, p)
    require((base, weight) == (10, 3))
    codes = [row[1] for row in rows.values()]
    out = {}
    for k, (size, code) in rows.items():
        valid = (
            len(code) == int(size)
            and len(code) in (8, 12, 13, 14, 18)
            and code.isdigit()
        )
        digit = (
            (
                -sum(
                    int(c) * (weight if i % 2 == 0 else 1)
                    for i, c in enumerate(code[-2::-1])
                )
            )
            % base
            if valid
            else None
        )
        duplicate = codes.count(code) > 1
        out[k] = dict(
            digit=digit,
            duplicate=duplicate,
            ok=valid and int(code[-1]) == digit and not duplicate,
        )
    return out, dict(errors=sum(not r["ok"] for r in out.values()))


def _solve_safety(p, rows, day):
    height, ext = p
    out = {}
    for k, row in rows.items():
        h, gap, stair, grip, length = nums(row)
        require(stair in (0, 1) and gap >= 0)
        flags = dict(
            height=h >= height,
            opening=gap < (D("4.375") if stair else 4),
            grip=D("1.25") <= grip <= 2,
            extension=length >= ext,
        )
        out[k] = dict(flags, ok=all(flags.values()))
    return out, dict(passed=sum(r["ok"] for r in out.values()))


def _solve_steel(p, rows, day):
    """Two bolt lines, uniform tension, inches/ksi. Clear distance to straight support
    at center and either edge, with angle measured from support normal.
    """
    fy, fu, hole = p
    out = {}
    for k, row in rows.items():
        length, gauge, t, n, clear, angle = nums(row)
        require(
            n >= 2
            and n == int(n)
            and 0 <= angle < 90
            and min(t, gauge - hole, length - (n - D(".5")) * hole) > 0
        )
        width = gauge + 2 * length / D(3).sqrt()
        offset = width / 2 * D(str(math.tan(math.radians(angle))))
        thornton = (max(0, clear - offset) + clear + clear + offset) / 3
        agv = 2 * length * t
        anv = agv - 2 * (n - D(".5")) * hole * t
        ant = (gauge - hole) * t
        block = D(".75") * (D(".6") * min(fu * anv, fy * agv) + fu * ant)
        yielding = D(".9") * fy * width * t
        rupture = D(".75") * fu * (width - 2 * hole) * t
        out[k] = dict(
            width=fmt(width),
            thornton=fmt(thornton),
            yielding=fmt(yielding),
            rupture=fmt(rupture),
            block=fmt(block),
            capacity=fmt(min(block, yielding, rupture)),
        )
    return out, dict(min_kip=min((r["capacity"] for r in out.values()), key=D))


def _solve_survey(p, rows, day):
    east, north = p
    points = []
    out = {}
    for k, row in rows.items():
        x, y, toc, depth = nums(row)
        points.append((x - east, y - north, toc - depth))
        out[k] = dict(head=fmt(toc - depth))
    (x, y, h), (a, b, c), (d, e, f) = points
    det = (a - x) * (e - y) - (b - y) * (d - x)
    require(det != 0)
    gx = ((c - h) * (e - y) - (f - h) * (b - y)) / det
    gy = ((a - x) * (f - h) - (d - x) * (c - h)) / det
    gradient = (gx**2 + gy**2).sqrt()
    bearing = fmt(math.degrees(math.atan2(-gx, -gy)) % 360) if gradient else None
    return out, dict(
        gradient=fmt(gradient, 8), azimuth=bearing, origin=fmt(h - gx * x - gy * y)
    )


def _solve_carbon(p, rows, day):
    """Meter in US gallons. Carbon use in lb GAC per lb captured."""
    lbs, last = p
    out = {}
    mass = D(0)
    for k, row in rows.items():
        meter, feed, effluent = nums(row)
        require(meter >= last and min(feed, effluent) >= 0)
        gain = (meter - last) * (feed - effluent) * D("3.785411784") / D("453592370")
        mass += gain
        out[k] = dict(
            gallons=fmt(meter - last), removed=fmt(gain, 8), running=fmt(mass, 8)
        )
        last = meter
    return out, dict(total=fmt(mass, 8), usage=fmt(lbs / mass) if mass > 0 else None)


def _solve_fence(p, rows, day):
    """Each row pairs an interval with wind FROM degrees clockwise from north."""
    h2s, benz, minutes = p
    totals = dict.fromkeys("NESW", 0)
    out = {}
    for k, row in rows.items():
        wind, h, b = nums(row)
        require(0 <= wind <= 360 and minutes > 0 and minutes == int(minutes))
        sector = "NESW"[int((wind + 45) % 360 // 90)]
        event = h > h2s or b > benz
        if event:
            totals[sector] += int(minutes)
        out[k] = dict(source=sector if event else None, h2s=h > h2s, benz=b > benz)
    return out, dict(sectors=totals, minutes=sum(totals.values()))


def _solve_supply(p, rows, day):
    """Single level ring in order, last pipe returns to source. m, mm, C,
    downstream demand in L/s. Adding a uniform circulation preserves continuity.
    """
    psi, minimum = map(float, p)
    resistance = []
    demand = []
    for row in rows.values():
        length, diameter, c, q = map(float, nums(row))
        require(min(length, diameter, c) > 0 and q >= 0)
        resistance.append(10.67 * length / c**1.852 / (diameter / 1000) ** 4.87)
        demand.append(q / 1000)
    require(demand[-1] == 0)
    flows = [sum(demand[i:]) for i in range(len(rows))]
    for _ in range(60):
        factors = [r * abs(q) ** 0.852 for q, r in zip(flows, resistance)]
        losses = [q * a for q, a in zip(flows, factors)]
        if abs(sum(losses)) < 1e-10:
            break
        correction = sum(losses) / (1.852 * sum(factors))
        flows = [q - correction for q in flows]
    require(abs(sum(losses)) < 1e-10)
    out = {}
    for i, k in enumerate(rows):
        require(
            abs(
                flows[i]
                - flows[(i + 1) % len(rows)]
                - (demand[i] if i < len(rows) - 1 else -sum(demand))
            )
            < 1e-9
        )
        psi -= losses[i] * 1.42233433
        out[k] = dict(
            lps=fmt(flows[i] * 1000, 7),
            loss=fmt(losses[i], 8),
            psi=fmt(psi),
            ok=psi >= minimum - 1e-10,
        )
    return out, dict(
        residual=fmt(sum(losses), 8), ok=all(r["ok"] for r in out.values())
    )


SOLVERS = {
    "Crop": (_solve_crop, "base cap start"),
    "Frame": (_solve_frame, "dof per"),
    "Limit": (_solve_limit, "mmc tol"),
    "Budget": (_solve_budget, "cap weekly"),
    "Loop": (_solve_loop, "freeze ft"),
    "Stack": (_solve_stack, "need units zero box"),
    "Window": (_solve_window, "inside rh"),
    "Stock": (_solve_stock, "pack target standard"),
    "Price": (_solve_price, "future basis dry store"),
    "Channel": (_solve_channel, "side vmax tau"),
    "Light": (_solve_light, "target led"),
    "Climate": (_solve_climate, "low high"),
    "Label": (_solve_label, "variable century"),
    "Keys": (_solve_keys, "base weight"),
    "Safety": (_solve_safety, "height ext"),
    "Steel": (_solve_steel, "fy fu hole"),
    "Survey": (_solve_survey, "east north"),
    "Carbon": (_solve_carbon, "lbs initial"),
    "Fence": (_solve_fence, "h2s benz minutes"),
    "Supply": (_solve_supply, "psi min"),
}

LABELS = {
    label.lower(): (tid, index)
    for tid, route in ROUTES.items()
    for index, label in enumerate(route)
    if index
}


def parse(lines, tid):
    task, header, settings, records = lines
    cue, param, data = ROUTES[tid]
    require(task == "Task: " + cue and header.startswith("Entity: "))
    entity, stamp = header[8:].split(" | Date: ")
    require(
        entity and settings.startswith(param + ": ") and records.startswith(data + ": ")
    )
    pairs = [item.split("=") for item in settings.split(": ", 1)[1].split("; ")]
    params = dict(pairs)
    solver, keys = SOLVERS[param]
    require(len(params) == len(pairs) and set(params) == set(keys.split()))
    args = tuple(params[k] for k in keys.split())
    rows = {}
    for record in records.split(": ", 1)[1].split("; "):
        key, *values = record.split("|")
        require(key and key not in rows and values)
        rows[key] = values
    return (
        entity,
        date.fromisoformat(stamp),
        params,
        rows,
        args if param == "Stack" else nums(args),
        solver,
    )


def calculate(tid, lines):
    entity, day, params, rows, args, solver = parse(lines, tid)
    results, summary = solver(args, rows, day)
    output = (
        [f"Entity: {entity} | Date: {day}"]
        + [key + "|" + compact(results[key]) for key in rows]
        + ["summary|" + compact(summary)]
    )
    digest = hashlib.sha256(
        compact([tid, params, list(rows.items()), output]).encode()
    ).hexdigest()[:16]
    return dict(task_id=tid, lines=output + ["proof|" + digest])


def _grade_crop(p, rows, r, s):
    return D(s["total"]) == p[2] + sum(D(v["gdd"]) for v in r.values())


def _grade_frame(p, rows, r, s):
    return s["errors"] == sum(not v["valid"] for v in r.values()) and all(
        0 <= v["free"] <= 6 for v in r.values()
    )


def _grade_limit(p, rows, r, s):
    return all(
        abs(D(v["allowed"]) - D(v["bonus"]) - p[1]) <= D(".0001") for v in r.values()
    )


def _grade_budget(p, rows, r, s):
    return D(s["total"]) == sum(D(v["burn"]) for v in r.values()) and s["over"] == (
        D(s["total"]) > p[0]
    )


def _grade_loop(p, rows, r, s):
    return all(
        abs(D(v["feet"]) * D(rows[k][1]) - p[1] * D(rows[k][0]))
        <= D(".0001") * D(rows[k][1])
        for k, v in r.items()
    )


def _grade_stack(p, rows, r, s):
    return set(s["missing"]) == set(p[0]) - set(
        "".join(row[0] for row in rows.values())
    )


def _grade_window(p, rows, r, s):
    return all(
        abs(D(v["surface"]) - D(s["dew"])) <= D(".0001")
        or v["risk"] == (D(v["surface"]) < D(s["dew"]))
        for v in r.values()
    )


def _grade_stock(p, rows, r, s):
    return D(s["bushels"]) == sum(D(v["dry"]) for v in r.values()) and all(
        D(v["wet"]) >= D(v["dry"]) for v in r.values()
    )


def _grade_price(p, rows, r, s):
    return D(s["check"]) == sum(D(v["revenue"]) - D(v["fees"]) for v in r.values())


def _grade_channel(p, rows, r, s):
    for k, v in r.items():
        b, slope, q = map(D, rows[k][:3])
        y = D(v["depth"])
        velocity = D(v["velocity"])
        if abs(y * (b + p[0] * y) * velocity - q) > D(".0001") * (
            (b + 2 * p[0] * y) * velocity + y * (b + p[0] * y) + 1
        ):
            return False
    return True


def _grade_light(p, rows, r, s):
    return abs(D(s["dli"]) - sum(D(v["mol"]) for v in r.values())) <= len(r) * D(
        ".000001"
    )


def _grade_climate(p, rows, r, s):
    return s["alerts"] == sum(v["band"] in ("stress", "mold") for v in r.values())


def _grade_label(p, rows, r, s):
    return s["valid"] == all(v["valid"] for v in r.values()) and all(
        v["ai"] == rows[k][0] for k, v in r.items()
    )


def _grade_keys(p, rows, r, s):
    return all(
        not v["ok"]
        or (
            not v["duplicate"]
            and sum(
                int(x) * (1 if i % 2 == 0 else 3)
                for i, x in enumerate(rows[k][1][::-1])
            )
            % 10
            == 0
        )
        for k, v in r.items()
    )


def _grade_safety(p, rows, r, s):
    return all(
        v["ok"] == all(v[field] for field in ("height", "opening", "grip", "extension"))
        for v in r.values()
    )


def _grade_steel(p, rows, r, s):
    return all(
        D(v["capacity"])
        == min(D(v[field]) for field in ("yielding", "rupture", "block"))
        for v in r.values()
    )


def _grade_survey(p, rows, r, s):
    return (
        all(
            abs(D(v["head"]) - D(rows[k][2]) + D(rows[k][3])) <= D(".0001")
            for k, v in r.items()
        )
        and D(s["gradient"]) >= 0
    )


def _grade_carbon(p, rows, r, s):
    return abs(sum(D(v["removed"]) for v in r.values()) - D(s["total"])) <= len(r) * D(
        ".00000001"
    )


def _grade_fence(p, rows, r, s):
    return (
        s["minutes"]
        == sum(s["sectors"].values())
        == p[2] * sum(v["h2s"] or v["benz"] for v in r.values())
    )


def _grade_supply(p, rows, r, s):
    flows = [D(v["lps"]) for v in r.values()]
    return abs(sum(D(v["loss"]) for v in r.values())) <= len(r) * D(
        ".00000001"
    ) and all(
        abs(a - b - D(row[3])) <= D(".0000001")
        for a, b, row in zip(flows, flows[1:], rows.values())
    )


GRADERS = {
    "Crop": _grade_crop,
    "Frame": _grade_frame,
    "Limit": _grade_limit,
    "Budget": _grade_budget,
    "Loop": _grade_loop,
    "Stack": _grade_stack,
    "Window": _grade_window,
    "Stock": _grade_stock,
    "Price": _grade_price,
    "Channel": _grade_channel,
    "Light": _grade_light,
    "Climate": _grade_climate,
    "Label": _grade_label,
    "Keys": _grade_keys,
    "Safety": _grade_safety,
    "Steel": _grade_steel,
    "Survey": _grade_survey,
    "Carbon": _grade_carbon,
    "Fence": _grade_fence,
    "Supply": _grade_supply,
}


def runtime(brief, text):
    lines = brief.splitlines()
    cue, header, param, data = lines
    tid, index = LABELS[param.split(":", 1)[0].lower()]
    require(index == 1 and LABELS[data.split(":", 1)[0].lower()] == (tid, 2))

    def unique(pairs):
        require(len(dict(pairs)) == len(pairs))
        return dict(pairs)

    candidate = json.loads(text, object_pairs_hook=unique)
    reference = calculate(tid, lines)
    require(candidate == reference)
    return tid, lines, candidate


def grade(case, tid, lines, candidate):
    entity, day, params, rows, args, solver = parse(lines, tid)
    result = {}
    for line in candidate["lines"][1:-2]:
        key, value = line.split("|", 1)
        result[key] = json.loads(value)
    summary = json.loads(candidate["lines"][-2].split("|", 1)[1])
    key = ROUTES[tid][1]
    return (
        list(result) == list(rows)
        and GRADERS[key](args, rows, result, summary)
        and candidate == case["expected"]
    )


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    phase = args.phase or args.mode
    try:
        require(
            phase in ("runtime", "grade")
            and not (args.phase and args.mode and args.phase != args.mode)
        )
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        text = Path(args.output).read_text(encoding="utf-8")
        verified = runtime(case["input"], text)
    except Exception:
        print(
            "FIX: preserve the original brief and return its full compact calculation with proof"
        )
        return 1
    if phase == "grade":
        try:
            if not grade(case, *verified):
                raise ValueError
        except Exception:
            print("FAIL: worksheet reconciliation or hidden payload mismatch")
            return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
