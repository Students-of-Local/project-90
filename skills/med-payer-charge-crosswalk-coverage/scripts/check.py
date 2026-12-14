"""Standalone arithmetic for compact administrative extracts. All currency is in cents."""

import argparse
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path


def pack(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def rounded(x, unit="0.01"):
    return str(D(x).quantize(D(unit), rounding=ROUND_HALF_UP))


def digits(value, n):
    return len(value) == n and value.isascii() and value.isdigit()


def _solve_charge(p, rows, day):
    active = [r for r in rows if r[1] == "1"]
    missing = [
        i
        for i, _, code, rev, mod in active
        if code not in p["live"].split(",")
        or not re.fullmatch("[A-Z0-9]{5}", code)
        or not digits(rev, 4)
        or rev not in p["rev"].split(",")
        or not re.fullmatch("[A-Z0-9]{2}", mod)
    ]
    return dict(
        revenue_errors=[
            i
            for i, _, _, rev, _ in active
            if not digits(rev, 4) or rev not in p["rev"].split(",")
        ],
        active=len(active),
        mapped=len(active) - len(missing),
        missing=missing,
        complete=not missing,
    )


def _solve_carrier(p, rows, day):
    codes = {i: n.zfill(5) for i, n, *_ in rows}
    bad = []
    for i, n, edi, hpid, state in rows:
        if not (
            digits(codes[i], 5)
            and digits(hpid, 10)
            and state == "live"
            and edi in p["edi"].split(",")
            and codes[i] not in p["merged"].split(",")
        ) or any(
            j != i and (codes[j] == codes[i] or e == edi or h == hpid)
            for j, _, e, h, _ in rows
        ):
            bad.append(i)
    return dict(naic=codes, invalid=bad)


def _solve_matrix(p, rows, day):
    rules = {}
    for rule in p.values():
        plan, code, pos, pa, portal = rule.split(",")
        key = plan, code, pos
        if key in rules:
            raise ValueError
        rules[key] = [pa, portal]
    return dict(
        routes={
            i: rules.get(tuple(fields), ["unknown", "review"]) for i, *fields in rows
        }
    )


def _solve_turnaround(p, rows, day):
    out = {}
    for i, kind, start, end in rows:
        a, b = [datetime.strptime(x, "%Y%m%d%H") for x in (start, end)]
        hours = (b - a) // timedelta(hours=1)
        days = (b.date() - a.date()).days
        if hours < 0:
            raise ValueError
        business = sum((a.weekday() + j + 1) % 7 < 5 for j in range(days))
        out[i] = [hours, days, business, hours > int(p[kind])]
    return dict(elapsed=out)


def _solve_network(p, rows, day):
    rates = {}
    bad = []
    for i, ref, code, kind, cents in rows:
        if (
            ref not in p
            or kind not in ("negotiated", "fee", "derived", "perdiem", "percentage")
            or int(cents) <= 0
        ):
            bad.append(i)
            continue
        for provider in p[ref].split(","):
            npi, tin = provider.split("/")
            key = ",".join([npi, tin, code])
            value = [kind, int(cents)]
            if key in rates and rates[key] != value:
                bad.append(i)
            else:
                rates[key] = value
    return dict(
        csv=[f"{k},{v[0]},{v[1]}" for k, v in sorted(rates.items())], invalid=bad
    )


def _solve_margin(p, rows, day):
    net = {
        i: int(paid) + int(fee) - int(cost) - int(copay) - int(p["dir"]) - int(p["tx"])
        for i, paid, fee, cost, copay in rows
    }
    return dict(net=net, total=sum(net.values()))


def _solve_reversal(p, rows, day):
    live = {}
    bad = []
    seen = set()
    for i, kind, auth, cycle, amt in rows:
        if cycle != p["month"]:
            bad.append(i)
        elif kind == "B1" and auth not in seen:
            live[auth] = int(amt)
            seen.add(auth)
        elif kind == "B2" and live.get(auth) == int(amt):
            del live[auth]
        else:
            bad.append(i)
    net = sum(live.values())
    return dict(
        other_cycles=[r[0] for r in rows if r[3] != p["month"]],
        surviving=live,
        net=net,
        invalid=bad,
        balanced=net == int(p["check"]) and not bad,
    )


def _solve_atom(p, rows, day):
    last = {}
    counts = {}
    bad = []
    for i, tag, chain, res, occ, b in rows:
        n = int(res)
        if (
            tag not in ("ATOM", "HETATM")
            or not D(occ).is_finite()
            or not 0 <= D(occ) <= 1
            or not D(b).is_finite()
            or n < last.get(chain, n)
        ):
            bad.append(i)
        last[chain] = n
        counts[chain] = counts.get(chain, 0) + 1
    return dict(
        nonfinite=[i for i, *_, b in rows if not D(b).is_finite()],
        chains=counts,
        invalid=bad,
        resolution=0 < D(p["res"]) <= D(p["max"]),
    )


def _solve_asap(p, rows, day):
    # Each compact record represents one file, with ordered segment names separated by commas.
    bad = []
    for i, seq, ncpdp, dea, ndc, hours in rows:
        tags = seq.split(",")
        valid = bool(re.fullmatch("[A-Z]{2}[0-9]{7}", dea))
        if valid:
            nums = list(map(int, dea[2:]))
            valid = (sum(nums[:6:2]) + 2 * sum(nums[1:6:2])) % 10 == nums[6]
        if not (
            tags == "TH IS PHA PAT DSP PRE TP TT".split()
            and len(tags) == int(p["tt02"])
            and digits(ncpdp, 7)
            and digits(ndc, 11)
            and valid
            and 0 <= int(hours) <= int(p["hours"])
        ):
            bad.append(i)
    return dict(
        errors=bad,
        ready=not bad,
        late=[r[0] for r in rows if int(r[-1]) > int(p["hours"])],
        count_errors=[r[0] for r in rows if len(r[1].split(",")) != int(p["tt02"])],
    )


def _solve_review(p, rows, day):
    # Age in months, completed charts, due charts, blood used, returned, complaints.
    sums = {}
    for i, provider, age, *metrics in rows:
        if 0 <= int(age) < 6:
            sums[provider] = [
                a + int(b) for a, b in zip(sums.get(provider, [0] * 5), metrics)
            ]
    scores = {}
    for key, (done, total, used, back, issues) in sums.items():
        rate = D(100) * done / total if total else None
        scores[key] = [
            rounded(rate) if total else None,
            used,
            back,
            issues,
            rate is None or rate < D(p["pct"]) or issues > int(p["complaints"]),
        ]
    return dict(scores=scores)


def _solve_package(p, rows, day):
    totals = {}
    conflict = []
    for i, ndc, qty, eligible, medicaid in rows:
        if not digits(ndc, 11):
            raise ValueError
        if eligible == "1":
            if medicaid == "1" and p["out"] == "1":
                conflict.append(i)
            else:
                totals[ndc] = totals.get(ndc, D(0)) + D(qty)
    return dict(
        orders={
            k: [int(v // D(p["size"])), str(v % D(p["size"]))]
            for k, v in totals.items()
        },
        conflicts=conflict,
    )


def _solve_formulary(p, rows, day):
    drugs = {}
    bad = []
    for i, name, rx, ndc, tier, pa, st, ql in rows:
        key = rx + ":" + ndc
        value = dict(
            name=name.lower(), tier=int(tier), pa=pa == "1", st=st == "1", limit=int(ql)
        )
        if (
            not (
                rx.isdigit()
                and digits(ndc, 11)
                and int(p["min"]) <= int(tier) <= int(p["max"])
                and pa in ("0", "1")
                and st in ("0", "1")
                and int(ql) >= 0
            )
            or drugs.get(key, value) != value
        ):
            bad.append(i)
        else:
            drugs[key] = value
    return dict(drugs=drugs, invalid=bad)


def _solve_cold(p, rows, day):
    lo, hi = map(D, p["range"].split(","))
    outside = {i: int(minutes) for i, temp, minutes in rows if not lo <= D(temp) <= hi}
    used = sum(outside.values())
    return dict(
        outside=outside,
        used=used,
        left=int(p["minutes"]) - used,
        over=used > int(p["minutes"]),
    )


def density(token):
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    if not re.fullmatch("[A-Za-z0-9+/]+={0,2}", token) or len(token) % 4:
        return None
    bits = "".join(format(alphabet.index(c), "06b") for c in token.rstrip("="))
    n = len(token) // 4 * 24 - 8 * token.count("=")
    if "1" in bits[n:]:
        return None
    return n, bits.count("1")


def _solve_bloom(p, rows, day):
    low, high = map(int, p["pct"].split(","))
    bad = []
    ones = {}
    for i, version, token, columns in rows:
        n, count = density(token) or (0, 0)
        ones[i] = count
        if not (
            n == int(p["bits"])
            and low * n <= 100 * count <= high * n
            and version == p["hmac"]
            and set(columns.split(",")) <= {"id", "hash", "version"}
        ):
            bad.append(i)
    return dict(
        popcount=ones,
        invalid=bad,
        versions=[i for i, v, _, _ in rows if v != p["hmac"]],
        extra_columns=[
            i for i, _, _, c in rows if set(c.split(",")) - {"id", "hash", "version"}
        ],
    )


def _solve_calendar(p, rows, day):
    events = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//Renewals//EN"]
    for i, start, end in rows:
        a, b = map(date.fromisoformat, (start, end))
        if a <= day <= b:
            dates = [
                ("renew" + x, b - timedelta(days=int(x)))
                for x in sorted(set(p["lead"].split(",")))
            ]
            for kind, when in dates + [("retro", a + timedelta(days=int(p["retro"])))]:
                events.extend(
                    [
                        "BEGIN:VEVENT",
                        f"UID:{i}-{kind}-{day}@p90",
                        f"DTSTAMP:{day:%Y%m%d}T000000Z",
                        f"DTSTART;VALUE=DATE:{when:%Y%m%d}",
                        f"SUMMARY:{kind} {i}",
                        "END:VEVENT",
                    ]
                )
    return dict(ics="\r\n".join(events + ["END:VCALENDAR", ""]))


def _solve_ledger(p, rows, day):
    start, end = map(date.fromisoformat, p["window"].split(","))
    left = int(p["units"])
    outside = []
    for i, dos, units in rows:
        if start <= date.fromisoformat(dos) <= end:
            left -= int(units)
        else:
            outside.append(i)
    return dict(
        left=left, outside=outside, alert=bool(outside) or left <= int(p["low"])
    )


def _solve_kappa(p, rows, day):
    groups = []
    for i, doi, pmid, title, a, b in rows:
        keys = {
            (j, v)
            for j, v in enumerate(
                [doi.lower(), pmid, re.sub("[^a-z0-9]", "", title.lower())]
            )
            if v not in ("", "NA", "na")
        }
        match = [g for g in groups if g[0] & keys]
        if not match:
            groups.append([keys, a, b, i])
        else:
            match[0][0].update(keys)
            for g in match[1:]:
                match[0][0].update(g[0])
                groups.remove(g)
    n = len(groups)
    agree = sum(a == b for _, a, b, _ in groups)
    chance = sum(
        sum(a == v for _, a, b, _ in groups) * sum(b == v for _, a, b, _ in groups)
        for v in p.values()
    )
    return dict(
        kept=[g[-1] for g in groups],
        agreement=rounded(D(100) * agree / n),
        kappa=rounded(D(n * agree - chance) / (n * n - chance), "0.0001")
        if chance != n * n
        else None,
    )


def _solve_interest(p, rows, day):
    charges = {}
    for i, start, end, cents in rows:
        late = max(
            0,
            (date.fromisoformat(end) - date.fromisoformat(start)).days - int(p["days"]),
        )
        charges[i] = [late, int(rounded(D(cents) * late * D(p["apr"]) / 36500, "1"))]
    return dict(charges=charges, total=sum(v[1] for v in charges.values()))


def _solve_directory(p, rows, day):
    bad = []
    ages = {}
    for i, npi, specialty, address, phone, accept, stamp in rows:
        ages[i] = (day - date.fromisoformat(stamp)).days
        valid = (
            digits(npi, 10)
            and sum(
                sum(map(int, str(int(c) * (2 if j % 2 else 1))))
                for j, c in enumerate(reversed("80840" + npi))
            )
            % 10
            == 0
        )
        if not (
            valid
            and specialty != "NA"
            and address != "NA"
            and digits(phone, int(p["phone"]))
            and accept in ("Y", "N")
            and 0 <= ages[i] <= int(p["days"])
        ):
            bad.append(i)
    return dict(ages=ages, invalid=bad)


def _solve_fold(p, rows, day):
    values = {}
    flags = []
    for i, rep, house in rows:
        if i == "NTC":
            if rep != "NA":
                flags.append(i)
            continue
        xs = list(map(D, rep.split(",")))
        mean = sum(xs) / len(xs)
        sd = (sum((x - mean) ** 2 for x in xs) / (len(xs) - 1)).sqrt()
        if sd > D(p["sd"]):
            flags.append(i)
        delta = mean - D(house)
        diff = delta - D(p["base"])
        values[i] = [
            rounded(mean),
            rounded(sd),
            rounded(delta),
            rounded(diff),
            rounded(D(2) ** (-diff), "0.000001"),
        ]
    return dict(values=values, flags=flags)


def answer(task, entity, stamp, params, records):
    pairs = [x.strip().split("=", 1) for x in params.split(";")]
    p = {k.strip(): v.strip() for k, v in pairs}
    rows = [[f.strip() for f in row.split("|")] for row in records.split(";")]
    ids = [row[0] for row in rows]
    if len(p) != len(pairs) or len(set(ids)) != len(ids) or not all(ids) or not entity:
        raise ValueError
    result = ROUTES[task][3](p, rows, date.fromisoformat(stamp))
    digest = hashlib.sha256(
        pack([task, entity, stamp, p, rows, result]).encode()
    ).hexdigest()[:16]
    return dict(
        task_id=task,
        lines=[
            "Entity: " + entity,
            "Date: " + stamp,
            "IDs: " + ",".join(ids),
            "Result: " + pack(result),
            "proof: " + digest,
        ],
    )


ROUTES = {
    "med-payer-charge-crosswalk-coverage": (
        "charge map coverage",
        "Codebook",
        "Orders",
        _solve_charge,
    ),
    "med-payer-naic-edi-id-crosswalk": (
        "carrier ID crosswalk",
        "Partners",
        "Carriers",
        _solve_carrier,
    ),
    "med-payer-pa-rule-matrix-lookup": (
        "prior authorization matrix",
        "Rules",
        "Bookings",
        _solve_matrix,
    ),
    "med-payer-prior-auth-turnaround-log": (
        "authorization turnaround",
        "Limits",
        "Decisions",
        _solve_turnaround,
    ),
    "med-payer-tic-innetwork-chunk": (
        "network rate join",
        "Providers",
        "Rates",
        _solve_network,
    ),
    "med-pbm-nadac-mac-dir-margin-audit": (
        "dispense net margin",
        "Fees",
        "Fills",
        _solve_margin,
    ),
    "med-pbm-ncpdp-b1-b2-reversal-tie": (
        "claim reversal settlement",
        "Cycle",
        "Claims",
        _solve_reversal,
    ),
    "med-pdb-mmcif-coord-header-lint": (
        "coordinate header audit",
        "Header",
        "Atoms",
        _solve_atom,
    ),
    "med-pdmp-asap-42b-file-validator": (
        "dispense file validation",
        "Trailer",
        "Segments",
        _solve_asap,
    ),
    "med-peer-review-fppe-oppe-metrics": (
        "provider review metrics",
        "Targets",
        "Reviews",
        _solve_review,
    ),
    "med-pharmacy-340b-split-accumulator": (
        "eligible package replenishment",
        "Packages",
        "Dispenses",
        _solve_package,
    ),
    "med-pharmacy-formulary-rxcui-tier": (
        "formulary drug tiers",
        "Plan",
        "Drugs",
        _solve_formulary,
    ),
    "med-pharmacy-temp-stability-budget": (
        "cold storage excursions",
        "Budget",
        "Logs",
        _solve_cold,
    ),
    "med-pprl-bloom-filter-hash-lint": (
        "linkage filter audit",
        "Filter",
        "Tokens",
        _solve_bloom,
    ),
    "med-prior-auth-expiry-ics": (
        "renewal reminder calendar",
        "Offsets",
        "Windows",
        _solve_calendar,
    ),
    "med-prior-auth-unit-ledger": (
        "authorization unit ledger",
        "Approval",
        "Visits",
        _solve_ledger,
    ),
    "med-prisma-citation-dedup-kappa": (
        "citation agreement score",
        "Labels",
        "Papers",
        _solve_kappa,
    ),
    "med-prompt-pay-interest-calc": (
        "late payment interest",
        "Clock",
        "Payments",
        _solve_interest,
    ),
    "med-provider-directory-caa-90d-sla": (
        "directory age",
        "Fresh",
        "Listings",
        _solve_directory,
    ),
    "med-qpcr-ct-deltadelta-fold-calc": (
        "replicate fold change",
        "Reference",
        "Readings",
        _solve_fold,
    ),
}


def _grade_charge(r, p, rows):
    return r["mapped"] + len(r["missing"]) == r["active"] == sum(
        x[1] == "1" for x in rows
    ) and r["complete"] == (r["mapped"] == r["active"])


def _grade_carrier(r, p, rows):
    return all(
        r["naic"][i] == n.rjust(5, "0") and (state == "live" or i in r["invalid"])
        for i, n, _, _, state in rows
    )


def _grade_matrix(r, p, rows):
    return all(
        r["routes"][i]
        == next(
            (x.split(",")[3:] for x in p.values() if x.split(",")[:3] == fields),
            ["unknown", "review"],
        )
        for i, *fields in rows
    )


def _grade_turnaround(r, p, rows):
    return all(
        0 <= work <= days and (hours > int(p[kind])) == late
        for i, kind, *_ in rows
        for hours, days, work, late in [r["elapsed"][i]]
    )


def _grade_network(r, p, rows):
    return len(set(x.rsplit(",", 2)[0] for x in r["csv"])) == len(r["csv"]) and all(
        int(x.split(",")[-1]) > 0 for x in r["csv"]
    )


def _grade_margin(r, p, rows):
    return r["total"] + len(rows) * (int(p["tx"]) + int(p["dir"])) == sum(
        int(a) + int(b) - int(c) - int(d) for _, a, b, c, d in rows
    )


def _grade_reversal(r, p, rows):
    return r["net"] == sum(
        (1 if kind == "B1" else -1) * int(amt)
        for i, kind, _, _, amt in rows
        if i not in r["invalid"]
    ) and r["balanced"] == (not r["invalid"] and r["net"] == int(p["check"]))


def _grade_atom(r, p, rows):
    return sum(r["chains"].values()) == len(rows) and all(
        i in r["invalid"] or D(b).is_finite() and D(o).is_finite() and 0 <= D(o) <= 1
        for i, _, _, _, o, b in rows
    )


def _grade_asap(r, p, rows):
    return r["ready"] == (not r["errors"]) and all(
        i in r["errors"]
        or len(seq.split(",")) == int(p["tt02"])
        and int(h) <= int(p["hours"])
        for i, seq, _, _, _, h in rows
    )


def _grade_review(r, p, rows):
    return all(
        value[1:4]
        == [
            sum(int(x[j]) for x in rows if x[1] == key and 0 <= int(x[2]) < 6)
            for j in (5, 6, 7)
        ]
        for key, value in r["scores"].items()
    )


def _grade_package(r, p, rows):
    return all(
        n * D(p["size"]) + D(rem)
        == sum(
            D(q)
            for i, code, q, e, m in rows
            if code == k and e == "1" and i not in r["conflicts"]
        )
        and 0 <= D(rem) < D(p["size"])
        for k, (n, rem) in r["orders"].items()
    )


def _grade_formulary(r, p, rows):
    return all(
        int(p["min"]) <= v["tier"] <= int(p["max"]) and digits(k.split(":")[1], 11)
        for k, v in r["drugs"].items()
    )


def _grade_cold(r, p, rows):
    return sum(r["outside"].values()) + r["left"] == int(p["minutes"]) and r[
        "over"
    ] == (r["left"] < 0)


def _grade_bloom(r, p, rows):
    lo, hi = map(int, p["pct"].split(","))
    return all(
        i in r["invalid"] or lo * int(p["bits"]) <= 100 * n <= hi * int(p["bits"])
        for i, n in r["popcount"].items()
    )


def _grade_calendar(r, p, rows):
    lines = r["ics"].splitlines()
    return (
        lines.count("BEGIN:VEVENT")
        == lines.count("END:VEVENT")
        == len({x for x in lines if x.startswith("UID:")})
        == sum(x.startswith("DTSTART;") for x in lines)
    )


def _grade_ledger(r, p, rows):
    return r["left"] + sum(int(n) for i, _, n in rows if i not in r["outside"]) == int(
        p["units"]
    ) and r["alert"] == (bool(r["outside"]) or r["left"] <= int(p["low"]))


def _grade_kappa(r, p, rows):
    kept = [x for x in rows if x[0] in r["kept"]]
    return r["agreement"] == rounded(
        100 * D(sum(x[-1] == x[-2] for x in kept)) / len(kept)
    ) and (r["kappa"] is None or abs(D(r["kappa"])) <= 1)


def _grade_interest(r, p, rows):
    return r["total"] == sum(v[1] for v in r["charges"].values()) and all(
        v[0] >= 0 and (v[0] or not v[1]) for v in r["charges"].values()
    )


def _grade_directory(r, p, rows):
    return all(
        i in r["invalid"] or 0 <= age <= int(p["days"]) for i, age in r["ages"].items()
    )


def _grade_fold(r, p, rows):
    return all(
        D(v[1]) >= 0
        and D(v[4]) >= 0
        and abs(D(v[2]) - D(p["base"]) - D(v[3])) <= D(".01")
        for v in r["values"].values()
    ) and all((i in r["flags"]) == (rep != "NA") for i, rep, _ in rows if i == "NTC")


GRADERS = {
    "med-payer-charge-crosswalk-coverage": _grade_charge,
    "med-payer-naic-edi-id-crosswalk": _grade_carrier,
    "med-payer-pa-rule-matrix-lookup": _grade_matrix,
    "med-payer-prior-auth-turnaround-log": _grade_turnaround,
    "med-payer-tic-innetwork-chunk": _grade_network,
    "med-pbm-nadac-mac-dir-margin-audit": _grade_margin,
    "med-pbm-ncpdp-b1-b2-reversal-tie": _grade_reversal,
    "med-pdb-mmcif-coord-header-lint": _grade_atom,
    "med-pdmp-asap-42b-file-validator": _grade_asap,
    "med-peer-review-fppe-oppe-metrics": _grade_review,
    "med-pharmacy-340b-split-accumulator": _grade_package,
    "med-pharmacy-formulary-rxcui-tier": _grade_formulary,
    "med-pharmacy-temp-stability-budget": _grade_cold,
    "med-pprl-bloom-filter-hash-lint": _grade_bloom,
    "med-prior-auth-expiry-ics": _grade_calendar,
    "med-prior-auth-unit-ledger": _grade_ledger,
    "med-prisma-citation-dedup-kappa": _grade_kappa,
    "med-prompt-pay-interest-calc": _grade_interest,
    "med-provider-directory-caa-90d-sla": _grade_directory,
    "med-qpcr-ct-deltadelta-fold-calc": _grade_fold,
}


def source(brief):
    cue, header, a, b = brief.splitlines()
    (task,) = [
        tid
        for tid, (_, key, data, _) in ROUTES.items()
        if a.startswith(key + ": ") and b.startswith(data + ": ")
    ]
    if cue != "Task: " + ROUTES[task][0] or not header.startswith("Entity: "):
        raise ValueError
    entity, stamp = header[8:].split(" | Date: ")
    return task, entity, stamp, a.split(": ", 1)[1], b.split(": ", 1)[1]


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def check_runtime(brief, text):
    candidate = json.loads(text, object_pairs_hook=unique)
    if candidate != answer(*source(brief)):
        return [
            "FIX: match the task cue and copy every header, parameter and record verbatim"
        ]
    return []


def check_grade(case, text):
    issues = check_runtime(case["input"], text)
    if issues:
        return issues
    task, _, _, params, records = source(case["input"])
    obj = json.loads(text)
    result = json.loads(obj["lines"][3].split(": ", 1)[1])
    p = dict(item.split("=", 1) for item in params.split("; "))
    rows = [row.split("|") for row in records.split("; ")]
    if not GRADERS[task](result, p, rows) or case["expected"] != obj:
        return ["FAIL: domain reconciliation or expected payload mismatch"]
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
        mode = args.mode or args.phase
        if mode == "runtime":
            issues = check_runtime(case["input"], text)
        elif mode == "grade":
            issues = check_grade(case, text)
        else:
            issues = ["FIX: choose runtime or grade"]
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        ArithmeticError,
        RecursionError,
    ):
        issues = ["FIX: use a valid JSON card and preserve the original brief"]
    print("\n".join(issues) if issues else "PASS")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
