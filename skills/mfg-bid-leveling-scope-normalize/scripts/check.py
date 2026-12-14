"""Recompute canonical briefs independently of the tolerant card parser."""

import argparse
import hashlib
import json
import math
import re
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

ROUTES = {
    "mfg-bid-leveling-scope-normalize": ("bid scope leveling", "Pricing", "Bids"),
    "mfg-bim-lod-parameter-audit": ("bim parameter audit", "Milestone", "Elements"),
    "mfg-biochar-pyrolysis-co2e-calc": ("biochar carbon storage", "Decay", "Kilns"),
    "mfg-bioretention-permeable-draw": ("rain garden drawdown", "Basin", "Layers"),
    "mfg-biosolids-part503-class-ab": ("biosolids metal limits", "Site", "Digesters"),
    "mfg-blanket-po-rebate-tieout": ("blanket rebate balance", "Terms", "Receipts"),
    "mfg-blower-door-ach50-duct-cfm": ("blower duct leakage", "Limits", "Homes"),
    "mfg-boiler-cooling-lsi-cycles": ("cooling tower cycles", "Tower", "Samples"),
    "mfg-bom-cpl-dnp-bijection-qa": ("placement bijection audit", "Assembly", "Parts"),
    "mfg-bom-std-cost-absorption": ("bom cost rollup", "Rates", "Nodes"),
    "mfg-boma-office-ru-load-calc": ("office rentable area", "Common", "Suites"),
    "mfg-bowditch-traverse-closure": ("survey traverse closure", "Origin", "Legs"),
    "mfg-brayton-rankine-heatrate": ("cycle heat rate", "Plant", "Points"),
    "mfg-brick-veneer-ties-weeps-qty": ("brick veneer takeoff", "Masonry", "Walls"),
    "mfg-bridge-formula-b-axle-calc": ("bridge axle groups", "Caps", "Axles"),
    "mfg-brokerage-load-margin-tie": ("load margin reconciliation", "Fees", "Loads"),
    "mfg-c0-zero-accept-sampling": ("zero acceptance sampling", "Plan", "Lots"),
    "mfg-cabinet-countertop-bom-check": ("cabinet wall balance", "Layout", "Boxes"),
    "mfg-cable-hipot-continuity-qa": ("cable insulation test", "Test", "Harnesses"),
    "mfg-cad-layer-iso13567-lint": ("cad layer audit", "Style", "LayersCAD"),
}


def number(x, places=2):
    return str(D(x).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP))


def require(ok):
    if not ok:
        raise ValueError("invalid brief")


def _solve_bids(p, rows):
    # Base excludes bond. Signed alternate and missing-scope flag precede bond.
    out = []
    for key, base, missing, alt in rows:
        require(missing in ("0", "1"))
        plug = D(missing) * D(p["plug"])
        subtotal = D(base) + plug + D(alt)
        bond = number(subtotal * D(p["bond"]) / 100)
        out.append(
            dict(
                id=key,
                base=base,
                plug=number(plug),
                alternate=alt,
                bond=bond,
                total=number(subtotal + D(bond)),
            )
        )
    out.sort(key=lambda x: (D(x["total"]), x["id"]))
    for rank, row in enumerate(out, 1):
        row["rank"] = rank
    return out


def _solve_bim(p, rows):
    # BEP codes O/U = OmniClass/Uniclass, F = fire, L = load, A = asset.
    lod = int(p["lod"])
    require(lod in (100, 200, 300, 400, 500) and p["class"] in ("O", "U"))
    out = []
    for key, category, props in rows:
        needed = set(p["class"] if lod >= 200 else "")
        if lod >= 300:
            needed.update({"door": "F", "beam": "L", "pump": "L"}[category])
        if lod >= 400 and category != "beam":
            needed.add("A")
        missing = sorted(needed - set(props))
        out.append(
            dict(id=key, required=sorted(needed), missing=missing, ok=not missing)
        )
    return out


def _solve_carbon(p, rows):
    # Scenario decay fraction: half the O:C ratio plus 0.5 points per degree above 10 C.
    out = []
    for key, tons, yield_pct, hc, oc, emissions in rows:
        retained = max(D(0), 1 - D(oc) / 2 - max(0, D(p["soil"]) - 10) / 200)
        gross = D(tons) * D(yield_pct) * D(p["carbon"]) * 44 / 120000
        net = gross * retained - D(emissions)
        eligible = D(hc) < D("0.70")
        out.append(
            dict(
                id=key,
                eligible=eligible,
                retained=number(retained, 4),
                net=number(net, 4),
                credit=number(max(0, net) if eligible else 0, 4),
            )
        )
    return out


def _solve_basin(p, rows):
    depth = D(0)
    out = []
    for key, inches, void in rows:
        water = D(inches) * D(void) / 100
        depth += water
        out.append(
            dict(
                id=key, water_in=number(water, 4), ft3=number(water * D(p["area"]) / 12)
            )
        )
    hours = depth / D(p["k"])
    return out + [
        dict(wqv=number(depth * D(p["area"]) / 12), hours=number(hours), ok=hours <= 48)
    ]


def _solve_sludge(p, rows):
    # Each metal starts at the stated prior kg/ha. Time is in days.
    limits = {
        "Cu": (4300, 1500),
        "Zn": (7500, 2800),
        "Pb": (840, 300),
        "Cd": (85, 39),
        "As": (75, 41),
        "Hg": (57, 17),
        "Ni": (420, 420),
        "Se": (100, 100),
    }
    out = []
    for metal, temp, days, vs, mg, tons in rows:
        ceiling, cap = limits[metal]
        duration = D(131700000) / (D(10) ** (D(".14") * D(temp)))
        load = D(p["prior"]) + D(mg) * D(tons) / 1000 / D(p["ha"])
        heat = D(temp) >= 50 and D(days) >= max(duration, D(20) / 1440)
        metals = D(mg) <= ceiling and load <= cap
        out.append(
            dict(
                id=metal,
                min_days=number(duration, 6),
                kg_ha=number(load, 4),
                heat=heat,
                metals=metals,
                vs=D(vs) >= 38,
                ok=heat and metals and D(vs) >= 38,
            )
        )
    return out


def _solve_rebates(p, rows):
    units = gross = rebate = released = D(0)
    out = []
    for key, order, received, price in rows:
        q = D(received)
        low = min(q, max(0, D(p["tier"]) - units))
        discount = number(
            D(price) * (low * D(p["low"]) + (q - low) * D(p["high"])) / 100
        )
        units += q
        released += D(order) * D(price)
        gross += q * D(price)
        rebate += D(discount)
        out.append(
            dict(id=key, units=str(units), rebate=discount, unfilled=str(D(order) - q))
        )
    return out + [
        dict(
            gross=number(gross),
            discount=number(rebate),
            net=number(gross - rebate),
            pending=number(released - gross),
            unreleased=number(D(p["cap"]) - released),
            balance=number(D(p["cap"]) - gross),
        )
    ]


def _solve_blower(p, rows):
    out = []
    for key, fan, volume, duct, area in rows:
        air = D(fan) * 60 / D(volume)
        leakage = D(duct) * 100 / D(area)
        out.append(
            dict(
                id=key,
                ach50=number(air, 4),
                cfm25_100=number(leakage, 4),
                ok=air <= D(p["ach"]) and leakage <= D(p["duct"]),
            )
        )
    return out


def _solve_tower(p, rows):
    out = []
    for key, make, blow, ph, phs in rows:
        cycles = D(blow) / D(make)
        require(cycles > 1 and D(p["target"]) > 1)
        rate = D(p["evap"]) / (cycles - 1)
        saved = rate - D(p["evap"]) / (D(p["target"]) - 1)
        out.append(
            dict(
                id=key,
                cycles=number(cycles, 4),
                lsi=number(D(ph) - D(phs)),
                gpm=number(rate),
                saved=number(saved),
            )
        )
    return out


def _solve_placement(p, rows):
    out = []
    for ref, flag, count in rows:
        require(flag in (p["fit"], p["skip"]) and int(count) >= 0)
        delta = int(count) - int(flag == p["fit"])
        out.append(dict(id=ref, missing=max(0, -delta), extra=max(0, delta)))
    return out + [dict(bijection=all(not (r["missing"] or r["extra"]) for r in out))]


def _solve_rollup(p, rows):
    # Node, parent, quantity per parent, material, scrap %, setup min/lot, run min.
    nodes = {key: fields for key, *fields in rows}
    roots = [key for key, (parent, *_) in nodes.items() if parent == "root"]
    require(len(roots) == 1)
    out = []

    def cost(key):
        _, qty, material, scrap, setup, run = nodes[key]
        children = sum(cost(child) for child, v in nodes.items() if v[0] == key)
        labor = (D(setup) / D(p["lot"]) + D(run)) * D(p["labor"]) / 60
        overhead = D(run) * D(p["machine"]) / 60
        total = children + D(material) * (1 + D(scrap) / 100) + labor + overhead
        out.append(
            dict(
                id=key,
                children=number(children),
                labor=number(labor),
                overhead=number(overhead),
                unit=number(total),
            )
        )
        return total * D(qty)

    cost(roots[0])
    require(len(out) == len(rows))
    return out


def _solve_office(p, rows):
    # Single floor. Method A distributes floor common first, B pools both.
    areas = [D(gross) - D(shaft) for _, gross, shaft in rows]
    require(
        min(areas) > 0
        and sum(D(r[2]) for r in rows) == D(p["shafts"])
        and p["method"] in ("A", "B")
    )
    usable = sum(areas)
    floor = usable + D(p["floor"])
    total = floor + D(p["service"])
    basis = (
        [D(number(a * floor / usable)) for a in areas] if p["method"] == "A" else areas
    )
    out = []
    left = total
    for (key, *_), a, b in zip(rows, areas, basis):
        share = left if len(out) == len(rows) - 1 else D(number(total * b / sum(basis)))
        left -= share
        out.append(dict(id=key, usable=number(a), rentable=number(share)))
    return out + [dict(ru=number(total / usable, 6), total=number(total))]


def _solve_traverse(p, rows):
    # Clockwise azimuth from north, feet. Snap trig noise at cardinal angles.
    legs = []
    for key, bearing, length in rows:
        theta = math.radians(float(bearing))
        legs.append(
            (
                key,
                D(length),
                D(length) * D(str(round(math.sin(theta), 15))),
                D(length) * D(str(round(math.cos(theta), 15))),
            )
        )
    perimeter, dx, dy = [sum(col) for col in list(zip(*legs))[1:]]
    error = (dx * dx + dy * dy).sqrt()
    x = y = area = D(0)
    out = []
    for key, length, dep, lat in legs:
        nx = x + dep - dx * length / perimeter
        ny = y + lat - dy * length / perimeter
        area += x * ny - y * nx
        x, y = nx, ny
        out.append(
            dict(
                id=key,
                lat=number(lat, 5),
                dep=number(dep, 5),
                east=number(D(p["east"]) + x, 5),
                north=number(D(p["north"]) + y, 5),
            )
        )
    return out + [
        dict(
            error=number(error, 6),
            precision=number(perimeter / error, 0) if error else "closed",
            acres=number(abs(area) / 87120, 6),
        )
    ]


def _solve_cycle(p, rows):
    # Ideal gas topping cycle (gamma 1.4, cp 1.005 kJ/kg K), recovered steam work.
    ratio = D(p["pr"]) ** (D(2) / 7)
    hot = D(p["tit"])
    out = []
    for key, ambient, load, steam, drop, aux in rows:
        cold = D(ambient) + D("273.15")
        capacity = D(p["flow"]) * D(load) * D("1.005") / 100000
        fuel = capacity * (hot - cold * ratio)
        gas = capacity * (hot * (1 - 1 / ratio) - cold * (ratio - 1))
        gross = gas + D(steam) * D(drop) / 1000
        net = gross - D(aux)
        require(0 < net < fuel)
        out.append(
            dict(
                id=key,
                gross=number(gross, 4),
                net=number(net, 4),
                eff_pct=number(net * 100 / fuel, 4),
                btu_kwh=number(D("3412.142") * fuel / net),
            )
        )
    return out


def _solve_brick(p, rows):
    out = []
    for key, area, base, bond in rows:
        rate = D({"modular": "6.75", "queen": "5.76", "king": "4.8"}[bond])
        bricks = math.ceil(D(area) * rate * (1 + D(p["waste"]) / 100))
        out.append(
            dict(
                id=key,
                bricks=bricks,
                ties=math.ceil(D(area) * 144 / 256),
                flashing=base,
                weeps=math.ceil(D(base) / 2),
                bags=math.ceil(D(bricks) / D(p["bag"])),
            )
        )
    return out


def _solve_bridge(p, rows):
    # FHWA Bridge Formula Weights, consecutive axle groups in feet and pounds.
    positions = [D(r[1]) for r in rows]
    require(all(b > a for a, b in zip(positions, positions[1:])))
    out = []
    for i, (key, *_) in enumerate(rows):
        for j in range(i, len(rows)):
            n = j - i + 1
            span = positions[j] - positions[i]
            load = sum(D(r[2]) for r in rows[i : j + 1])
            if span <= D(40) / 12:
                cap = 20000
            elif span <= 8:
                cap = 34000
            else:
                cap = 500 * D(number(span * n / (n - 1) + 12 * n + 36, 0))
                if (
                    n == 4
                    and span >= 36
                    and positions[i + 1] - positions[i] <= 8
                    and positions[j] - positions[j - 1] <= 8
                ):
                    cap = max(cap, 68000)
            if n == 1 and i == 0:
                cap = min(cap, D(p["steer"]))
            cap = min(cap, D(p["gross"]), 80000)
            out.append(
                dict(
                    id=key,
                    end=rows[j][0],
                    weight=str(load),
                    limit=str(cap),
                    ok=load <= cap,
                )
            )
    return out


def _solve_margin(p, rows):
    ap = {ref: (D(pay), D(extra)) for _, _, ref, pay, extra in rows}
    require(len(ap) == len(rows))
    out = []
    total = D(0)
    for key, bill, *_ in rows:
        if key not in ap:
            out.append(dict(id=key, missing=True))
            continue
        cost = sum(ap[key])
        fee = D(number(D(bill) * D(p["factor"]) / 100)) + D(
            number(cost * D(p["quick"]) / 100)
        )
        margin = D(bill) - cost - fee
        total += margin
        out.append(
            dict(id=key, cost=number(cost), fees=number(fee), margin=number(margin))
        )
    extra = sorted(set(ap) - {r[0] for r in rows})
    return out + [dict(unmatched=extra, net=None if extra else number(total))]


# Squeglia, Zero Acceptance Number Sampling Plans, fifth edition, Table 1a.
# Zero means full inspection. Columns run from AQL 0.065 through 6.5.
AQL = list(map(D, ".065 .10 .15 .25 .40 .65 1 1.5 2.5 4 6.5".split()))
PLANS = [
    (8, [0, 0, 0, 0, 0, 0, 0, 0, 5, 3, 2]),
    (15, [0, 0, 0, 0, 0, 0, 13, 8, 5, 3, 2]),
    (25, [0, 0, 0, 0, 0, 20, 13, 8, 5, 3, 3]),
    (50, [0, 0, 0, 0, 32, 20, 13, 8, 5, 5, 5]),
    (90, [0, 0, 80, 50, 32, 20, 13, 8, 7, 6, 5]),
    (150, [0, 125, 80, 50, 32, 20, 13, 12, 11, 7, 6]),
    (280, [200, 125, 80, 50, 32, 20, 20, 19, 13, 10, 7]),
    (500, [200, 125, 80, 50, 48, 47, 29, 21, 16, 11, 9]),
    (1200, [200, 125, 80, 75, 73, 47, 34, 27, 19, 15, 11]),
    (3200, [200, 125, 120, 116, 73, 53, 42, 35, 23, 18, 13]),
    (10000, [200, 192, 189, 116, 86, 68, 50, 38, 29, 22, 15]),
    (35000, [300, 294, 189, 135, 108, 77, 60, 46, 35, 29, 15]),
    (150000, [476, 294, 218, 170, 123, 96, 74, 56, 40, 29, 15]),
    (500000, [476, 345, 270, 200, 156, 119, 90, 64, 40, 29, 15]),
    (math.inf, [556, 435, 303, 244, 189, 143, 102, 64, 40, 29, 15]),
]


def _solve_sampling(p, rows):
    require(int(p["accept"]) == 0)
    column = AQL.index(D(p["aql"]))
    out = []
    for key, lot, bad in rows:
        size = int(lot)
        count = next(plan[column] for bound, plan in PLANS if size <= bound)
        n = min(size, count or size)
        require(size > 0 and 0 <= int(bad) <= n)
        out.append(dict(id=key, sample=n, accept=int(bad) == 0))
    return out


def _solve_cabinet(p, rows):
    out = [dict(id=k, span=str(D(w) + D(f)), pulls=int(h)) for k, w, f, h in rows]
    run = sum(D(x["span"]) for x in out)
    gap = D(p["wall"]) - D(p["appliance"]) - run
    return out + [
        dict(
            boxes=sum(D(r[1]) > 0 for r in rows),
            gap=number(gap),
            ok=gap == 0,
            stone=number(run * D(p["depth"]) / 144),
            pulls=sum(x["pulls"] for x in out),
        )
    ]


def _solve_cable(p, rows):
    out = []
    for key, opens, shorts, ua, ir in rows:
        faults = [
            name
            for name, fail in (
                ("open", int(opens) != 0),
                ("short", int(shorts) != 0),
                ("leak", D(ua) > D(p["ua"])),
                ("ir", D(ir) < max(100, D(p["ir"]))),
            )
            if fail
        ]
        out.append(dict(id=key, faults=faults, ok=not faults))
    return out


def _solve_cad(p, rows):
    out = []
    for layer, color, line, orphans in rows:
        valid = bool(re.fullmatch(r"[ASMEPC]-[A-Z0-9]{4}-[A-Z0-9]{4}", layer))
        style = color == p["color"] and line == p["line"]
        out.append(
            dict(
                id=layer,
                name=valid,
                style=style,
                orphans=int(orphans),
                ok=valid and style and int(orphans) == 0,
            )
        )
    return out


SOLVERS = dict(
    zip(
        ROUTES,
        (
            _solve_bids,
            _solve_bim,
            _solve_carbon,
            _solve_basin,
            _solve_sludge,
            _solve_rebates,
            _solve_blower,
            _solve_tower,
            _solve_placement,
            _solve_rollup,
            _solve_office,
            _solve_traverse,
            _solve_cycle,
            _solve_brick,
            _solve_bridge,
            _solve_margin,
            _solve_sampling,
            _solve_cabinet,
            _solve_cable,
            _solve_cad,
        ),
        strict=True,
    )
)


def parse(task, lines):
    cue, pkey, rkey = ROUTES[task]
    title, header, params, records = lines
    require(title == "Task: " + cue and header.startswith("Entity: "))
    entity, stamp = header[8:].split(" | Date: ")
    require(entity and date.fromisoformat(stamp).isoformat() == stamp)
    pairs = [
        part.split("=", 1) for part in params.removeprefix(pkey + ": ").split("; ")
    ]
    rows = [part.split("|") for part in records.removeprefix(rkey + ": ").split("; ")]
    require(
        len(dict(pairs)) == len(pairs) and len({row[0] for row in rows}) == len(rows)
    )
    return entity, stamp, dict(pairs), rows


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def proof(task, doc, result):
    return hashlib.sha256(compact([task, *doc, result]).encode()).hexdigest()[:16]


def _grade_bids(p, r, a):
    return [D(x["total"]) for x in a] == sorted(D(x["total"]) for x in a) and all(
        x["rank"] == i
        and D(x["total"]) == sum(D(x[k]) for k in ("base", "plug", "alternate", "bond"))
        for i, x in enumerate(a, 1)
    )


def _grade_bim(p, r, a):
    return all(
        set(x["missing"]) == set(x["required"]) - set(row[2])
        and x["ok"] == not_missing(x)
        for row, x in zip(r, a)
    )


def not_missing(x):
    return not x["missing"]


def _grade_carbon(p, r, a):
    return all(
        x["eligible"] == (D(row[3]) < D(".70"))
        and D(x["credit"]) == (max(0, D(x["net"])) if x["eligible"] else 0)
        for row, x in zip(r, a)
    )


def _grade_basin(p, r, a):
    depth = sum(D(v) * D(h) / 100 for _, h, v in r)
    return a[-1]["wqv"] == number(depth * D(p["area"]) / 12) and a[-1]["ok"] == (
        depth <= 48 * D(p["k"])
    )


def _grade_sludge(p, r, a):
    return all(
        x["ok"] == (x["heat"] and x["metals"] and D(row[3]) >= 38)
        and x["kg_ha"]
        == number(D(p["prior"]) + D(row[4]) * D(row[5]) / (1000 * D(p["ha"])), 4)
        for row, x in zip(r, a)
    )


def _grade_rebates(p, r, a):
    t = a[-1]
    return D(t["net"]) + sum(D(x["rebate"]) for x in a[:-1]) + D(t["balance"]) == D(
        p["cap"]
    ) and D(t["pending"]) + D(t["unreleased"]) == D(t["balance"])


def _grade_blower(p, r, a):
    return all(
        x["ok"]
        == (60 * D(f) <= D(v) * D(p["ach"]) and 100 * D(d) <= D(c) * D(p["duct"]))
        for (_, f, v, d, c), x in zip(r, a)
    )


def _grade_tower(p, r, a):
    return all(
        x["lsi"] == number(D(ph) - D(s))
        and x["gpm"] == number(D(p["evap"]) * D(m) / (D(b) - D(m)))
        for (_, m, b, ph, s), x in zip(r, a)
    )


def _grade_placement(p, r, a):
    return a[-1]["bijection"] == all(int(n) == int(f == p["fit"]) for _, f, n in r)


def _grade_rollup(p, r, a):
    costs = {x["id"]: D(x["unit"]) for x in a}
    return all(
        abs(
            D(x["children"])
            - sum(costs[k] * D(q) for k, parent, q, *_ in r if parent == x["id"])
        )
        <= D(".005") * (1 + sum(D(q) for _, parent, q, *_ in r if parent == x["id"]))
        for x in a
    )


def _grade_office(p, r, a):
    return (
        sum(D(x["rentable"]) for x in a[:-1])
        == D(a[-1]["total"])
        == sum(D(x[1]) for x in r) - D(p["shafts"]) + D(p["floor"]) + D(p["service"])
    )


def _grade_traverse(p, r, a):
    return (
        D(a[-2]["east"]) == D(p["east"])
        and D(a[-2]["north"]) == D(p["north"])
        and D(a[-1]["acres"]) >= 0
    )


def _grade_cycle(p, r, a):
    return all(
        D(x["gross"]) - D(x["net"]) == D(row[5])
        and abs(D(x["eff_pct"]) * D(x["btu_kwh"]) - D("341214.2"))
        <= D(x["btu_kwh"]) * D(".00005") + D(".5")
        for row, x in zip(r, a)
    )


def _grade_brick(p, r, a):
    return all(
        x["ties"] == math.ceil(D(row[1]) * 9 / 16)
        and x["weeps"] == math.ceil(D(row[2]) / 2)
        and x["bags"] == math.ceil(D(x["bricks"]) / D(p["bag"]))
        for row, x in zip(r, a)
    )


def _grade_bridge(p, r, a):
    return (
        len(a) == len(r) * (len(r) + 1) // 2
        and all(x["ok"] == (D(x["weight"]) <= D(x["limit"])) for x in a)
        and D(a[len(r) - 1]["weight"]) == sum(D(row[2]) for row in r)
    )


def _grade_margin(p, r, a):
    if {x[0] for x in r} != {x[2] for x in r}:
        return a[-1]["net"] is None and bool(a[-1]["unmatched"])
    return D(a[-1]["net"]) + sum(D(x["fees"]) + D(x["cost"]) for x in a[:-1]) == sum(
        D(x[1]) for x in r
    )


def _grade_sampling(p, r, a):
    return all(
        0 < x["sample"] <= int(row[1]) and x["accept"] == (int(row[2]) == 0)
        for row, x in zip(r, a)
    )


def _grade_cabinet(p, r, a):
    return D(a[-1]["gap"]) + sum(D(w) + D(f) for _, w, f, _ in r) + D(
        p["appliance"]
    ) == D(p["wall"]) and a[-1]["pulls"] == sum(int(x[3]) for x in r)


def _grade_cable(p, r, a):
    return all(
        x["ok"]
        == (
            int(o) == int(s) == 0
            and D(leak) <= D(p["ua"])
            and D(i) >= max(100, D(p["ir"]))
        )
        for (_, o, s, leak, i), x in zip(r, a)
    )


def _grade_cad(p, r, a):
    return all(
        x["ok"] == (x["name"] and c == p["color"] and line == p["line"] and int(n) == 0)
        for (_, c, line, n), x in zip(r, a)
    )


GRADERS = dict(
    zip(
        ROUTES,
        (
            _grade_bids,
            _grade_bim,
            _grade_carbon,
            _grade_basin,
            _grade_sludge,
            _grade_rebates,
            _grade_blower,
            _grade_tower,
            _grade_placement,
            _grade_rollup,
            _grade_office,
            _grade_traverse,
            _grade_cycle,
            _grade_brick,
            _grade_bridge,
            _grade_margin,
            _grade_sampling,
            _grade_cabinet,
            _grade_cable,
            _grade_cad,
        ),
        strict=True,
    )
)


def verify(brief, answer):
    lines = brief.splitlines()
    keys = tuple(x.split(":", 1)[0] for x in lines[2:])
    (task,) = [t for t, route in ROUTES.items() if route[1:] == keys]
    doc = parse(task, lines)
    entity, stamp, params, rows = doc
    results = SOLVERS[task](params, rows)
    grounded = {x["id"] for x in results if "id" in x}
    expected_lines = [
        "Entity: " + entity,
        "Date: " + stamp,
        *map(compact, results),
        "proof: " + proof(task, doc, results),
    ]
    if grounded != {x[0] for x in rows} or answer != {
        "task_id": task,
        "lines": expected_lines,
    }:
        raise ValueError("mismatch")
    return task, params, rows, results


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate")
    return obj


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    cli.add_argument("--mode", choices=["runtime", "grade"])
    cli.add_argument("--case", required=True)
    cli.add_argument("--output", required=True)
    args = cli.parse_args()
    phase = args.phase or args.mode
    try:
        if not phase or (args.mode and phase != args.mode):
            raise ValueError("phase")
        case = json.loads(Path(args.case).read_text())
        answer = json.loads(Path(args.output).read_text(), object_pairs_hook=unique)
        task, p, r, a = verify(case["input"], answer)
        if phase == "grade" and (
            answer != case["expected"] or not GRADERS[task](p, r, a)
        ):
            print("FAIL: check the domain totals and exact rendered payload")
            return 1
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        ArithmeticError,
        AttributeError,
    ):
        print(
            "FIX: use the cue table and copy all brief lines verbatim before rendering"
        )
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
