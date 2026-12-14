"""Four-line operations briefs. Units and record order are given at each solver."""

import argparse
import hashlib
import json
import math
import re
from calendar import monthrange
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path


def require(ok):
    if not ok:
        raise ValueError("check field names, units, dates and numeric ranges")


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def fmt(x):
    if isinstance(x, (float, D)):
        return str(D(str(x)).quantize(D(".000001"), rounding=ROUND_HALF_UP))
    return x


def _solve_hatch(dry, wet, tol, db, wb, eggs, fertile, chicks, count):
    require(
        eggs >= fertile >= chicks >= 0
        and eggs > 0
        and count >= 0
        and all(x == int(x) for x in (eggs, fertile, chicks, count))
    )
    return dict(
        dry_ok=abs(db - dry) <= tol,
        wet_ok=abs(wb - wet) <= tol,
        fertility=100 * fertile / eggs,
        hatch_set=100 * chicks / eggs,
        hatch_fertile=100 * chicks / fertile if fertile else None,
        count_gap=count - chicks,
        tied=count == chicks,
    )


def _solve_packs(mode, lq, eq, outer, inner, total, kg):
    # Mode-specific ceilings supplied in mL or g, gross weight in kg.
    require(mode in ("air", "road") and total >= inner > 0 and kg > 0)
    return dict(
        mode=mode,
        lq_ok=inner <= lq and kg < 30,
        eq_ok=inner <= eq and total <= outer,
        outer_margin=outer - total,
    )


def _solve_buffer(gap, dike, left, right, distance, berm, cabinet):
    # Site matrix: O/F requires distance, C and W require containment, W requires isolation.
    require(
        left in ("O", "F", "C", "W")
        and right in ("O", "F", "C", "W")
        and distance >= 0
        and berm in (0, 1)
        and cabinet in (0, 1)
    )
    pair = {left, right}
    spacing = pair != {"O", "F"} or distance >= gap
    contained = not pair.intersection({"C", "W"}) or berm >= dike
    isolated = "W" not in pair or bool(cabinet)
    return dict(
        spacing=spacing,
        contained=contained,
        isolated=isolated,
        ok=spacing and contained and isolated,
    )


def _solve_rates(kwh, therm, grid, gas, temp, hours, kbtuh, cop):
    # Bin COP is measured at temp. Emission factors are kg per kWh and therm.
    require(cop > 0 and hours >= 0 and kbtuh >= 0)
    heat = hours * kbtuh
    power = heat / (D("3.412141633") * cop)
    result = dict(
        outdoor_f=temp,
        kwh=power,
        pump_cost=power * kwh,
        pump_tonnes=power * grid / 1000,
    )
    for efficiency in (80, 95):
        fuel = heat / efficiency
        result["boiler_" + str(efficiency)] = fuel * therm
        result["delta_cost_" + str(efficiency)] = power * kwh - fuel * therm
        result["delta_tonnes_" + str(efficiency)] = (power * grid - fuel * gas) / 1000
    return result


def _solve_recipe(target, soak, delay, ramp, low, high, minutes, seconds, rate):
    require(low <= high and min(minutes, seconds, rate) >= 0)
    return dict(
        spread=high - low,
        band_ok=low >= target - 15 and high <= target + 15,
        soak_ok=minutes >= soak,
        quench_ok=seconds <= delay,
        ramp_ok=rate <= ramp,
    )


def _solve_bearing(kt, load, sf, depth, feet, a, b, c):
    require(min(kt, load, sf, depth, feet, a, b, c) > 0)
    total = a + b + c
    return dict(
        mean=total / 3,
        capacity=kt * total / 3,
        required=load * sf,
        capacity_ok=kt * total >= 3 * load * sf,
        depth_ok=feet >= depth,
    )


def _solve_vacuum(bg, cap, unit, rate):
    # Baseline and cap in Pa m3/s.
    require(rate >= 0 and bg >= 0)
    net = max(
        D(0), rate * {"mbar": D(".1"), "atm": D(".101325"), "Pa": D(1)}[unit] - bg
    )
    return dict(pa_m3_s=net, atm_cc_s=net / D(".101325"), ok=net <= cap)


def _solve_assay(limit, mu, d9, acid, moisture):
    require(0 <= moisture < 100 and min(mu, d9, acid) >= 0)
    dry = (d9 + D(".877") * acid) / (1 - moisture / 100)
    return dict(
        dry_pct=dry,
        lower=max(D(0), dry - mu),
        upper=dry + mu,
        within=dry <= limit,
        within_mu=dry - mu <= limit,
    )


def _solve_rotation(today, months, ph, rain, sprayed, soil, water):
    require(months == int(months) and months >= 0 and sprayed <= today)
    year, m = divmod(sprayed.year * 12 + sprayed.month - 1 + int(months), 12)
    ready = date(year, m + 1, min(sprayed.day, monthrange(year, m + 1)[1]))
    return dict(
        earliest=ready.isoformat(),
        days_left=max(0, (ready - today).days),
        ph_ok=soil <= ph,
        rain_ok=water >= rain,
        clear=today >= ready and soil <= ph and water >= rain,
    )


def _solve_drain(q, velocity, k, de, h, acres):
    # q in inches/day, K in feet/day, supplied equivalent depth and midpoint head in feet.
    require(min(q, velocity, k, de, h, acres) > 0)
    flow = q / 12 * acres * 43560 / 86400
    return dict(
        spacing_ft=((8 * k * de * h + 4 * k * h * h) * 12 / q).sqrt(),
        cfs=flow,
        diameter_in=12 * math.sqrt(float(4 * flow / velocity) / math.pi),
    )


def _solve_road(width, grad, friction, delta, radius, speed, pi):
    require(0 < delta < 180 and min(radius, width, grad, speed) > 0)
    a = math.radians(float(delta)) / 2
    r = float(radius)
    tangent = r * math.tan(a)
    length = 2 * r * a
    pc = float(pi) - tangent
    e = max(D(0), speed**2 / (15 * radius) - friction)
    return dict(
        T=tangent,
        L=length,
        LC=2 * r * math.sin(a),
        E=r * (1 / math.cos(a) - 1),
        M=r * (1 - math.cos(a)),
        PC=pc,
        PT=pc + length,
        deflection_deg=delta / 2,
        e=e,
        runoff_ft=width * e / grad,
    )


def _solve_home(lat, lon, x, y, start, end):
    # Elapsed hours on a continuous clock from dispatch through return.
    require(
        max(abs(lat), abs(x)) <= 90 and max(abs(lon), abs(y)) <= 180 and end >= start
    )
    a, b, c, d = map(math.radians, (lat, lon, x, y))
    h = (
        math.sin((c - a) / 2) ** 2
        + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    )
    nm = 2 * 3440.065 * math.asin(math.sqrt(min(1, h)))
    return dict(nm=nm, hours=end - start, eligible=nm <= 150 and end - start <= 14)


def _solve_clocks(drive, window, berth, off, driven, duty):
    # Driven and duty are between breaks. A failed pair grants no pause.
    require(min(berth, off, driven) >= 0 and driven <= duty and max(berth, off) < 10)
    split = berth >= 7 and off >= 2 and berth + off >= 10
    left = max(D(0), window - duty - (0 if split else berth + off))
    return dict(
        split=split, window_left=left, drive_left=max(D(0), min(drive - driven, left))
    )


def _solve_aspect(ratio, factor, a, b, cfm):
    require(min(a, b) > 0 and cfm >= 0)
    ar = max(a, b) / min(a, b)
    return dict(
        de=factor * (a * b) ** D(".625") / (a + b) ** D(".25"),
        fpm=144 * cfm / (a * b),
        aspect=ar,
        ok=ar <= ratio,
    )


def _solve_totals(band, fan, design, actual):
    require(design > 0 and fan > 0 and actual >= 0)
    deviation = 100 * (actual - design) / design
    return dict(
        deviation=deviation, ok=abs(deviation) <= band, fan_share=100 * actual / fan
    )


def _solve_design(cp, ua, hot, hi, ho, cold, ci, co):
    require(min(hot, cold, cp, hi - ho, co - ci, hi - co, ho - ci) > 0)
    qh = cp * hot * (hi - ho)
    qc = cp * cold * (co - ci)
    a, b = hi - co, ho - ci
    lm = a if a == b else (a - b) / (a / b).ln()
    actual = (qh + qc) / (2 * lm)
    return dict(
        hot_kw=qh,
        cold_kw=qc,
        balanced=abs(qh - qc) <= qh / 20,
        lmtd=lm,
        ua=actual,
        meets=actual >= ua,
    )


def _solve_hold(atm, loss, p1, t1, p2, t2):
    require(min(t1, t2, p1 + atm, p2 + atm) > 0)
    corrected = (p2 + atm) * t1 / t2 - atm
    return dict(corrected=corrected, decay=p1 - corrected, ok=p1 - corrected <= loss)


def _solve_chill(cp, water, lbs, field, target, resp, half):
    # Respiration in BTU/h. Half-cooling time in minutes.
    require(field > target > water and min(cp, lbs, half) > 0 and resp >= 0)
    heat = lbs * cp * (field - target)
    return dict(
        sensible=heat,
        total=heat + resp,
        tons=(heat + resp) / 12000,
        dwell78=3 * half,
        temp78=water + (field - water) / 8,
        target_minutes=half * ((field - water) / (target - water)).ln() / D(2).ln(),
    )


def _solve_loop(fill, maximum, expansion, btu, dt, diameter, gallons):
    require(maximum > fill >= 0 and min(btu, dt, diameter, gallons, expansion) > 0)
    gpm = btu / (500 * dt)
    fps = gpm * 231 / 60 / 12 * 4 / (D(str(math.pi)) * diameter**2)
    acceptance = gallons * expansion
    return dict(
        gpm=gpm,
        fps=fps,
        ok=D("1.5") <= fps <= 4,
        acceptance=acceptance,
        tank=acceptance * (maximum + D("14.7")) / (maximum - fill),
    )


def _solve_stock(liters, alk, n, p, k, ca, mg, s):
    # Anhydrous salts. Anchor Ca, P, Mg and K. Report residual N and S instead of assuming feasibility.
    require(liters > 0 and min(alk, n, p, k, ca, mg, s) >= 0)
    calcium = ca / D("40.078")
    phosphate = p / D("30.974")
    magnesium = mg / D("24.305")
    nitrate = max(D(0), k / D("39.0983") - phosphate)
    scale = liters / 1000
    return dict(
        A_CaNO3_2_g=calcium * D("164.086") * scale,
        B_KNO3_g=nitrate * D("101.1032") * scale,
        B_KH2PO4_g=phosphate * D("136.086") * scale,
        B_MgSO4_g=magnesium * D("120.366") * scale,
        N_gap=n - (2 * calcium + nitrate) * D("14.007"),
        S_gap=s - magnesium * D("32.06"),
        K_gap=k - (nitrate + phosphate) * D("39.0983"),
        alk_meq=alk * liters / 50,
    )


ROUTES = {
    "mfg-hatchery-incubator-fertility": (
        "egg hatch fertility",
        "Hatch",
        "Trays",
        ["dry", "wet", "tol"],
        _solve_hatch,
    ),
    "mfg-hazmat-lq-eq-threshold-qa": (
        "hazmat quantity limits",
        "Packs",
        "Loads",
        ["mode", "lq", "eq", "outer"],
        _solve_packs,
    ),
    "mfg-hazmat-warehouse-matrix": (
        "warehouse bay segregation",
        "Buffer",
        "Bays",
        ["gap", "dike"],
        _solve_buffer,
    ),
    "mfg-heatpump-vs-boiler-fuel-parity": (
        "heat pump parity",
        "Rates",
        "Bins",
        ["kwh", "therm", "grid", "gas"],
        _solve_rates,
    ),
    "mfg-heattreat-furnace-soak-qa": (
        "furnace soak delay",
        "Recipe",
        "Cycles",
        ["target", "soak", "delay", "ramp"],
        _solve_recipe,
    ),
    "mfg-helical-pile-torque-log-qa": (
        "pile torque capacity",
        "Bearing",
        "Piers",
        ["kt", "load", "sf", "depth"],
        _solve_bearing,
    ),
    "mfg-helium-mass-spec-leak-qa": (
        "helium leak conversion",
        "Vacuum",
        "Parts",
        ["bg", "cap"],
        _solve_vacuum,
    ),
    "mfg-hemp-total-thc-coa-audit": (
        "hemp dry weight",
        "Assay",
        "Lots",
        ["limit", "mu"],
        _solve_assay,
    ),
    "mfg-herbicide-carryover-plantback": (
        "crop rotation interval",
        "Rotation",
        "Sprays",
        ["months", "ph", "rain"],
        _solve_rotation,
    ),
    "mfg-hooghoudt-tile-drain-spacing": (
        "tile drain spacing",
        "Drain",
        "Mains",
        ["q", "velocity"],
        _solve_drain,
    ),
    "mfg-horizontal-circular-curve": (
        "horizontal curve stations",
        "Road",
        "Arcs",
        ["width", "grad", "friction"],
        _solve_road,
    ),
    "mfg-hos-150-airmile-shorthaul": (
        "short haul radius",
        "Home",
        "Trips",
        ["lat", "lon"],
        _solve_home,
    ),
    "mfg-hos-sleeper-berth-split": (
        "sleeper berth split",
        "Clocks",
        "Shifts",
        ["drive", "window"],
        _solve_clocks,
    ),
    "mfg-huebscher-rect-round-duct": (
        "duct round equivalent",
        "Aspect",
        "Ducts",
        ["ratio", "factor"],
        _solve_aspect,
    ),
    "mfg-hvac-tab-air-water-balance": (
        "terminal flow balance",
        "Totals",
        "Outlets",
        ["band", "fan"],
        _solve_totals,
    ),
    "mfg-hx-lmtd-fouling-perf-audit": (
        "exchanger duty balance",
        "Design",
        "Coils",
        ["cp", "ua"],
        _solve_design,
    ),
    "mfg-hydro-pressure-decay-test": (
        "pressure decay correction",
        "Hold",
        "Vessels",
        ["atm", "loss"],
        _solve_hold,
    ),
    "mfg-hydrocooler-78-cooling-btu": (
        "produce cooling dwell",
        "Chill",
        "Crops",
        ["cp", "water"],
        _solve_chill,
    ),
    "mfg-hydronic-gpm-expansion-tank": (
        "hydronic expansion tank",
        "Loop",
        "Pipes",
        ["fill", "max", "expansion"],
        _solve_loop,
    ),
    "mfg-hydroponic-ab-stock-ec-ppm": (
        "nutrient stock salts",
        "Stock",
        "Blends",
        ["liters", "alk"],
        _solve_stock,
    ),
}
KEYS = {
    label.lower(): (t, kind)
    for t, (cue, p, r, _, _) in ROUTES.items()
    for label, kind in [(p, "args"), (r, "rows")]
}


def normalize(s):
    return re.sub("[^a-z0-9]+", " ", s.lower()).strip()


def parse(lines, task):
    require(
        isinstance(lines, list)
        and 2 <= len(lines) <= 16
        and all(isinstance(s, str) for s in lines)
    )
    fields = {}
    for raw in "\n".join(lines).replace("\\n", "\n").replace("\\r", "\n").splitlines():
        s = re.sub(r"^(?:[-*#\u2022]+\s*)+", "", raw.strip()).strip()
        require("<" not in s and ">" not in s)
        if not s:
            continue
        m = re.match(r"^([\w ]+?)\s*[:=]\s*(.*)$", s)
        key, value = (m[1].lower(), m[2]) if m else ("", s)
        if key == "task" or not m and "|" not in s:
            cue = normalize(value)
            for other, (phrase, _, _, _, _) in ROUTES.items():
                if other != task and cue in (
                    phrase,
                    normalize(other),
                    normalize(other[4:]),
                ):
                    raise ValueError("set task_id to " + other)
            continue
        if key in KEYS:
            owner, kind = KEYS[key]
            if owner != task:
                raise ValueError("set task_id to " + owner)
            if not value:
                continue
        elif key in ("date", "release date"):
            kind = "date"
        elif (
            key == "entity"
            or re.search(
                r"\|\s*(?:(?:release )?date\s*[:=]\s*)?\d{4}-\d\d-\d\d$", s, re.I
            )
            and s.count("|") == 1
        ):
            kind = "entity"
            if "|" in value:
                value, stamp = value.split("|", 1)
                require("date" not in fields)
                fields["date"] = re.sub(
                    r"^(?:release )?date\s*[:=]\s*", "", stamp.strip(), flags=re.I
                )
        elif "|" in s:
            kind, value = "rows", s
        elif "=" in s:
            kind, value = "args", s
        else:
            continue
        if kind in fields:
            require(kind in ("args", "rows"))
            fields[kind] = fields[kind].rstrip(";, ") + "; " + value
        else:
            fields[kind] = value.strip()
    return fields


def number(s):
    if re.fullmatch(r"-?(?:\d+(?:\.\d*)?|\.\d+)", s):
        return D(s)
    if re.fullmatch(r"\d{4}-\d\d-\d\d", s):
        return date.fromisoformat(s)
    return s


def compute(task, fields):
    cue, p, r, names, solve = ROUTES[task]
    entity = fields["entity"]
    today = date.fromisoformat(fields["date"])
    require(entity and today.isoformat() == fields["date"])
    args = {}
    for item in re.split("[;,]", fields["args"].strip(";, ")):
        name, val = map(str.strip, item.split("=", 1))
        require(name not in args and val)
        args[name] = val
    require(set(args) == set(names))
    params = [number(args[k]) for k in names]
    if p == "Rotation":
        params.insert(0, today)
    records = []
    answers = []
    seen = set()
    for row in re.split("[;,]", fields["rows"].strip(";, ")):
        rid, *values = map(str.strip, row.split("|"))
        require(re.fullmatch("[A-Za-z0-9_-]+", rid) and rid not in seen)
        seen.add(rid)
        records.append([rid] + values)
        answers.append(dict(id=rid, **solve(*params, *map(number, values))))
    summary = {}
    if p == "Rates":
        summary = {
            key: sum(row[key] for row in answers)
            for key in answers[0]
            if key not in ("id", "outdoor_f")
        }
    elif p == "Totals":
        design = sum(D(row[1]) for row in records)
        actual = sum(D(row[2]) for row in records)
        band, fan = params
        summary = dict(
            design=design,
            actual=actual,
            fan_gap=actual - fan,
            fan_ok=100 * abs(actual - fan) <= band * fan,
            balanced=100 * abs(actual - design) <= band * design,
        )
    elif p == "Rotation":
        summary = dict(clear=all(a["clear"] for a in answers))
    elif p == "Hatch":
        eggs, fertile, chicks, count = [
            sum(D(row[i]) for row in records) for i in range(3, 7)
        ]
        summary = dict(
            eggs=eggs,
            fertile=fertile,
            chicks=chicks,
            count=count,
            tied=count == chicks,
            fertility=100 * fertile / eggs,
            hatch_set=100 * chicks / eggs,
            hatch_fertile=100 * chicks / fertile if fertile else None,
        )
    body = ["Entity: " + entity + " | Date: " + today.isoformat()]
    body.extend(compact({k: fmt(v) for k, v in a.items()}) for a in answers)
    if summary:
        body.append(compact({k: fmt(v) for k, v in summary.items()}))
    proof = hashlib.sha256(compact([task, body, args, records]).encode()).hexdigest()[
        :16
    ]
    return (
        dict(task_id=task, lines=body + ["proof: " + proof]),
        params,
        records,
        answers,
    )


def render(card):
    require(set(card) == {"task_id", "lines"} and card["task_id"] in ROUTES)
    task = card["task_id"]
    return compute(task, parse(card["lines"], task))[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        print(compact(render(json.loads(Path(args.input).read_text()))))
    except ValueError as exc:
        print(
            "FIX: " + str(exc)
            if str(exc).startswith("set task_id to ")
            else "FIX: copy the complete brief and verify every field"
        )
        return 1
    except (KeyError, TypeError, ArithmeticError, OSError, OverflowError):
        print("FIX: supply one complete card with matching labels and records")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
