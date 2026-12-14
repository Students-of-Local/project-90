"""Bounded engineering worksheets. Decimal quantities use half-up display rounding."""

import argparse
import hashlib
import json
import re
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP, ROUND_CEILING
from pathlib import Path

ROUTES = {
    "mfg-pm-compliance-wrench-kpi": ("pm wrench compliance", "Labor", "Orders", "pm"),
    "mfg-pneumatic-cylinder-scfm-calc": (
        "cylinder air demand",
        "Drive",
        "Rams",
        "cylinder",
    ),
    "mfg-pollinator-bloom-spray-gate": (
        "bloom spray gate",
        "Orchard",
        "Tickets",
        "bloom",
    ),
    "mfg-pond-fish-feed-biomass-curve": (
        "pond feeding curve",
        "Ration",
        "Ponds",
        "feed",
    ),
    "mfg-pool-gunite-turnover-nec680": (
        "pool turnover bonding",
        "Filter",
        "Shells",
        "pool",
    ),
    "mfg-port-dual-turn-gate-opt": ("dual turn slots", "Shift", "Loads", "port"),
    "mfg-post-tension-tendon-elongate": (
        "tendon gauge elongation",
        "Jack",
        "Tendons",
        "tendon",
    ),
    "mfg-poultry-house-nh3-water-feed": (
        "flock water ammonia",
        "Brood",
        "Days",
        "flock",
    ),
    "mfg-powdercoat-surface-film-calc": (
        "powder film cost",
        "Coating",
        "Racks",
        "coat",
    ),
    "mfg-ppap-18element-level-audit": (
        "ppap element audit",
        "Submission",
        "Packets",
        "ppap",
    ),
    "mfg-ppi-enr-escalation-adjust": (
        "index escalation claim",
        "Bid",
        "Materials",
        "ppi",
    ),
    "mfg-ppv-fx-variance-decomp": (
        "purchase fx variance",
        "Standard",
        "Receipts",
        "ppv",
    ),
    "mfg-precon-crack-survey-index": (
        "crack survey evidence",
        "Demo",
        "Parcels",
        "survey",
    ),
    "mfg-prescribed-burn-rx-window-qa": (
        "burn weather window",
        "Rx",
        "Forecast",
        "burn",
    ),
    "mfg-press-shrink-fit-stress": ("shrink fit stress", "Alloy", "Hubs", "fit"),
    "mfg-pretreatment-siu-categorical": (
        "effluent metal limits",
        "Permit",
        "Samples",
        "siu",
    ),
    "mfg-process-energy-delta-h-train": (
        "process heat duty",
        "Utility",
        "Streams",
        "heat",
    ),
    "mfg-process-mass-balance-recycle": (
        "mass recycle closure",
        "Loop",
        "Feeds",
        "mass",
    ),
    "mfg-proctor-nuclear-density-qa": (
        "proctor density check",
        "Optimum",
        "Tests",
        "soil",
    ),
    "mfg-psychrometric-moist-air-solve": (
        "moist air properties",
        "Atmosphere",
        "Zones",
        "air",
    ),
}
PI = D("3.14159265358979323846")


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def fmt(value, digits=2):
    return str(D(value).quantize(D(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def number(s):
    return D(s) if re.fullmatch(r"-?\d+(?:\.\d+)?", s) else s


def parse(task, lines):
    fields = {}
    active = None
    cue, param, data, _ = ROUTES[task]
    for raw in "\n".join(lines).replace("\\n", "\n").replace("\\r", "\n").splitlines():
        line = re.sub(r"^(?:[-*\u2022]+\s*)+", "", raw.strip()).strip()
        if not line:
            continue
        if "<" in line or ">" in line:
            raise ValueError("copy actual values")
        key, sep, val = re.match(r"^([^:=|]*)([:=]?)(.*)$", line).groups()
        key = key.strip().lower()
        val = val.strip()
        label = (val if key == "task" else line).lower()
        for other, (phrase, p, r, _) in ROUTES.items():
            if other != task and (
                label in (phrase, other) or (sep and key in (p.lower(), r.lower()))
            ):
                raise ValueError("set task_id to " + other)
        if key == "task" or label in (cue, task):
            continue
        header = re.fullmatch(
            r"(?:Entity\s*[:=]\s*)?([^|]+?)\s*\|\s*(?:(?:Release )?Date\s*[:=]\s*)?(\d{4}-\d\d-\d\d)",
            line,
            re.I,
        )
        if header:
            fields["entity"], fields["date"] = header.groups()
            continue
        if sep and key in ("entity", "date", "release date"):
            fields[key.split()[-1]] = val
            continue
        if sep and key in (param.lower(), data.lower()):
            active = key
            if active in fields:
                raise ValueError("copy each section once")
            fields[active] = val
            continue
        if "|" in line:
            active = data.lower()
        elif "=" in line:
            active = param.lower()
        elif not active or not fields[active].endswith((";", ",")):
            continue
        old = fields.get(active, "")
        fields[active] = (
            old + (";" if old and not old.endswith((";", ",", "|")) else "") + line
        )
    entity = fields["entity"].strip()
    day = fields["date"]
    date.fromisoformat(day)

    def items(key):
        return [
            item.strip()
            for item in re.split("[;,]", fields[key.lower()])
            if item.strip()
        ]

    params = {}
    for item in items(param):
        k, v = item.split("=", 1)
        if k.strip() in params:
            raise ValueError("copy parameters once")
        params[k.strip()] = number(v.strip())
    rows = {}
    for item in items(data):
        ident, *values = [x.strip() for x in item.split("|")]
        if not ident or ident in rows:
            raise ValueError("copy unique record IDs")
        rows[ident] = tuple(map(number, values))
    if not entity or not rows:
        raise ValueError("copy the complete brief")
    return entity, day, params, rows


def _solve_pm(p, rows):
    planned = emergency = passed = count = 0
    out = {}
    for i, (kind, offset, h) in rows.items():
        if kind not in ("P", "E") or h < 0:
            raise ValueError("check work order")
        if kind == "P":
            planned += h
            count += 1
            ok = 10 * abs(offset) <= p["period"]
            passed += ok
            out[i] = dict(on_time=ok, hours=fmt(h))
        else:
            emergency += h
            out[i] = dict(emergency=fmt(h))
    total = planned + emergency
    return out, dict(
        planned=fmt(planned),
        emergency=fmt(emergency),
        idle=fmt(p["paid"] - total),
        wrench_pct=fmt(100 * total / p["paid"]),
        compliance_pct=fmt(100 * D(passed) / count) if count else "NA",
        over=total > p["paid"],
    )


def _solve_cylinder(p, rows):
    # Inches, gauge psi, pinned ends, steel rod, full double-acting cycle.
    out = {}
    total = 0
    for i, (b, r, length) in rows.items():
        if not 0 < r < b or length <= 0:
            raise ValueError("check cylinder dimensions")
        a = PI * b * b / 4
        back = a - PI * r * r / 4
        force = a * p["psi"]
        critical = PI**3 * 29000000 * r**4 / (64 * length * length)
        air = (
            (a + back) * length * p["cpm"] * (p["psi"] + D("14.7")) / (1728 * D("14.7"))
        )
        total += air
        out[i] = dict(
            extend_lbf=fmt(force),
            retract_lbf=fmt(back * p["psi"]),
            buckling_sf=fmt(critical / force),
            scfm=fmt(air, 4),
        )
    return out, dict(scfm=fmt(total, 4))


def bounds(s):
    return tuple(map(D, s.split("-")))


def _solve_bloom(p, rows):
    # Day of month, local hour, toxicity class. Foraging interval [7,18).
    lo, hi = bounds(p["bloom"])
    out = {}
    for i, (day, hour, tox) in rows.items():
        bloom = lo <= day <= hi
        forage = bool(p["hives"]) and 7 <= hour < 18
        out[i] = dict(
            bloom=bloom, forage=forage, block=tox == "H" and (bloom or forage)
        )
    return out, dict(blocked=sum(v["block"] for v in out.values()))


def _solve_feed(p, rows):
    # Site ration curves at 15 and 30 C, percent biomass/day, split at 200 g.
    curves = {"T": ((2, 5), (1, 3)), "C": ((1, 4), (D("0.5"), 2))}
    out = {}
    total = 0
    for i, (species, n, g, dead) in rows.items():
        low, high = curves[species][g >= 200]
        rate = low + (high - low) * min(D(15), max(D(0), p["temp"] - 15)) / 15
        kg = (n - dead) * g / 1000
        feed = kg * rate * 7 / 100
        total += feed
        out[i] = dict(
            rate=fmt(rate), start=fmt(kg), feed=fmt(feed), end=fmt(kg + feed / p["fcr"])
        )
    return out, dict(
        kg=fmt(total),
        bags25=int((total / 25).to_integral_value(rounding=ROUND_CEILING)),
    )


def _solve_pool(p, rows):
    # Rectangular feet. Site minimum 2 GPM per bather. Surviving drain rating and bond inspection.
    out = {}
    for i, (length, w, d, rating, bond) in rows.items():
        gal = length * w * d * D("7.48052")
        gpm = max(gal / (60 * p["hours"]), 2 * p["bathers"])
        out[i] = dict(
            gallons=fmt(gal), gpm=fmt(gpm), drain=rating >= gpm, bond=bond == 1
        )
    return out, dict(holds=sum(not (v["drain"] and v["bond"]) for v in out.values()))


def _solve_port(p, rows):
    # One driver, single-hour appointments. Exact slot matches make slots independent.
    out = {i: dict(pair="", slot="") for i in rows}
    used = set()
    for i, (kind, line, terminal, hour) in rows.items():
        if kind != "E" or hour in used or not p["start"] <= hour < p["end"]:
            continue
        for j, row in rows.items():
            if row == ("I", line, terminal, hour):
                out[i] = dict(pair=j, slot=str(hour))
                out[j] = dict(pair=i, slot=str(hour))
                used.add(hour)
                break
    return out, dict(turns=len(used))


def _solve_tendon(p, rows):
    # Straight strand, length ft, effective jack stress ksi, modulus 28500 ksi.
    out = {}
    for i, (length, gauge) in rows.items():
        x = p["wobble"] * length
        theoretical = (
            p["ksi"] * 12 * length / 28500 * ((1 - (-x).exp()) / x if x else 1)
        )
        err = 100 * (gauge - theoretical) / theoretical
        out[i] = dict(
            inches=fmt(theoretical, 4), error_pct=fmt(err, 4), ok=abs(err) <= 7
        )
    return out, dict(recheck=sum(not v["ok"] for v in out.values()))


def _solve_flock(p, rows):
    out = {}
    live = p["birds"]
    for i, (dead, gal, lb, ppm, weight) in rows.items():
        live -= dead
        ratio = gal * D("8.34") / lb
        out[i] = dict(
            live_pct=fmt(100 * live / p["birds"]),
            ratio=fmt(ratio),
            water_ok=D("1.6") <= ratio <= 2,
            air_ok=ppm <= 25,
            weight_ok=weight >= p["target"],
        )
    return out, dict(live=int(live))


def _solve_coat(p, rows):
    out = {}
    total = 0
    for i, (area, mil, eff, hooks) in rows.items():
        theoretical = D("192.3") / (mil * p["sg"])
        coverage = theoretical * eff / 100
        mass = area * hooks / coverage
        total += mass
        out[i] = dict(
            theory=fmt(theoretical),
            coverage=fmt(coverage),
            lb=fmt(mass, 4),
            cost=fmt(mass * p["price"]),
        )
    return out, dict(lb=fmt(total, 4), cost=fmt(total * p["price"]))


def _solve_ppap(p, rows):
    # Positions 1..18 in submission order. W denotes customer waiver on this index.
    rules = {
        1: "R" * 17 + "S",
        2: "SRRRRRRRRSSSSRRRSS",
        3: "S" * 13 + "RRRSS",
        4: p["rule"],
        5: "R" * 18,
    }
    rule = rules[p["level"]]
    out = {}
    for i, (flags,) in rows.items():
        if len(flags) != 18 or len(rule) != 18 or set(flags + rule) - set("SRW"):
            raise ValueError("check element flags")
        missing = [n for n, (a, b) in enumerate(zip(flags, rule), 1) if a != b]
        out[i] = dict(mismatch=missing, complete=not missing)
    return out, dict(required=rule, complete=sum(v["complete"] for v in out.values()))


def _solve_ppi(p, rows):
    out = {}
    for i, (index, unbought) in rows.items():
        change = 100 * (index - p["base"]) / p["base"]
        excess = max(D(0), change - p["band"])
        out[i] = dict(
            change=fmt(change), excess=fmt(excess), cents=int(fmt(unbought * excess, 0))
        )
    return out, dict(cents=sum(v["cents"] for v in out.values()))


def _solve_ppv(p, rows):
    out = {}
    for i, (qty, price, fx) in rows.items():
        ap = int(fmt(qty * price * fx * 100, 0))
        std = int(fmt(qty * p["unit"] * p["fx"] * 100, 0))
        price_delta = int(fmt(qty * (price - p["unit"]) * p["fx"] * 100, 0))
        out[i] = dict(
            ap=ap,
            standard=std,
            price=price_delta,
            fx=ap - std - price_delta,
            gl=ap - std,
        )
    return out, {k: sum(v[k] for v in out.values()) for k in ("price", "fx", "gl")}


def _solve_survey(p, rows):
    out = {}
    for i, (geo, stamp, width, sign) in rows.items():
        checks = dict(
            geotag=geo == 1,
            before=isinstance(stamp, D) and 1 <= stamp < p["day"],
            gauge=isinstance(width, D) and width >= 0,
            witness=sign == 1,
        )
        out[i] = dict(**checks, ready=all(checks.values()))
    return out, dict(
        complete=len(rows) == p["count"] and all(v["ready"] for v in out.values())
    )


def _solve_burn(p, rows):
    out = {}
    for i, (t, rh, w, f, h) in rows.items():
        vi = w * h
        margins = []
        for key, x in zip(("t", "rh", "w", "f"), (t, rh, w, f)):
            lo, hi = bounds(p[key])
            margins.append(min(x - lo, hi - x) / (hi - lo))
        margin = min(*margins, vi / p["vi"] - 1)
        out[i] = dict(
            vent=fmt(vi),
            status="outside"
            if margin < 0
            else "marginal"
            if margin <= D(".1")
            else "inside",
        )
    return out, dict(outside=sum(v["status"] == "outside" for v in out.values()))


def _solve_fit(p, rows):
    # Solid shaft and hub of identical alloy (Poisson terms cancel), mm, MPa.
    out = {}
    for i, (d, od, delta, length) in rows.items():
        if not 0 < d < od or delta < 0:
            raise ValueError("check interference")
        factor = (od**2 + d**2) / (od**2 - d**2)
        contact = p["E"] * delta / (d * (factor + 1))
        hoop = contact * factor
        out[i] = dict(
            mpa=fmt(contact),
            hoop=fmt(hoop),
            ok=hoop * p["sf"] <= p["yield"],
            slip_n=fmt(PI * d * length * contact * D(".15")),
            delta_c=fmt(delta / (d * D(".000012"))),
        )
    return out, dict(limit=fmt(p["yield"] / p["sf"]))


def _solve_siu(p, rows):
    # Four consecutive daily samples. Screen observed fractions only, no six-month determination.
    if len(rows) != 4:
        raise ValueError("copy four daily samples")
    out = {}
    for i, (metal, ph, minutes) in rows.items():
        out[i] = dict(
            excursion=int(minutes) if not 5 < ph < D("12.5") else 0,
            high=metal > p["max"],
            trc=metal >= D("1.2") * p["max"],
        )
    mean = sum(r[0] for r in rows.values()) / 4
    high = sum(v["high"] for v in out.values())
    trc = sum(v["trc"] for v in out.values())
    return out, dict(
        mean=fmt(mean),
        avg_high=mean > p["avg"],
        minutes=sum(v["excursion"] for v in out.values()),
        snc_screen=100 * high >= 66 * len(rows) or 100 * trc >= 33 * len(rows),
    )


def _solve_heat(p, rows):
    # lb/h, Btu/lb/F, delta F, signed latent and reaction heat per lb.
    out = {}
    net = 0
    for i, (flow, cp, dt, latent, rxn) in rows.items():
        duty = flow * (cp * dt + latent + rxn)
        net += duty
        out[i] = dict(
            sensible=fmt(flow * cp * dt),
            latent=fmt(flow * latent),
            reaction=fmt(flow * rxn),
            duty=fmt(duty),
        )
    return out, dict(
        net=fmt(net),
        steam_lb_hr=fmt(max(net, D(0)) / p["steam"]),
        cw_gpm=fmt(max(-net, D(0)) / (500 * p["rise"])),
    )


def _solve_mass(p, rows):
    # Perfect product separation, mass-conserving A to B, inert leaves via purge.
    purge = p["purge"] / 100
    x = p["conversion"] / 100
    out = {}
    for i, (fresh, inert) in rows.items():
        feed = fresh / (1 - (1 - x) * (1 - purge))
        ballast = inert / purge
        product = feed * x
        loss = feed * (1 - x) * purge
        error = (
            100
            * abs(fresh + inert - product - loss - ballast * purge)
            / (fresh + inert)
        )
        out[i] = dict(
            mixer=fmt(feed, 5),
            inert=fmt(ballast, 5),
            product=fmt(product, 5),
            purge_a=fmt(loss, 5),
            purge_inert=fmt(ballast * purge, 5),
            recycle=fmt(feed - fresh + ballast - inert, 5),
            error_pct=fmt(error, 6),
            closed=error < D(".01"),
        )
    return out, dict(closed=all(v["closed"] for v in out.values()))


def _solve_soil(p, rows):
    out = {}
    for i, (wet, water, target) in rows.items():
        dry = wet * 100 / (100 + water)
        pct = dry * 100 / p["mdd"]
        diff = water - p["omc"]
        out[i] = dict(
            dry=fmt(dry),
            pct=fmt(pct),
            delta=fmt(diff),
            ok=pct >= target and abs(diff) <= 2,
        )
    return out, dict(accepted=sum(v["ok"] for v in out.values()))


def saturation(t):
    # Hyland-Wexler, liquid water branch, kPa.
    k = t + D("273.15")
    return (
        -D("5800.2206") / k
        + D("1.3914993")
        - D(".048640239") * k
        + D(".000041764768") * k * k
        - D(".000000014452093") * k**3
        + D("6.5459673") * k.ln()
    ).exp() / 1000


def _solve_air(p, rows):
    out = {}
    for i, (t, rh) in rows.items():
        vapor = saturation(t) * rh / 100
        lo, hi = D(".01"), t
        if p["unit"] != "C" or not saturation(lo) <= vapor < p["kpa"] or rh > 100:
            raise ValueError("check liquid-water range")
        for step in range(42):
            mid = (lo + hi) / 2
            if saturation(mid) < vapor:
                lo = mid
            else:
                hi = mid
        w = D(".621945") * vapor / (p["kpa"] - vapor)
        f = t * 9 / 5 + 32
        h = D(".24") * f + w * (1061 + D(".444") * f)
        v = D(".287042") * (t + D("273.15")) * (1 + D("1.607858") * w) / p["kpa"]
        out[i] = dict(
            w=fmt(w, 7),
            btu_lb=fmt(h, 4),
            dew_c=fmt(mid, 4),
            m3_kg=fmt(v, 6),
            density=fmt((1 + w) / v, 6),
        )
    return out, dict(kpa=str(p["kpa"]))


SOLVERS = {
    "mfg-pm-compliance-wrench-kpi": _solve_pm,
    "mfg-pneumatic-cylinder-scfm-calc": _solve_cylinder,
    "mfg-pollinator-bloom-spray-gate": _solve_bloom,
    "mfg-pond-fish-feed-biomass-curve": _solve_feed,
    "mfg-pool-gunite-turnover-nec680": _solve_pool,
    "mfg-port-dual-turn-gate-opt": _solve_port,
    "mfg-post-tension-tendon-elongate": _solve_tendon,
    "mfg-poultry-house-nh3-water-feed": _solve_flock,
    "mfg-powdercoat-surface-film-calc": _solve_coat,
    "mfg-ppap-18element-level-audit": _solve_ppap,
    "mfg-ppi-enr-escalation-adjust": _solve_ppi,
    "mfg-ppv-fx-variance-decomp": _solve_ppv,
    "mfg-precon-crack-survey-index": _solve_survey,
    "mfg-prescribed-burn-rx-window-qa": _solve_burn,
    "mfg-press-shrink-fit-stress": _solve_fit,
    "mfg-pretreatment-siu-categorical": _solve_siu,
    "mfg-process-energy-delta-h-train": _solve_heat,
    "mfg-process-mass-balance-recycle": _solve_mass,
    "mfg-proctor-nuclear-density-qa": _solve_soil,
    "mfg-psychrometric-moist-air-solve": _solve_air,
}


def compute(task, lines):
    entity, day, p, rows = parse(task, lines)
    result, summary = SOLVERS[task](p, rows)
    answer = (
        ["entity=" + entity, "date=" + day]
        + [i + "|" + compact(result[i]) for i in rows]
        + ["summary=" + compact(summary)]
    )
    proof = hashlib.sha256(
        compact(
            [
                task,
                answer,
                sorted((k, str(v)) for k, v in p.items()),
                [[i, *map(str, r)] for i, r in rows.items()],
            ]
        ).encode()
    ).hexdigest()[:16]
    return dict(task_id=task, lines=answer + ["proof=" + proof])


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("remove duplicate keys")
    return obj


def _grade_pm(p, r, o, s):
    return D(s["planned"]) + D(s["emergency"]) + D(s["idle"]) == p["paid"] and all(
        v.get("on_time") == (10 * abs(r[i][1]) <= p["period"])
        for i, v in o.items()
        if r[i][0] == "P"
    )


def _grade_cylinder(p, r, o, s):
    return all(
        D(v["extend_lbf"]) > D(v["retract_lbf"]) > 0 and D(v["buckling_sf"]) > 0
        for v in o.values()
    ) and abs(sum(D(v["scfm"]) for v in o.values()) - D(s["scfm"])) <= D(".00005") * (
        len(o) + 1
    )


def _grade_bloom(p, r, o, s):
    return s["blocked"] == sum(
        r[i][2] == "H" and (v["bloom"] or v["forage"]) for i, v in o.items()
    )


def _grade_feed(p, r, o, s):
    return (s["bags25"] - 1) * 25 < D(s["kg"]) <= s["bags25"] * 25 and all(
        abs(D(v["end"]) - D(v["start"]) - D(v["feed"]) / p["fcr"]) <= D(".02")
        for v in o.values()
    )


def _grade_pool(p, r, o, s):
    return all(
        D(v["gpm"]) >= 2 * p["bathers"]
        and D(v["gpm"]) * p["hours"] * 60 >= D(v["gallons"]) - D(".31") * p["hours"]
        for v in o.values()
    )


def _grade_port(p, r, o, s):
    slots = set()
    for i, v in o.items():
        j = v["pair"]
        if not j:
            continue
        if (
            o[j]["pair"] != i
            or r[i][1:] != r[j][1:]
            or r[i][0] == r[j][0]
            or not p["start"] <= r[i][-1] < p["end"]
        ):
            return False
        slots.add(v["slot"])
    return len(slots) == s["turns"] == sum(bool(v["pair"]) for v in o.values()) // 2


def _grade_tendon(p, r, o, s):
    return all(
        abs(D(v["inches"]) * (1 + D(v["error_pct"]) / 100) - r[i][1]) < D(".001")
        for i, v in o.items()
    )


def _grade_flock(p, r, o, s):
    return s["live"] + sum(x[0] for x in r.values()) == p["birds"] and all(
        v["air_ok"] == (r[i][3] <= 25) for i, v in o.items()
    )


def _grade_coat(p, r, o, s):
    return abs(sum(D(v["cost"]) for v in o.values()) - D(s["cost"])) <= D(".005") * (
        1 + len(o)
    ) and all(D(v["coverage"]) <= D(v["theory"]) for v in o.values())


def _grade_ppap(p, r, o, s):
    return all(
        v["complete"] == (r[i][0] == s["required"])
        and len(v["mismatch"]) == sum(a != b for a, b in zip(r[i][0], s["required"]))
        for i, v in o.items()
    )


def _grade_ppi(p, r, o, s):
    return s["cents"] == sum(
        int(fmt(max(D(0), 100 * x / p["base"] - 100 - p["band"]) * value, 0))
        for x, value in r.values()
    )


def _grade_ppv(p, r, o, s):
    return s["gl"] == s["fx"] + s["price"] == sum(
        v["ap"] - v["standard"] for v in o.values()
    ) and all(v["gl"] == v["price"] + v["fx"] for v in o.values())


def _grade_survey(p, r, o, s):
    return s["complete"] == (
        len(r) == p["count"]
        and all(
            geo == sign == 1
            and stamp != "NA"
            and 0 < stamp < p["day"]
            and width != "NA"
            and width >= 0
            for geo, stamp, width, sign in r.values()
        )
    )


def _grade_burn(p, r, o, s):
    return all(
        v["vent"] == fmt(r[i][2] * r[i][4])
        and (D(v["vent"]) >= p["vi"] or v["status"] == "outside")
        for i, v in o.items()
    )


def _grade_fit(p, r, o, s):
    return all(
        abs(
            D(v["mpa"]) * (r[i][1] ** 2 + r[i][0] ** 2) / (r[i][1] ** 2 - r[i][0] ** 2)
            - D(v["hoop"])
        )
        < D(".03")
        for i, v in o.items()
    )


def _grade_siu(p, r, o, s):
    return s["minutes"] == sum(
        minutes for _, ph, minutes in r.values() if ph <= 5 or ph >= D("12.5")
    ) and s["avg_high"] == (sum(x[0] for x in r.values()) > 4 * p["avg"])


def _grade_heat(p, r, o, s):
    return D(s["net"]) == sum(
        D(v[k]) for v in o.values() for k in ("sensible", "latent", "reaction")
    ) and not D(s["steam_lb_hr"]) * D(s["cw_gpm"])


def _grade_mass(p, r, o, s):
    return all(
        abs(D(v["product"]) + D(v["purge_a"]) - r[i][0]) <= D(".00001")
        and D(v["purge_inert"]) == r[i][1]
        and D(v["error_pct"]) < D(".01")
        for i, v in o.items()
    )


def _grade_soil(p, r, o, s):
    return s["accepted"] == sum(
        wet * 10000 >= goal * p["mdd"] * (100 + water) and abs(water - p["omc"]) <= 2
        for wet, water, goal in r.values()
    )


def _grade_air(p, r, o, s):
    return all(
        D(v["dew_c"]) <= r[i][0]
        and abs(D(v["density"]) * D(v["m3_kg"]) - 1 - D(v["w"])) < D(".000003")
        for i, v in o.items()
    )


GRADERS = {
    "mfg-pm-compliance-wrench-kpi": _grade_pm,
    "mfg-pneumatic-cylinder-scfm-calc": _grade_cylinder,
    "mfg-pollinator-bloom-spray-gate": _grade_bloom,
    "mfg-pond-fish-feed-biomass-curve": _grade_feed,
    "mfg-pool-gunite-turnover-nec680": _grade_pool,
    "mfg-port-dual-turn-gate-opt": _grade_port,
    "mfg-post-tension-tendon-elongate": _grade_tendon,
    "mfg-poultry-house-nh3-water-feed": _grade_flock,
    "mfg-powdercoat-surface-film-calc": _grade_coat,
    "mfg-ppap-18element-level-audit": _grade_ppap,
    "mfg-ppi-enr-escalation-adjust": _grade_ppi,
    "mfg-ppv-fx-variance-decomp": _grade_ppv,
    "mfg-precon-crack-survey-index": _grade_survey,
    "mfg-prescribed-burn-rx-window-qa": _grade_burn,
    "mfg-press-shrink-fit-stress": _grade_fit,
    "mfg-pretreatment-siu-categorical": _grade_siu,
    "mfg-process-energy-delta-h-train": _grade_heat,
    "mfg-process-mass-balance-recycle": _grade_mass,
    "mfg-proctor-nuclear-density-qa": _grade_soil,
    "mfg-psychrometric-moist-air-solve": _grade_air,
}


def validate(brief, output):
    lines = brief.splitlines()
    if len(lines) != 4:
        raise ValueError
    (task,) = [
        tid
        for tid, (_, p, r, _) in ROUTES.items()
        if lines[2].startswith(p + ":") and lines[3].startswith(r + ":")
    ]
    candidate = json.loads(output, object_pairs_hook=unique)
    if candidate != compute(task, lines):
        raise ValueError
    return candidate


def grade(case, candidate):
    if candidate != case["expected"]:
        return False
    task = candidate["task_id"]
    _, _, params, rows = parse(task, case["input"].splitlines())
    lines = candidate["lines"]
    result = {
        i: json.loads(body) for i, body in (line.split("|", 1) for line in lines[2:-2])
    }
    summary = json.loads(lines[-2].split("=", 1)[1])
    return GRADERS[task](params, rows, result, summary)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if phase not in ("runtime", "grade") or (
        args.mode and args.phase and args.mode != args.phase
    ):
        print("FIX: choose runtime or grade")
        return 1
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
        candidate = validate(case["input"], output)
        if phase == "grade" and not grade(case, candidate):
            print("FAIL: worksheet reconciliation failed")
            return 1
    except Exception:
        print("FIX: copy the original labels, record IDs, values and header exactly")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
