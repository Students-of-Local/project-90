"""Deterministic calculations for compact engineering briefs."""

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
LABELS = {
    label.lower(): (task, i)
    for task, route in ROUTES.items()
    for i, label in enumerate(route)
    if i
}


def normalized(s):
    return " ".join(re.findall("[a-z0-9]+", s.lower()))


CUES = {normalized(s): t for t, r in ROUTES.items() for s in (r[0], t, t[4:])}


class Misroute(ValueError):
    pass


def parse(task, lines):
    require(
        task in ROUTES
        and isinstance(lines, list)
        and 2 <= len(lines) <= 16
        and all(isinstance(x, str) for x in lines)
    )
    raw = "\n".join(lines).replace("\\n", "\n").replace("\\r", "\n")
    require(not re.search(r"<[^>]*>", raw))
    fields = {}
    last = None
    for text in raw.splitlines():
        line = re.sub(r"^\s*(?:[-*•●▪]+\s*|#+\s*)", "", text).strip()
        if not line:
            continue
        match = re.match(r"^([\w ]+?)\s*[:=]\s*(.*)$", line)
        label, value = (
            (match[1].lower().strip(), match[2].strip()) if match else ("", line)
        )
        if label in LABELS:
            owner, index = LABELS[label]
            if owner != task:
                raise Misroute(owner)
            last = index
            fields[index] = value
            continue
        if label == "task" or normalized(line) in CUES:
            owner = CUES.get(normalized(value))
            if owner and owner != task:
                raise Misroute(owner)
            continue
        dated = re.fullmatch(
            r"(.+?)\s*\|\s*(?:(?:release +)?date\s*[:=]\s*)?(\d{4}-\d{2}-\d{2})",
            value,
            re.I,
        )
        if dated:
            fields["entity"], fields["date"] = dated.groups()
        elif label in ("entity", "date", "release date"):
            fields["entity" if label == "entity" else "date"] = value
        elif "|" in line:
            last = 2
            fields[2] = fields.get(2, "").rstrip(";, ") + ";" + line
        elif "=" in line:
            last = 1
            fields[1] = fields.get(1, "").rstrip(";, ") + ";" + line
        elif (
            last
            and fields[last].endswith((";", ","))
            and ":" not in line
            and " " not in line
        ):
            fields[last] += line
    entity = fields["entity"].strip()
    stamp = fields["date"]
    require(entity and date.fromisoformat(stamp).isoformat() == stamp)
    pairs = [
        tuple(x.strip() for x in part.split("=", 1))
        for part in re.split("[;,]", fields[1])
        if part.strip()
    ]
    params = dict(pairs)
    rows = [
        [x.strip() for x in part.split("|")]
        for part in re.split("[;,]", fields[2])
        if part.strip()
    ]
    require(
        params
        and len(params) == len(pairs)
        and rows
        and all(all(r) for r in rows)
        and len({r[0] for r in rows}) == len(rows)
    )
    return entity, stamp, params, rows


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def proof(task, doc, result):
    return hashlib.sha256(compact([task, *doc, result]).encode()).hexdigest()[:16]


def render(card):
    require(set(card) == {"task_id", "lines"})
    task = card["task_id"]
    doc = parse(task, card["lines"])
    result = SOLVERS[task](*doc[2:])
    return dict(
        task_id=task,
        lines=[
            "Entity: " + doc[0],
            "Date: " + doc[1],
            *map(compact, result),
            "proof: " + proof(task, doc, result),
        ],
    )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--input", required=True)
    args = cli.parse_args()
    try:
        print(compact(render(json.loads(Path(args.input).read_text()))))
        return 0
    except Misroute as exc:
        print("FIX: set task_id to " + str(exc))
    except (OSError, ValueError, TypeError, KeyError, IndexError, ArithmeticError):
        print("FIX: copy the brief labels, values and records exactly")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
