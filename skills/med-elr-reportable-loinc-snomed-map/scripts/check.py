"""Standalone clinical card arithmetic. Reference values are synthetic fixture inputs."""

import argparse
import hashlib
import json
import re
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def rounded(x, places=2):
    return str(D(x).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP))


def table(s):
    return dict(x.split("/") for x in s.split(","))


def _solve_elr(p, rows, day):
    out = []
    for rid, status, order, obs, org in rows:
        hits = [
            label
            for label, value, key in [
                ("order", order, "loinc"),
                ("observation", obs, "loinc"),
                ("organism", org, "snomed"),
            ]
            if value in p[key].split(",")
        ]
        out.append(
            dict(
                id=rid,
                hits=hits,
                final=status == "F",
                route=status == "F" and bool(hits),
            )
        )
    return out


def soundex(word):
    codes = {
        c: str(i)
        for i, chars in enumerate(["BFPV", "CGJKQSXZ", "DT", "L", "MN", "R"], 1)
        for c in chars
    }
    word = word.upper()
    result = word[0]
    prev = codes.get(result)
    for c in word[1:]:
        if c in "HW":
            continue
        code = codes.get(c)
        if code and code != prev:
            result += code
        prev = code
    return (result + "000")[:4]


def winkler(a, b):
    radius = max(0, max(len(a), len(b)) // 2 - 1)
    matched = []
    used = set()
    for i, c in enumerate(a):
        for j in range(max(0, i - radius), min(len(b), i + radius + 1)):
            if j not in used and b[j] == c:
                matched.append(c)
                used.add(j)
                break
    count = D(len(matched))
    if not count:
        return D(0)
    trans = D(sum(x != b[j] for x, j in zip(matched, sorted(used)))) / 2
    score = (count / len(a) + count / len(b) + (count - trans) / count) / 3
    prefix = 0
    for x, y in zip(a[:4], b):
        if x != y:
            break
        prefix += 1
    return score + prefix * (1 - score) / 10 if score > D(".7") else score


def _solve_empi(p, rows, day):
    # Fixed illustrative log likelihood weights for seven demographic fields.
    out = []
    for rid, left, right in rows:
        a, b = left.split("."), right.split(".")
        weights = []
        for i, (x, y, w) in enumerate(zip(a, b, [3, 2, 3, 1, 4, 2, 2], strict=True)):
            partial = i in (0, 1, 5) and (
                winkler(x, y) >= D(".85") or (i < 2 and soundex(x) == soundex(y))
            )
            weights.append(
                0 if "-" in (x, y) else w if x == y else 1 if partial else -2
            )
        score = sum(weights)
        out.append(
            dict(
                id=rid,
                weights=weights,
                score=score,
                decision="Auto-Link"
                if score >= int(p["auto"])
                else "Clerical"
                if score >= int(p["review"])
                else "Non-Match",
            )
        )
    return out


def _solve_twin(p, rows, day):
    out = []
    for rid, left, right in rows:
        a, b = left.split("."), right.split(".")
        shared = sum(x == y for x, y in zip(a[:3], b[:3])) == int(p["shared"])
        marker = any(
            m.lower() in name.lower()
            for name in [a[3], b[3]]
            for m in p["markers"].split(",")
        )
        different = a[3] != b[3]
        out.append(
            dict(
                id=rid,
                shared=shared,
                marker=marker,
                different=different,
                block=shared and (marker or different),
            )
        )
    return out


def _solve_eob(p, rows, day):
    out = []
    for rid, dos, cpt, *values, reason in rows:
        billed, allowed, ded, coins, copay, paid = [
            int((D(x) * 100).to_integral_value(rounding=ROUND_HALF_UP)) for x in values
        ]
        pr = ded + coins + copay
        if min(billed - allowed, ded, coins, copay, paid) < 0 or allowed != pr + paid:
            raise ValueError
        out.append(
            dict(
                id=rid,
                SVC=dict(
                    DOS=dos,
                    CPT=cpt,
                    billed=billed,
                    allowed=allowed,
                    PR=[ded, coins, copay],
                    paid=paid,
                    CO=[reason, billed - allowed],
                ),
            )
        )
    out.append(
        dict(
            CLP=dict(
                claim=p["claim"],
                payer=p["payer"],
                billed=sum(x["SVC"]["billed"] for x in out),
                paid=sum(x["SVC"]["paid"] for x in out),
                patient=sum(sum(x["SVC"]["PR"]) for x in out),
            )
        )
    )
    return out


def _solve_metrics(p, rows, day):
    z = D(p["z"])

    def ratio(a, b):
        return rounded(a / b, int(p["places"])) if b else None

    def wilson(k, n):
        if not n:
            return [None] * 3
        mid = k + z * z / 2
        delta = z * (k * (n - k) / n + z * z / 4).sqrt()
        return [
            ratio(k, n),
            ratio(max(0, mid - delta), n + z * z),
            ratio(min(n + z * z, mid + delta), n + z * z),
        ]

    out = []
    for rid, *counts in rows:
        tp, fp, fn, tn = map(D, counts)
        pos, neg = tp + fn, tn + fp
        out.append(
            dict(
                id=rid,
                sens=wilson(tp, pos),
                spec=wilson(tn, neg),
                ppv=wilson(tp, tp + fp),
                npv=wilson(tn, tn + fn),
                lrPlus=ratio(tp * neg, fp * pos),
                lrMinus=ratio(fn * neg, tn * pos),
                odds=ratio(tp * tn, fp * fn),
            )
        )
    return out


def _solve_variance(p, rows, day):
    fees = table(p["fees"])
    out = []
    for rid, key, paid in rows:
        gap = int(fees[key]) - int(paid) if key in fees else None
        out.append(
            dict(
                id=rid,
                fee=fees.get(key),
                gap=gap,
                underpaid=gap is not None and gap > int(p["tol"]),
            )
        )
    return out


def _solve_caps(p, rows, day):
    out = []
    for rid, *parts in rows:
        ded, coins, copay = map(D, parts)
        total = ded + coins + copay
        cap = min(D(p["oop"]), ded + coins + min(copay, D(p["copay"])))
        out.append(
            dict(
                id=rid,
                total=rounded(total),
                allowed=rounded(cap),
                excess=rounded(total - cap),
            )
        )
    return out


def _solve_pps(p, rows, day):
    # Illustrative adult rate schedule. Onset is zero-based elapsed days.
    out = []
    for rid, *values in rows:
        age, days, bsa, bmi, treatments, units = map(D, values)
        if age < 18:
            raise ValueError
        age_factor = D(
            ["1.257", "1.068", "1", "1.07", "1.109"][
                sum(age >= x for x in (45, 60, 70, 80))
            ]
        )
        factor = age_factor * D("1.032") ** ((bsa - D("1.90")) * 10)
        if bmi < D("18.5"):
            factor *= D("1.017")
        if days < 120:
            factor *= D("1.327")
        base = D(rounded(D(p["base"]) * factor)) * treatments
        addon = units * D(p["unit"])
        out.append(
            dict(
                id=rid,
                onset=days < 120,
                base=rounded(base),
                tdapa=rounded(addon),
                payment=rounded(base + addon),
            )
        )
    return out


def _solve_artifacts(p, rows, day):
    need = p["need"].split(",")
    out = [
        dict(
            id=rid,
            artifact=code,
            required=code in need,
            expired=date.fromisoformat(exp) < day,
            unsigned=sign != p["signed"],
        )
        for rid, code, exp, sign in rows
    ]
    return out + [dict(missing=sorted(set(need) - {r[1] for r in rows}))]


def _solve_calendar(p, rows, day):
    out = []
    for rid, event, shift in rows:
        step = {"generator": 1, "fire": 3, "inspection": 12}[event]
        count = (int(p["months"]) + step - 1) // step
        duration = "PT" + p["minutes"] + "M" if event == "generator" else "PT1H"
        stamp = day.strftime("%Y%m%d")
        ics = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//P90//EN",
            "BEGIN:VEVENT",
            "UID:" + rid + "-" + stamp + "@p90",
            "DTSTAMP:" + stamp + "T000000Z",
            "DTSTART:" + stamp + "T090000",
            "DURATION:" + duration,
            "SUMMARY:" + event + " " + shift,
            f"RRULE:FREQ=MONTHLY;INTERVAL={step};COUNT={count}",
            "END:VEVENT",
            "END:VCALENDAR",
        ]
        out.append(dict(id=rid, count=count, ics="\r\n".join(ics) + "\r\n"))
    return out


def _solve_fasta(p, rows, day):
    kind = p["kind"]
    alphabet = {
        "DNA": "ACGTRYSWKMBDHVN",
        "RNA": "ACGURYSWKMBDHVN",
        "Protein": "ACDEFGHIKLMNPQRSTVWYBXZJUO",
    }[kind]
    width = int(p["wrap"])
    if width not in (60, 80) or len({r[0] for r in rows}) != len(rows):
        raise ValueError
    out = []
    for rid, *chunks in rows:
        seq = "".join(chunks)
        if not seq:
            raise ValueError
        valid = set(seq) <= set(alphabet)
        gc = (
            rounded(D(seq.count("G") + seq.count("C")) * 100 / len(seq))
            if valid and kind != "Protein"
            else None
        )
        out.append(
            dict(
                id=rid,
                length=len(seq),
                valid=valid,
                gc=gc,
                wrapped=[seq[i : i + width] for i in range(0, len(seq), width)]
                if valid
                else [],
            )
        )
    return out


def _solve_fastp(p, rows, day):
    out = []
    for rid, *values in rows:
        raw, after, bases, passed, low, n, short, before_adapter, after_adapter = map(
            D, values
        )
        diff = bases - passed - low - n - short
        retention = 100 * after / raw
        drop = before_adapter - after_adapter
        out.append(
            dict(
                id=rid,
                retention=rounded(retention),
                delta=int(diff),
                drop=int(drop),
                ok=0 <= after <= raw
                and diff == 0
                and retention >= D(p["min"])
                and drop >= D(p["drop"]),
            )
        )
    return out


def _solve_fastq(p, rows, day):
    # Compact mate tuples store header ID, sequence and quality. The separator is implicit.
    out = []
    for rid, a, s, q, b, t, r in rows:
        codes = list(map(ord, q + r))
        offsets = [
            o for o in (33, 64) if codes and all(0 <= x - o <= 41 for x in codes)
        ]

        def pct(k):
            return (
                rounded(
                    D(sum(x - offsets[0] >= int(p[k]) for x in codes))
                    * 100
                    / len(codes)
                )
                if len(offsets) == 1
                else None
            )

        out.append(
            dict(
                id=rid,
                paired=a == b,
                lengths=len(s) == len(q) and len(t) == len(r),
                offsets=offsets,
                q20=pct("low"),
                q30=pct("high"),
            )
        )
    return out


def _solve_recall(p, rows, day):
    lo, hi = p["exp"].split(",")
    out = []
    for rid, ndc, lot, exp in rows:
        match = any(
            lot.startswith(x[:-1]) if x.endswith("*") else lot == x
            for x in p["lots"].split(",")
        )
        out.append(
            dict(
                id=rid,
                ndc=ndc == p["ndc"],
                lot=match,
                expiry=lo <= exp <= hi,
                quarantine=p["class"]
                if match and ndc == p["ndc"] and lo <= exp <= hi
                else None,
            )
        )
    return out


def _solve_fei(p, rows, day):
    out = []
    for rid, fei, label in rows:
        a = fei.isascii() and fei.isdigit() and len(fei) == int(p["fei"])
        b = (
            label.isascii()
            and label.isdigit()
            and str(len(label)) in p["label"].split(",")
        )
        out.append(dict(id=rid, fei=a, label=b, valid=a and b))
    return out


def _solve_orange(p, rows, day):
    book = table(p["te"])
    out = []
    for rid, app, ndc in rows:
        te = book.get(app + "." + ndc)
        out.append(
            dict(
                id=rid,
                te=te,
                exclusive=app in p["excl"].split(","),
                ab=bool(re.fullmatch("AB[0-9]*", te or "")),
            )
        )
    return out


def _solve_spl(p, rows, day):
    # Flattened SPL package records retain the three NDC segment boundaries.
    out = []
    for rid, ndc, rx, route, dea, active, inactive in rows:
        parts = ndc.split("-")
        if (
            tuple(map(len, parts)) not in [(4, 4, 2), (5, 3, 2), (5, 4, 1)]
            or not "".join(parts).isdigit()
        ):
            raise ValueError
        label, product, pack = [v.zfill(w) for v, w in zip(parts, [5, 4, 2])]
        out.append(
            dict(
                id=rid,
                setId=p["set"],
                effectiveTime=date.fromisoformat(p["time"]).isoformat(),
                product=label + product,
                ndc10=ndc,
                ndc11=label + product + pack,
                rxcui=rx,
                route=route,
                dea=dea,
                active=active.split(","),
                inactive=inactive.split(","),
            )
        )
    return out


def _solve_unii(p, rows, day):
    registry = table(p["active"])
    out = []
    for rid, code, name in rows:
        syntax = len(code) == int(p["width"]) and bool(
            re.fullmatch("[A-Z0-9]{10}", code)
        )
        # Check the complete code including its final character against the supplied registry.
        known = syntax and code in registry
        out.append(
            dict(
                id=rid,
                syntax=syntax,
                registered=known,
                linked=known and registry[code].casefold() == name.casefold(),
            )
        )
    return out


def _solve_fhir(p, rows, day):
    def evaluate(expr, items):
        for op in (" implies ", " XOR "):
            if op in expr:
                a, b = expr.split(op, 1)
                left, right = evaluate(a, items), evaluate(b, items)
                if type(left) != bool or type(right) != bool:
                    raise ValueError
                return (not left or right) if op == " implies " else left != right
        match = re.fullmatch(r"where\((\w+)\)\.(.+)", expr)
        if match:
            return evaluate(match[2], [v for v in items if v == match[1]])
        if expr == "exists()":
            return bool(items)
        if expr == "empty()":
            return not items
        if expr == "count()":
            return len(items)
        match = re.fullmatch(r"all\((\w+)\)", expr)
        if match:
            return all(v == match[1] for v in items)
        raise ValueError

    return [
        dict(
            id=rid,
            path=typ + "." + p["path"],
            value=evaluate(p["expr"], [] if raw == "-" else raw.split(",")),
        )
        for rid, typ, raw in rows
    ]


def _solve_flow(p, rows, day):
    tubes = int(p["samples"]) + int(p["fmo"])
    scale = D(tubes) * (1 + D(p["extra"]) / 100)
    balance = D(p["final"]) - sum(D(row[2]) for row in rows)
    if balance < 0 or scale <= 0:
        raise ValueError
    out = [
        dict(id=rid, component=kind, perTube=rounded(v), volume=rounded(D(v) * scale))
        for rid, kind, v in rows
    ]
    return out + [
        dict(
            tubes=tubes,
            balance=rounded(balance * scale),
            total=rounded(D(p["final"]) * scale),
        )
    ]


META = {
    "med-elr-reportable-loinc-snomed-map": ("elr trigger match", "Rctc", "Tests"),
    "med-empi-fellegi-sunter-match-score": ("empi match score", "Weights", "Pairs"),
    "med-empi-twin-false-merge-guard": ("twin merge guard", "Guard", "Homes"),
    "med-eob-paper-text-to-835-json": ("paper eob conversion", "Remit", "Charges"),
    "med-epi-2x2-diag-metrics-wilson-ci": (
        "diagnostic wilson metrics",
        "Interval",
        "Tables",
    ),
    "med-era-contract-variance-audit": (
        "era contract variance",
        "Schedule",
        "Services",
    ),
    "med-era-patient-resp-cap-check": ("patient cap audit", "Benefits", "Bills"),
    "med-esrd-pps-dialysis-tdapa": ("dialysis pps payment", "Rates", "Visits"),
    "med-etmf-dia-artifact-completeness": (
        "trial artifact audit",
        "Milestone",
        "Files",
    ),
    "med-facility-generator-life-safety-ics": (
        "facility safety calendar",
        "Calendar",
        "Events",
    ),
    "med-fasta-iupac-gc-wrap-lint": ("fasta alphabet lint", "Alphabet", "Sequences"),
    "med-fastp-adapter-trim-retention": ("fastp retention audit", "Bounds", "Trims"),
    "med-fastq-phred-q30-paired-check": ("fastq mate quality", "Quality", "Mates"),
    "med-fda-drug-recall-lot-stock-match": ("recall stock match", "Recall", "Stock"),
    "med-fda-fei-establishment-id-lint": ("fei labeler audit", "Digits", "Vendors"),
    "med-fda-orange-book-te-code-join": ("orange book join", "Book", "Products"),
    "med-fda-spl-dailymed-xml-metadata": ("spl label metadata", "SPL", "Packages"),
    "med-fda-unii-10char-registry-join": ("unii registry join", "Registry", "Moieties"),
    "med-fhirpath-deterministic-eval": (
        "fhirpath invariant evaluation",
        "Invariant",
        "Resources",
    ),
    "med-flow-antibody-panel-cocktail": (
        "flow volume accounting",
        "Batch",
        "Components",
    ),
}
SOLVERS = dict(
    zip(
        META,
        [
            _solve_elr,
            _solve_empi,
            _solve_twin,
            _solve_eob,
            _solve_metrics,
            _solve_variance,
            _solve_caps,
            _solve_pps,
            _solve_artifacts,
            _solve_calendar,
            _solve_fasta,
            _solve_fastp,
            _solve_fastq,
            _solve_recall,
            _solve_fei,
            _solve_orange,
            _solve_spl,
            _solve_unii,
            _solve_fhir,
            _solve_flow,
        ],
        strict=True,
    )
)


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def compute(tid, entity, stamp, params, data):
    day = date.fromisoformat(stamp)
    p = unique([v.strip().split("=", 1) for v in params.split(";")])
    rows = [[v.strip() for v in row.split("|")] for row in data.split(";")]
    if not entity or not all(row[0] for row in rows):
        raise ValueError
    result = SOLVERS[tid](p, rows, day)
    lines = ["Entity: " + entity, "Date: " + stamp] + [compact(x) for x in result]
    digest = hashlib.sha256(
        compact([tid, entity, stamp, p, rows, result]).encode()
    ).hexdigest()[:16]
    return dict(task_id=tid, lines=lines + ["proof: " + digest]), p, rows, result


def _grade_elr(p, rows, result):
    return all(
        (x["route"] == (r[1] == "F" and bool(x["hits"]))) for r, x in zip(rows, result)
    )


def _grade_empi(p, rows, result):
    return all(
        (x["score"] == sum(x["weights"]) and len(x["weights"]) == 7)
        for r, x in zip(rows, result)
    )


def _grade_twin(p, rows, result):
    return all(
        (x["block"] == (x["shared"] and (x["marker"] or x["different"])))
        for r, x in zip(rows, result)
    )


def _grade_eob(p, rows, result):
    return all(
        (
            x["SVC"]["paid"] + sum(x["SVC"]["PR"]) == x["SVC"]["allowed"]
            and result[-1]["CLP"]["billed"]
            == sum(item["SVC"]["billed"] for item in result[:-1])
        )
        for r, x in zip(rows, result)
    )


def _grade_metrics(p, rows, result):
    return all(
        (
            all(
                lo is None or D(lo) <= D(v) <= D(hi)
                for v, lo, hi in [x[k] for k in ("sens", "spec", "ppv", "npv")]
            )
        )
        for r, x in zip(rows, result)
    )


def _grade_variance(p, rows, result):
    return all(
        (x["gap"] == (None if x["fee"] is None else int(x["fee"]) - int(r[2])))
        for r, x in zip(rows, result)
    )


def _grade_caps(p, rows, result):
    return all(
        (
            D(x["total"]) == D(x["allowed"]) + D(x["excess"])
            and D(x["allowed"]) <= D(p["oop"])
        )
        for r, x in zip(rows, result)
    )


def _grade_pps(p, rows, result):
    return all(
        (
            D(x["payment"]) == D(x["base"]) + D(x["tdapa"])
            and x["onset"] == (int(r[2]) < 120)
        )
        for r, x in zip(rows, result)
    )


def _grade_artifacts(p, rows, result):
    return all(
        (
            x["unsigned"] == (r[3] != p["signed"])
            and set(result[-1]["missing"])
            == set(p["need"].split(",")) - {v[1] for v in rows}
        )
        for r, x in zip(rows, result)
    )


def _grade_calendar(p, rows, result):
    return all(
        (
            "COUNT=" + str(x["count"]) + "\r\n" in x["ics"]
            and "SUMMARY:" + r[1] + " " + r[2] + "\r\n" in x["ics"]
        )
        for r, x in zip(rows, result)
    )


def _grade_fasta(p, rows, result):
    return all(
        (
            x["length"] == len("".join(r[1:]))
            and (not x["valid"] or "".join(x["wrapped"]) == "".join(r[1:]))
        )
        for r, x in zip(rows, result)
    )


def _grade_fastp(p, rows, result):
    return all(
        (
            x["delta"] == int(r[3]) - sum(map(int, r[4:8]))
            and (not x["ok"] or int(r[2]) <= int(r[1]))
        )
        for r, x in zip(rows, result)
    )


def _grade_fastq(p, rows, result):
    return all(
        (
            x["paired"] == (r[1] == r[4])
            and (x["q20"] is None or D(x["q20"]) >= D(x["q30"]))
        )
        for r, x in zip(rows, result)
    )


def _grade_recall(p, rows, result):
    return all(
        (bool(x["quarantine"]) == (x["ndc"] and x["lot"] and x["expiry"]))
        for r, x in zip(rows, result)
    )


def _grade_fei(p, rows, result):
    return all((x["valid"] == (x["fei"] and x["label"])) for r, x in zip(rows, result))


def _grade_orange(p, rows, result):
    return all(
        (x["te"] == table(p["te"]).get(r[1] + "." + r[2])) for r, x in zip(rows, result)
    )


def _grade_spl(p, rows, result):
    return all(
        (
            len(x["ndc11"]) == 11
            and x["ndc11"].startswith(x["product"])
            and x["active"] == r[5].split(",")
        )
        for r, x in zip(rows, result)
    )


def _grade_unii(p, rows, result):
    return all(
        (
            not x["linked"]
            or (x["syntax"] and x["registered"] and r[1] in table(p["active"]))
        )
        for r, x in zip(rows, result)
    )


def _grade_fhir(p, rows, result):
    return all(
        (
            x["path"] == r[1] + "." + p["path"]
            and x["value"]
            == {
                "exists() implies all(Y)": r[2] == "-" or set(r[2].split(",")) == {"Y"},
                "empty() XOR exists()": True,
                "where(Y).count()": r[2].split(",").count("Y"),
                "all(Y)": r[2] == "-" or set(r[2].split(",")) == {"Y"},
            }.get(p["expr"], x["value"])
        )
        for r, x in zip(rows, result)
    )


def _grade_flow(p, rows, result):
    return all(
        (
            D(result[-1]["balance"]) + sum(D(v["volume"]) for v in result[:-1])
            == D(result[-1]["total"])
            and D(x["perTube"]) == D(r[2])
        )
        for r, x in zip(rows, result)
    )


GRADERS = dict(
    zip(
        META,
        [
            _grade_elr,
            _grade_empi,
            _grade_twin,
            _grade_eob,
            _grade_metrics,
            _grade_variance,
            _grade_caps,
            _grade_pps,
            _grade_artifacts,
            _grade_calendar,
            _grade_fasta,
            _grade_fastp,
            _grade_fastq,
            _grade_recall,
            _grade_fei,
            _grade_orange,
            _grade_spl,
            _grade_unii,
            _grade_fhir,
            _grade_flow,
        ],
        strict=True,
    )
)


def verify(brief, output):
    cue, header, params, data = brief.splitlines()
    (tid,) = [
        k
        for k, (c, a, b) in META.items()
        if params.startswith(a + ": ") and data.startswith(b + ": ")
    ]
    if cue != "Task: " + META[tid][0]:
        raise ValueError
    h = re.fullmatch(r"Entity: ([^|]+) \| Date: (\d{4}-\d\d-\d\d)", header)
    answer, p, rows, result = compute(
        tid, h[1], h[2], params.split(": ", 1)[1], data.split(": ", 1)[1]
    )
    obj = json.loads(output, object_pairs_hook=unique)
    if obj != answer or any(row[0] != x["id"] for row, x in zip(rows, result)):
        raise ValueError
    return tid, p, rows, result, obj


def check_runtime(brief, output):
    try:
        verify(brief, output)
    except Exception:
        return [
            "FIX: preserve the exact headers and record IDs and recompute every result and proof from the brief"
        ]
    return []


def check_grade(case, output):
    issues = check_runtime(case["input"], output)
    if issues:
        return issues
    tid, p, rows, result, obj = verify(case["input"], output)
    if obj != case["expected"] or not GRADERS[tid](p, rows, result):
        return [
            "FIX: check domain totals, decisions and proof against the supplied records"
        ]
    return []


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf8"))
        output = Path(args.output).read_text(encoding="utf8")
        mode = args.phase or args.mode
        if not mode or (args.phase and args.mode and args.phase != args.mode):
            raise ValueError
        issues = (
            check_runtime(case["input"], output)
            if mode == "runtime"
            else check_grade(case, output)
        )
    except Exception:
        issues = ["FIX: provide a valid brief and a single rendered JSON object"]
    if issues:
        print(*issues, sep="\n")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
