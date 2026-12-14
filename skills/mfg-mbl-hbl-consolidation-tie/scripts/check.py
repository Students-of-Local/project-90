"""Four-line manufacturing briefs. Input units and field order are specified per solver."""

import argparse
import hashlib
import json
import re
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP, ROUND_CEILING
from pathlib import Path

TASKS = {
    "mfg-mbl-hbl-consolidation-tie": ["master house tie", "Master", "Houses"],
    "mfg-medgas-brazing-pressure-test": ["brazing pressure test", "Purge", "Pressures"],
    "mfg-medical-dhr-udi-completeness": [
        "device history records",
        "Traveler",
        "Serials",
    ],
    "mfg-megger-ir-ground-fall-test": ["insulation ground test", "Meggers", "Grids"],
    "mfg-method9-opacity-fugitive-dust": ["opacity dust log", "Dust", "Readings"],
    "mfg-micro-hydro-penstock-yield": ["hydro penstock yield", "Penstock", "Flows"],
    "mfg-milkrun-inbound-route-plan": ["milk run pickups", "Truck", "Stops"],
    "mfg-millwork-field-measure-delta": [
        "millwork field fit",
        "Allowances",
        "Openings",
    ],
    "mfg-mining-aba-acid-rock-ratio": ["acid rock balance", "Acid", "Samples"],
    "mfg-monument-sign-footing-led": ["sign footing led", "Design", "Signs"],
    "mfg-motor-vfd-amp-unbalance-qa": ["motor phase balance", "Nameplate", "Phases"],
    "mfg-mrb-quarantine-aging-sla": ["quarantine hold aging", "Hold", "Lots"],
    "mfg-mrf-bale-residue-mass-tie": ["bale residue balance", "Intake", "Bales"],
    "mfg-mro-critical-spare-poisson": ["critical spare stock", "Service", "Spares"],
    "mfg-mrp-net-req-explosion": ["net order planning", "Stock", "Periods"],
    "mfg-msgp-stormwater-benchmark-qa": [
        "stormwater benchmark average",
        "Permit",
        "Outfalls",
    ],
    "mfg-msl-floorlife-bake-clock": ["reel floor life", "Drypack", "Reels"],
    "mfg-msw-route-collection-tieout": ["refuse route billing", "Tipping", "Routes"],
    "mfg-mtr-en10204-31-heat-audit": ["steel heat audit", "Grade", "Heats"],
    "mfg-multilevel-bom-flatten-qty": ["multilevel bom explosion", "Build", "Edges"],
}

PI = D("3.141592653589793238462643383")


def rounded(x, places=3):
    return str(D(x).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP))


def ceil(x):
    return int(x.to_integral_value(rounding=ROUND_CEILING))


def require(condition):
    if not condition:
        raise ValueError("check field counts, units and ranges")


def _solve_manifest(p, r):
    totals = [sum(col) for col in zip(*(map(D, row) for row in r.values()))]
    require(len(totals) == 3 and all(len(x) == 3 for x in r.values()))
    delta = [x - D(p[k]) for x, k in zip(totals, ("cartons", "kg", "cbm"))]
    listed = set(p["list"].split("."))
    return dict(
        totals=list(map(str, totals)),
        delta=list(map(str, delta)),
        orphans=sorted(r.keys() - listed),
        missing=sorted(listed - r.keys()),
        tie=not any(delta) and listed == r.keys(),
    )


def _solve_pressure(p, r):
    # Gauge PSI, Celsius endpoints, elapsed hours and signed nitrogen purge.
    out = {}
    for k, (start, end, c0, c1, h, signed) in r.items():
        atm = D(p["atm"])
        corrected = (D(end) + atm) * (D(c0) + D("273.15")) / (D(c1) + D("273.15")) - atm
        loss = D(start) - corrected
        out[k] = dict(
            loss=rounded(loss),
            ok=D(start) >= 150 and D(h) >= 24 and signed == "Y" and loss <= D(p["tol"]),
        )
    return out


def valid_di(code):
    if code.startswith("+"):
        alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%"
        return (
            bool(re.fullmatch(r"\+[A-Z][A-Z0-9]{3}[A-Z0-9.-]{1,18}[0-9].", code))
            and alphabet[sum(alphabet.index(c) for c in code[:-1]) % 43] == code[-1]
        )
    # GS1 AI 01 or bare GTIN-14.
    if len(code) == 16 and code.startswith("01"):
        code = code[2:]
    return (
        len(code) == 14
        and code.isdigit()
        and any(c != "0" for c in code)
        and sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(code)) % 10 == 0
    )


def _solve_history(p, r):
    out = {}
    for k, (steps, tool, cert, udi) in r.items():
        checks = [
            steps == "1" * int(p["steps"]),
            tool in p["tools"].split("."),
            cert in p["certs"].split("."),
            valid_di(udi),
        ]
        out[k] = dict(checks=checks, complete=all(checks))
    return out


def _solve_insulation(p, r):
    # Supplied correction factor to reference temperature and specified table minimum.
    out = {}
    for k, (ir, factor, ground) in r.items():
        corrected = D(ir) * D(factor)
        out[k] = dict(
            mohm=rounded(corrected),
            insulation=corrected >= D(p["min"]),
            ground=D(ground) <= D(p["ohms"]),
        )
    return out


def _solve_opacity(p, r):
    # Consecutive runs of identical 15-second observations, count and watering flag.
    values = []
    dry = []
    for k, (pct, n, water) in r.items():
        require(0 < int(n) <= 1000 and 0 <= D(pct) <= 100)
        values.extend([D(pct)] * int(n))
        if water != "Y":
            dry.append(k)
    require(len(values) >= 24)
    sums = [sum(values[i : i + 24]) for i in range(len(values) - 23)]
    peak = max(sums) / 24
    return dict(
        windows=len(sums),
        peak=rounded(peak),
        first=sums.index(max(sums)) + 1,
        dry=dry,
        ok=not dry and peak <= D(p["limit"]) and int(p["sec"]) == 15,
    )


def _solve_hydro(p, r):
    # Flow m3/s and equivalent hours in each duration bin, SI pipe dimensions.
    g = D("9.81")
    d = D(p["d"])
    net = {}
    energy = D(0)
    for k, (flow, hours) in r.items():
        q = D(flow)
        speed = 4 * q / (PI * d * d)
        head = max(
            D(0), D(p["head"]) - D(p["f"]) * D(p["len"]) / d * speed**2 / (2 * g)
        )
        net[k] = rounded(head)
        if q >= D(p["min"]):
            energy += g * q * head * D(p["eff"]) * D(hours) / 1000
    return dict(head=net, mwh=rounded(energy, 6))


def _solve_milkrun(p, r):
    # Road miles per leg, arrival and window in minutes, LTL cents. Return leg separate.
    kg = cube = ltl = 0
    miles = D(p["back"])
    late = []
    time = D(p["start"])
    for k, (w, v, leg, lo, hi, cost) in r.items():
        kg += D(w)
        cube += D(v)
        miles += D(leg)
        ltl += int(cost)
        time = max(D(lo), time + 60 * D(leg) / D(p["mph"]))
        if time > D(hi):
            late.append(k)
    cents = int(rounded(miles * D(p["rate"]), 0))
    return dict(
        miles=str(miles),
        cost=cents,
        savings=ltl - cents,
        late=late,
        feasible=not late and kg <= D(p["kg"]) and cube <= D(p["cube"]),
    )


def _solve_fit(p, r):
    out = {}
    for k, row in r.items():
        w, h, pl, sw, sh, sp = map(D, row)
        delta = [w - sw, h - sh, pl - sp]
        out[k] = dict(
            delta=list(map(str, delta)),
            fit=all(-D(p["scribe"]) <= x <= D(p["shim"]) for x in delta[:2])
            and abs(delta[2]) <= D(p["plumb"]),
        )
    return out


def _solve_acid(p, r):
    out = {}
    for k, (s, np) in r.items():
        ap = D(s) * D(p["factor"])
        out[k] = dict(
            ap=str(ap),
            nnp=str(D(np) - ap),
            ratio=rounded(D(np) / ap) if ap else None,
            paf=D(np) < D(p["cut"]) * ap,
        )
    return out


def _solve_sign(p, r):
    # Feet, psf. Select the first rated anchor pattern by wind moment (ft lb).
    out = {}
    for k, row in r.items():
        w, h, d, depth, arm = map(D, row)
        moment = w * h * arm * D(p["psf"])
        pattern = next(
            (
                name
                for name, capacity in (a.split("/") for a in p["bolts"].split("."))
                if D(capacity) >= moment
            ),
            "review",
        )
        count = ceil(w * h * D(p["density"]))
        per = int(D(p["watts"]) * D(".8") / D(p["module"]))
        require(per > 0)
        out[k] = dict(
            cy=rounded(PI * d * d * depth / 108),
            moment=str(moment),
            anchors=pattern,
            modules=count,
            psu24=(count + per - 1) // per,
        )
    return out


def _solve_motor(p, r):
    # Supplied MG-1 curve ordinates at 1..5 percent, linearly interpolated.
    require(len(r) == 3)

    def balance(vals):
        mean = sum(vals) / 3
        return mean, max(abs(v - mean) for v in vals) * 100 / mean

    (v, vu), (a, au) = map(balance, zip(*(map(D, row) for row in r.values())))
    curve = list(map(D, p["curve"].split("/")))
    i = int(vu)
    factor = (
        D(1)
        if vu <= 1
        else D(0)
        if vu > 5
        else curve[4]
        if i == 5
        else curve[i - 1] + (vu - i) * (curve[i] - curve[i - 1])
    )
    kva = D(3).sqrt() * v * a / 1000
    kw = kva * D(p["pf"])
    return dict(
        volts=rounded(vu),
        amps=rounded(au),
        factor=rounded(factor, 5),
        kva=rounded(kva),
        kw=rounded(kw),
        ok=vu <= 5 and kw <= D(p["kw"]) * factor,
    )


def _solve_hold(p, r):
    buckets = {}
    overdue = []
    total = 0
    for k, (defect, since, qty, cents) in r.items():
        days = (date.fromisoformat(p["_date"]) - date.fromisoformat(since)).days
        require(days >= 0)
        buckets.setdefault(defect, {})[k] = days
        if days > int(p["sla"]):
            overdue.append(k)
        total += int(qty) * int(cents)
    return dict(
        days=buckets,
        overdue=overdue,
        cents=total,
        scrap=int(rounded(total * D(p["recover"]), 0)),
    )


def _solve_bales(p, r):
    shipped = sum(D(q) for q, change in r.values())
    delta = sum(D(change) for q, change in r.values())
    gap = D(p["tons"]) - shipped - delta - D(p["residue"])
    return dict(
        shipped=str(shipped),
        delta=str(delta),
        gap=str(gap),
        tie=abs(gap) <= D(p["tons"]) / 100,
    )


def _solve_spares(p, r):
    out = {}
    for k, (rate, days) in r.items():
        mean = D(rate) * D(days) / D(p["year"])
        require(0 <= mean <= 1000 and 0 < D(p["risk"]) <= D(".01"))
        term = cdf = (-mean).exp()
        n = 0
        while 1 - cdf > D(p["risk"]):
            n += 1
            term *= mean / n
            cdf += term
            require(n < 3000)
        out[k] = dict(stock=n, risk=rounded(1 - cdf, 9))
    return out


def _solve_mrp(p, r):
    onhand = int(p["open"])
    lot = int(p["lot"])
    require(lot > 0)
    out = {}
    for i, (k, (gross, po)) in enumerate(r.items(), 1):
        onhand += int(po) - int(gross)
        net = max(0, -onhand)
        receipt = (net + lot - 1) // lot * lot
        onhand += receipt
        out[k] = dict(
            net=net,
            receipt=receipt,
            balance=onhand,
            release=i - int(p["lead"]) if receipt else None,
        )
    return out


def _solve_storm(p, r):
    # Each outfall/pollutant carries prior AIM level and chronological quarterly results.
    out = {}
    for k, (prior, *qs) in r.items():
        require(len(qs) >= 4 and 0 <= int(prior) <= 3)
        avgs = [sum(map(D, qs[i : i + 4])) / 4 for i in range(len(qs) - 3)]
        level = min(3, int(prior) + 1) if avgs[-1] > D(p["limit"]) else 0
        out[k] = dict(pollutant=p["analyte"], averages=list(map(str, avgs)), tier=level)
    return out


def _solve_floor(p, r):
    # Package-specific RH acceleration factors and prescribed bake schedule supplied by shop.
    limits = {"2": 8760, "2a": 672, "3": 168, "4": 72, "5": 48, "5a": 24}
    out = {}
    for k, (level, *events) in r.items():
        require(events and len(events) % 2 == 0)
        used = sum(
            D(h) * (D(p["wet"]) if D(rh) > 60 else 1)
            for h, rh in zip(events[::2], events[1::2])
        )
        remaining = limits[level] - used
        out[k] = dict(
            hours=str(used),
            remaining=str(remaining),
            bake=p["bake"] if remaining <= 0 else None,
        )
    return out


def _solve_refuse(p, r):
    out = {}
    for k, row in r.items():
        hours, lifts, planned, gps, tons, bill = map(D, row)
        require(0 <= gps <= planned)
        cost = int(rounded(tons * D(p["rate"]) + D(p["fee"]), 0))
        out[k] = dict(
            tph=rounded(tons / hours),
            lph=rounded(lifts / hours),
            missed=rounded(100 * (planned - gps) / planned),
            due=cost,
            difference=int(bill) - cost,
            tie=bill == cost,
        )
    return out


def _solve_heat(p, r):
    p = dict(p, **dict(zip(("yield", "low", "high", "elong"), p["mp"].split("/"))))
    # Chemistry in hundredths of a percent. Mechanical limits from the supplied grade.
    out = {}
    for k, row in r.items():
        c, mn, cr, mo, v, ni, cu, y, t, e = map(D, row)
        cev = (c + mn / 6 + (cr + mo + v) / 5 + (ni + cu) / 15) / 100
        out[k] = dict(
            cev=rounded(cev, 6),
            chemistry=cev <= D(p["max"]),
            mechanical=y >= D(p["yield"])
            and D(p["low"]) <= t <= D(p["high"])
            and e >= D(p["elong"]),
        )
    return out


def _solve_bom(p, r):
    children = {}
    for edge, (parent, part, qty) in r.items():
        require(D(qty) > 0)
        children.setdefault(parent, []).append((part, D(qty)))
    seen = set()
    leaves = {}

    def visit(part, count, path):
        require(part not in path)
        if part not in children:
            leaves[part] = leaves.get(part, 0) + count
            return
        seen.add(part)
        for child, mult in children[part]:
            visit(child, count * mult, path | {part})

    visit(p["root"], D(p["qty"]), set())
    require(seen == children.keys())
    return {k: str(v) for k, v in leaves.items()}


SOLVERS = dict(
    zip(
        TASKS,
        (
            _solve_manifest,
            _solve_pressure,
            _solve_history,
            _solve_insulation,
            _solve_opacity,
            _solve_hydro,
            _solve_milkrun,
            _solve_fit,
            _solve_acid,
            _solve_sign,
            _solve_motor,
            _solve_hold,
            _solve_bales,
            _solve_spares,
            _solve_mrp,
            _solve_storm,
            _solve_floor,
            _solve_refuse,
            _solve_heat,
            _solve_bom,
        ),
    )
)


# The checker receives canonical briefs, never the student's tolerant card.
def parse(lines):
    cue, header, params, records = lines
    (task,) = (
        t
        for t, (_, a, b) in TASKS.items()
        if params.startswith(a + ": ") and records.startswith(b + ": ")
    )
    require(cue == "Task: " + TASKS[task][0] and header.startswith("Entity: "))
    entity, day = header[8:].split(" | Date: ")
    require(entity and date.fromisoformat(day))
    p = dict(pair.split("=", 1) for pair in params.split(": ", 1)[1].split("; "))
    p["_date"] = day
    rows = [row.split("|") for row in records.split(": ", 1)[1].split("; ")]
    r = {row[0]: row[1:] for row in rows}
    require(len(r) == len(rows))
    return task, entity, p, r


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def result(task, entity, p, r):
    answer = SOLVERS[task](p, r)
    lines = [
        "Entity: " + entity,
        "Date: " + p["_date"],
        "records: " + "|".join(r),
        "answer: " + compact(answer),
    ]
    proof = hashlib.sha256(
        compact([task, entity, p, list(r.items()), answer]).encode()
    ).hexdigest()[:16]
    return dict(task_id=task, lines=lines + ["proof: " + proof])


def _grade_manifest(a, p, r):
    return a["tie"] == (
        set(p["list"].split(".")) == r.keys()
        and all(
            sum(D(row[i]) for row in r.values()) == D(p[key])
            for i, key in enumerate(("cartons", "kg", "cbm"))
        )
    )


def _grade_pressure(a, p, r):
    return all(
        a[k]["ok"]
        == (
            D(h) >= 24
            and D(s) >= 150
            and sign == "Y"
            and (D(e) + D(p["atm"])) * (D(x) + D("273.15"))
            >= (D(s) + D(p["atm"]) - D(p["tol"])) * (D(y) + D("273.15"))
        )
        for k, (s, e, x, y, h, sign) in r.items()
    )


def _grade_history(a, p, r):
    return all(
        a[k]["complete"] == all(a[k]["checks"])
        and a[k]["checks"][3] == valid_di(row[-1])
        for k, row in r.items()
    )


def _grade_insulation(a, p, r):
    return all(
        a[k]["ground"] == (D(g) <= D(p["ohms"]))
        and a[k]["insulation"] == (D(m) * D(f) >= D(p["min"]))
        for k, (m, f, g) in r.items()
    )


def _grade_opacity(a, p, r):
    return a["windows"] == sum(int(row[1]) for row in r.values()) - 23 and set(
        a["dry"]
    ) == {k for k, row in r.items() if row[2] != "Y"}


def _grade_hydro(a, p, r):
    return (
        all(
            0 <= D(h) <= D(p["head"]) and (D(r[k][0]) != 0 or D(h) == D(p["head"]))
            for k, h in a["head"].items()
        )
        and D(a["mwh"]) >= 0
    )


def _grade_milkrun(a, p, r):
    return a["cost"] + a["savings"] == sum(int(v[-1]) for v in r.values()) and D(
        a["miles"]
    ) == D(p["back"]) + sum(D(v[2]) for v in r.values())


def _grade_fit(a, p, r):
    return all(
        D(x) + D(r[k][i + 3]) == D(r[k][i])
        for k, v in a.items()
        for i, x in enumerate(v["delta"])
    )


def _grade_acid(a, p, r):
    return all(
        D(v["nnp"]) + D(v["ap"]) == D(r[k][1]) and D(v["ap"]) == D("31.25") * D(r[k][0])
        for k, v in a.items()
    )


def _grade_sign(a, p, r):
    cap = int(D(p["watts"]) * D(".8") / D(p["module"]))
    return all(
        (v["psu24"] - 1) * cap < v["modules"] <= v["psu24"] * cap
        and v["cy"] == rounded(PI * (D(r[k][2]) / 2) ** 2 * D(r[k][3]) / 27)
        for k, v in a.items()
    )


def _grade_motor(a, p, r):
    return all(
        a[key]
        == rounded(
            100 * max(abs(3 * D(x) - sum(map(D, col))) for x in col) / sum(map(D, col))
        )
        for key, col in zip(("volts", "amps"), zip(*r.values()))
    )


def _grade_hold(a, p, r):
    return a["cents"] == sum(int(q) * int(c) for _, _, q, c in r.values()) and set(
        a["overdue"]
    ) == {
        k
        for k, row in r.items()
        if (date.fromisoformat(p["_date"]) - date.fromisoformat(row[1])).days
        > int(p["sla"])
    }


def _grade_bales(a, p, r):
    return D(a["gap"]) + D(p["residue"]) + sum(D(x) + D(y) for x, y in r.values()) == D(
        p["tons"]
    )


def _grade_spares(a, p, r):
    for k, (rate, days) in r.items():
        m = D(rate) * D(days) / D(p["year"])
        n = a[k]["stock"]
        term = (-m).exp()
        tail = D(1)
        for j in range(n):
            tail -= term
            term *= m / (j + 1)
        if not tail - term <= D(p["risk"]) < tail:
            return False
    return True


def _grade_mrp(a, p, r):
    balance = int(p["open"])
    for k, (gross, po) in r.items():
        balance += int(po) - int(gross) + a[k]["receipt"]
        if a[k]["receipt"] % int(p["lot"]) or balance != a[k]["balance"] or balance < 0:
            return False
    return True


def _grade_storm(a, p, r):
    return all(
        D(v["averages"][-1]) * 4 == sum(map(D, r[k][-4:]))
        and (v["tier"] > 0) == (D(v["averages"][-1]) > D(p["limit"]))
        for k, v in a.items()
    )


def _grade_floor(a, p, r):
    return all(
        (v["bake"] is not None) == (D(v["remaining"]) <= 0) and D(v["hours"]) >= 0
        for v in a.values()
    )


def _grade_refuse(a, p, r):
    return all(
        v["due"] + v["difference"] == int(r[k][-1])
        and v["tie"] == (v["difference"] == 0)
        for k, v in a.items()
    )


def _grade_heat(a, p, r):
    for k, row in r.items():
        c, mn, cr, mo, v, ni, cu = map(D, row[:7])
        if a[k]["cev"] != rounded(
            (30 * c + 5 * mn + 6 * (cr + mo + v) + 2 * (ni + cu)) / 3000, 6
        ):
            return False
    return True


def _grade_bom(a, p, r):
    need = {p["root"]: D(p["qty"])}
    pending = list(r.values())
    while pending:
        children = {row[1] for row in pending}
        ready = [row for row in pending if row[0] not in children]
        if not ready:
            return False
        for parent, child, q in ready:
            need[child] = need.get(child, 0) + need[parent] * D(q)
        pending = [row for row in pending if row not in ready]
    return {k: D(v) for k, v in a.items()} == {
        k: v for k, v in need.items() if k not in {x[0] for x in r.values()}
    }


GRADERS = dict(
    zip(
        TASKS,
        (
            _grade_manifest,
            _grade_pressure,
            _grade_history,
            _grade_insulation,
            _grade_opacity,
            _grade_hydro,
            _grade_milkrun,
            _grade_fit,
            _grade_acid,
            _grade_sign,
            _grade_motor,
            _grade_hold,
            _grade_bales,
            _grade_spares,
            _grade_mrp,
            _grade_storm,
            _grade_floor,
            _grade_refuse,
            _grade_heat,
            _grade_bom,
        ),
    )
)


def unique_keys(pairs):
    require(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def check_runtime(brief, text):
    doc = parse(brief.splitlines())
    if json.loads(text, object_pairs_hook=unique_keys) != result(*doc):
        return [
            "FIX: preserve the task cue, entity, date, record IDs and every original field exactly"
        ]
    return []


def check_grade(case, text):
    issues = check_runtime(case["input"], text)
    if issues:
        return issues
    task, _, p, r = parse(case["input"].splitlines())
    obj = json.loads(text)
    if obj != case["expected"] or not GRADERS[task](
        json.loads(obj["lines"][3][8:]), p, r
    ):
        return ["FAIL: domain reconciliation or hidden payload mismatch"]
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
        text = Path(args.output).read_text()
        phase = args.mode or args.phase
        if phase == "runtime":
            issues = check_runtime(case["input"], text)
        elif phase == "grade":
            issues = check_grade(case, text)
        else:
            issues = ["FIX: choose runtime or grade"]
    except Exception:
        issues = ["FIX: provide a valid brief and compact rendered JSON"]
    print("\n".join(issues) if issues else "PASS")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
