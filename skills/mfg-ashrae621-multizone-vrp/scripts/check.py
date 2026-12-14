"""Industrial schedule calculations. Dimensions and row order are documented per solver."""

import argparse
import hashlib
import json
import math
import re
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP, ROUND_CEILING
from pathlib import Path

ROUTES = {
    "mfg-ashrae621-multizone-vrp": ["multizone ventilation", "Vent", "Zones"],
    "mfg-ashrae621-rtu-oa-damper-qa": ["damper airflow audit", "Damper", "Rooms"],
    "mfg-ashrae901-appg-pci-tieout": ["energy performance index", "Tariff", "Uses"],
    "mfg-asme-b313-pipe-wall-loop": ["pipe wall loop", "Pipe", "Runs"],
    "mfg-asme-pcc1-flange-bolt-torque": ["flange bolt torque", "Bolts", "Joints"],
    "mfg-asme-viii-vessel-shell-head": ["vessel head thickness", "Shell", "Vessels"],
    "mfg-asphalt-paving-tonnage-tack": ["asphalt tonnage tack", "Paving", "Lots"],
    "mfg-asrs-vlm-tray-balance": ["tray balance audit", "Tray", "Bins"],
    "mfg-ata-carnet-serial-reconcile": ["carnet serial return", "Carnet", "Scans"],
    "mfg-ats-generator-load-shed-kw": ["generator load shed", "Genset", "Circuits"],
    "mfg-attic-blown-batt-insul-qty": ["attic insulation bags", "Attic", "Cavities"],
    "mfg-autoclave-composite-cure-qa": ["autoclave cure audit", "Cure", "Samples"],
    "mfg-avl-aml-single-source-qa": ["approved source risk", "Bom", "Parts"],
    "mfg-awb-mod7-checkdigit-audit": ["air waybill audit", "Freight", "Parcels"],
    "mfg-baba-buy-america-cost-pct": ["domestic steel audit", "Domestic", "Components"],
    "mfg-backflush-floor-stock-audit": ["backflush stock variance", "Stock", "Issues"],
    "mfg-baf-pss-prorata-alloc": ["ocean surcharge allocation", "Ocean", "Cargo"],
    "mfg-bearing-l10h-fatigue-life": ["bearing fatigue hours", "Bearing", "Shafts"],
    "mfg-belt-chain-drive-center-sf": ["belt chain drive", "Drive", "Sheaves"],
    "mfg-bess-peak-shaving-dispatch": ["battery peak shaving", "Battery", "Intervals"],
}


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def fmt(x, places=4):
    return str(D(x).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP))


def ceil(x):
    return int(x.to_integral_value(rounding=ROUND_CEILING))


def nums(*values):
    return tuple(map(D, values))


def require(condition):
    if not condition:
        raise ValueError("check the schedule fields and limits")


def parse(lines, task=None):
    labels = {v.lower(): t for t, route in ROUTES.items() for v in route[1:]}
    cues = {v.lower(): t for t, route in ROUTES.items() for v in [t, route[0]]}
    fields = {}
    loose = []

    def route(t):
        nonlocal task
        if task and task != t:
            raise ValueError("set task_id to " + t)
        task = t

    for line in "\n".join(lines).splitlines():
        line = re.sub(r"^(?:[-*•]\s*|#+\s*)", "", line.strip()).strip()
        require("<" not in line and ">" not in line)
        if not line:
            continue
        match = re.match(r"^([\w -]+?)\s*[:=]\s*(.*)$", line)
        key, value = (match[1].lower(), match[2]) if match else ("", line)
        if key == "task" or line.lower() in cues:
            if value.lower() in cues:
                route(cues[value.lower()])
            continue
        if key in labels:
            route(labels[key])
            kind = "params" if ROUTES[task][1].lower() == key else "data"
        elif key in ("date", "release date"):
            kind = "date"
        elif key == "entity" or (
            not fields.get("entity")
            and re.search(
                r"\|\s*(?:(?:release )?date\s*[:=]\s*)?\d{4}-\d\d-\d\d$", line, re.I
            )
        ):
            if key != "entity":
                value = line
            name, sep, stamp = value.partition("|")
            fields["entity"] = name.strip()
            if sep:
                fields["date"] = re.sub(
                    r"^(?:release )?date\s*[:=]\s*", "", stamp.strip(), flags=re.I
                )
            continue
        elif (
            "|" in line or "=" in line or (loose and loose[-1][1].endswith((";", ",")))
        ):
            kind = "data" if "|" in line else "params"
            if loose and loose[-1][1].endswith((";", ",")):
                kind = loose[-1][0]
            value = line
        else:
            continue
        if kind == "date":
            fields[kind] = value
        else:
            loose.append((kind, value))
    require(task in ROUTES and fields["entity"])
    date.fromisoformat(fields["date"])
    for k, v in loose:
        prev = fields.get(k, "")
        fields[k] = prev + (";" if prev and not prev.endswith((";", ",")) else "") + v
    params = {}
    for part in fields["params"].strip(";").split(";"):
        k, v = map(str.strip, part.split("=", 1))
        require(k and v and k not in params)
        params[k] = v
    rows = [
        [x.strip() for x in row.split("|")]
        for row in fields["data"].strip(";").split(";")
    ]
    require(all(all(r) and len(r) > 1 for r in rows))
    return task, fields["entity"], fields["date"], params, rows


def _solve_vent(p, rows):
    """Single path. Zone people, square feet, Ez, primary cfm."""
    rp, ra, div = nums(p["rp"], p["ra"], p["diversity"])
    require(0 < div <= 1)
    zones = []
    vou = flow = D(0)
    for key, n, a, e, v in rows:
        n, a, e, v = nums(n, a, e, v)
        require(e > 0 and v > 0)
        bz = rp * n + ra * a
        zones.append((key, bz, bz / e, bz / e / v))
        vou += div * rp * n + ra * a
        flow += v
    xs = vou / flow
    critical = max(zones, key=lambda z: z[3])
    ev = 1 + xs - critical[3]
    require(ev > 0)
    return dict(
        rows=[
            dict(id=k, vbz=fmt(b), voz=fmt(o), zpz=fmt(z), evz=fmt(1 + xs - z))
            for k, b, o, z in zones
        ],
        critical=critical[0],
        vou=fmt(vou),
        xs=fmt(xs),
        ev=fmt(ev),
        vot=fmt(vou / ev),
    )


def _solve_damper(p, rows):
    supply, ret, oa = nums(p["supply"], p["return"], p["oa"])
    require(sum(D(r[-1]) for r in rows) == supply)
    out = _solve_vent(dict(p, diversity="1"), rows)
    z = max(
        (D(n) * D(p["rp"]) + D(a) * D(p["ra"])) / D(e) / D(v) for _, n, a, e, v in rows
    )
    total = sum(D(n) * D(p["rp"]) + D(a) * D(p["ra"]) for _, n, a, e, v in rows)
    out.update(
        measured=fmt(oa),
        imbalance=fmt(supply - ret - oa),
        adequate=oa * (1 + total / supply - z) >= total,
    )
    return out


def _solve_pci(p, rows):
    """Regulated flag, baseline kWh/therms, proposed kWh/therms."""
    k, t, f = nums(p["kwh"], p["therm"], p["bpf"])
    reg = unreg = pro = D(0)
    detail = []
    for key, flag, a, b, c, d in rows:
        require(flag in ("R", "U"))
        base = D(a) * k + D(b) * t
        proposed = D(c) * k + D(d) * t
        if flag == "R":
            reg += base
        else:
            unreg += base
        pro += proposed
        detail.append(dict(id=key, base=fmt(base), proposed=fmt(proposed)))
    total = reg + unreg
    allowed = reg * f + unreg
    return dict(
        rows=detail,
        regulated=fmt(reg),
        unregulated=fmt(unreg),
        bbp=fmt(total),
        pbp=fmt(pro),
        pci=fmt(pro / total),
        target=fmt(allowed / total),
        passes=pro <= allowed,
    )


def _solve_pipe(p, rows):
    """OD, nominal wall and thermal growth in inches. Guided cantilever leg."""
    pressure, sew, y, ca, e, sa = map(
        D, [p[k] for k in ("psi", "sew", "y", "ca", "e", "sa")]
    )
    out = []
    for key, d, w, g in rows:
        d, w, g = nums(d, w, g)
        need = pressure * d / (2 * (sew + pressure * y)) + ca
        mill = w * D("0.875")
        out.append(
            dict(
                id=key,
                minimum=fmt(need),
                available=fmt(mill),
                passes=mill >= need,
                leg_in=fmt((3 * e * d * g / (2 * sa)).sqrt()),
            )
        )
    return dict(rows=out)


PI = D(str(math.pi))


def _solve_flange(p, rows):
    """Gasket diameter, effective width, bolt count, tensile area, bolt diameter."""
    pressure, m, y, sy, k = [D(p[x]) for x in ("psi", "m", "y", "sy", "k")]
    out = []
    for key, g, b, n, a, d in rows:
        g, b, n, a, d = nums(g, b, n, a, d)
        seat = PI * b * g * y
        operating = PI * pressure * (g * g / 4 + 2 * b * g * m)
        target = max(seat, operating, D("0.4") * sy * n * a)
        stress = target / n / a
        out.append(
            dict(
                id=key,
                seat=fmt(seat),
                operating=fmt(operating),
                stress=fmt(stress),
                yield_fraction=fmt(stress / sy),
                passes=target <= D("0.7") * sy * n * a,
                ft_lb=fmt(k * d * target / n / 12, 2),
            )
        )
    return dict(rows=out)


def _solve_vessel(p, rows):
    """Corroded ID in inches, design psi and MAWP. Equal test/design allowable stress."""
    se, ca = nums(p["se"], p["ca"])
    out = []
    for key, d, q, m in rows:
        d, q, m = nums(d, q, m)
        require(0 < q <= m and se > D("0.6") * q)
        out.append(
            dict(
                id=key,
                shell=fmt(q * d / (2 * se - D("1.2") * q) + ca),
                ellipsoid=fmt(q * d / (2 * se - D("0.2") * q) + ca),
                hemisphere=fmt(q * d / (4 * se - D("0.4") * q) + ca),
                hydro=fmt(m * D("1.3")),
            )
        )
    return dict(rows=out)


def _solve_paving(p, rows):
    """Square feet, binder and surface inches, stall count."""
    out = []
    tons = gal = lf = D(0)
    for key, a, b, s, n in rows:
        a, b, s, n = nums(a, b, s, n)
        mass = a / 9 * (b + s) * 110 * (1 + D(p["waste"]) / 100) / 2000
        tack = a / 9 * D(p["tack"])
        stripe = n * D(p["stripe"])
        tons += mass
        gal += tack
        lf += stripe
        out.append(dict(id=key, tons=fmt(mass), gal=fmt(tack), lf=fmt(stripe)))
    return dict(rows=out, tons=fmt(tons), gal=fmt(gal), lf=fmt(lf))


def _solve_tray(p, rows):
    """Bin mass kg, height and signed lateral position mm."""
    out = []
    mass = moment = height = D(0)
    for key, w, h, x in rows:
        w, h, x = nums(w, h, x)
        require(w >= 0 and h >= 0)
        mass += w
        moment += w * x
        height = max(height, h)
        out.append(dict(id=key, moment=fmt(w * x)))
    return dict(
        rows=out,
        kg=fmt(mass),
        height=fmt(height),
        offset=fmt(moment / mass),
        passes=mass <= D(p["kg"])
        and height <= D(p["pitch"])
        and abs(moment) <= mass * D(p["offset"]),
    )


def _solve_carnet(p, rows):
    issued = date.fromisoformat(p["issued"])
    try:
        expiry = issued.replace(year=issued.year + 1)
    except ValueError:
        expiry = issued.replace(year=issued.year + 1, day=28)
    outbound = p["outbound"].split(",")
    seen = set()
    out = []
    for key, stamp in rows:
        valid = (
            key in outbound
            and key not in seen
            and issued <= date.fromisoformat(stamp) < expiry
        )
        out.append(dict(id=key, valid=valid))
        seen.add(key)
    missing = sorted(set(outbound) - seen)
    return dict(
        rows=out,
        expiry=str(expiry),
        missing=missing,
        passes=not missing
        and len(rows) == len(outbound)
        and all(r["valid"] for r in out),
    )


def _solve_genset(p, rows):
    """Article, running kW at unity PF, starting kVA. Optional loads shed first."""
    kw, kva = nums(p["kw"], p["kva"])
    load = D(0)
    out = []
    totals = dict.fromkeys(["700", "701", "702"], D(0))
    for key, article, w, start in sorted(rows, key=lambda r: r[1]):
        totals[article] += D(w)
        surge = load + D(start)
        fits = load + D(w) <= kw and surge <= kva
        shed = not fits and article == "702"
        if not shed:
            load += D(w)
        out.append(
            dict(
                id=key, step=fmt(load), surge=fmt(surge), shed=shed, passes=fits or shed
            )
        )
    return dict(
        rows=out,
        articles={k: fmt(v) for k, v in totals.items()},
        running=fmt(load),
        passes=all(r["passes"] for r in out),
    )


def _solve_attic(p, rows):
    """Net sqft, R rating, installed bags. Chart: inches, bags per 1000, sqft per roll."""
    out = []
    for key, area, r, installed in rows:
        depth, bags, coverage = nums(*p["r" + r].split(","))
        minimum = ceil(D(area) * bags / 1000)
        out.append(
            dict(
                id=key,
                inches=fmt(depth),
                bags=minimum,
                rolls=ceil(D(area) / coverage),
                passes=int(installed) >= minimum,
            )
        )
    return dict(rows=out)


def _solve_cure(p, rows):
    """Minute, two thermocouples and pressure. Count only contiguous hot intervals."""
    temp, low, high = [D(p[x]) for x in ("temp", "low", "high")]
    first = prev = begin = None
    dwell = D(0)
    out = []
    for key, t, a, b, q in rows:
        t, a, b, q = nums(t, a, b, q)
        require(prev is None or t > prev)
        prev = t
        if min(a, b) >= temp:
            if first is None:
                first = t
            if begin is None:
                begin = t
            dwell = max(dwell, t - begin)
        else:
            begin = None
        out.append(dict(id=key, lag=fmt(min(a, b)), pressure_ok=low <= q <= high))
    return dict(
        rows=out,
        ramp=None if first is None else fmt(first),
        dwell=fmt(dwell),
        passes=D(p["leak"]) <= 5
        and first is not None
        and first <= D(p["ramp"])
        and dwell >= D(p["dwell"])
        and all(r["pressure_ok"] for r in out),
    )


def _solve_sources(p, rows):
    out = []
    for key in dict.fromkeys(p["required"].split(",") + [r[0] for r in rows]):
        active = sorted({m for k, m, s in rows if key == k and s == "active"})
        risks = sorted(m + ":" + s for k, m, s in rows if key == k and s != "active")
        out.append(
            dict(
                id=key, qualified=active, risks=risks, short=len(active) < int(p["min"])
            )
        )
    return dict(rows=out)


def _solve_awb(p, rows):
    out = []
    for key, prefix, serial, digit, g, length_cm, w, h in rows:
        valid = bool(
            re.fullmatch("[0-9]{3}", prefix)
            and prefix == p["prefix"]
            and re.fullmatch("[0-9]{7}", serial)
            and str(int(serial) % 7) == digit
        )
        volume = D(length_cm) * D(w) * D(h) / D(p["divisor"])
        out.append(
            dict(
                id=key,
                valid=valid,
                volumetric=fmt(volume),
                chargeable=fmt(max(D(g), volume)),
            )
        )
    return dict(rows=out)


def _solve_domestic(p, rows):
    """Category, melt and pour origins (component origin and manufacture for parts), cents."""
    out = []
    local = total = 0
    steel = True
    for key, kind, a, b, c in rows:
        require(kind in ("steel", "part"))
        home = a == b == p["origin"]
        if kind == "steel":
            steel = steel and home
        else:
            total += int(c)
            if home:
                local += int(c)
        out.append(dict(id=key, domestic=home))
    return dict(
        rows=out,
        steel=steel,
        local=local,
        total=total,
        percent=fmt(D(local) * 100 / total),
        passes=steel and local * 100 >= D(p["min"]) * total,
    )


def _solve_stock(p, rows):
    """BOM per unit, opening, receipts, closing. Planned additive scrap percent."""
    out = []
    for key, qty, start, received, end in rows:
        plan = D(qty) * D(p["units"]) * (1 + D(p["scrap"]) / 100)
        used = D(start) + D(received) - D(end)
        out.append(
            dict(
                id=key,
                plan=fmt(plan),
                used=fmt(used),
                variance=fmt(used - plan),
                unrecorded=fmt(max(0, used - plan)),
            )
        )
    return dict(rows=out)


def _solve_ocean(p, rows):
    """CBM and kg. Largest remainder allocation in cents, ties in input order."""
    bill = sum(int(p[k]) for k in ("baf", "eca", "pss"))
    index = {"cbm": 1, "kg": 2}[p["basis"]]
    weights = [D(r[index]) for r in rows]
    require(min(weights) >= 0 and bill >= 0)
    total = sum(weights)
    shares = [int(w * bill // total) for w in weights]
    order = sorted(
        range(len(rows)), key=lambda i: weights[i] * bill % total, reverse=True
    )
    for i in order[: bill - sum(shares)]:
        shares[i] += 1
    return dict(rows=[dict(id=r[0], cents=c) for r, c in zip(rows, shares)], bill=bill)


def _solve_bearing(p, rows):
    """Type, radial load, axial load, dynamic rating, RPM."""
    out = []
    for key, kind, r, a, c, rpm in rows:
        load = D(p["x"]) * D(r) + D(p["y"]) * D(a)
        exponent = {"ball": D(3), "roller": D(10) / 3}[kind]
        life = (D(c) / load) ** exponent
        out.append(
            dict(
                id=key,
                load=fmt(load),
                million_rev=fmt(life),
                hours=fmt(life * 1000000 / (60 * D(rpm)), 2),
            )
        )
    return dict(rows=out)


def _solve_drive(p, rows):
    """Pitch diameters, center distance, driver rpm. Catalog arc factor at 120 degrees, linear to unity at 180."""
    power = D(p["hp"]) * D(p["sf"])
    out = []
    for key, small, large, center, rpm in rows:
        s, large_diameter, c = nums(small, large, center)
        delta = (large_diameter - s) / 2
        require(0 < s <= large_diameter and c > (large_diameter + s) / 2)
        angle = D(str(math.asin(float(delta / c))))
        wrap = 180 - 360 * angle / PI
        length = (
            2 * (c * c - delta * delta).sqrt()
            + PI * (large_diameter + s) / 2
            + 2 * delta * angle
        )
        require(wrap >= 120)
        correction = 1 - (1 - D(p["arc"])) * (180 - wrap) / 60
        out.append(
            dict(
                id=key,
                length=fmt(length),
                wrap=fmt(wrap),
                rpm=fmt(D(rpm) * s / large_diameter),
                factor=fmt(correction),
                belts=ceil(power / (D(p["belt"]) * correction)),
                strands=ceil(power / D(p["chain"])),
            )
        )
    return dict(rows=out, design_hp=fmt(power))


def _solve_battery(p, rows):
    """Quarter-hour loads, AC power cap, initial stored kWh and symmetric conversion losses."""
    cap, soc, rate, rte, target, tariff = [
        D(p[k]) for k in ("cap", "soc", "rate", "rte", "target", "tariff")
    ]
    low, high = cap / 10, cap * 9 / 10
    require(0 < rte <= 1 and low <= soc <= high and rate >= 0)
    eta = rte.sqrt()
    peak = before = D(0)
    out = []
    for key, load in rows:
        load = D(load)
        discharge = min(rate, max(0, load - target), (soc - low) * 4 * eta)
        charge = min(rate, max(0, target - load), (high - soc) * 4 / eta)
        soc += (charge * eta - discharge / eta) / 4
        grid = load + charge - discharge
        before = max(before, load)
        peak = max(peak, grid)
        out.append(
            dict(
                id=key,
                grid=fmt(grid),
                soc=fmt(soc),
                charge=fmt(charge),
                discharge=fmt(discharge),
            )
        )
    return dict(
        rows=out,
        peak=fmt(peak),
        bill=fmt(peak * tariff, 2),
        before=fmt(before * tariff, 2),
    )


SOLVERS = dict(
    zip(
        ROUTES,
        (
            _solve_vent,
            _solve_damper,
            _solve_pci,
            _solve_pipe,
            _solve_flange,
            _solve_vessel,
            _solve_paving,
            _solve_tray,
            _solve_carnet,
            _solve_genset,
            _solve_attic,
            _solve_cure,
            _solve_sources,
            _solve_awb,
            _solve_domestic,
            _solve_stock,
            _solve_ocean,
            _solve_bearing,
            _solve_drive,
            _solve_battery,
        ),
    )
)


def answer(doc):
    task, entity, stamp, p, rows = doc
    result = SOLVERS[task](p, rows)
    proof = hashlib.sha256(
        compact([task, entity, stamp, p, rows, result]).encode()
    ).hexdigest()[:16]
    return dict(
        task_id=task,
        lines=[
            "Entity: " + entity,
            "Date: " + stamp,
            *[compact(r) for r in result["rows"]],
            compact({k: v for k, v in result.items() if k != "rows"}),
            "proof: " + proof,
        ],
    )


# Standalone checker: the skill sandbox permits only standard library imports.
def _grade_vent(p, rows, r, s):
    return (
        s["critical"] in {a["id"] for a in r if D(a["evz"]) == D(s["ev"])}
        and D(s["ev"]) > 0
    )


def _grade_damper(p, rows, r, s):
    return D(s["imbalance"]) == D(p["supply"]) - D(p["return"]) - D(p["oa"]) and D(
        s["measured"]
    ) == D(p["oa"])


def _grade_pci(p, rows, r, s):
    return D(s["bbp"]) == D(s["regulated"]) + D(s["unregulated"]) and abs(
        sum(D(a["proposed"]) for a in r) - D(s["pbp"])
    ) <= D("0.0001") * len(r)


def _grade_pipe(p, rows, r, s):
    return all(
        a["available"] == fmt(D(b[2]) * D("0.875")) and D(a["minimum"]) >= D(p["ca"])
        for a, b in zip(r, rows)
    )


def _grade_flange(p, rows, r, s):
    return all(D(a["yield_fraction"]) >= D("0.4") and D(a["ft_lb"]) > 0 for a in r)


def _grade_vessel(p, rows, r, s):
    return all(
        a["hydro"] == fmt(D(b[3]) * 13 / 10)
        and D(a["shell"]) >= D(a["ellipsoid"]) >= D(a["hemisphere"])
        for a, b in zip(r, rows)
    )


def _grade_paving(p, rows, r, s):
    return all(
        abs(sum(D(a[k]) for a in r) - D(s[k])) <= D("0.0001") * len(r)
        for k in ("tons", "gal", "lf")
    )


def _grade_tray(p, rows, r, s):
    return D(s["kg"]) == sum(D(b[1]) for b in rows) and D(s["height"]) == max(
        D(b[2]) for b in rows
    )


def _grade_carnet(p, rows, r, s):
    return set(s["missing"]) == set(p["outbound"].split(",")) - {
        b[0] for b in rows
    } and (not s["passes"] or all(a["valid"] for a in r))


def _grade_genset(p, rows, r, s):
    return D(s["running"]) == sum(
        D(b[2]) for a, b in zip(r, sorted(rows, key=lambda b: b[1])) if not a["shed"]
    ) and all(
        not a["shed"] or b[1] == "702"
        for a, b in zip(r, sorted(rows, key=lambda b: b[1]))
    )


def _grade_attic(p, rows, r, s):
    return all(
        a["passes"] == (int(b[3]) >= a["bags"])
        and a["rolls"] == ceil(D(b[1]) / D(p["r" + b[2]].split(",")[2]))
        for a, b in zip(r, rows)
    )


def _grade_cure(p, rows, r, s):
    return all(D(a["lag"]) == min(D(b[2]), D(b[3])) for a, b in zip(r, rows)) and (
        not s["passes"] or D(s["dwell"]) >= D(p["dwell"])
    )


def _grade_sources(p, rows, r, s):
    return all(
        set(a["qualified"]) == {m for k, m, v in rows if k == a["id"] and v == "active"}
        and a["short"] == (len(a["qualified"]) < int(p["min"]))
        for a in r
    )


def _grade_awb(p, rows, r, s):
    return all(
        D(a["chargeable"]) == max(D(a["volumetric"]), D(b[4]))
        and (not a["valid"] or int(b[2]) % 7 == int(b[3]))
        for a, b in zip(r, rows)
    )


def _grade_domestic(p, rows, r, s):
    return s["total"] == sum(int(b[4]) for b in rows if b[1] == "part") and s[
        "passes"
    ] == (s["steel"] and 100 * s["local"] >= s["total"] * D(p["min"]))


def _grade_stock(p, rows, r, s):
    return all(
        D(a["variance"]) == D(a["used"]) - D(a["plan"]) and D(a["unrecorded"]) >= 0
        for a in r
    )


def _grade_ocean(p, rows, r, s):
    return (
        sum(a["cents"] for a in r)
        == s["bill"]
        == sum(int(p[k]) for k in ("baf", "eca", "pss"))
    )


def _grade_bearing(p, rows, r, s):
    return all(
        a["load"] == fmt(D(b[2]) * D(p["x"]) + D(b[3]) * D(p["y"]))
        and D(a["hours"]) >= 0
        for a, b in zip(r, rows)
    )


def _grade_drive(p, rows, r, s):
    return all(
        120 <= D(a["wrap"]) <= 180
        and a["strands"] == ceil(D(p["hp"]) * D(p["sf"]) / D(p["chain"]))
        for a in r
    )


def _grade_battery(p, rows, r, s):
    cap = D(p["cap"])
    return all(
        cap / 10 <= D(a["soc"]) <= cap * 9 / 10
        and max(D(a["charge"]), D(a["discharge"])) <= D(p["rate"])
        and not D(a["charge"]) * D(a["discharge"])
        for a in r
    ) and D(s["peak"]) == max(D(a["grid"]) for a in r)


GRADERS = dict(
    zip(
        ROUTES,
        (
            _grade_vent,
            _grade_damper,
            _grade_pci,
            _grade_pipe,
            _grade_flange,
            _grade_vessel,
            _grade_paving,
            _grade_tray,
            _grade_carnet,
            _grade_genset,
            _grade_attic,
            _grade_cure,
            _grade_sources,
            _grade_awb,
            _grade_domestic,
            _grade_stock,
            _grade_ocean,
            _grade_bearing,
            _grade_drive,
            _grade_battery,
        ),
    )
)


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def runtime(brief, text):
    lines = brief.splitlines()
    doc = parse(lines[1:])
    candidate = json.loads(text, object_pairs_hook=unique)
    if compact(candidate) != compact(answer(doc)):
        raise ValueError
    return doc, candidate


def grade(doc, candidate, expected):
    task, entity, stamp, p, rows = doc
    lines = candidate["lines"]
    r = [json.loads(line) for line in lines[2:-2]]
    summary = json.loads(lines[-2])
    return (
        compact(candidate) == compact(expected)
        and {b[0] for b in rows} <= {a["id"] for a in r}
        and GRADERS[task](p, rows, r, summary)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    try:
        if phase not in ("runtime", "grade"):
            raise ValueError
        case = json.loads(Path(args.case).read_text())
        doc, candidate = runtime(case["input"], Path(args.output).read_text())
    except Exception:
        print("FIX: copy the matching task and all four original lines exactly")
        return 1
    if phase == "grade":
        try:
            if grade(doc, candidate, case["expected"]):
                return 0
        except Exception:
            pass
        print("FAIL: check the schedule calculations and proof")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
