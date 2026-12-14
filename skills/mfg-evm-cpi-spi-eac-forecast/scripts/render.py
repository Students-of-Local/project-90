"""Standalone engineering calculations. Each solver receives normalized parameters and ID-first rows."""

import argparse, hashlib, json, math, re
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40
ROUTES = {
    "mfg-evm-cpi-spi-eac-forecast": ("earned value forecast", "Budget", "Packages"),
    "mfg-excellon-drill-dfm-lint": ("drill aspect audit", "Board", "Holes"),
    "mfg-exhaust-hood-branch-balance": ("hood branch balance", "Duct", "Branches"),
    "mfg-extrusion-die-linemass-qa": ("extrusion coil check", "Limits", "Coils"),
    "mfg-fan-system-curve-bhp-match": ("fan operating point", "System", "Curve"),
    "mfg-fao56-eto-kc-water-balance": ("crop water balance", "Root", "Weather"),
    "mfg-farm-pond-seepage-stage-bal": ("pond storage balance", "Pool", "Flows"),
    "mfg-fault-current-aic-point2pt": ("fault current audit", "Source", "Feeders"),
    "mfg-feedlot-adg-fcr-breakeven": ("feedlot closeout", "Lot", "Cattle"),
    "mfg-fefo-lot-pick-allocation": ("expiry pick plan", "Order", "Lots"),
    "mfg-fema-floodway-cutfill-comp": ("flood stage offsets", "Datum", "Stages"),
    "mfg-fence-guardrail-post-takeoff": ("fence post takeoff", "Pier", "Runs"),
    "mfg-fgi-healthcare-room-ach-qa": ("room air audit", "Criteria", "Rooms"),
    "mfg-fgi-stc-nc-acoustic-audit": ("wall noise audit", "Sound", "Walls"),
    "mfg-fiber-cement-siding-takeoff": ("siding board takeoff", "Lap", "Faces"),
    "mfg-field-coc-preserv-hold-qa": ("sample custody audit", "Cooler", "Bottles"),
    "mfg-fillrate-type2-service-calc": ("unit fill rate", "Service", "Stock"),
    "mfg-firestop-ul-penetration-log": ("firestop rating audit", "Listing", "Seals"),
    "mfg-firewise-defensible-space-qa": ("crown spacing audit", "Slope", "Zones"),
    "mfg-flare-thermal-ox-dre-nhv": ("flare efficiency audit", "Combustion", "Gases"),
}
PI = D("3.141592653589793238462643383279502884")


def q(x, places=2):
    return str(D(x).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP))


def ratio(a, b):
    return q(a / b, 5) if b else "NA"


def nums(values):
    return [D(x) for x in values]


def require(ok):
    if not ok:
        raise ValueError("check record fields and parameter ranges")


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _solve_evm(p, rows, day):
    # Each package uses its own BAC and management target.
    b, t = D(p["bac"]), D(p["target"])
    for i, pv, ev, ac in rows:
        v, e, a = nums([pv, ev, ac])
        require(0 <= e <= b and v >= 0 and a >= 0)
        left = b - e
        yield dict(
            id=i,
            cv=q(e - a),
            sv=q(e - v),
            cpi=ratio(e, a),
            spi=ratio(e, v),
            eac_cpi=q(b * a / e) if e and a else "NA",
            eac_plan=q(a + left),
            eac_joint=q(a + left * a * v / (e * e)) if e and a and v else "NA",
            etc_plan=q(left),
            etc_cpi=q(left * a / e) if e and a else "NA",
            tcpi=ratio(left, b - a) if b > a else "NA",
            tcpi_target=ratio(left, t - a) if t > a else "NA",
        )


def _solve_drill(p, rows, day):
    for i, xy, flag in rows:
        code, hole = re.fullmatch(r"(T\d+)C(\d+\.?\d*)", i).groups()
        x, y = nums(re.fullmatch(r"X(-?\d+)Y(-?\d+)", xy).groups())
        h = D(hole)
        s = D(p["scale"])
        require(flag in ("P", "NPTH") and h > 0 and s > 0)
        yield dict(
            id=i,
            tool=code,
            x_mm=q(x / s, 5),
            y_mm=q(y / s, 5),
            plated=flag == "P",
            aspect=ratio(D(p["mm"]), h),
            size_ok=h >= D(p["min"]),
            aspect_ok=D(p["mm"]) <= 10 * h,
        )


def _solve_hood(p, rows, day):
    # Parallel paths to a common junction. Coefficients multiply velocity pressure.
    paths = []
    for i, *r in rows:
        flow, area, entry, duct = nums(r)
        speed = flow / area
        vp = D(p["rho"]) * (speed / 4005) ** 2
        paths.append((i, speed, entry * vp, (1 + entry + duct) * vp))
    peak = max(x[-1] for x in paths)
    for i, v, loss, sp in paths:
        yield dict(
            id=i,
            fpm=q(v),
            transport=v >= D(p["min"]),
            entry=q(loss, 5),
            static=q(sp, 5),
            add_loss=q(peak - sp, 5),
            balanced=20 * (peak - sp) <= peak,
        )


def _solve_extrusion(p, rows, day):
    for i, *r in rows:
        major, minor, thick, thin, length, kg = nums(r)
        require(major >= minor > 0 and thick >= thin > 0 and length > 0)
        oval = 200 * (major - minor) / (major + minor)
        ecc = 100 * (thick - thin) / (thick + thin)
        mass = kg / length
        yield dict(
            id=i,
            oval_pct=q(oval),
            ecc_pct=q(ecc),
            kg_m=q(mass, 5),
            oval_ok=oval <= D(p["oval"]),
            wall_ok=ecc <= D(p["ecc"]),
            mass_ok=D(p["low"]) <= mass <= D(p["high"]),
        )


def _solve_fan(p, rows, day):
    # CFM, reference inches water gauge, reference shaft hp. K is at site density.
    k, d = D(p["k"]), D(p["density"])
    points = sorted((D(x), D(y) * d, D(h) * d, i) for i, x, y, h in rows)
    require(k > 0 and d > 0)
    for (x, y, h, i), (u, v, w, j) in zip(points, points[1:]):
        require(u > x and y >= v)
        if y >= k * x * x and v <= k * u * u:
            slope = (v - y) / (u - x)
            flow = (slope + (slope * slope + 4 * k * (y - slope * x)).sqrt()) / (2 * k)
            pressure = k * flow * flow
            hp = h + (w - h) * (flow - x) / (u - x)
            yield dict(
                id=i,
                end=j,
                curve_ids=[row[0] for row in rows],
                cfm=q(flow),
                static=q(pressure, 5),
                bhp=q(hp, 5),
                eff_pct=q(100 * flow * pressure / (6356 * hp)),
            )
            return
    raise ValueError("bracket the operating point")


def _solve_crop(p, rows, day):
    # Daily mean C, RH percent, u2, solar and net longwave MJ/m2, Kc, effective water mm.
    dep, g = D(p["start"]), D(p["gamma"])
    for i, *r in rows:
        t, rh, u, rs, lw, k, water = nums(r)
        es = D("0.6108") * (D("17.27") * t / (t + D("237.3"))).exp()
        slope = 4098 * es / (t + D("237.3")) ** 2
        eto = max(
            D(0),
            (
                D("0.408") * slope * (D("0.77") * rs - lw)
                + g * 900 / (t + 273) * u * es * (1 - rh / 100)
            )
            / (slope + g * (1 + D("0.34") * u)),
        )
        etc = eto * k
        dep = max(0, dep + etc - water)
        yield dict(id=i, eto=q(eto, 5), etc=q(etc, 5), depletion=q(dep, 5))


def _solve_pond(p, rows, day):
    storage = D(p["start"])
    for i, *r in rows:
        area, inflow, mm, seep, out = nums(r)
        evap = area * mm * D(p["kp"]) / 1000
        change = inflow - evap - seep - out
        storage += change
        require(storage >= 0)
        yield dict(
            id=i,
            evap=q(evap),
            delta=q(change),
            storage=q(storage),
            low=storage < D(p["low"]),
        )


def _solve_fault(p, rows, day):
    # Independent three-phase feeders, infinite primary, one conductor per phase.
    volts = D(p["volts"])
    source = D(p["kva"]) * 100000 / (D(3).sqrt() * volts * D(p["z"]))
    for i, *r in rows:
        length, c, aic = nums(r)
        f = D(3).sqrt() * length * source / (c * volts)
        amps = source / (1 + f)
        yield dict(
            id=i,
            source_a=q(source),
            factor=q(f, 6),
            available_ka=q(amps / 1000, 5),
            adequate=aic * 1000 >= amps,
        )


def _solve_feedlot(p, rows, day):
    # Losses at placement. Weights per head, feed and all costs per lot.
    for i, *r in rows:
        arrived, sold, start, end, feed, cost = nums(r)
        require(arrived >= sold > 0 and end > start)
        days = sold * D(p["days"])
        gain = sold * (end - start)
        yield dict(
            id=i,
            head_days=int(days),
            adg=ratio(gain, days),
            fcr=ratio(feed * D(p["dm"]) / 100, gain),
            death_pct=q(100 * (arrived - sold) / arrived),
            breakeven=q(100 * cost / (sold * end)),
        )


def _solve_fefo(p, rows, day):
    left = int(p["qty"])
    life = int(p["life"])
    require(left >= 0 and life >= 0)
    for expiry, i, qty in sorted(
        (date.fromisoformat(e), i, int(n)) for i, e, n in rows
    ):
        require(qty >= 0)
        days = (expiry - day).days
        pick = min(qty, left) if days >= life else 0
        left -= pick
        yield dict(id=i, days=days, pick=pick, remain=qty - pick, unfilled=left)


def _solve_flood(p, rows, day):
    margin = D(p["floor"]) - D(p["bfe"]) - D(p["free"])
    for i, fill, cut in rows:
        net = D(cut) - D(fill)
        yield dict(
            id=i,
            freeboard_margin=q(margin),
            surplus=q(net),
            compensated=net >= 0,
            floor_ok=margin >= 0,
        )


def _solve_fence(p, rows, day):
    # Shared starting corners charged to the preceding run. Embed six inches below frost.
    depth = D(p["frost"]) + 6
    volume = PI * (D(p["dia"]) / 24) ** 2 * depth / 12
    for index, (i, *r) in enumerate(rows):
        length, spacing, rails, shared = nums(r)
        next_shared = int(rows[index + 1][-1]) if index + 1 < len(rows) else 0
        require(shared in (0, 1) and length > 0 and spacing > 0)
        bays = math.ceil(length / spacing)
        yield dict(
            id=i,
            terminal=int(2 - shared - next_shared),
            corners=next_shared,
            line=bays - 1,
            depth_in=q(depth),
            bags=math.ceil((bays + 1 - shared) * volume / D(p["bag"])),
            rails=int(rails * bays),
            mesh_ft=q(length),
        )


def _solve_room(p, rows, day):
    for i, a, h, s, o, sign in rows:
        vol = D(a) * D(h)
        air = 60 * D(s) / vol
        outside = 60 * D(o) / vol
        yield dict(
            id=i,
            ach=q(air),
            outdoor=q(outside),
            area_ok=D(a) >= D(p["area"]),
            air_ok=air >= D(p["ach"]),
            oa_ok=outside >= D(p["oa"]),
            pressure_ok=sign == p["sign"],
        )


def _solve_sound(p, rows, day):
    for i, *r in rows:
        a, x, b, y, nc = nums(r)
        tau = (a * D(10) ** (-x / 10) + b * D(10) ** (-y / 10)) / (a + b)
        stc = -10 * tau.log10()
        yield dict(
            id=i,
            composite=q(stc, 4),
            stc_ok=stc >= D(p["stc"]),
            noise_ok=nc <= D(p["nc"]),
        )


def _solve_siding(p, rows, day):
    for i, *r in rows:
        area, openings, base, inside, outside = nums(r)
        require(area >= openings)
        count = (area - openings) * (100 + D(p["waste"])) / (100 * D(p["inches"]))
        yield dict(
            id=i,
            net=q(area - openings),
            boards=math.ceil(count),
            starter_ft=q(base),
            inside_ft=q(inside),
            outside_ft=q(outside),
            trim_ft=q(inside + outside),
        )


def _solve_custody(p, rows, day):
    matched = sorted(x[0] for x in rows) == sorted(x[1] for x in rows)
    for i, lab, want, got, hours in rows:
        yield dict(
            id=i,
            bijection=matched,
            sample_ok=i == lab,
            cooler_ok=0 <= D(p["temp"]) <= 6,
            preservative_ok=want == got and got in ("HCl", "NaOH", "HNO3"),
            hold_ok=0 <= D(hours) <= D(p["hold"]),
        )


def _solve_fill(p, rows, day):
    order = float(p["order"])
    target = float(p["target"]) / 100
    require(order > 0 and 0 < target < 1)
    for i, m, s, b in rows:
        mean, sigma, buffer = map(float, (m, s, b))
        require(sigma > 0 and mean >= 0)

        def loss(stock):
            z = stock / sigma
            return sigma * (
                math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
                - z * math.erfc(z / math.sqrt(2)) / 2
            )

        def meets(level):
            return loss(level - mean) <= order * (1 - target)

        low = -1
        high = max(1, math.ceil(mean))
        require(math.isfinite(mean + sigma + buffer + order))
        while not meets(high):
            high *= 2
        while high - low > 1:
            mid = (high + low) // 2
            if meets(mid):
                high = mid
            else:
                low = mid
        bo = loss(buffer)
        yield dict(
            id=i,
            backorders=q(str(bo), 6),
            fill_pct=q(str(100 * (1 - bo / order)), 5),
            reorder=high,
            target_met=meets(mean + buffer),
            prior_fails=high == 0 or not meets(low),
        )


def _solve_firestop(p, rows, day):
    # Opening and penetrant diameters in inches, one face, 18 cubic inches per tube.
    for i, hole, pipe, mat, f, t, depth in rows:
        h, b = D(hole), D(pipe)
        gap = (h - b) / 2
        require(h >= b > 0)
        vol = PI * (h * h - b * b) * D(depth) / 4
        yield dict(
            id=i,
            gap=q(gap),
            space_ok=D(p["min"]) <= gap <= D(p["max"]),
            material_ok=mat == p["mat"],
            rating_ok=D(f) >= D(p["f"]) and D(t) >= D(p["t"]),
            volume=q(vol),
            tubes=math.ceil(vol / 18),
        )


def _solve_firewise(p, rows, day):
    slope = D(p["pct"])
    minimum = 10 if slope < 20 else 20 if slope <= 40 else 30
    for i, zone, gap, height, clear in rows:
        require(zone in ("0", "1", "2"))
        crown = zone == "0" or D(gap) >= minimum
        ladder = zone == "0" or D(height) >= D(p["ladder"])
        yield dict(
            id=i,
            zone=zone,
            required=0 if zone == "0" else minimum,
            crown_ok=crown,
            ladder_ok=ladder,
            ember_ok=clear == "1",
            passes=crown and ladder and clear == "1",
        )


def _solve_flare(p, rows, day):
    # Combustible volume percent in diluted zone, pure gas NHV, temperature and THC mass rates.
    for i, *r in rows:
        pct, heat, temp, inlet, outlet = nums(r)
        require(0 <= pct <= 100 and inlet > 0 and outlet >= 0)
        nhv = pct * heat / 100
        dre = 100 * (inlet - outlet) / inlet
        yield dict(
            id=i,
            nhvcz=q(nhv),
            dre=q(dre, 5),
            heat_ok=nhv >= 270,
            dre_ok=dre >= D(p["dre"]),
            temp_ok=temp >= D(p["temp"]),
        )


SOLVERS = dict(
    zip(
        ROUTES,
        [
            _solve_evm,
            _solve_drill,
            _solve_hood,
            _solve_extrusion,
            _solve_fan,
            _solve_crop,
            _solve_pond,
            _solve_fault,
            _solve_feedlot,
            _solve_fefo,
            _solve_flood,
            _solve_fence,
            _solve_room,
            _solve_sound,
            _solve_siding,
            _solve_custody,
            _solve_fill,
            _solve_firestop,
            _solve_firewise,
            _solve_flare,
        ],
    )
)


def calculate(task, entity, stamp, params, data):
    day = date.fromisoformat(stamp)
    pairs = [x.strip().split("=", 1) for x in re.split("[;,]", params) if x.strip()]
    p = {k.strip(): v.strip() for k, v in pairs}
    rows = [
        [v.strip() for v in r.split("|")] for r in re.split("[;,]", data) if r.strip()
    ]
    require(
        entity
        and len(p) == len(pairs)
        and rows
        and all(r[0] for r in rows)
        and len(set(r[0] for r in rows)) == len(rows)
    )
    result = list(SOLVERS[task](p, rows, day))
    digest = hashlib.sha256(
        compact([task, entity, stamp, p, rows, result]).encode()
    ).hexdigest()[:16]
    lines = (
        ["Entity: " + entity, "Date: " + stamp]
        + [compact(r) for r in result]
        + ["proof: " + digest]
    )
    return dict(task_id=task, lines=lines), p, rows, result


def render(card):
    require(set(card) == {"task_id", "lines"})
    task = card["task_id"]
    lines = card["lines"]
    require(task in ROUTES and isinstance(lines, list) and 2 <= len(lines) <= 16)
    raw = "\n".join(lines).replace("\\r", "\n").replace("\\n", "\n")
    require("<" not in raw and ">" not in raw)
    fields = {}
    labels = {
        key.lower(): (tid, kind)
        for tid, (_, pk, rk) in ROUTES.items()
        for key, kind in [(pk, "params"), (rk, "data")]
    }

    def route(tid):
        if task != tid:
            raise ValueError("set task_id to " + tid)

    for line in raw.splitlines():
        line = re.sub(r"^[-*•#]+\s*", "", line.strip()).strip()
        if not line:
            continue
        match = re.match(r"^([^:=|]+?)\s*[:=]\s*(.*)$", line)
        key, value = (
            (match[1].strip().lower(), match[2].strip()) if match else ("", line)
        )
        if key in labels:
            tid, kind = labels[key]
            route(tid)
        elif key == "task" or (not match and "|" not in line):
            cue = re.sub(r"[-_ ]+", " ", value.lower())
            for tid, (phrase, _, _) in ROUTES.items():
                if cue in (phrase, tid.replace("-", " "), tid[4:].replace("-", " ")):
                    route(tid)
            continue
        elif key in ("date", "release date"):
            kind = "stamp"
        elif key == "entity" or re.search(
            r"\|\s*(?:(?:release )?date\s*[:=]\s*)?\d{4}-\d\d-\d\d$", line, re.I
        ):
            parts = (value if key == "entity" else line).split("|", 1)
            fields["entity"] = parts[0].strip()
            if len(parts) > 1:
                fields["stamp"] = re.sub(
                    r"^(?:release )?date\s*[:=]\s*", "", parts[1].strip(), flags=re.I
                )
            continue
        elif "|" in line:
            kind, value = "data", line
        elif "=" in line:
            kind, value = "params", line
        else:
            continue
        if kind in fields:
            value = fields[kind].rstrip(";, ") + "; " + value
        fields[kind] = value
    return calculate(task, **fields)[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        print(compact(render(json.loads(Path(args.input).read_text()))))
    except Exception as exc:
        msg = str(exc)
        print(
            "FIX: "
            + (
                msg
                if msg.startswith("set task_id to ")
                else "copy the complete brief with valid fields"
            )
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
