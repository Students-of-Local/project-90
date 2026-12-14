"""Standalone input recomputation and domain grading for the stdlib sandbox."""

import argparse
import hashlib
import json
import math
import re
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP, ROUND_CEILING
from pathlib import Path

ROUTES = {
    "mfg-public-lands-grazing-aum-bill": ("grazing allotment bill", "Lease", "Herds"),
    "mfg-pump-affinity-npsh-margin": ("pump suction margin", "Drive", "Pumps"),
    "mfg-pv-dc-ac-clipping-yield": ("solar clipping yield", "Array", "Hours"),
    "mfg-r2v3-ewaste-downstream-mass": ("ewaste downstream mass", "Inbound", "Lots"),
    "mfg-radiant-pex-loop-manifold": ("radiant loop balance", "Heating", "Rooms"),
    "mfg-radon-ssd-mitigation-log-qa": ("radon monitor mean", "Closure", "Readings"),
    "mfg-ras-aquaculture-tan-biofilter": (
        "biofilter oxygen demand",
        "Culture",
        "Tanks",
    ),
    "mfg-rational-stormwater-runoff": ("storm runoff tiers", "Storm", "Basins"),
    "mfg-rbd-series-parallel-avail": ("network availability", "Topology", "Blocks"),
    "mfg-rcra-hazwaste-90day-clock": ("waste drum clock", "Generator", "Drums"),
    "mfg-rebar-bar-schedule-tonnage": ("rebar mill tonnage", "Splice", "Bars"),
    "mfg-reefer-setpoint-return-air": ("reefer defrost audit", "Cooling", "Intervals"),
    "mfg-reflow-jstd020-profile-qa": ("reflow temperature profile", "Oven", "Samples"),
    "mfg-reforestation-survival-replant": (
        "seedling replant order",
        "Stocking",
        "Plots",
    ),
    "mfg-reineke-sdi-stand-thinning": ("stand density thinning", "Density", "Stands"),
    "mfg-relay-tcc-cti-coordination": ("relay coordination check", "Pickup", "Faults"),
    "mfg-remediation-soil-grid-tonnage": (
        "soil haul reconciliation",
        "Excavation",
        "Cells",
    ),
    "mfg-retaining-wall-geogrid-qty": ("wall material takeoff", "Units", "Sections"),
    "mfg-retaining-wall-sliding-ot-sf": ("wall stability factors", "Backfill", "Walls"),
    "mfg-rfi-aging-cost-impact-log": ("rfi response aging", "Contract", "Requests"),
}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def number(x):
    if not re.fullmatch(r"-?\d{1,12}(?:\.\d{1,10})?", x):
        raise ValueError
    return D(x)


def ceil(x):
    return int(x.to_integral_value(rounding=ROUND_CEILING))


def rounded(x, unit="0.000001"):
    return format(x.quantize(D(unit), rounding=ROUND_HALF_UP), "f")


def parse(lines, task):
    cue, pk, rk = ROUTES[task]
    header, stamp, settings, records = lines
    if header != "Task: " + cue or not stamp.startswith("Entity: "):
        raise ValueError
    name, when = stamp[8:].split(" | Date: ")
    pairs = settings.removeprefix(pk + ": ").split("; ")
    params = dict(pair.split("=", 1) for pair in pairs)
    rows = {}
    for record in records.removeprefix(rk + ": ").split("; "):
        key, *values = record.split("|")
        if key in rows or not values:
            raise ValueError
        rows[key] = values
    return name, date.fromisoformat(when), params, rows


def _solve_grazing(p, r, day):
    animal_days = sum(number(h) * number(f) * number(days) for h, f, days in r.values())
    aum = animal_days / D("30.416")
    return dict(
        animal_days=animal_days,
        aum=aum,
        over=animal_days > number(p["cap"]) * D("30.416"),
        fee_cents=rounded(aum * number(p["cents"]), "1"),
    )


def _solve_pump(p, r, day):
    ratio = number(p["speed"]) * number(p["trim"])
    out = {}
    for key, row in r.items():
        q, h, bhp, available, required = map(number, row)
        margin = available - D("1.1") * required * ratio**2
        out[key] = [q * ratio, h * ratio**2, bhp * ratio**3, margin, margin >= 0]
    return dict(flow_head_bhp_margin_ok=out)


def _solve_solar(p, r, day):
    out = {}
    total = lost = D(0)
    for key, row in r.items():
        poa, ambient = map(number, row)
        cell = ambient + (number(p["noct"]) - 20) * poa / 800
        dc = max(
            D(0),
            number(p["kw"])
            * poa
            / 1000
            * (1 - D(".004") * (cell - 25))
            * (1 - number(p["loss"]) / 100),
        )
        ac = min(dc, number(p["dcmax"]), number(p["acmax"]))
        total += ac
        lost += dc - ac
        out[key] = [cell, ac / 1000, dc - ac]
    return dict(cell_mwh_clip=out, mwh=total / 1000, clip_kwh=lost)


def _solve_ewaste(p, r, day):
    balance = {k: number(v) for k, v in p.items()}
    uncertified = []
    for key, (material, lbs, cert) in r.items():
        if cert != "1":
            uncertified.append(key)
        else:
            balance[material] -= number(lbs)
    return dict(
        unmatched_lb=balance,
        uncertified=uncertified,
        tied=not any(balance.values()) and not uncertified,
    )


def _solve_radiant(p, r, day):
    rooms = {}
    for key, row in r.items():
        area, load = map(number, row)
        length = area * 12 / number(p["spacing"])
        n = ceil(length / 300)
        rooms[key] = [n, length / n, load / (500 * number(p["dt"]) * n)]
    return dict(ports=sum(v[0] for v in rooms.values()), loops_ft_gpm=rooms)


def _solve_radon(p, r, day):
    skip = int(p["delay"])
    left = int(p["window"])
    if skip < 12 or left != 48:
        raise ValueError
    total = D(0)
    for hours, reading in r.values():
        h = int(hours)
        ignored = min(skip, h)
        skip -= ignored
        used = min(left, h - ignored)
        total += used * number(reading)
        left -= used
    if left:
        raise ValueError
    mean = total / 48
    return dict(sum_hours_pci=total, mean=mean, under4=mean < 4, under2=mean < 2)


def _solve_biofilter(p, r, day):
    feed = sum(number(f) for f, _ in r.values())
    tan = sum(
        number(f) * 1000 * number(protein) / 100 * D(".092")
        for f, protein in r.values()
    )
    return dict(
        feed_kg=feed,
        tan_g=tan,
        media_m2=tan / number(p["vtr"]),
        lox_kg=feed * number(p["oxygen"]),
    )


def _solve_storm(p, r, day):
    area = sum(number(a) for a, c in r.values())
    weighted = sum(number(a) * number(c) for a, c in r.values())
    intensity = [
        number(a) / (number(p["tc"]) + number(p["offset"]))
        for a in p["tiers"].split(",")
    ]
    return dict(
        acres=area,
        c_avg=weighted / area,
        intensity=intensity,
        cfs=[i * weighted for i in intensity],
    )


def _solve_network(p, r, day):
    # Series chain of independent groups. Each group uses its own success threshold.
    groups = {}
    for (key, row), mode in zip(r.items(), p["expr"], strict=True):
        k = {"S": len(row), "P": 1, "K": int(p["k"])}[mode]
        if not 1 <= k <= len(row):
            raise ValueError
        dist = [D(1)]
        for a in map(number, row):
            if not 0 <= a <= 1:
                raise ValueError
            dist = [x * (1 - a) + y * a for x, y in zip(dist + [0], [0] + dist)]
        groups[key] = sum(dist[k:])
    return dict(groups=groups, availability=math.prod(groups.values()))


def _solve_waste(p, r, day):
    # Non-acute monthly mass. Check code syntax and D001 through D043 range.
    kg = number(p["kg"])
    tier, limit = (
        ("VSQG", None) if kg <= 100 else ("SQG", 180) if kg < 1000 else ("LQG", 90)
    )
    flags = {}
    for key, (code, age) in r.items():
        valid = bool(re.fullmatch("[DFKU][0-9]{3}", code)) and 0 < int(code[1:]) <= (
            43 if code[0] == "D" else 999
        )
        remaining = None if limit is None else limit - int(age)
        flags[key] = [
            valid,
            remaining,
            "none"
            if remaining is None
            else "late"
            if remaining < 0
            else "due"
            if remaining <= int(p["warn"])
            else "ok",
        ]
    return dict(tier=tier, limit=limit, code_days_status=flags)


def _solve_rebar(p, r, day):
    sizes = "3 4 5 6 7 8 9 10 11".split()
    diameters = ".375 .5 .625 .75 .875 1 1.128 1.27 1.41".split()
    weights = ".376 .668 1.043 1.502 2.044 2.67 3.4 4.303 5.313".split()
    pounds = {}
    for key, (size, count, feet, hook, laps) in r.items():
        i = sizes.index(size)
        db = D(diameters[i])
        # Straight schedule length includes bend arc, excludes tail and laps.
        tail = {"0": 0, "90": 12 * db, "180": max(4 * db, D("2.5"))}[hook]
        inches = number(feet) * 12 + tail + int(laps) * db * number(p["lapdb"])
        pounds[key] = int(count) * inches * D(weights[i]) / 12
    return dict(lb=pounds, tons=sum(pounds.values()) / number(p["scale"]))


def _solve_reefer(p, r, day):
    out = {}
    elapsed = drift = 0
    for key, (minutes, supply, ret, defrost, fuel) in r.items():
        elapsed = elapsed + int(minutes) if defrost == "1" else 0
        warm = abs(number(ret) - number(p["set"])) > number(p["band"])
        drift = drift + int(minutes) if warm else 0
        out[key] = [
            number(ret) - number(supply),
            "defrost" if 0 < elapsed <= 30 else "drift" if drift > 30 else "normal",
            number(fuel) < 20,
        ]
        if 0 < elapsed <= 30:
            drift = 0
    return dict(delta_state_low=out)


def _solve_reflow(p, r, day):
    points = [tuple(map(number, v)) for v in r.values()]
    slopes = []
    soak = tal = D(0)
    for (t, a), (u, b) in zip(points, points[1:]):
        if u <= t:
            raise ValueError
        slopes.append((b - a) / (u - t))
        lo, hi = sorted([a, b])
        if a == b:
            soak += (u - t) * int(number(p["low"]) <= a <= number(p["high"]))
            tal += (u - t) * int(a > 217)
        else:
            soak += (
                (u - t)
                * max(0, min(hi, number(p["high"])) - max(lo, number(p["low"])))
                / (hi - lo)
            )
            tal += (u - t) * max(0, hi - max(lo, 217)) / (hi - lo)
    peak = max(y for x, y in points)
    return dict(slopes=slopes, soak_s=soak, tal_s=tal, peak=peak, ok=235 <= peak <= 250)


def _solve_seedling(p, r, day):
    tpa = D(43560) / (number(p["row"]) * number(p["gap"]))
    survival = {
        k: 100 * number(live) / number(planted) for k, (planted, live) in r.items()
    }
    deficit = sum(
        max(0, ceil(number(a) * number(p["floor"]) / 100) - int(b))
        for a, b in r.values()
    )
    return dict(
        tpa=tpa,
        survival=survival,
        short=deficit,
        trays=ceil(D(deficit) / number(p["tray"])),
    )


def _solve_stand(p, r, day):
    out = {}
    for key, row in r.items():
        trees, ba = map(number, row)
        dq = (ba / (D(".005454") * trees)).sqrt()
        factor = (dq / 10) ** D("1.605")
        sdi = trees * factor
        keep = min(
            int(trees), int(number(p["max"]) * number(p["target"]) / 100 / factor)
        )
        out[key] = [dq, sdi, 100 * sdi / number(p["max"]), keep, int(trees) - keep]
    return dict(dq_sdi_percent_keep_cut=out)


def _solve_relay(p, r, day):
    curves = {
        "M": (".0515", ".114", ".02"),
        "V": ("19.61", ".491", "2"),
        "E": ("28.2", ".1217", "2"),
    }
    out = {}
    for key, (curve, amps) in r.items():
        a, b, e = map(D, curves[curve])
        times = []
        for pickup, dial in (("up", "ud"), ("down", "dd")):
            multiple = number(amps) / number(p[pickup])
            if multiple <= 1:
                raise ValueError
            times.append(number(p[dial]) * (a / (multiple**e - 1) + b))
        cti = times[0] - times[1]
        out[key] = times + [cti, cti >= D(".3")]
    return dict(up_down_cti_ok=out)


def _solve_soil(p, r, day):
    cells = {}
    for key, (kind, area, depth, ticket) in r.items():
        ft3 = number(area) * number(depth)
        tons = ft3 * number(p["pcf"]) / number(p["ton"])
        cells[key] = [kind, ft3 / 27, tons, number(ticket) - tons]
    return dict(class_cy_tons_delta=cells, tied=all(x[3] == 0 for x in cells.values()))


def _solve_material(p, r, day):
    sections = {}
    for key, row in r.items():
        length, height = map(number, row)
        courses = ceil(height * 12 / number(p["rise"]))
        caps = ceil(length * 12 / number(p["width"]))
        layers = (courses - 1) // int(p["step"])
        embed = max(D(4), D(".6") * height)
        # One foot of drainage stone behind the face.
        sections[key] = [
            courses,
            courses * caps,
            caps,
            layers,
            embed,
            length * layers,
            embed * length * layers,
            length,
            length * height * number(p["gravel"]) / 2000,
        ]
    return dict(courses_blocks_caps_layers_embed_gridlf_gridsf_pipe_tons=sections)


def _solve_stability(p, r, day):
    # Vertical smooth wall, level fill, stem centered at B/4 and soil on rear half.
    sine = D(str(math.sin(math.radians(float(number(p["phi"]))))))
    ka = (1 - sine) / (1 + sine)
    gamma = number(p["gamma"])
    out = {}
    for key, row in r.items():
        h, b, wall, depth = map(number, row)
        active = ka * gamma * h * h / 2
        passive = gamma * depth * depth / (2 * ka)
        soil = gamma * h * b / 2
        weight = wall + soil
        resist = wall * b / 4 + soil * 3 * b / 4 + passive * depth / 3
        overturn = active * h / 3
        slide = (number(p["mu"]) * weight + passive) / active
        fs = resist / overturn
        eccentricity = abs(b / 2 - (resist - overturn) / weight)
        middle = eccentricity <= b / 6
        contact = b / 2 - eccentricity
        q = (
            weight / b * (1 + 6 * eccentricity / b)
            if middle
            else 2 * weight / (3 * contact)
            if contact > 0
            else None
        )
        out[key] = [
            active,
            passive,
            resist,
            overturn,
            slide,
            fs,
            middle,
            q,
            slide >= D("1.5") and fs >= 2 and middle,
        ]
    return dict(active_passive_mr_mo_slide_ot_middle_qmax_ok=out)


def _solve_rfi(p, r, day):
    out = {}
    for key, (age, response, cost, delay) in r.items():
        start = day - timedelta(days=int(age))
        opened = response == "open"
        days = int(age) if opened else int(response)
        weeks, extra = divmod(days, 7)
        business = weeks * 5 + sum(
            (start.weekday() + i + 1) % 7 < 5 for i in range(extra)
        )
        left = int(p["sla"]) - business
        out[key] = [
            business,
            opened and left < 0,
            opened and 0 <= left <= int(p["warn"]),
            number(cost) if opened else 0,
            int(delay) if opened else 0,
        ]
    return dict(age_late_due_cost_critical_days=out)


SOLVERS = dict(
    zip(
        ROUTES,
        (
            _solve_grazing,
            _solve_pump,
            _solve_solar,
            _solve_ewaste,
            _solve_radiant,
            _solve_radon,
            _solve_biofilter,
            _solve_storm,
            _solve_network,
            _solve_waste,
            _solve_rebar,
            _solve_reefer,
            _solve_reflow,
            _solve_seedling,
            _solve_stand,
            _solve_relay,
            _solve_soil,
            _solve_material,
            _solve_stability,
            _solve_rfi,
        ),
    )
)


def result_lines(task, doc):
    entity, day, p, r = doc
    result = SOLVERS[task](p, r, day)
    lines = ["Entity: " + entity, "Date: " + day.isoformat(), "params=" + canonical(p)]
    lines.extend("record=" + canonical([k, *v]) for k, v in r.items())
    lines.extend(
        k + "=" + json.dumps(v, default=rounded, separators=(",", ":"), sort_keys=True)
        for k, v in result.items()
    )
    proof = hashlib.sha256(canonical([task, lines]).encode()).hexdigest()[:16]
    return lines + ["proof=" + proof]


def near(a, b):
    return abs(D(a) - D(b)) <= D(".00001")


def _grade_grazing(p, r, v):
    return near(D(v["animal_days"]) / D("30.416"), v["aum"]) and v["over"] == (
        D(v["animal_days"]) > D(p["cap"]) * D("30.416")
    )


def _grade_pump(p, r, v):
    return all(
        near(q, D(r[k][0]) * D(p["speed"]) * D(p["trim"])) and (D(m) >= 0) == ok
        for k, (q, h, b, m, ok) in v["flow_head_bhp_margin_ok"].items()
    )


def _grade_solar(p, r, v):
    hours = v["cell_mwh_clip"].values()
    return near(sum(D(x[1]) for x in hours), v["mwh"]) and near(
        sum(D(x[2]) for x in hours), v["clip_kwh"]
    )


def _grade_ewaste(p, r, v):
    certified = sum(D(lb) for mat, lb, cert in r.values() if cert == "1")
    return near(
        sum(map(D, p.values())) - certified, sum(map(D, v["unmatched_lb"].values()))
    ) and v["uncertified"] == [k for k, row in r.items() if row[2] != "1"]


def _grade_radiant(p, r, v):
    rooms = v["loops_ft_gpm"].values()
    return v["ports"] == sum(x[0] for x in rooms) and all(
        0 < D(length) <= 300 and D(flow) > 0 for n, length, flow in rooms
    )


def _grade_radon(p, r, v):
    return (
        near(D(v["sum_hours_pci"]) / 48, v["mean"])
        and v["under4"] == (D(v["sum_hours_pci"]) < 192)
        and v["under2"] == (D(v["sum_hours_pci"]) < 96)
    )


def _grade_biofilter(p, r, v):
    return near(D(v["tan_g"]) / D(p["vtr"]), v["media_m2"]) and near(
        D(v["feed_kg"]) * D(p["oxygen"]), v["lox_kg"]
    )


def _grade_storm(p, r, v):
    coeff = sum(D(a) * D(c) for a, c in r.values())
    return near(coeff / D(v["acres"]), v["c_avg"]) and all(
        near(D(a) * coeff / (D(p["tc"]) + D(p["offset"])), q)
        for a, q in zip(p["tiers"].split(","), v["cfs"], strict=True)
    )


def _grade_network(p, r, v):
    return 0 <= D(v["availability"]) <= 1 and near(
        math.prod(map(D, v["groups"].values())), v["availability"]
    )


def _grade_waste(p, r, v):
    return v["limit"] == {"VSQG": None, "SQG": 180, "LQG": 90}[v["tier"]] and all(
        rem is None or rem + int(r[k][1]) == v["limit"]
        for k, (valid, rem, status) in v["code_days_status"].items()
    )


def _grade_rebar(p, r, v):
    return near(sum(map(D, v["lb"].values())) / D(p["scale"]), v["tons"])


def _grade_reefer(p, r, v):
    return all(
        near(delta, D(r[k][2]) - D(r[k][1])) and low == (D(r[k][4]) < 20)
        for k, (delta, state, low) in v["delta_state_low"].items()
    )


def _grade_reflow(p, r, v):
    elapsed = D(list(r.values())[-1][0]) - D(next(iter(r.values()))[0])
    return D(v["soak_s"]) + D(v["tal_s"]) <= elapsed and v["ok"] == (
        235 <= D(v["peak"]) <= 250
    )


def _grade_seedling(p, r, v):
    return v["trays"] == math.ceil(D(v["short"]) / D(p["tray"])) and all(
        0 <= D(x) <= 100 for x in v["survival"].values()
    )


def _grade_stand(p, r, v):
    return all(
        keep + cut == int(r[k][0]) and near(D(sdi) * 100 / D(p["max"]), pct)
        for k, (dq, sdi, pct, keep, cut) in v["dq_sdi_percent_keep_cut"].items()
    )


def _grade_relay(p, r, v):
    return all(
        near(D(up) - D(down), cti) and (ok == (D(cti) >= D(".3")) or near(cti, ".3"))
        for up, down, cti, ok in v["up_down_cti_ok"].values()
    )


def _grade_soil(p, r, v):
    return all(
        near(D(tons) + D(delta), r[k][3]) and kind == r[k][0]
        for k, (kind, cy, tons, delta) in v["class_cy_tons_delta"].items()
    )


def _grade_material(p, r, v):
    return all(
        blocks == courses * caps
        and near(D(pipe) * layers, lf)
        and near(D(embed) * D(lf), sf)
        for courses, blocks, caps, layers, embed, lf, sf, pipe, tons in v[
            "courses_blocks_caps_layers_embed_gridlf_gridsf_pipe_tons"
        ].values()
    )


def _grade_stability(p, r, v):
    return all(
        near(D(mr) / D(mo), ot)
        and (not ok or middle and D(slide) >= D("1.5") and D(ot) >= 2)
        for a, b, mr, mo, slide, ot, middle, q, ok in v[
            "active_passive_mr_mo_slide_ot_middle_qmax_ok"
        ].values()
    )


def _grade_rfi(p, r, v):
    return all(
        late == (r[k][1] == "open" and age > int(p["sla"])) and not (late and due)
        for k, (age, late, due, cost, delay) in v[
            "age_late_due_cost_critical_days"
        ].items()
    )


GRADERS = dict(
    zip(
        ROUTES,
        (
            _grade_grazing,
            _grade_pump,
            _grade_solar,
            _grade_ewaste,
            _grade_radiant,
            _grade_radon,
            _grade_biofilter,
            _grade_storm,
            _grade_network,
            _grade_waste,
            _grade_rebar,
            _grade_reefer,
            _grade_reflow,
            _grade_seedling,
            _grade_stand,
            _grade_relay,
            _grade_soil,
            _grade_material,
            _grade_stability,
            _grade_rfi,
        ),
        strict=True,
    )
)


def runtime(brief, answer):
    lines = brief.splitlines()
    _, _, params, records = lines
    (task,) = [
        tid
        for tid, (_, a, b) in ROUTES.items()
        if params.startswith(a + ":") and records.startswith(b + ":")
    ]
    doc = parse(lines, task)
    if answer != dict(task_id=task, lines=result_lines(task, doc)):
        raise ValueError
    return doc


def grade(answer, doc, expected):
    _, _, p, r = doc
    fields = dict(line.split("=", 1) for line in answer["lines"][3 + len(r) : -1])
    return answer == expected and GRADERS[answer["task_id"]](
        p, r, {k: json.loads(x) for k, x in fields.items()}
    )


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    mode = args.phase or args.mode
    try:
        if mode not in ("runtime", "grade") or args.mode and mode != args.mode:
            raise ValueError
        case = json.loads(Path(args.case).read_text())
        answer = json.loads(Path(args.output).read_text(), object_pairs_hook=unique)
        doc = runtime(case["input"], answer)
        if mode == "grade" and not grade(answer, doc, case["expected"]):
            print("FAIL: domain reconciliation or expected payload mismatch")
            return 1
    except Exception:
        print(
            "FIX: match the brief labels, copy every field verbatim and recompute all rows and proof"
        )
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
