"""Bounded FHIR extracts. A dash denotes absence and plus separates set members."""

import argparse
import hashlib
import json
import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("duplicate key")
    return d


def instant(s):
    try:
        return bool(
            re.fullmatch(
                r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)", s
            )
            and datetime.fromisoformat(s.replace("Z", "+00:00"))
        )
    except ValueError:
        return False


def ordered(*values):
    try:
        dates = [date.fromisoformat(x) for x in values]
        return sorted(dates) == dates
    except ValueError:
        return False


def reference(s):
    return bool(re.fullmatch(r"[A-Z][A-Za-z]+/[A-Za-z0-9.-]{1,64}", s))


def _solve_event(p, r):
    actions = {
        "create": "C",
        "read": "R",
        "update": "U",
        "delete": "D",
        "search": "E",
        "execute": "E",
    }
    return dict(
        outcome_errors=[i for i, _, o, *_ in r if o not in {"0", "4", "8", "12"}],
        recorded=instant(p["at"]),
        rest=p["kind"] == "rest",
        invalid=[
            i
            for i, a, o, w, n, t in r
            if a != actions.get(p["op"])
            or o not in {"0", "4", "8", "12"}
            or not reference(w)
            or not re.fullmatch(r"[\w]+[\w.-]*", n)
            or not reference(t)
        ],
    )


def _solve_export(p, r):
    resources = {kind + "/" + i for i, declared, kind, refs in r}
    types = set(p["types"].split("+"))
    return dict(
        manifest=len(r) == int(p["count"]) and {x[1] for x in r} == types,
        mismatch=[i for i, d, k, _ in r if d != k or k not in types],
        broken=[
            ref
            for i, d, k, refs in r
            for ref in refs.split("+")
            if ref != "-" and ref not in resources
        ],
    )


def _solve_merge(p, r):
    first = {}
    rewrite = {}
    for i, k, v, _ in r:
        ref = k + "/" + i
        key = (
            (k, p["system"], v)
            if v != "-" and k in {"Patient", "Practitioner", "Location"}
            else (ref,)
        )
        rewrite[ref] = first.setdefault(key, ref) if p["keep"] == "first" else ref
    return dict(
        canonical=rewrite,
        links={i: rewrite.get(t, t) for i, k, v, t in r},
        broken=[i for i, k, v, t in r if t != "-" and t not in rewrite],
        retained=len(set(rewrite.values())),
    )


def _solve_capability(p, r):
    required = {"Patient": {"name", "birthdate"}, "Observation": {"patient", "code"}}
    return dict(
        version=p["version"] == "4.0.1",
        missing_oauth=sorted({"authorize", "token"} - set(p["oauth"].split("+"))),
        missing_profiles=sorted(
            set(required)
            - {
                k
                for i, k, profile, params in r
                if profile == k.lower()
                and required.get(k, set()) <= set(params.split("+"))
            }
        ),
    )


def cents(v):
    return Decimal(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _solve_payment(p, r):
    total = Decimal("0.00")
    bad = []
    for i, *fields in r:
        submitted, eligible, benefit, deduct, copay, coins = map(cents, fields)
        total += benefit
        if (
            min(benefit, deduct, copay, coins) < 0
            or submitted < eligible
            or eligible != benefit + deduct + copay + coins
        ):
            bad.append(i)
    return dict(
        coverage=reference(p["coverage"]) and p["coverage"].startswith("Coverage/"),
        invalid=bad,
        total=str(total),
        delta=str(total - cents(p["paid"])),
    )


def _solve_ips(p, r):
    available = {x[3] for x in r} - {"-"}
    return dict(
        composition=p["first"] == "Composition" and p["code"] == "60591-5",
        missing=sorted({"Allergies", "Meds", "Problems"} - {x[1] for x in r}),
        broken=[i for i, k, ref, v in r if ref not in available],
    )


def _solve_map(p, r):
    groups = {}
    bad = []
    for i, s, t, e in r:
        if e not in {"equivalent", "relatedto", "wider", "narrower", "unmatched"} or (
            t == "-"
        ) != (e == "unmatched"):
            bad.append(i)
        elif e != "unmatched":
            groups.setdefault(s, set()).add(t)
    targets = sorted(groups.get(p["sample"], set()))
    return dict(
        invalid=bad,
        ambiguous=sorted(k for k, v in groups.items() if len(v) > 1),
        translations=targets,
        matched=targets == [p["target"]],
    )


def _solve_status(p, r):
    return dict(
        chronology=ordered(p["onset"], p["recorded"]),
        invalid=[
            i
            for i, k, s, v in r
            if (
                k == "Condition"
                and v == "abated"
                and s not in {"inactive", "resolved", "remission"}
            )
            or (k == "Allergy" and (v == "entered-in-error") != (s == "-"))
            or k not in {"Allergy", "Condition"}
        ],
    )


def _solve_consent(p, r):
    i, start, end = r[0]
    return dict(
        unresolved=[j for j, target, role, at in r[1:] if target != "Consent/" + i],
        policy=p["status"]
        in {"draft", "proposed", "active", "rejected", "inactive", "entered-in-error"}
        and p["scope"] in {"privacy", "patient-privacy", "research", "adr", "treatment"}
        and p["category"] != "-",
        period=ordered(start, end),
        invalid=[
            j
            for j, t, role, at in r[1:]
            if t != "Consent/" + i
            or role not in {"author", "performer", "verifier", "enterer"}
            or not instant(at)
        ],
    )


def _solve_benefits(p, r):
    _, start, end = r[0]
    return dict(
        member=all(p[k] != "-" for k in ("sub", "group", "plan"))
        and reference(p["payor"])
        and p["payor"].startswith("Organization/"),
        period=ordered(start, end),
        matrix=[
            dict(id=i, category=k.upper(), amount=str(cents(v))) for i, k, v in r[1:]
        ],
    )


def _solve_auth(p, r):
    docs = set(p["docs"].split("+"))
    return dict(
        preauth=p["use"] == "preauthorization",
        mismatch=[
            i for i, c, x, t in r if c != x or not re.fullmatch("[0-9A-Z][0-9]{4}", c)
        ],
        unsupported=[
            i
            for i, c, x, t in r
            if not reference(t)
            or t.split("/")[0] not in {"QuestionnaireResponse", "DocumentReference"}
            or t.split("/")[1] not in docs
        ],
    )


def _solve_payer(p, r):
    required = {
        "Patient",
        "Coverage",
        "EOB",
        "Condition",
        "MedicationDispense",
        "Provenance",
    }
    targets = {t for i, k, v in r if k == "Provenance" for t in v.split("+")}
    ids = {i for i, k, v in r if k != "Provenance"}
    return dict(
        missing=sorted(required - {k for i, k, v in r}),
        uncovered=sorted(ids - targets),
        unknown=sorted(targets - ids),
        invalid=[
            i
            for i, k, v in r
            if (k == "Patient" and i != p["patient"])
            or (k in {"Coverage", "EOB"} and v != p["payer"])
            or (k in {"Condition", "MedicationDispense"} and v != p["patient"])
        ],
    )


def _solve_scrub(p, r):
    i, name, phone, address, birth, identifier = r[0]
    return dict(
        leaks=[
            k
            for k, v in zip(
                ("name", "telecom", "address", "identifier"),
                (name, phone, address, identifier),
            )
            if v != "-"
        ],
        year=birth == p["year"] and bool(re.fullmatch("[0-9]{4}", birth)),
        unshifted=[
            j
            for j, a, b in r[1:]
            if date.fromisoformat(a) + timedelta(days=int(p["days"]))
            != date.fromisoformat(b)
        ],
    )


def attachment(p, s):
    # Decode canonical four-character groups using the RFC 4648 alphabet.
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    if not re.fullmatch("[A-Za-z0-9+/]+={0,2}", s) or len(s) % 4:
        return dict(decoded=False)
    bits = "".join(format(alphabet.index(c), "06b") for c in s.rstrip("="))
    size = len(bits) // 8
    if "1" in bits[size * 8 :]:
        return dict(decoded=False)
    data = bytes(int(bits[k : k + 8], 2) for k in range(0, size * 8, 8))
    digest = hashlib.sha1(data).hexdigest()
    return dict(
        decoded=True,
        size=size,
        sha=digest,
        match=size == int(p["size"]) and digest == p["sha"],
    )


def _solve_report(p, r):
    _, results, specimen, data = r[0]
    nodes = {i: (k, s) for i, k, s in r[1:]}
    return dict(
        specimen=nodes.get(specimen, ("",))[0] == "Specimen",
        broken=[
            x for x in results.split("+") if nodes.get(x) != ("Observation", specimen)
        ],
        form=attachment(p, data),
    )


def _solve_binary(p, r):
    _, mime, link = r[0]
    files = {"Binary/" + i: (kind, data) for i, kind, data in r[1:]}
    kind, data = (
        files.get(link, ("", "")) if link.startswith("Binary/") else (mime, link)
    )
    return dict(
        resolved=bool(data),
        mime=bool(re.fullmatch(r"[\w.+-]+/[\w.+-]+", mime)) and kind == mime,
        content=attachment(p, data),
    )


def _solve_period(p, r):
    def stamp(s):
        return (
            datetime.fromisoformat(s.replace("Z", "+00:00"))
            if "T" in s
            else time.fromisoformat(s)
        )

    start, end = map(stamp, r[0][1:])
    return dict(
        reversed_periods=[i for i, a, b in r if stamp(a) > stamp(b)],
        status=p["status"]
        in {
            "planned",
            "arrived",
            "triaged",
            "in-progress",
            "onleave",
            "finished",
            "cancelled",
            "entered-in-error",
            "unknown",
        },
        act=p["class"]
        in {
            "AMB",
            "EMER",
            "FLD",
            "HH",
            "IMP",
            "ACUTE",
            "NONAC",
            "OBSENC",
            "PRENC",
            "SS",
            "VR",
        },
        ordered=start <= end,
        outside=[i for i, a, b in r[1:] if not start <= stamp(a) <= stamp(b) <= end],
    )


def _solve_extension(p, r):
    def valid(t, v):
        if t == "boolean":
            return v in {"true", "false"}
        if t == "integer":
            return (
                bool(re.fullmatch("-?(0|[1-9][0-9]*)", v))
                and -(2**31) <= int(v) < 2**31
            )
        if t == "date":
            return ordered(v)
        return t == "string" and v != "-"

    prefix = (
        re.escape(p["scheme"])
        + r"://[\w.-]+(?:/\S*)?|urn:"
        + re.escape(p["ns"])
        + r":\S+"
    )
    return dict(
        url=[
            i
            for i, u, t, v, n in r
            if p["scheme"] not in {"http", "https"} or not re.fullmatch(prefix, u)
        ],
        values=[
            i
            for i, u, t, v, n in r
            if not ((int(n) > 0 and t == v == "-") or (int(n) == 0 and valid(t, v)))
        ],
    )


def _solve_graph(p, r):
    nodes = {i: (k, v) for i, k, v in r}

    def trace(i):
        seen = set()
        while i in nodes and i not in seen:
            seen.add(i)
            k, parent = nodes[i]
            if k == p["type"]:
                return "target" if i == p["target"] else "foreign"
            i = parent
        return "cycle" if i in seen else "orphan"

    return dict(
        paths={i: trace(i) for i in nodes},
        leaks=[i for i in nodes if trace(i) != "target"],
    )


def _solve_vaccine(p, r):
    codes = p["cvx"].split("+")
    return dict(
        unknown_cvx=[x[0] for x in r if x[2] not in codes],
        invalid=[
            i
            for i, s, c, d, lot, e, b in r
            if s not in {"completed", "entered-in-error", "not-done"}
            or c not in codes
            or not c.isdigit()
            or not ordered(p["birth"], d, e)
            or lot == "-"
            or b not in {"true", "false"}
        ],
        lots=len({x[4] for x in r if x[4] != "-"}),
    )


def _solve_measure(p, r):
    groups = {}
    for i, ip, d, x, n, score in r:
        ip, d, x, n = map(int, (ip, d, x, n))
        net = d - x
        ratio = (
            (Decimal(n) * Decimal(p["scale"]) / net).quantize(
                Decimal(1).scaleb(-int(p["digits"])), rounding=ROUND_HALF_UP
            )
            if net > 0
            else None
        )
        groups[i] = dict(
            net=net,
            ratio=str(ratio) if ratio is not None else None,
            valid=0 <= n <= net <= d <= ip
            and ratio is not None
            and ratio == Decimal(score),
        )
    return dict(groups=groups)


TASKS = {
    "med-fhir-auditevent-balp-atna-lint": ("audit event lint", "Event", "Agents"),
    "med-fhir-bulk-ndjson-export-audit": ("bulk export", "Manifest", "Files"),
    "med-fhir-bundle-entity-dedup-merge": (
        "bundle entity merge",
        "Identity",
        "Entries",
    ),
    "med-fhir-capabilitystatement-lint": ("server capability", "Server", "Profiles"),
    "med-fhir-carin-bb-eob-reconcile": ("benefit payment tie", "Payment", "Items"),
    "med-fhir-composition-ips-sections": ("ips section check", "Summary", "Sections"),
    "med-fhir-conceptmap-translate-check": (
        "concept map audit",
        "Translate",
        "Mappings",
    ),
    "med-fhir-condition-allergy-invariant": (
        "condition allergy status",
        "History",
        "Statuses",
    ),
    "med-fhir-consent-provenance-audit": ("consent provenance", "Policy", "Origins"),
    "med-fhir-coverage-eligibility-map": (
        "coverage benefit matrix",
        "Member",
        "Benefits",
    ),
    "med-fhir-da-vinci-crd-dtr-pas-check": ("prior auth parity", "Claim", "Services"),
    "med-fhir-da-vinci-pdex-payer-data": ("payer bundle", "Payer", "Resources"),
    "med-fhir-deid-redaction-profile": ("redaction profile check", "Shift", "Patients"),
    "med-fhir-diagnosticreport-graph": ("diagnostic report graph", "Form", "Nodes"),
    "med-fhir-documentreference-binary": (
        "document binary audit",
        "Attachment",
        "Binaries",
    ),
    "med-fhir-encounter-period-containment": (
        "encounter period check",
        "Visit",
        "Periods",
    ),
    "med-fhir-extension-url-canonical": (
        "extension value lint",
        "Schema",
        "Extensions",
    ),
    "med-fhir-graph-patient-everything": (
        "patient compartment graph",
        "Compartment",
        "Links",
    ),
    "med-fhir-immunization-cdc-profile": ("vaccine check", "Vaccine", "Doses"),
    "med-fhir-measure-report-deqm-tie": ("measure population tie", "Measure", "Groups"),
}


def fields(params, data):
    p = unique(
        [tuple(v.strip() for v in item.split("=", 1)) for item in params.split(";")]
    )
    rows = [[v.strip() for v in row.split("|")] for row in data.split(";")]
    if len({row[0] for row in rows}) != len(rows) or not all(all(row) for row in rows):
        raise ValueError("invalid records")
    return p, rows


SOLVERS = {
    "med-fhir-auditevent-balp-atna-lint": _solve_event,
    "med-fhir-bulk-ndjson-export-audit": _solve_export,
    "med-fhir-bundle-entity-dedup-merge": _solve_merge,
    "med-fhir-capabilitystatement-lint": _solve_capability,
    "med-fhir-carin-bb-eob-reconcile": _solve_payment,
    "med-fhir-composition-ips-sections": _solve_ips,
    "med-fhir-conceptmap-translate-check": _solve_map,
    "med-fhir-condition-allergy-invariant": _solve_status,
    "med-fhir-consent-provenance-audit": _solve_consent,
    "med-fhir-coverage-eligibility-map": _solve_benefits,
    "med-fhir-da-vinci-crd-dtr-pas-check": _solve_auth,
    "med-fhir-da-vinci-pdex-payer-data": _solve_payer,
    "med-fhir-deid-redaction-profile": _solve_scrub,
    "med-fhir-diagnosticreport-graph": _solve_report,
    "med-fhir-documentreference-binary": _solve_binary,
    "med-fhir-encounter-period-containment": _solve_period,
    "med-fhir-extension-url-canonical": _solve_extension,
    "med-fhir-graph-patient-everything": _solve_graph,
    "med-fhir-immunization-cdc-profile": _solve_vaccine,
    "med-fhir-measure-report-deqm-tie": _solve_measure,
}


def parse(card):
    if set(card) != {"task_id", "lines"}:
        raise ValueError("use only task_id and lines")
    task = card["task_id"]
    lines = card["lines"]
    if (
        task not in TASKS
        or not isinstance(lines, list)
        or not 2 <= len(lines) <= 16
        or not all(isinstance(x, str) for x in lines)
    ):
        raise ValueError("copy the brief into lines")
    cues = {cue: key for key, (cue, a, b) in TASKS.items()}
    keys = {k: key for key, (cue, a, b) in TASKS.items() for k in (a, b)}
    _, param, data = TASKS[task]
    parts = {}

    def put(k, v):
        if k in parts:
            raise ValueError("duplicate brief field")
        parts[k] = v

    for raw in "\n".join(lines).replace("\\n", "\n").replace("\\r", "\n").splitlines():
        s = re.sub(r"^[-*\u2022\u25cf]\s*", "", raw.strip()).strip()
        if not s:
            continue
        if "<" in s or ">" in s:
            raise ValueError("replace placeholders with input values")
        label = re.match(r"^([A-Za-z ]+?)\s*[:=]\s*(.*)$", s)
        k, v = label.groups() if label else ("", s)
        cue = v if k == "Task" else s
        owner = keys.get(k) or cues.get(cue) or (cue if cue in TASKS else None)
        if owner and owner != task:
            raise ValueError("set task_id to " + owner)
        if k in keys:
            if v:
                put(k, v)
        elif owner:
            continue
        elif k == "Task":
            raise ValueError("copy the task cue")
        elif k in {"Date", "Release date"}:
            put("date", v)
        elif (
            k == "Entity"
            or re.search(
                r"\|\s*(?:(?:Release date|Date)\s*[:=]\s*)?\d{4}-\d\d-\d\d$", s
            )
            and s.count("|") == 1
        ):
            name, sep, day = (v if k == "Entity" else s).partition("|")
            put("entity", name.strip())
            if sep:
                put(
                    "date", re.sub(r"^(?:Release date|Date)\s*[:=]\s*", "", day.strip())
                )
        elif "|" in s or "=" in s:
            key = data if "|" in s else param
            prior = parts.get(key, "").rstrip(" ,;")
            parts[key] = (prior + "; " if prior else "") + s
        elif s.endswith((";", ",")) or any(
            parts.get(x, "").endswith((";", ",")) for x in (param, data)
        ):
            key = data if data in parts else param
            parts[key] = parts.get(key, "") + s
    if not parts["entity"]:
        raise ValueError("copy the entity")
    return (
        task,
        parts["entity"],
        date.fromisoformat(parts["date"]).isoformat(),
        *fields(parts[param], parts[data]),
    )


def render(card):
    task, name, day, p, r = parse(card)
    result = SOLVERS[task](p, r)
    proof = hashlib.sha256(
        compact([task, name, day, p, r, result]).encode()
    ).hexdigest()[:16]
    return dict(
        task_id=task,
        lines=[
            "Entity: " + name,
            "Date: " + day,
            "IDs: " + "|".join(x[0] for x in r),
            "Result: " + compact(result),
            "proof: " + proof,
        ],
    )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--input", required=True)
    try:
        print(
            compact(
                render(
                    json.loads(
                        Path(cli.parse_args().input).read_text(),
                        object_pairs_hook=unique,
                    )
                )
            )
        )
    except ValueError as exc:
        print(
            "FIX: "
            + (
                str(exc)
                if str(exc).startswith("set task_id to ")
                else "copy the four original lines exactly"
            )
        )
        return 1
    except (
        ArithmeticError,
        TypeError,
        KeyError,
        IndexError,
        OSError,
        AttributeError,
        OverflowError,
    ):
        print("FIX: supply a complete card with the original brief")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
