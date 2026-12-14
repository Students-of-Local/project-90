"""Normalize copied manufacturing briefs and calculate compact audit rows."""

import argparse
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP, ROUND_CEILING
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROUTES = {
    "mfg-ee-component-derating-qa": (
        "component stress audit",
        "Limits",
        "Parts",
        "stress",
    ),
    "mfg-elevator-5min-handling-calc": (
        "elevator traffic capacity",
        "Bank",
        "Trips",
        "traffic",
    ),
    "mfg-elevator-hoistway-plumb-qa": (
        "shaft plumb check",
        "Design",
        "Landings",
        "shaft",
    ),
    "mfg-endmill-radial-chip-thin": ("radial chip thinning", "Cutter", "Cuts", "mill"),
    "mfg-eol-ltb-bridge-buy-calc": ("last time buy", "Bridge", "Years", "buy"),
    "mfg-epa-lcr-lead-90th-pct-calc": (
        "tap metal percentile",
        "Action",
        "Taps",
        "water",
    ),
    "mfg-epa608-refrigerant-leak-rate": (
        "refrigerant leak rate",
        "Charge",
        "Services",
        "leak",
    ),
    "mfg-epcis-20-trace-chain-qa": ("lot handoff audit", "Chain", "Events", "trace"),
    "mfg-epcra-tier2-tri-threshold": (
        "chemical reporting thresholds",
        "Thresholds",
        "Chemicals",
        "chemical",
    ),
    "mfg-epoxy-anchor-embed-gel-calc": (
        "anchor adhesive volume",
        "Cartridge",
        "Holes",
        "anchor",
    ),
    "mfg-epoxy-floor-coating-mvt-qa": (
        "floor moisture kits",
        "Coating",
        "Slabs",
        "floor",
    ),
    "mfg-equine-barn-ration-deworm-ics": (
        "stable feed calendar",
        "Feed",
        "Stalls",
        "stable",
    ),
    "mfg-equip-rental-week-month-opt": (
        "rental tariff audit",
        "Rates",
        "Rentals",
        "rent",
    ),
    "mfg-erg-isolation-distance-map": (
        "spill isolation map",
        "Guide",
        "Loads",
        "spill",
    ),
    "mfg-erv-wheel-effectiveness-calc": (
        "recovery wheel energy",
        "Air",
        "Bins",
        "wheel",
    ),
    "mfg-esd-workstation-s2020-log": (
        "workstation resistance audit",
        "Shift",
        "Tests",
        "esd",
    ),
    "mfg-eu-cbam-embedded-carbon": (
        "embedded carbon report",
        "Factors",
        "Imports",
        "carbon",
    ),
    "mfg-eur1-hs-tariff-shift-check": (
        "tariff shift proof",
        "Product",
        "Inputs",
        "origin",
    ),
    "mfg-ev-depot-smart-charge-sched": (
        "depot charge schedule",
        "Grid",
        "Vans",
        "depot",
    ),
    "mfg-ev-van-lastmile-range-plan": (
        "van delivery range",
        "Battery",
        "Stops",
        "route",
    ),
}


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def require(ok):
    if not ok:
        raise ValueError("check the brief fields and units")


def parse(lines, task=None):
    keys = {key.lower(): tid for tid, items in ROUTES.items() for key in items[1:3]}
    cues = {
        label.lower(): tid for tid, items in ROUTES.items() for label in (items[0], tid)
    }
    fields = {}
    active = None
    owners = set()

    def put(key, value):
        require(key not in fields)
        fields[key] = value.strip()

    for raw in "\n".join(lines).replace("\\r", "\n").replace("\\n", "\n").splitlines():
        line = re.sub(r"^[-*\u2022]+\s*", "", raw.strip())
        if not line:
            continue
        require(not re.search(r"<[^>]*>", line))
        match = re.match(r"^([\w ]+?)\s*[:=]\s*(.*)$", line)
        key, value = (match[1].lower(), match[2]) if match else ("", line)
        cue = (value if key == "task" else line).lower()
        owner = cues.get(cue) or keys.get(key)
        if owner:
            if task and task != owner:
                raise ValueError("set task_id to " + owner)
            owners.add(owner)
        if key == "task" or cue in cues:
            continue
        if key in keys:
            active = "params" if key == ROUTES[owner][1].lower() else "rows"
            put(active, value)
        elif key in ("date", "release date"):
            put("date", value)
        elif key == "entity" or re.search(
            r"\|\s*(?:(?:release )?date\s*[:=]\s*)?\d{4}-\d\d-\d\d$", line, re.I
        ):
            name, sep, day = (value if key == "entity" else line).partition("|")
            put("entity", name)
            if sep:
                put(
                    "date",
                    re.sub(
                        r"^(?:release )?date\s*[:=]\s*", "", day.strip(), flags=re.I
                    ),
                )
        elif active and (
            fields[active].endswith((";", ",")) or line.startswith((";", ","))
        ):
            fields[active] += line
        elif "|" in line:
            if active == "rows":
                fields[active] += ";" + line
            else:
                active = "rows"
                put(active, line)
        elif "=" in line:
            if active == "params":
                fields[active] += ";" + line
            else:
                active = "params"
                put(active, line)
    if task is None:
        require(len(owners) == 1)
        task = next(iter(owners))
    require(
        fields["entity"]
        and date.fromisoformat(fields["date"]).isoformat() == fields["date"]
    )
    params = {}
    for part in re.split("[;,]", fields["params"]):
        k, v = map(str.strip, part.split("="))
        require(k and v and k not in params)
        params[k] = v
    rows = [
        list(map(str.strip, item.split("|")))
        for item in re.split("[;,]", fields["rows"])
    ]
    require(len({r[0] for r in rows}) == len(rows) and all(all(r) for r in rows))
    return task, fields["entity"], fields["date"], params, rows


def q(x):
    return str(D(x).quantize(D("0.01"), rounding=ROUND_HALF_UP))


def ceil(x):
    return int(x.to_integral_value(rounding=ROUND_CEILING))


def nums(p, names):
    return [D(p[n]) for n in names.split()]


def _solve_stress(p, rows, day):
    out = {}
    for i, kind, load, rating in rows:
        limit = D(rating) * D(p[kind]) / 100
        out[i] = dict(
            limit=q(limit), pct=q(100 * D(load) / D(rating)), ok=D(load) <= limit
        )
    return out


def _solve_traffic(p, rows, day):
    pop, cars, seats, speed = nums(p, "pop cars seats mps")
    out = {}
    for i, height, stops, dwell, door in rows:
        rtt = 2 * D(height) / speed + D(stops) * (D(dwell) + D(door))
        gap = rtt / cars
        out[i] = dict(
            rtt=q(rtt),
            interval=q(gap),
            hc5=q(30000 * seats / (gap * pop)),
            ok=gap <= 30,
        )
    return out


def _solve_shaft(p, rows, day):
    w, d, pit, actual = nums(p, "w d pit actual")
    offsets = {i: max(abs(D(x) - w), abs(D(y) - d)) for i, x, y in rows}
    # Sump, ladder, GFCI, disconnect, shunt trip.
    return dict(
        offsets={i: q(x) for i, x in offsets.items()},
        pit=actual >= pit,
        checks=p["checks"],
        ok=actual >= pit and p["checks"] == "11111" and max(offsets.values()) <= 1,
    )


PI = D("3.141592653589793238462643383")


def _solve_mill(p, rows, day):
    d, f, e, tol = nums(p, "d fz E tol")
    inertia = PI * d**4 / 64
    out = {}
    for i, ae, force, length in rows:
        require(0 < D(ae) <= d)
        delta = D(force) * D(length) ** 3 / (3 * e * inertia)
        out[i] = dict(
            feed=q(f * max(D(1), d / (2 * D(ae))).sqrt()),
            deflection=str(delta.quantize(D("0.000001"), rounding=ROUND_HALF_UP)),
            ok=delta <= tol,
        )
    return out


def _solve_buy(p, rows, day):
    until, stock, po, scrap = nums(p, "until stock po scrap")
    demand = sum(
        (D(a) + D(b) for y, a, b in rows if int(day[:4]) <= int(y) <= until), D(0)
    )
    gross = ceil(demand * (100 + scrap) / 100)
    return dict(demand=int(demand), gross=gross, buy=max(0, gross - int(stock + po)))


def _solve_water(p, rows, day):
    def percentile(values):
        values = sorted(values)
        rank = D("0.9") * len(values)
        k = int(rank)
        return (
            values[k - 1] + (rank - k) * (values[k] - values[k - 1]) if k else values[0]
        )

    lead = percentile([max(D(a), D(b)) for _, a, b, c in rows])
    copper = percentile([D(c) for _, a, b, c in rows])
    return dict(
        pb=q(lead),
        cu=q(copper),
        lead_alert=lead > D(p["pb"]),
        copper_alert=copper > D(p["cu"]),
    )


def _solve_leak(p, rows, day):
    lb, trigger = nums(p, "lb trigger")
    out = {}
    for i, added, elapsed, repair, verified in rows:
        rate = D(added) * 36500 / (lb * min(365, D(elapsed)))
        alert = lb >= 50 and rate > trigger
        out[i] = dict(
            rate=q(rate),
            alert=alert,
            ok=not alert or (0 <= int(repair) <= 30 and verified == "1"),
        )
    return out


def _solve_trace(p, rows, day):
    site = p["start"]
    last = -1
    out = {}
    for i, t, step, parent, children, path in rows:
        a, b = path
        uri = step if ":" in step else "urn:epcglobal:cbv:bizstep:" + step
        valid = uri in {
            "urn:epcglobal:cbv:bizstep:" + s
            for s in ("packing", "shipping", "receiving", "unpacking")
        }
        out[i] = dict(
            time=int(t) >= last,
            step=valid,
            link=site == a,
            conserved=parent == p["parent"]
            and sorted(children) == sorted(p["children"]),
        )
        site, last = b, int(t)
    return out


def _solve_chemical(p, rows, day):
    tier, tri, use = nums(p, "tier tri use")
    out = {}
    for i, peak, tpq, made, processed, used in rows:
        limit = min(D(500), D(tpq)) if D(tpq) > 0 else tier
        out[i] = dict(
            limit=q(limit),
            tier2=D(peak) >= limit,
            form_r=max(D(made), D(processed)) > tri or D(used) > use,
        )
    return out


def _solve_anchor(p, rows, day):
    rod, ml, temp, gel, cure = nums(p, "rod ml temp gel cure")
    require(all(D(d) > rod for _, d, h, n in rows))
    volume = (
        sum((D(d) ** 2 - rod**2) * D(h) * D(n) for _, d, h, n in rows)
        * PI
        * D("1.15")
        / 4000
    )
    # Supplied reference times at 20 C, illustrative product bands.
    factor = (
        D(4) if temp < 10 else D(2) if temp < 20 else D(1) if temp < 30 else D("0.5")
    )
    return dict(
        ml=q(volume),
        cartridges=ceil(volume / ml),
        gel=q(gel * factor),
        cure=q(cure * factor),
    )


def _solve_floor(p, rows, day):
    mvt, rh, cover, coats = nums(p, "mvt rh cover coats")
    primer = [i for i, a, m, h in rows if D(m) > mvt or D(h) > rh]
    area = sum(D(a) for i, a, m, h in rows)
    return dict(primer=primer, area=q(area), kits=ceil(area * coats / cover))


def _solve_stable(p, rows, day):
    pct, flake, scoop = nums(p, "pct flake scoop")
    require(D("1.5") <= pct <= 2)
    feed = {}
    total = D(0)
    cal = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//Stable//EN"]
    for i, bw, grain, farrier, coggins, deworm in rows:
        hay = D(bw) * pct / 100
        total += hay
        feed[i] = dict(
            hay=q(hay),
            flakes_per_meal=q(hay / (2 * flake)),
            grain_per_meal=q(D(grain) / 2),
            scoops_per_meal=q(D(grain) / (2 * scoop)),
        )
        for event, offset in zip(
            ("Farrier", "Coggins", "Deworm"), (farrier, coggins, deworm)
        ):
            when = date.fromisoformat(day) + timedelta(days=int(offset))
            cal.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{i}-{event}-{day}@p90",
                    f"DTSTAMP:{day.replace('-', '')}T000000Z",
                    f"DTSTART;VALUE=DATE:{when:%Y%m%d}",
                    f"SUMMARY:{i} {event}",
                    "END:VEVENT",
                ]
            )
    return dict(feed=feed, total=q(total), ics="\r\n".join(cal + ["END:VCALENDAR", ""]))


def _solve_rent(p, rows, day):
    rates = list(zip((1, 7, 30), nums(p, "day week month")))
    cost = [D(0)]
    out = {}
    for i, days, off, credit, bill in rows:
        n = int(days) - int(off)
        require(0 <= n <= 3660)
        while len(cost) <= n:
            cost.append(
                min(cost[max(0, len(cost) - span)] + price for span, price in rates)
            )
        due = max(D(0), cost[n] - D(credit))
        out[i] = dict(due=q(due), over=q(max(0, D(bill) - due)))
    return out


# ERG 2024 Tables 1 and 3, highway tank trucks. NOAA CAMEO /unna/1005 and /unna/1017.
ERG = {
    "1005": (
        125,
        (100, ("0.1",), ("0.1",)),
        (500, ("0.5", "0.3", "0.3"), ("1.1", "0.4", "0.4")),
    ),
    "1017": (
        124,
        (200, ("0.2",), ("0.9",)),
        (2000, ("3.5", "2.1", "1.6"), ("4.0", "2.9", "2.4")),
    ),
}


def _solve_spill(p, rows, day):
    require(p["tank"] == "truck")
    wind = ("low", "moderate", "high").index(p["wind"])
    out = {}
    for i, un, size, period in rows:
        guide, small, large = ERG[un]
        feet, days, nights = {"small": small, "large": large}[size]
        miles = {"day": days, "night": nights}[period][wind if size == "large" else 0]
        out[i] = dict(guide=guide, isolate_ft=feet, protect_mi=miles)
    return out


def _solve_wheel(p, rows, day):
    supply, exhaust, s, latent_efficiency, frost = nums(p, "supply exhaust s l frost")
    flow = min(supply, exhaust)
    bypass = sensible = latent = peak = D(0)
    for i, temp, delta, grains, hours in rows:
        if D(temp) < frost:
            bypass += D(hours)
            continue
        a = D("1.08") * flow * D(delta) * s / 100
        b = D("0.68") * flow * D(grains) * latent_efficiency / 100
        peak = max(peak, a + b)
        sensible += a * D(hours)
        latent += b * D(hours)
    return dict(
        sensible=q(sensible),
        latent=q(latent),
        kwh=q((sensible + latent) / D("3412.142")),
        therms=q((sensible + latent) / 100000),
        peak_tons=q(peak / 12000),
        bypass=q(bypass),
    )


def _solve_esd(p, rows, day):
    tested = {i for i, w, m, t in rows if D(t) < D(p["start"])}
    return dict(
        missing=sorted(set(p["roster"]) - tested),
        resistance={
            i: D("0.75") <= D(w) <= 35 and 0 <= D(m) < 1000 for i, w, m, t in rows
        },
    )


def _solve_carbon(p, rows, day):
    direct = indirect = D(0)
    excess = []
    for i, cn, mass, precursor in rows:
        require(re.fullmatch("[0-9]{8}", cn))
        if D(precursor) > D(mass):
            excess.append(i)
        direct += D(mass) * D(p[cn])
        indirect += D(mass) * D(p["power"])
    return dict(
        quarter=(int(day[5:7]) - 1) // 3 + 1,
        direct=q(direct),
        indirect=q(indirect),
        total=q(direct + indirect),
        excess=excess,
    )


def _solve_origin(p, rows, day):
    n = int(p["digits"])
    require(n in (4, 6) and len(p["hs"]) >= n)
    foreign = D(0)
    blocked = []
    for i, hs, value, local in rows:
        require(hs.isdigit() and len(hs) >= n and local in ("0", "1"))
        if local == "0":
            foreign += D(value)
            if hs[:n] == p["hs"][:n]:
                blocked.append(i)
    pct = 100 * foreign / D(p["value"])
    return dict(blocked=blocked, pct=q(pct), ok=not blocked and pct <= D(p["cap"]))


def _solve_depot(p, rows, day):
    # Integer kWh in one-hour slots.
    prices = list(map(D, p["prices"].split("-")))
    cap = ceil(D(p["cap"])) - 1
    require(0 <= cap <= 50 and 1 <= len(prices) <= 12)
    needs = {}
    for i, a, b, kwh in rows:
        require(0 <= int(a) < int(b) <= len(prices) and int(kwh) >= 0)
        needs[i] = [int(a), int(b), int(kwh)]
    # Fill cheap slots first, rerouting prior assignments by augmenting paths.
    slots = [[] for _ in prices]

    def fill(t, seen):
        if t in seen:
            return False
        seen.add(t)
        for i, (a, b, need) in needs.items():
            if a <= t < b and need:
                slots[t].append(i)
                needs[i][2] -= 1
                return True
        for u, assigned in enumerate(slots):
            for i in list(assigned):
                a, b, _ = needs[i]
                if a <= t < b and fill(u, seen):
                    assigned.remove(i)
                    slots[t].append(i)
                    return True
        return False

    for t in sorted(range(len(prices)), key=prices.__getitem__):
        while len(slots[t]) < cap and fill(t, set()):
            pass
    return dict(
        slots=slots,
        ready=all(v[2] == 0 for v in needs.values()),
        cost=q(sum(price * len(s) for price, s in zip(prices, slots))),
    )


def _solve_route(p, rows, day):
    # One mile per minute, waiting allowed. Loss is the percent of pack unavailable.
    kwh, rate, loss, cube = nums(p, "kwh rate loss cube")
    usable = kwh * (100 - loss) / 100
    load = sum(D(r[2]) for r in rows)
    elapsed = miles = D(0)
    late = []
    for i, leg, parcel, opens, closes in rows:
        miles += D(leg)
        elapsed = max(elapsed + D(leg), D(opens))
        if elapsed > D(closes):
            late.append(i)
    soc = 100 * (usable - rate * miles) / usable
    return dict(
        late=late, cube=q(load), soc=q(soc), ok=not late and load <= cube and soc >= 15
    )


SOLVERS = {
    "mfg-ee-component-derating-qa": _solve_stress,
    "mfg-elevator-5min-handling-calc": _solve_traffic,
    "mfg-elevator-hoistway-plumb-qa": _solve_shaft,
    "mfg-endmill-radial-chip-thin": _solve_mill,
    "mfg-eol-ltb-bridge-buy-calc": _solve_buy,
    "mfg-epa-lcr-lead-90th-pct-calc": _solve_water,
    "mfg-epa608-refrigerant-leak-rate": _solve_leak,
    "mfg-epcis-20-trace-chain-qa": _solve_trace,
    "mfg-epcra-tier2-tri-threshold": _solve_chemical,
    "mfg-epoxy-anchor-embed-gel-calc": _solve_anchor,
    "mfg-epoxy-floor-coating-mvt-qa": _solve_floor,
    "mfg-equine-barn-ration-deworm-ics": _solve_stable,
    "mfg-equip-rental-week-month-opt": _solve_rent,
    "mfg-erg-isolation-distance-map": _solve_spill,
    "mfg-erv-wheel-effectiveness-calc": _solve_wheel,
    "mfg-esd-workstation-s2020-log": _solve_esd,
    "mfg-eu-cbam-embedded-carbon": _solve_carbon,
    "mfg-eur1-hs-tariff-shift-check": _solve_origin,
    "mfg-ev-depot-smart-charge-sched": _solve_depot,
    "mfg-ev-van-lastmile-range-plan": _solve_route,
}


def calculate(doc):
    task, entity, day, params, rows = doc
    result = SOLVERS[task](params, rows, day)
    proof = sha256(compact([doc, result]).encode()).hexdigest()[:16]
    return {
        "task_id": task,
        "lines": [
            "Entity: " + entity,
            "Date: " + day,
            "IDs: " + "|".join(r[0] for r in rows),
            "Result: " + compact(result),
            "proof: " + proof,
        ],
    }


def render(raw):
    card = json.loads(raw)
    require(set(card) == {"task_id", "lines"} and card["task_id"] in ROUTES)
    lines = card["lines"]
    require(
        isinstance(lines, list)
        and 2 <= len(lines) <= 16
        and all(isinstance(x, str) for x in lines)
    )
    return calculate(parse(lines, card["task_id"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        print(compact(render(Path(args.input).read_text(encoding="utf-8"))))
    except ValueError as exc:
        print(
            "FIX: "
            + (
                str(exc)
                if str(exc).startswith("set task_id to ")
                else "copy all brief fields exactly"
            )
        )
        return 1
    except (OSError, KeyError, TypeError, ArithmeticError, IndexError):
        print("FIX: check the copied parameters and record fields")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
