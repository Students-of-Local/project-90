"""Standalone rules for normalized clinical extracts. No external reference data."""

import argparse
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def require(ok):
    if not ok:
        raise ValueError("check field formats and required values")


def day(s):
    require(bool(re.fullmatch(r"\d{8}", s)))
    return date(int(s[:4]), int(s[4:6]), int(s[6:]))


def calendar_ok(s):
    try:
        day(s)
        return True
    except ValueError:
        return False


def flags(**checks):
    return dict(
        valid=all(checks.values()), failed=[k for k, v in checks.items() if not v]
    )


def luhn(s):
    return (
        s.isdigit()
        and sum(
            (int(x) * 2 - 9 if int(x) > 4 else int(x) * 2) if i % 2 else int(x)
            for i, x in enumerate(s[::-1])
        )
        % 10
        == 0
    )


def rounded(x):
    return str(x.quantize(D("0.01"), rounding=ROUND_HALF_UP))


def _solve_quality(p, rows):
    return {
        i: flags(
            depth=D(d) >= D(p["depth"]),
            q30=D(q) >= D(p["q"]),
            duplicates=D(u) <= D(p["dup"]),
            mix=D(m) <= D(p["mix"]),
            sex=a == b and a in ("XX", "XY"),
        )
        for i, d, q, u, m, a, b in rows
    }


def _solve_spectrum(p, rows):
    out = {}
    previous = D(p["minrt"])
    for i, m, z, t, n, block in rows:
        out[i] = flags(
            block=block == "BE",
            mass=D(m) > 0,
            charge=z.lstrip("+-").isdigit() and D(z) != 0,
            time=D(t) >= previous,
            peaks=int(n) >= int(p["peaks"]),
        )
        previous = D(t)
    return out


def _solve_registry(p, rows):
    return {
        i: flags(
            diagnosis=calendar_ok(d),
            county=f in p["fips"].split(","),
            edition=e == p["tnm"],
            complete=c == "Y",
        )
        for i, d, f, e, c in rows
    }


def _solve_purity(p, rows):
    out = {}
    for i, a, b, n, q in rows:
        require(D(q) > 0 and D(n) > 0)
        out[i] = dict(
            **flags(
                ratio280=D("1.7") <= D(a) <= D("2.1"), ratio230=D(b) >= D(p["min230"])
            ),
            ratio=rounded(D(n) / D(q)),
            volume=rounded(D(p["target"]) / D(q)),
        )
    return out


def _solve_metadata(p, rows):
    return {
        i: flags(
            collected=calendar_ok(d),
            latitude=abs(D(a)) <= 90,
            longitude=abs(D(b)) <= 180,
            layout=layout in p["layout"].split(","),
            strategy=s in p["strategy"].split(","),
            privacy=not re.search(
                r"MRN|SSN|DOB|@|\b\d{3}-\d{2}-\d{4}\b",
                " ".join([i, d, a, b, layout, s]),
                re.I,
            ),
        )
        for i, d, a, b, layout, s in rows
    }


def _solve_facility(p, rows):
    totals = {}
    for i, c, d, n in rows:
        totals[c, d] = totals.get((c, d), 0) + int(n)
    out = {}
    for i, c, d, n in rows:
        active = day(p["start"]) <= day(p["start"][:4] + d) <= day(p["end"])
        out[i] = dict(
            active=active,
            total=totals[c, d],
            excess=max(0, totals[c, d] - int(p[c])) if active else 0,
        )
    return out


def _solve_units(p, rows):
    out = {}
    for i, mai, d, a, b in rows:
        require(mai in ("1", "2", "3"))
        x, y, cap = int(a), int(b), int(p["cap"])
        excess = (
            max(x - cap, 0) + max(y - cap, 0) if mai == "1" else max(x + y - cap, 0)
        )
        out[i] = dict(code=p["code"], dos=d, mai=mai, units=x + y, excess=excess)
    return out


def _solve_hospital(p, rows):
    out = {}
    for i, d, m, a, b in rows:
        active = (
            day(p["from"]) <= day(p["from"][:4] + d) < day(p["delete"]) and m != "9"
        )
        bypass = m == "1" and {a, b} == {"LT", "RT"}
        out[i] = dict(pair=p["pair"], active=active, bundled=active and not bypass)
    return out


def _solve_professional(p, rows):
    out = {}
    for i, a, b, m, mod in rows:
        match = {a, b} == set(p["pair"].split(","))
        require(m in ("0", "1", "9"))
        out[i] = dict(
            match=match,
            bundled=match
            and (m == "0" or m == "1" and mod not in p["allow"].split(",")),
        )
    return out


def _solve_segments(p, rows):
    require(
        re.fullmatch(r"\d{6}", p["bin"])
        and p["ver"] == "D0"
        and p["tx"] in ("B1", "B2", "B3")
        and p["provider"].isdigit()
    )
    out = {}
    for i, am, key, v in rows:
        require(re.fullmatch(r"\d\d", am) and len(key) == 2)
        field = dict(header=p, segment="AM" + am, field=key)
        if am == "11":
            require(D(v) * 100 == int(D(v) * 100))
            field["cents"] = int(D(v) * 100)
        else:
            field["value"] = v
        out[i] = field
    return out


def _solve_overpunch(p, rows):
    out = {}
    for i, s in rows:
        require(len(s) == int(p["width"]) and s[:-1].isdigit() and int(p["scale"]) == 2)
        chars = "{ABCDEFGHI" if s[-1] in "{ABCDEFGHI" else "}JKLMNOPQR"
        n = int(s[:-1] + str(chars.index(s[-1])))
        out[i] = dict(
            cents=n if chars[0] == "{" else -n,
            encoded=str(n // 10).zfill(len(s) - 1) + chars[n % 10],
        )
    return out


def _solve_provider(p, rows):
    return {
        i: flags(
            format=len(s) == 7 and s.isdigit(),
            prefix=s[:2] == p["prefix"] and state == p["state"],
            checksum=luhn(s),
        )
        for i, s, state in rows
    }


def _solve_message(p, rows):
    return {
        i: flags(
            message=bool(i)
            and p["type"] in ("NewRx", "RxChange", "CancelRx", "RxFill"),
            prescriber=len(p["npi"]) == 10 and luhn("80840" + p["npi"]),
            patient=p["demo"] == "Y",
            drug=bool(re.fullmatch(r"\d{11}|R\d+", drug)),
            potency=unit in ("C38046", "C48542"),
            quantity=D(q) > 0,
            days=int(d) > 0,
        )
        for i, drug, unit, q, d in rows
    }


def _solve_sig(p, rows):
    out = {}
    for i, s in rows:
        action, dose, unit, route, freq, *reason = s.split()
        require(D(dose) > 0)
        out[i] = dict(
            text=s,
            action=action,
            dose=dose,
            unit=unit,
            route=p[route],
            frequency=freq,
            reason=" ".join(reason),
        )
    return out


def _solve_package(p, rows):
    out = {}
    for i, s in rows:
        n, u, join, count, container = s.split()
        require(join == "in" and count == "1" and D(n) > 0)
        unit = p.get(u, u)
        require(unit in ("EA", "g", "mL", "IU"))
        out[i] = dict(quantity=str(D(n)), unit=unit, container=container)
    return out


def _solve_crosswalk(p, rows):
    index = {}
    for entry in p["map"].split(","):
        suffix, rx, tty, status, spl = entry.split(":")
        require(tty in ("SCD", "SBD"))
        index[p["base"] + suffix] = (rx, tty, status, spl)
    out = {}
    for i, ndc, n in rows:
        require(len(ndc) == 11 and ndc.isdigit())
        rx, tty, status, spl = index.get(ndc, (None, None, "U", None))
        out[i] = dict(
            ndc=ndc,
            count=int(n),
            rxcui=rx,
            tty=tty,
            spl=spl,
            obsolete=status == "O",
            remapped=status == "R",
            matched=status != "U",
        )
    return out


def _solve_ems(p, rows):
    out = {}
    for i, state, unit, s in rows:
        times = list(map(int, s.split(",")))
        out[i] = flags(
            state=state == p["state"],
            agency=unit == p["unit"],
            complete=len(times) == 7,
            chronology=times == sorted(times),
        )
    return out


def distance(a, b):
    x, y = map(math.radians, a)
    u, v = map(math.radians, b)
    h = (
        math.sin((x - u) / 2) ** 2
        + math.cos(x) * math.cos(u) * math.sin((y - v) / 2) ** 2
    )
    return D(str(7917.6 * math.asin(math.sqrt(min(1, h)))))


def _solve_trips(p, rows):
    out = {}
    home, clinic = [list(map(float, p[k].split(","))) for k in ("home", "clinic")]
    for i, a, b, c, d, n, bill in rows:
        start, end = (float(a), float(b)), (float(c), float(d))
        miles = distance(start, end)
        cents = int(
            (D(p["base"]) + miles * D(p["rate"])).quantize(D(1), rounding=ROUND_HALF_UP)
        )
        out[i] = dict(
            inside=max(distance(home, start), distance(clinic, end)) * 5280
            <= D(p["feet"]),
            shared=int(n) > 1,
            miles=rounded(miles),
            cents=cents,
            delta=int(bill) - cents,
        )
    return out


def _solve_tree(p, rows):
    def validate(s):
        tokens = re.findall(r"[^(),:]+|[(),:]", s)
        leaves = []

        def node(pos):
            if tokens[pos] == "(":
                pos = node(pos + 1)
                require(tokens[pos] == ",")
                while tokens[pos] == ",":
                    pos = node(pos + 1)
                require(tokens[pos] == ")")
                pos += 1
                if pos < len(tokens) and tokens[pos] not in (":", ",", ")"):
                    require(0 <= D(tokens[pos]) <= D(p["support"]))
                    pos += 1
            else:
                require(tokens[pos] not in (")", ",", ":"))
                leaves.append(tokens[pos])
                pos += 1
            if pos < len(tokens) and tokens[pos] == ":":
                length = D(tokens[pos + 1])
                require(length.is_finite() and length >= 0)
                pos += 2
            return pos

        try:
            return (
                node(0) == len(tokens)
                and sorted(leaves) == sorted(p["taxa"].split(","))
                and len(set(leaves)) == len(leaves)
            )
        except (IndexError, ValueError, ArithmeticError):
            return False

    return {i: dict(valid=validate(s)) for i, s in rows}


def _solve_pool(p, rows):
    # Concentrations and dilution factors are rational, even for repeating volumes.
    volume, target, minimum = [Fraction(p[k]) for k in ("volume", "target", "min")]
    require(min(volume, target, minimum) > 0)
    share = volume * target / len(rows)
    portions = {i: share * Fraction(f) / Fraction(c) for i, c, f in rows}
    reserve = volume - sum(portions.values())
    fits = min(portions.values()) >= minimum and (reserve == 0 or reserve >= minimum)
    return {
        i: dict(
            volume=str(v),
            diluent=str(reserve),
            feasible=fits,
            final=str(target) if fits else None,
        )
        for i, v in portions.items()
    }


ROUTES = {
    "med-multiqc-ngs-acceptance-gate": ("sample quality gate", "Gates", "Samples"),
    "med-mzml-mgf-proteomics-meta-lint": ("spectrum block audit", "Spectrum", "Scans"),
    "med-naaccr-fixed-width-record-lint": ("tumor registry edit", "Registry", "Tumors"),
    "med-nanodrop-qubit-purity-qc": ("purity ratio review", "Purity", "Extracts"),
    "med-ncbi-biosample-sra-meta-lint": (
        "biosample metadata lint",
        "Package",
        "Accessions",
    ),
    "med-ncci-mue-dme-outpatient-audit": ("facility unit cap", "Quarter", "Charges"),
    "med-ncci-mue-practitioner-audit": (
        "practitioner unit edit",
        "Indicator",
        "Services",
    ),
    "med-ncci-ptp-hospital-outpt-audit": (
        "hospital bundle window",
        "Window",
        "Procedures",
    ),
    "med-ncci-ptp-practitioner-audit": (
        "professional pair edit",
        "Bundle",
        "Encounters",
    ),
    "med-ncpdp-d0-claim-segment-parse": (
        "pharmacy claim segments",
        "Header",
        "Segments",
    ),
    "med-ncpdp-d0-overpunch-signed-cents": ("signed cents decode", "Zones", "Amounts"),
    "med-ncpdp-provider-id-7digit-luhn": (
        "pharmacy identifier check",
        "Directory",
        "Pharmacies",
    ),
    "med-ncpdp-script-newrx-xml-lint": (
        "prescription message lint",
        "Message",
        "Orders",
    ),
    "med-ncpdp-structured-sig-json": ("structured sig tokens", "Routes", "Directions"),
    "med-ndc-package-size-unit-norm": ("package quantity units", "Units", "Packages"),
    "med-ndc-to-rxnorm-spl-crosswalk": ("drug crosswalk", "Concepts", "Stock"),
    "med-nemsis-v35-ems-xml-validator": ("ambulance event order", "Agency", "Runs"),
    "med-nemt-trip-manifest-geofence-tie": ("transport invoice tie", "Fare", "Trips"),
    "med-newick-nexus-tree-taxa-lint": ("tree taxon bijection", "Metadata", "Trees"),
    "med-ngs-library-pooling-equimolar": (
        "equimolar pool balance",
        "Pool",
        "Libraries",
    ),
}
SOLVERS = dict(
    zip(
        ROUTES,
        (
            _solve_quality,
            _solve_spectrum,
            _solve_registry,
            _solve_purity,
            _solve_metadata,
            _solve_facility,
            _solve_units,
            _solve_hospital,
            _solve_professional,
            _solve_segments,
            _solve_overpunch,
            _solve_provider,
            _solve_message,
            _solve_sig,
            _solve_package,
            _solve_crosswalk,
            _solve_ems,
            _solve_trips,
            _solve_tree,
            _solve_pool,
        ),
        strict=True,
    )
)


def parse(task, lines):
    require(
        task in ROUTES
        and isinstance(lines, list)
        and 2 <= len(lines) <= 16
        and all(isinstance(x, str) for x in lines)
    )
    raw = "\n".join(lines).replace("\\n", "\n").replace("\\r", "\n")
    require("<" not in raw and ">" not in raw)
    cues = {name.lower(): t for t, (cue, k, v) in ROUTES.items() for name in (cue, t)}
    labels = {
        name.lower(): (t, kind)
        for t, (_, k, v) in ROUTES.items()
        for name, kind in [(k, "params"), (v, "rows")]
    }
    fields = {}
    last = None
    for line in raw.splitlines():
        line = re.sub(r"^(?:[-*#\u2022]+\s*)+", "", line.strip()).strip()
        if not line:
            continue
        m = re.fullmatch(r"([\w ]+?)\s*[:=]\s*(.*)", line)
        key, val = (m[1].lower(), m[2]) if m else ("", line)
        if key == "task" or line.lower() in cues:
            other = cues.get(val.lower())
            require(other)
            if other != task:
                raise ValueError("set task_id to " + other)
            continue
        if key in labels:
            other, kind = labels[key]
            if other != task:
                raise ValueError("set task_id to " + other)
        elif key in ("date", "release date"):
            kind = "date"
        elif key == "entity" or re.search(
            r"\|\s*(?:(?:release )?date\s*[:=]\s*)?\d{4}-\d\d-\d\d$", line, re.I
        ):
            header = (val if key == "entity" else line).split("|")
            require(len(header) <= 2)
            if len(header) == 2:
                require("date" not in fields)
                fields["date"] = re.sub(
                    r"^(?:release )?date\s*[:=]\s*", "", header[1].strip(), flags=re.I
                )
            kind, val = "entity", header[0].strip()
        elif last in ("params", "rows") and fields[last].endswith((";", ",")):
            fields[last] += line
            continue
        elif "|" in line:
            kind, val = "rows", line
        elif "=" in line:
            if last == "params":
                fields[last] += ";" + line
                continue
            kind, val = "params", line
        else:
            continue
        if not val:
            continue
        require(kind not in fields)
        fields[kind] = val
        last = kind
    date.fromisoformat(fields["date"])
    p = {}
    for chunk in fields["params"].split(";"):
        k, v = map(str.strip, chunk.split("=", 1))
        require(k and v and k not in p)
        p[k] = v
    rows = [
        list(map(str.strip, r.split("|")))
        for r in fields["rows"].split(";")
        if r.strip()
    ]
    require(
        rows and all(all(r) for r in rows) and len({r[0] for r in rows}) == len(rows)
    )
    return fields["entity"], fields["date"], p, rows


def answer(task, doc):
    entity, day, p, rows = doc
    result = SOLVERS[task](p, rows)
    proof = hashlib.sha256(
        compact([task, entity, day, p, rows, result]).encode()
    ).hexdigest()[:16]
    return dict(
        task_id=task,
        lines=["entity=" + entity, "date=" + day]
        + [r[0] + "=" + compact(result[r[0]]) for r in rows]
        + ["proof=" + proof],
    )


def unique(items):
    require(len(dict(items)) == len(items))
    return dict(items)


def _grade_quality(x, p, r, len_current):
    return ("depth" in x["failed"]) == (D(r[1]) < D(p["depth"]))


def _grade_spectrum(x, p, r, len_current):
    return ("peaks" in x["failed"]) == (int(r[4]) < int(p["peaks"]))


def _grade_registry(x, p, r, len_current):
    return ("county" in x["failed"]) == (r[2] not in p["fips"].split(","))


def _grade_purity(x, p, r, len_current):
    return abs(D(x["volume"]) * D(r[4]) - D(p["target"])) <= D("0.005") * D(r[4])


def _grade_metadata(x, p, r, len_current):
    return ("latitude" in x["failed"]) == (abs(D(r[2])) > 90)


def _grade_facility(x, p, r, len_current):
    return x["total"] >= int(r[3]) and x["excess"] == (
        max(0, x["total"] - int(p[r[1]])) if x["active"] else 0
    )


def _grade_units(x, p, r, len_current):
    return x["units"] == int(r[3]) + int(r[4]) and 0 <= x["excess"] <= x["units"]


def _grade_hospital(x, p, r, len_current):
    return x["bundled"] == (x["active"] and (r[2] != "1" or set(r[3:]) != {"RT", "LT"}))


def _grade_professional(x, p, r, len_current):
    return (
        not x["bundled"]
        or x["match"]
        and r[3] != "9"
        and (r[3] == "0" or r[4] not in p["allow"].split(","))
    )


def _grade_segments(x, p, r, len_current):
    return x["header"] == p and (
        D(x["cents"]) / 100 == D(r[3]) if r[1] == "11" else x["value"] == r[3]
    )


def _grade_overpunch(x, p, r, len_current):
    return x["encoded"] == r[1] and abs(x["cents"]) // 10 == int(r[1][:-1])


def _grade_provider(x, p, r, len_current):
    return ("checksum" in x["failed"]) != luhn(r[1])


def _grade_message(x, p, r, len_current):
    return ("quantity" in x["failed"]) == (D(r[3]) <= 0) and (
        "days" in x["failed"]
    ) == (int(r[4]) <= 0)


def _grade_sig(x, p, r, len_current):
    return x["text"] == r[1] and x["route"] == p[r[1].split()[3]]


def _grade_package(x, p, r, len_current):
    return D(x["quantity"]) == D(r[1].split()[0]) and x["unit"] in (
        "EA",
        "mL",
        "IU",
        "g",
    )


def _grade_crosswalk(x, p, r, len_current):
    return (
        x["matched"] == (x["rxcui"] is not None)
        and x["ndc"] == r[1]
        and not (x["obsolete"] and x["remapped"])
    )


def _grade_ems(x, p, r, len_current):
    times = list(map(int, r[3].split(",")))
    return ("chronology" in x["failed"]) == any(a > b for a, b in zip(times, times[1:]))


def _grade_trips(x, p, r, len_current):
    return x["delta"] + x["cents"] == int(r[-1]) and x["shared"] == (int(r[-2]) > 1)


def _grade_tree(x, p, r, len_current):
    return (
        not x["valid"]
        or r[1].count("(") == r[1].count(")")
        and r[1].count(",") + 1 == len(p["taxa"].split(","))
    )


def _grade_pool(x, p, r, len_current):
    return (
        Fraction(x["volume"]) * Fraction(r[1]) / Fraction(r[2])
        == Fraction(p["volume"]) * Fraction(p["target"]) / len_current
    )


GRADERS = dict(
    zip(
        ROUTES,
        (
            _grade_quality,
            _grade_spectrum,
            _grade_registry,
            _grade_purity,
            _grade_metadata,
            _grade_facility,
            _grade_units,
            _grade_hospital,
            _grade_professional,
            _grade_segments,
            _grade_overpunch,
            _grade_provider,
            _grade_message,
            _grade_sig,
            _grade_package,
            _grade_crosswalk,
            _grade_ems,
            _grade_trips,
            _grade_tree,
            _grade_pool,
        ),
        strict=True,
    )
)


def source(brief):
    lines = brief.splitlines()
    require(len(lines) == 4)
    keys = [line.partition(":")[0] for line in lines[2:]]
    task = next(t for t, (_, a, b) in ROUTES.items() if keys == [a, b])
    return task, parse(task, lines)


def check_runtime(brief, text):
    task, doc = source(brief)
    obj = json.loads(text, object_pairs_hook=unique)
    if compact(obj) != compact(answer(task, doc)):
        return [
            "FIX: preserve the cue, entity, date and all records verbatim and recompute the result and proof"
        ]
    return []


def check_grade(case, text):
    errors = check_runtime(case["input"], text)
    if errors:
        return errors
    task, (_, _, p, rows) = source(case["input"])
    obj = json.loads(text)
    if compact(case["expected"]) != compact(obj):
        return ["FAIL: graded payload mismatch"]
    for line, r in zip(obj["lines"][2:-1], rows, strict=True):
        key, _, value = line.partition("=")
        if key != r[0] or not GRADERS[task](json.loads(value), p, r, len(rows)):
            return ["FAIL: record invariant mismatch"]
    return []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        mode = args.phase or args.mode
        require(mode and (not args.mode or mode == args.mode))
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        text = Path(args.output).read_text(encoding="utf-8")
        issues = (
            check_runtime(case["input"], text)
            if mode == "runtime"
            else check_grade(case, text)
        )
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        StopIteration,
        ArithmeticError,
        OSError,
        AttributeError,
    ):
        issues = ["FIX: supply a valid brief and one complete JSON result"]
    print("\n".join(issues) if issues else "PASS")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
