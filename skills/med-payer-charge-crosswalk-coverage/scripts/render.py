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


class Misroute(ValueError):
    pass


def norm(s):
    return re.sub("[^a-z0-9]", "", s.lower())


def parse_brief(lines, task):
    labels = {
        key.lower(): (tid, j)
        for tid, (_, a, b, _) in ROUTES.items()
        for j, key in enumerate((a, b))
    }
    cues = {norm(x): tid for tid, (cue, *_) in ROUTES.items() for x in (cue, tid)}
    fields = ["", ""]
    entity = stamp = ""
    active = None
    for raw in "\n".join(lines).replace("\\n", "\n").replace("\\r", "\n").splitlines():
        line = re.sub(r"^[-*#•]+\s*", "", raw.strip()).strip()
        if not line:
            continue
        if re.search("<[^>]*>", line):
            raise ValueError
        key, sep, value = (
            re.split(r"\s*([:=])\s*", line, maxsplit=1)
            if re.search("[:=]", line)
            else ("", "", line)
        )
        key = key.lower()
        if key == "task" or (not sep and norm(line) in cues):
            owner = cues.get(norm(value), task)
            if owner != task:
                raise Misroute(owner)
            continue
        if key in labels:
            owner, active = labels[key]
            if owner != task:
                raise Misroute(owner)
            if fields[active]:
                raise ValueError
            fields[active] = value
            continue
        if key in ("date", "release date"):
            stamp = value
            continue
        head = value if key == "entity" else line
        match = re.fullmatch(
            r"(.+?)\s*\|\s*(?:(?:release )?date\s*[:=]\s*)?(\d{4}-\d\d-\d\d)",
            head,
            re.I,
        )
        if match and ("|" not in match.group(1)):
            entity, stamp = match.groups()
            continue
        if key == "entity":
            entity = value
            continue
        if active is not None and fields[active].endswith((";", ",")) and sep != ":":
            fields[active] += line
        elif "|" in line:
            active = 1
            fields[1] += ("; " if fields[1] else "") + line
        elif sep == "=":
            active = 0
            fields[0] += ("; " if fields[0] else "") + line
        elif (
            not entity
            and not sep
            and not stamp
            and not fields[0]
            and not raw.strip().startswith("#")
        ):
            entity = line
    return answer(task, entity, stamp, *fields)


def render(raw):
    card = json.loads(raw)
    if set(card) != {"task_id", "lines"} or card["task_id"] not in ROUTES:
        raise ValueError
    lines = card["lines"]
    if (
        not isinstance(lines, list)
        or not 2 <= len(lines) <= 16
        or not all(isinstance(x, str) for x in lines)
    ):
        raise ValueError
    return parse_brief(lines, card["task_id"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    try:
        print(pack(render(Path(parser.parse_args().input).read_text())))
        return 0
    except Misroute as exc:
        print("FIX: set task_id to " + str(exc))
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError, OSError):
        print("FIX: copy the four original brief lines and their labels exactly")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
