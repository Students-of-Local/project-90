"""Standalone source-brief verifier. Only grade reads stored answers."""

import argparse
import hashlib
import json
import math
from datetime import date
from decimal import ROUND_HALF_UP
from decimal import Decimal as D
from pathlib import Path

ROUTES = {
    "mfg-leed-waste-diversion-log": ("waste diversion", "Limits", "Tickets"),
    "mfg-leo-sat-eclipse-momentum": ("orbit eclipse", "Power", "Orbits"),
    "mfg-lien-waiver-draw-reconcile": ("draw waivers", "Cutoff", "Waivers"),
    "mfg-light-curtain-safety-dist": ("curtain distance", "Response", "Stops"),
    "mfg-light-gauge-cfs-stud-qty": ("stud takeoff", "Framing", "Walls"),
    "mfg-liquidated-damages-weather": ("weather damages", "Contract", "Delays"),
    "mfg-lithium-soc30-air-gate": ("battery release", "Voltage", "Cells"),
    "mfg-livestock-trailer-tqa-density": ("trailer density", "Heat", "Decks"),
    "mfg-logging-bmp-waterbar-culvert": ("waterbar spacing", "Runoff", "Trails"),
    "mfg-lopa-sil-pfdavg-risk-check": ("risk layers", "Hazard", "Layers"),
    "mfg-lot-genealogy-trace-graph": ("lot recall", "Recall", "Links"),
    "mfg-loto-isolation-audit-log": ("lockout audit", "Energy", "Locks"),
    "mfg-ltl-linear-foot-rule-check": ("linear freight", "Tariff", "Pallets"),
    "mfg-ltl-nmfc-pcf-density-audit": ("density class", "Rates", "Loads"),
    "mfg-make-vs-buy-crossover-calc": ("make buy", "Tooling", "Quotes"),
    "mfg-mannings-storm-sewer-hgl": ("sewer profile", "Outfall", "Pipes"),
    "mfg-manual-d-duct-friction-size": ("duct sizing", "Static", "Rooms"),
    "mfg-maple-sugarbush-tap-brix86": ("maple yield", "Harvest", "Trees"),
    "mfg-marine-hydrostatics-gm-gz": ("vessel stability", "Hull", "Stations"),
    "mfg-masonry-prism-mortar-psi-qa": ("prism strength", "Design", "Breaks"),
}


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def q(x):
    return str(D(str(x)).quantize(D("0.0001"), rounding=ROUND_HALF_UP))


def require(condition):
    if not condition:
        raise ValueError("check field values and record layout")


def num(x):
    v = D(x)
    require(v.is_finite() and abs(v) <= 10**12 and v.as_tuple().exponent >= -12)
    return v


def _solve_waste(day, rows, low, high):
    recycled = landfill = D(0)
    for _, kind, weight in rows:
        require(
            kind in ("concrete", "metal", "wood", "cardboard", "landfill")
            and num(weight) >= 0
        )
        if kind == "landfill":
            landfill += num(weight)
        else:
            recycled += num(weight)
    pct = 100 * recycled / (recycled + landfill)
    return dict(
        recycled=str(recycled),
        landfill=str(landfill),
        percent=q(pct),
        aboveLow=pct > num(low),
        aboveHigh=pct > num(high),
    )


def _solve_orbit(day, rows, watts, torqueNm):
    out = {}
    for key, h, inc, beta in rows:
        r = 6378.137 + float(num(h))
        require(r > 6378.137 and 0 <= num(inc) <= 180 and abs(num(beta)) <= 90)
        period = 2 * math.pi * math.sqrt(r**3 / 398600.4418)
        # Signed beta already incorporates orbital plane orientation.
        ratio = math.sqrt(1 - (6378.137 / r) ** 2) / math.cos(math.radians(float(beta)))
        shadow = math.acos(min(1, ratio)) / math.pi
        out[key] = dict(
            seconds=q(period),
            shadow=q(shadow),
            avgW=q(float(num(watts)) * (1 - shadow)),
            Nms=q(float(num(torqueNm)) * period),
        )
    return out


def _solve_waiver(day, rows, prior, draw, priorDate):
    terms = {
        "C": (int(prior) + int(draw), day),
        "U": (int(prior), date.fromisoformat(priorDate)),
    }
    require(terms["U"][1] <= day)
    bad = [i for i, t, a, d in rows if (int(a), date.fromisoformat(d)) != terms[t]]
    return dict(
        cumulative=terms["C"][0],
        exceptions=bad,
        release=not bad and {r[1] for r in rows} == set(terms),
    )


def _solve_curtain(day, rows, control, sensor, speed):
    result = {}
    for i, stop, res, mount in rows:
        require(
            0 < num(res) <= 40
            and min(map(num, [stop, control, sensor])) >= 0
            and num(speed) > 0
        )
        depth = max(0, 8 * (num(res) - 14))
        distance = num(speed) * (num(stop) + num(control) + num(sensor)) / 1000 + depth
        result[i] = dict(
            depth=str(depth), requiredMM=str(distance), meets=num(mount) >= distance
        )
    return result


def _solve_studs(day, rows, spacing, box):
    # Both end studs, one bridging run per interior four-foot level, four screws per stud.
    require(spacing in ("16", "24") and int(box) > 0)
    counts = dict.fromkeys(["16", "18", "20"], 0)
    track = crc = 0
    for _, length, height, gauge in rows:
        counts[gauge] += math.ceil(num(length) * 12 / int(spacing)) + 1
        track += int(length)
        crc += int(length) * (math.ceil(num(height) / 4) - 1)
    screws = 4 * sum(counts.values())
    return dict(
        studs=counts,
        top=track,
        bottom=track,
        bridge=crc,
        screws=screws,
        boxes=math.ceil(D(screws) / int(box)),
    )


def _solve_weather(day, rows, due, daily):
    days = dict.fromkeys(["change", "rain", "normal"], 0)
    for _, kind, count in rows:
        days[kind] += int(count)
    over = max(0, (day - date.fromisoformat(due)).days)
    excuse = days["change"] + max(0, days["rain"] - days["normal"])
    net = max(0, over - excuse)
    return dict(overrun=over, excused=excuse, net=net, cents=net * int(daily))


def _solve_cells(day, rows, min, max):
    require(num(min) <= num(max))
    bad = [
        i
        for i, soc, v in rows
        if not (0 <= num(soc) <= 30 and num(min) <= num(v) <= num(max))
    ]
    return dict(hold=bad, un3480QC="hold" if bad else "release")


def _solve_decks(day, rows, thi, split):
    heat = "emergency" if num(thi) >= 84 else "danger" if num(thi) >= 79 else "normal"
    out = {}
    for i, lb, head, area, light, heavy in rows:
        required = num(heavy if num(lb) >= num(split) else light)
        space = num(area) / int(head)
        out[i] = dict(
            space=q(space),
            minimum=str(required),
            board=heat == "normal" and space >= required,
        )
    return dict(heat=heat, decks=out)


def _solve_trails(day, rows, velocity, breakPct):
    # Project spacing table and full circular area at supplied design velocity.
    out = {}
    for i, slope, gap, flow, gentle, steep in rows:
        limit = num(steep if num(slope) >= num(breakPct) else gentle)
        diameter = 24 * math.sqrt(float(num(flow) / num(velocity)) / math.pi)
        out[i] = dict(
            limit=str(limit), gapOK=num(gap) <= limit, minInches=math.ceil(diameter)
        )
    return out


def _solve_risk(day, rows, freq, target):
    # Credit one protection layer per common-cause group, conservatively using worst PFD.
    groups = {}
    for _, group, p in rows:
        require(0 < num(p) <= 1)
        groups[group] = max(groups.get(group, 0), num(p))
    residual = num(freq) * math.prod(groups.values())
    require(residual > 0 and num(target) > 0)
    sil = next((k for k in range(5) if residual <= num(target) * 10**k), None)
    return dict(
        independent=len(groups) == len(rows),
        risk=str(residual),
        meets=residual <= num(target),
        sil=sil,
        exceedsSIL4=sil is None,
    )


def _solve_trace(day, rows, lot, serial):
    edges = {(a, b) for _, a, b in rows}
    require(not ({a for a, b in edges} & {b for a, b in edges}))
    return dict(
        impacted=sorted({b for a, b in edges if a == lot}),
        sources=sorted({a for a, b in edges if b == serial}),
    )


def _solve_locks(day, rows, need, days):
    require(0 < int(days) <= 365)
    missing = sorted(set(need) - {r[0] for r in rows})
    bad = [
        i
        for i, lock, step, age in rows
        if "none" in (lock, step) or not 0 <= int(age) <= int(days)
    ]
    return dict(missing=missing, defects=bad, current=not (missing or bad))


def _solve_freight(day, rows, feet, cube, minimum, base):
    # Tender declares one nonstackable pallet per longitudinal position.
    length = sum(num(length_in) for _, length_in, w, h in rows) / 12
    volume = sum(num(length_in) * num(w) * num(h) for _, length_in, w, h in rows) / 1728
    trigger = length >= num(feet) or volume >= num(cube)
    return dict(
        feet=q(length),
        cube=q(volume),
        trigger=trigger,
        cents=max(int(base), int(minimum)) if trigger else int(base),
    )


def _solve_density(day, rows, quote, bill):
    # Eleven project tariff bands. Do not substitute a different tariff edition.
    bands = [
        (50, 50),
        (30, 60),
        (D("22.5"), 65),
        (15, 70),
        (12, 85),
        (10, 92.5),
        (8, 100),
        (6, 125),
        (4, 175),
        (1, 250),
        (0, 500),
    ]
    out = {}
    for i, length_in, w, h, lb, billed in rows:
        pcf = num(lb) * 1728 / (num(length_in) * num(w) * num(h))
        cls = next(c for floor, c in bands if pcf >= floor)
        out[i] = dict(pcf=q(pcf), rated=cls, reclass=num(billed) != cls)
    return dict(loads=out, deltaCents=int(bill) - int(quote))


def _solve_buy(day, rows, fixed, unit):
    out = {}
    for i, lo, hi, price, freight in rows:
        saving = int(price) + int(freight) - int(unit)
        require(0 < int(lo) <= int(hi) and int(fixed) >= 0)
        first = (
            max(int(lo), -(-int(fixed) // saving))
            if saving > 0
            else int(lo)
            if saving == int(fixed) == 0
            else None
        )
        if first and first > int(hi):
            first = None
        out[i] = dict(
            saving=saving,
            firstMake=first,
            equal=first is not None and first * saving == int(fixed),
            endDelta=int(fixed) - int(hi) * saving,
        )
    return out


def _solve_sewer(day, rows, rough, stage):
    # Parent-first tree. Inverts are downstream elevations. Use normal depth
    # unless controlled by a downstream stage (full-pipe friction approximation).
    levels = {"out": float(num(stage))}
    result = {}
    for i, parent, d, s, z, length, flow in rows:
        d, s, z, length, flow = map(lambda v: float(num(v)), (d, s, z, length, flow))
        require(min(d, s, length, flow, float(num(rough))) > 0 and i != "out")
        velocity = 1.486 / float(rough) * (d / 4) ** (2 / 3) * math.sqrt(s)
        full = velocity * math.pi * d * d / 4
        lo, hi = 0.0, 2 * math.pi
        for _ in range(60):
            angle = (lo + hi) / 2
            segment = angle - math.sin(angle)
            if full * segment / (2 * math.pi) * (segment / angle) ** (2 / 3) < flow:
                lo = angle
            else:
                hi = angle
        ratio = 1.0 if flow >= full else (1 - math.cos(hi / 2)) / 2
        levels[i] = max(
            z + s * length + d * ratio, levels[parent] + s * length * (flow / full) ** 2
        )
        result[i] = dict(
            full=q(full),
            fps=q(velocity),
            velocityOK=2 <= velocity <= 10,
            depthRatio=q(ratio),
            hgl=q(levels[i]),
            over=flow > full,
        )
    return result


def _solve_duct(day, rows, asp, trunk, main, branch):
    tel = num(trunk) + max(num(run) + num(fittings) for _, cfm, run, fittings in rows)
    rate = 100 * num(asp) / tel

    def size(cfm, cap):
        for inches in range(3, 73):
            velocity = 576 * cfm / (math.pi * inches**2)
            friction = 0.109136 * cfm**1.9 / inches**5.02
            if velocity <= float(cap) and friction <= float(rate):
                return inches
        raise ValueError("duct outside sizing range")

    flows = {i: int(c) for i, c, _, _ in rows}
    return dict(
        tel=str(tel),
        rate=q(rate),
        trunk=size(sum(flows.values()), main),
        branches={i: size(c, branch) for i, c in flows.items()},
    )


def _solve_maple(day, rows, brix, goal):
    limits = {i: int(num(dbh) >= 10) + int(num(dbh) >= 18) for i, dbh, _, _ in rows}
    bad = [i for i, _, t, _ in rows if not 0 <= int(t) <= limits[i]]
    sap = sum(num(gal) for _, _, _, gal in rows)
    syrup = sap * num(brix) / 86
    return dict(
        limits=limits,
        violations=bad,
        sap=str(sap),
        ratio=q(86 / num(brix)),
        syrup=q(syrup),
        goalMet=syrup >= num(goal),
    )


def _solve_hull(day, rows, step, kg, kb, fsm, minGM):
    require(len(rows) >= 3 and len(rows) % 2 == 1)

    def integrate(values):
        return (
            num(step)
            * (
                values[0]
                + values[-1]
                + 4 * sum(values[1:-1:2])
                + 2 * sum(values[2:-1:2])
            )
            / 3
        )

    widths = [num(w) for _, w, a in rows]
    volume = integrate([num(a) for _, w, a in rows])
    inertia = integrate([w**3 / 12 for w in widths])
    mass = volume * D("1.025")
    bm = inertia / volume
    correction = num(fsm) / mass
    gm = num(kb) + bm - num(kg) - correction
    return dict(
        area=q(integrate(widths)),
        inertia=q(inertia),
        volume=q(volume),
        tonnes=q(mass),
        bm=q(bm),
        fsc=q(correction),
        gm=q(gm),
        above=gm > num(minGM),
    )


def _solve_prism(day, rows, fm, mortar):
    # C1314-20 prism factors with linear interpolation.
    table = list(
        zip(
            map(D, "1.3 1.5 2 2.5 3 4 5".split()),
            map(D, ".75 .86 1 1.04 1.07 1.15 1.22".split()),
        )
    )
    strengths = {}
    for i, ratio, psi, cube in rows:
        x = num(ratio)
        require(D("1.3") <= x <= 5)
        factor = next(
            a + (x - lower) * (b - a) / (h - lower)
            for (lower, a), (h, b) in zip(table, table[1:])
            if lower <= x <= h
        )
        strengths[i] = num(psi) * factor
    mean = sum(strengths.values()) / len(rows)
    return dict(
        corrected={i: q(v) for i, v in strengths.items()},
        mean=q(mean),
        passes=mean >= num(fm),
        lowCubes=[i for i, _, _, cube in rows if num(cube) < num(mortar)],
    )


SOLVERS = dict(
    zip(
        ROUTES,
        [
            _solve_waste,
            _solve_orbit,
            _solve_waiver,
            _solve_curtain,
            _solve_studs,
            _solve_weather,
            _solve_cells,
            _solve_decks,
            _solve_trails,
            _solve_risk,
            _solve_trace,
            _solve_locks,
            _solve_freight,
            _solve_density,
            _solve_buy,
            _solve_sewer,
            _solve_duct,
            _solve_maple,
            _solve_hull,
            _solve_prism,
        ],
    )
)


def _grade_waste(a, p, r, d):
    return D(a["landfill"]) + D(a["recycled"]) == sum(D(w) for _, _, w in r)


def _grade_orbit(a, p, r, d):
    return all(
        0 <= D(v["shadow"]) <= D(".5")
        and abs(D(v["seconds"]) * D(p["torqueNm"]) - D(v["Nms"])) < D(".001")
        for v in a.values()
    )


def _grade_waiver(a, p, r, d):
    return a["cumulative"] == int(p["prior"]) + int(p["draw"]) and not (
        a["release"] and a["exceptions"]
    )


def _grade_curtain(a, p, r, d):
    return all(a[i]["meets"] == (D(m) >= D(a[i]["requiredMM"])) for i, _, _, m in r)


def _grade_studs(a, p, r, d):
    return a["top"] == a["bottom"] == sum(int(x[1]) for x in r) and a[
        "boxes"
    ] == math.ceil(D(a["screws"]) / int(p["box"]))


def _grade_weather(a, p, r, d):
    return a["net"] == max(0, a["overrun"] - a["excused"]) and a["cents"] == a[
        "net"
    ] * int(p["daily"])


def _grade_cells(a, p, r, d):
    return (a["un3480QC"] == "release") == all(
        0 <= D(s) <= 30 and D(p["min"]) <= D(v) <= D(p["max"]) for _, s, v in r
    )


def _grade_decks(a, p, r, d):
    return all(
        a["decks"][i]["board"]
        == (D(p["thi"]) < 79 and D(area) >= int(head) * D(a["decks"][i]["minimum"]))
        for i, _, head, area, _, _ in r
    )


def _grade_trails(a, p, r, d):
    return all(
        a[i]["gapOK"] == (D(gap) <= D(a[i]["limit"]))
        and a[i]["minInches"] ** 2 * math.pi * float(p["velocity"]) >= 576 * float(flow)
        for i, _, gap, flow, _, _ in r
    )


def _grade_risk(a, p, r, d):
    risk, target, k = D(a["risk"]), D(p["target"]), a["sil"]
    return a["independent"] == (len({x[1] for x in r}) == len(r)) and (
        risk > target * 10000
        if k is None
        else risk <= target * 10**k and (k == 0 or risk > target * 10 ** (k - 1))
    )


def _grade_trace(a, p, r, d):
    return set(a["impacted"]) == {y for _, x, y in r if x == p["lot"]} and set(
        a["sources"]
    ) == {x for _, x, y in r if y == p["serial"]}


def _grade_locks(a, p, r, d):
    return a["current"] == (
        set(p["need"]) <= {x[0] for x in r}
        and all(
            "none" not in (lock, s) and 0 <= int(age) <= int(p["days"])
            for _, lock, s, age in r
        )
    )


def _grade_freight(a, p, r, d):
    return a["cents"] == max(
        int(p["base"]), int(p["minimum"]) if a["trigger"] else int(p["base"])
    )


def _grade_density(a, p, r, d):
    return a["deltaCents"] == int(p["bill"]) - int(p["quote"]) and all(
        a["loads"][i]["pcf"] == q(D(lb) * 1728 / (D(length_in) * D(w) * D(h)))
        for i, length_in, w, h, lb, _ in r
    )


def _grade_buy(a, p, r, d):
    for i, lo, hi, price, fee in r:
        n = a[i]["firstMake"]
        saving = int(price) + int(fee) - int(p["unit"])
        if n is None:
            if max(int(lo) * saving, int(hi) * saving) >= int(p["fixed"]):
                return False
        elif not (
            int(lo) <= n <= int(hi)
            and n * saving >= int(p["fixed"])
            and (n == int(lo) or (n - 1) * saving < int(p["fixed"]))
        ):
            return False
    return True


def _grade_sewer(a, p, r, d):
    return all(
        0 <= D(a[i]["depthRatio"]) <= 1
        and D(a[i]["hgl"])
        >= (D(p["stage"]) - D(".0001") if parent == "out" else D(a[parent]["hgl"]))
        for i, parent, *_ in r
    )


def _grade_duct(a, p, r, d):
    return a["rate"] == q(100 * D(p["asp"]) / D(a["tel"])) and all(
        576 * int(c) <= math.pi * a["branches"][i] ** 2 * float(p["branch"])
        for i, c, _, _ in r
    )


def _grade_maple(a, p, r, d):
    return a["syrup"] == q(sum(D(x[3]) for x in r) * D(p["brix"]) / 86) and all(
        0 <= v <= 2 for v in a["limits"].values()
    )


def _grade_hull(a, p, r, d):
    return abs(D(a["gm"]) + D(p["kg"]) + D(a["fsc"]) - D(p["kb"]) - D(a["bm"])) <= D(
        ".0002"
    )


def _grade_prism(a, p, r, d):
    return abs(D(a["mean"]) - sum(map(D, a["corrected"].values())) / len(r)) <= D(
        ".0001"
    ) and a["lowCubes"] == [i for i, _, _, v in r if D(v) < D(p["mortar"])]


GRADERS = dict(
    zip(
        ROUTES,
        [
            _grade_waste,
            _grade_orbit,
            _grade_waiver,
            _grade_curtain,
            _grade_studs,
            _grade_weather,
            _grade_cells,
            _grade_decks,
            _grade_trails,
            _grade_risk,
            _grade_trace,
            _grade_locks,
            _grade_freight,
            _grade_density,
            _grade_buy,
            _grade_sewer,
            _grade_duct,
            _grade_maple,
            _grade_hull,
            _grade_prism,
        ],
    )
)


def rebuild(brief):
    cue, header, settings, data = brief.splitlines()
    (task,) = [
        t
        for t, (c, k, v) in ROUTES.items()
        if (cue, settings.partition(":")[0], data.partition(":")[0])
        == ("Task: " + c, k, v)
    ]
    name, stamp = header.split(" | Date: ")
    require(name.startswith("Entity: "))
    entity = name[8:]
    day = date.fromisoformat(stamp)
    args = dict(item.split("=") for item in settings.split(": ", 1)[1].split("; "))
    rows = [item.split("|") for item in data.split(": ", 1)[1].split("; ")]
    require(len({x[0] for x in rows}) == len(rows))
    result = SOLVERS[task](day, rows, **args)
    lines = [
        "entity=" + entity,
        "date=" + stamp,
        "params=" + compact(args),
        "records=" + compact(rows),
        "result=" + compact(result),
    ]
    proof = hashlib.sha256(compact([task, lines]).encode()).hexdigest()[:16]
    return (task, entity, day, args, rows), dict(
        task_id=task, lines=lines + ["proof=" + proof]
    )


def check_runtime(brief, output):
    try:
        _, answer = rebuild(brief)
        if output.strip() == compact(answer):
            return []
    except Exception:
        pass
    return [
        "FIX: match the cue and copy the entity, date, parameters and every complete record exactly"
    ]


def check_grade(case, output):
    issues = check_runtime(case["input"], output)
    if issues:
        return issues
    (task, _, day, params, rows), answer = rebuild(case["input"])
    result = json.loads(answer["lines"][4].partition("=")[2])
    if compact(case["expected"]) != compact(
        dict(
            task_id=task,
            entity=answer["lines"][0][7:],
            date=day.isoformat(),
            result=result,
            proof=answer["lines"][-1][6:],
        )
    ) or not GRADERS[task](result, params, rows, day):
        return ["FAIL: expected payload or domain reconciliation failed"]
    return []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        case = json.loads(Path(args.case).read_text())
        output = Path(args.output).read_text()
        mode = args.phase or args.mode
        if mode == "runtime":
            issues = check_runtime(case["input"], output)
        elif mode == "grade":
            issues = check_grade(case, output)
        else:
            issues = ["FIX: select runtime or grade"]
    except Exception:
        issues = ["FIX: supply a valid brief and rendered card"]
    print("\n".join(issues) if issues else "PASS")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
