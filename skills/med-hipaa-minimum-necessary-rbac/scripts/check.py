"""Rebuild results from the original, strict brief. Never trust card routing."""

import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROUTES = {
    "med-hipaa-minimum-necessary-rbac": ["role permission audit", "Policy", "Grants"],
    "med-hipaa-pseudonym-hmac-consistency": [
        "research token check",
        "Study",
        "Subjects",
    ],
    "med-hipaa-right-of-access-30d-sla": ["access fee deadline", "Access", "Copies"],
    "med-hipaa-roi-authorization-lint": [
        "authorization element check",
        "Consent",
        "Forms",
    ],
    "med-hipaa-safeharbor-18id-scan": ["identifier residue scan", "Harbor", "Exports"],
    "med-hipaa-sanction-policy-log-audit": [
        "incident closure audit",
        "Review",
        "Tickets",
    ],
    "med-hipaa-sra-risk-register-matrix": ["asset risk matrix", "Risk", "Assets"],
    "med-hipaa-test-to-prod-phi-scanner": ["fixture leak scan", "Sandbox", "Fixtures"],
    "med-hipaa-training-completion-roster": [
        "training renewal audit",
        "Renew",
        "Staff",
    ],
    "med-hipaa-user-termination-deprov": ["account disable lag", "Exit", "Accounts"],
    "med-hipaa-workstation-encryption-tie": [
        "device encryption audit",
        "Endpoint",
        "Devices",
    ],
    "med-hl7-phi-mask-log-sanitizer": ["log privacy mask", "Mask", "Snippets"],
    "med-hl7-table-0396-0078-dict-lint": ["interface code audit", "Tables", "Codes"],
    "med-hl7v2-nte-parent-segment-bind": ["note parent binding", "Binding", "Segments"],
    "med-hl7v2-orm-oml-order-control": ["order state audit", "Control", "Orders"],
    "med-hl7v2-oru-obx-typed-normalize": [
        "observation type conversion",
        "Typing",
        "Values",
    ],
    "med-hl7v2-oru-to-flat-obx-csv": ["observation csv flatten", "Envelope", "Events"],
    "med-hl7v2-pid3-cx-assigning-auth": [
        "patient identifier split",
        "Authority",
        "Tuples",
    ],
    "med-hl7v2-pipe-truncation-diff": ["transform loss check", "Compare", "Fields"],
    "med-hl7v2-qbp-q11-rsp-k11-match": ["query response match", "Match", "Messages"],
}


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def _solve_roles(p, rows, day):
    return [
        dict(
            id=i,
            role=role,
            excess=sorted(set(grant) - set(p.get(role, "")) - {"-"}),
            unknown=role not in p,
        )
        for i, role, grant in rows
    ]


def mac_sha256(key, message):
    """RFC 2104 for synthetic public salts. P90 permits hashlib only."""
    if len(key) > 64:
        key = hashlib.sha256(key).digest()
    block = key.ljust(64, b"\0")
    inner = hashlib.sha256(bytes(b ^ 0x36 for b in block) + message).digest()
    return hashlib.sha256(bytes(b ^ 0x5C for b in block) + inner).digest()


def _solve_tokens(p, rows, day):
    seen = {}
    out = []
    for i, table, mrn, study, token in rows:
        key = (mrn, study)
        want = mac_sha256(p["salt"].encode(), (study + ":" + mrn).encode()).hex()[
            : int(p["width"])
        ]
        out.append(
            dict(
                id=i,
                table=table,
                valid=token == want,
                consistent=seen.setdefault(key, token) == token,
                linked=any(
                    m == mrn and s != study and t == token for _, _, m, s, t in rows
                ),
                raw=any(m in token for _, _, m, _, _ in rows),
            )
        )
    return out


def _solve_access(p, rows, day):
    out = []
    for i, start, extensions, cost, fee in rows:
        due = date.fromisoformat(start) + timedelta(
            days=int(p["days"]) * (1 + int(int(extensions) > 0))
        )
        cap = int(p["flat"]) if cost == "flat" else sum(map(int, cost.split("+")))
        out.append(
            dict(
                id=i,
                due=str(due),
                late=day > due,
                invalid_extension=extensions not in ("0", "1"),
                cap=cap,
                over=max(0, int(fee) - cap),
            )
        )
    return out


def _solve_consent(p, rows, day):
    return [
        dict(
            id=i,
            missing=sorted(set(p["core"]) - set(core))
            + sorted(set(p["clauses"]) - set(clauses)),
        )
        for i, core, clauses in rows
    ]


# Annotated field types capture categories that cannot be inferred from free text.
IDENTIFIERS = set(
    "name city statepart street county geo phone fax mail email ssn mrn plan acct license vin device url ip biometric photo unique".split()
)
PATTERNS = {
    "email": r"\S+@\S+\.\w+",
    "ssn": r"\b\d{3}-?\d{2}-?\d{4}\b",
    "phone": r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",
    "ip": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    "url": r"https?://|www\.",
    "date": r"\b(?:\d{4}[-/]\d{1,2}|\d{1,2}/\d{1,2})\b",
    "mrn": r"\bMRN\s*\d+",
}


def _solve_harbor(p, rows, day):
    out = []
    for i, kind, value in rows:
        hits = set()
        if value not in ("-", "MASK"):
            if (
                kind in IDENTIFIERS
                or kind == "age"
                and int(value) > int(p["maxage"])
                or kind == "zip"
                and len(value) > int(p["zip"])
                or kind == "date"
                and not re.fullmatch(r"\d{4}", value)
            ):
                hits.add(kind)
            hits.update(k for k, pat in PATTERNS.items() if re.search(pat, value, re.I))
        out.append(dict(id=i, flags=sorted(hits)))
    return out


def _solve_incidents(p, rows, day):
    out = []
    for i, start, kind, sign in rows:
        elapsed = (day - date.fromisoformat(start)).days
        closed = (
            kind in ("snooping", "unintentional", "fax", "misdirected-fax")
            and sign == p["sign"]
        )
        out.append(
            dict(
                id=i,
                days=elapsed,
                disposition=kind,
                closed=closed,
                overdue=not closed and elapsed > int(p["sla"]),
            )
        )
    return out


def _solve_risk(p, rows, day):
    out = []
    for i, likelihood, impact, owner, target in rows:
        score = int(likelihood) * int(impact)
        level = (
            "critical"
            if score >= int(p["critical"])
            else "high"
            if score >= int(p["high"])
            else "routine"
        )
        out.append(
            dict(
                id=i,
                score=score,
                level=level,
                incomplete=level != "routine" and "-" in (owner, target),
                overdue=target != "-" and date.fromisoformat(target) < day,
            )
        )
    return out


def _solve_fixtures(p, rows, day):
    out = []
    for i, k, v in rows:
        ssn = v.replace("-", "")
        live = (
            bool(re.fullmatch(r"\d{9}", ssn))
            and ssn[:3] not in ("000", "666")
            and int(ssn[:3]) < 900
        )
        flags = {
            "ssn": live,
            "mrn": v.startswith(p["mrn"]),
            "payer": v.startswith(p["payer"]),
            "mail": not v.lower().endswith("@example.org"),
        }
        out.append(dict(id=i, field=k, leak=flags[k]))
    return out


def _solve_training(p, rows, day):
    out = []
    for i, role, hire, completed in rows:
        missing = completed == "-"
        due = date.fromisoformat(hire if missing else completed) + timedelta(
            days=int(p["grace" if missing else "annual"])
        )
        out.append(
            dict(
                id=i,
                role=role,
                due=str(due),
                status=("overdue" if missing else "expired")
                if day > due
                else ("pending" if missing else "current"),
            )
        )
    return out


def _solve_exit(p, rows, day):
    if p["zone"] != "UTC":
        raise ValueError

    def instant(x):
        return datetime.strptime(x, "%Y%m%d%H")

    out = []
    for i, start, end in rows:
        lag = (
            None
            if end == "-"
            else int((instant(end) - instant(start)).total_seconds() // 3600)
        )
        out.append(
            dict(
                id=i,
                hours=lag,
                orphan=lag is None,
                late=lag is not None and lag > int(p["hours"]),
            )
        )
    return out


def _solve_devices(p, rows, day):
    return [
        dict(
            id=i,
            encrypted=mode in ("BitLocker", "FileVault"),
            lock_ok=0 < int(lock) <= int(p["lock"]),
            patch_ok=0 <= int(age) <= int(p["patch"]),
        )
        for i, mode, lock, age in rows
    ]


def _solve_mask(p, rows, day):
    return [
        dict(
            id=i,
            field=tag,
            value=value
            if tag in p["keep"].split("+") and tag in ("MSH10", "ISA09", "ERR2")
            else p["hide"],
        )
        for i, tag, value in rows
    ]


TABLES = {
    "0001": "F M O U A N",
    "0002": "A D I L M P S T U W X Y Z",
    "0003": "A01 A02 A03 A04 A05 A06 A07 A08 A09 A10 A11 A12 A13 A28 A31 A40 O01 O21 R01 Q11 K11",
    "0078": "L H LL HH LU HU A AA N U D B W S R I MS VS < >",
    "0396": "LN SCT SNM ICD10 ICD10CM I10 I9C CPT4 L NCIT UCUM RXNORM HL70396",
}


def _solve_codes(p, rows, day):
    if p["version"] != "2.5":
        raise ValueError
    return [
        dict(
            id=i,
            table=t,
            code=v,
            allowed=(v if p["strict"] == "Y" else v.upper())
            in TABLES.get(t, "").split(),
        )
        for i, t, v in rows
    ]


def _solve_notes(p, rows, day):
    parent = None
    out = []
    for n, (i, tag, *rest) in enumerate(rows, 1):
        if tag != "NTE":
            parent = n if tag in p["parents"].split("+") else None
            seq = int(p["start"])
            out.append(dict(id=i, segment=tag, index=n))
        else:
            ordinal, text = rest
            out.append(
                dict(
                    id=i,
                    parent=parent,
                    comment=text,
                    sequence=int(ordinal),
                    valid=parent is not None and int(ordinal) == seq,
                )
            )
            if parent is not None:
                seq += 1
    return out


def _solve_orders(p, rows, day):
    active = {}
    used = set()
    out = []
    for i, control, placer, filler, code, spec in rows:
        pair = placer, filler
        item = code, spec
        if control == p["start"]:
            ok = (
                all(a != placer and b != filler for a, b in active)
                and item not in used
                and "-" not in (*pair, *item)
            )
            if ok:
                active[pair] = item
                used.add(item)
        else:
            ok = (
                pair in active
                and control in ["SC", "XO", *p["stop"].split("+")]
                and (
                    active[pair] == item
                    or control == "XO"
                    and item not in used
                    and "-" not in item
                )
            )
            if ok:
                if control in p["stop"].split("+"):
                    del active[pair]
                else:
                    active[pair] = item
                    used.add(item)
        out.append(dict(id=i, accepted=ok, active=pair in active, control=control))
    return out


def _solve_values(p, rows, day):
    out = []
    for i, kind, v, unit, ref, flag in rows:
        if kind in ("NM", "SN"):
            op, num = re.fullmatch(
                r"(GT|GE|LT|LE|EQ|>=|<=|>|<|=)?\^?([+-]?\d+(?:\.\d+)?)", v
            ).groups()
            if kind == "NM" and op:
                raise ValueError
            number = str(
                Decimal(num).quantize(
                    Decimal(1).scaleb(-int(p["decimal"])), rounding=ROUND_HALF_UP
                )
            )
            value = (
                number if kind == "NM" else dict(comparator=op or "=", number=number)
            )
        elif kind in ("CE", "CWE"):
            code, label, system = v.split("^")
            value = dict(code=code, label=label, system=system)
        elif kind == "TX":
            value = v
        else:
            raise ValueError
        out.append(
            dict(
                id=i,
                type=kind,
                value=value,
                unit=unit,
                reference=ref,
                flag=flag,
                valid=flag in TABLES[p["flags"]].split(),
            )
        )
    return out


def _solve_csv(p, rows, day):
    order = None
    out = []
    for i, kind, *data in rows:
        if kind == "OBR":
            (order,) = data
            out.append(dict(id=i, order=order))
        elif kind == "OBX" and order:
            code, value, unit, ref = data
            buf = io.StringIO()
            csv.writer(buf, lineterminator="\n").writerow(
                [p["msg"], p["mrn"], order, code, value, unit, ref]
            )
            out.append(dict(id=i, csv=buf.getvalue().rstrip("\n")))
        else:
            raise ValueError
    return out


def _solve_cx(p, rows, day):
    out = []
    for i, raw in rows:
        parts = []
        for field in raw.split("~"):
            ident, check, scheme, authority, kind = field.split("^")
            oid = authority.split("&")[1] if "&" in authority else authority
            valid = bool(re.fullmatch(r"[012](?:\.(?:0|[1-9]\d*))+", oid)) and (
                oid.startswith("2.") or int(oid.split(".")[1]) <= 39
            )
            parts.append(
                dict(
                    identifier=ident,
                    check=check,
                    scheme=scheme,
                    oid=oid,
                    type=kind,
                    valid=valid
                    and (oid == p["root"] or oid.startswith(p["root"] + "."))
                    and kind in p["types"].split("+"),
                )
            )
        out.append(dict(id=i, identifiers=parts))
    return out


def _solve_diff(p, rows, day):
    out = []
    for i, before, after in rows:

        def split(x):
            return [] if x == "-" else x.split(p["repeat"])

        a, b = split(before), split(after)
        lost = list((Counter(a) - Counter(b)).elements())
        out.append(
            dict(
                id=i,
                changed=a != b,
                missing=lost,
                truncated=len(after) < len(before) and before.startswith(after),
                components=sum(len(x.split(p["component"])) for x in a)
                - sum(len(x.split(p["component"])) for x in b),
            )
        )
    return out


def _solve_queries(p, rows, day):
    queries = Counter((t, m) for _, kind, t, m, *_ in rows if kind == "Q")
    replies = Counter((t, m) for _, kind, t, m, *_ in rows if kind == "R")
    out = []
    for i, kind, tag, msg, *extra in rows:
        matched = queries[tag, msg] == replies[tag, msg] == 1
        row = dict(id=i, matched=matched, tag=tag, message=msg)
        if kind == "R":
            ack, status, vaccines = extra
            ok = matched and ack == p["ack"] and status == p["status"]
            row.update(
                accepted=ok, rxa=vaccines.split("+") if ok and vaccines != "-" else []
            )
        elif kind != "Q":
            raise ValueError
        out.append(row)
    return out


SOLVERS = dict(
    zip(
        ROUTES,
        [
            _solve_roles,
            _solve_tokens,
            _solve_access,
            _solve_consent,
            _solve_harbor,
            _solve_incidents,
            _solve_risk,
            _solve_fixtures,
            _solve_training,
            _solve_exit,
            _solve_devices,
            _solve_mask,
            _solve_codes,
            _solve_notes,
            _solve_orders,
            _solve_values,
            _solve_csv,
            _solve_cx,
            _solve_diff,
            _solve_queries,
        ],
    )
)


def _grade_roles(p, r, a, d):
    return a["unknown"] == (r[1] not in p) and set(a["excess"]) == set(
        r[2].replace("-", "")
    ).difference(p.get(r[1], ""))


def _grade_tokens(p, r, a, d):
    return (
        not a["valid"]
        or bool(re.fullmatch("[0-9a-f]+", r[-1]))
        and len(r[-1]) == int(p["width"])
    )


def _grade_access(p, r, a, d):
    return a["late"] == (a["due"] < str(d)) and a["over"] + a["cap"] == max(
        a["cap"], int(r[-1])
    )


def _grade_consent(p, r, a, d):
    return set(a["missing"]) == set(p["core"] + p["clauses"]) - set(r[1] + r[2])


def _grade_harbor(p, r, a, d):
    return a["flags"] == sorted(set(a["flags"])) and (
        r[1] != "age" or ("age" in a["flags"]) == (int(r[2]) > int(p["maxage"]))
    )


def _grade_incidents(p, r, a, d):
    return a["days"] == (d - date.fromisoformat(r[1])).days and (
        not a["closed"] or r[3] == p["sign"] and not a["overdue"]
    )


def _grade_risk(p, r, a, d):
    return a["score"] == int(r[1]) * int(r[2]) and (a["level"] == "critical") == (
        a["score"] >= int(p["critical"])
    )


def _grade_fixtures(p, r, a, d):
    return a["field"] == r[1] and (
        r[1] not in p or a["leak"] == r[2].startswith(p[r[1]])
    )


def _grade_training(p, r, a, d):
    return (a["status"] in ("expired", "overdue")) == (
        date.fromisoformat(a["due"]) < d
    ) and (a["status"] in ("pending", "overdue")) == (r[3] == "-")


def _grade_exit(p, r, a, d):
    return a["orphan"] == (r[2] == "-") and a["late"] == (
        a["hours"] is not None and a["hours"] > int(p["hours"])
    )


def _grade_devices(p, r, a, d):
    return a["lock_ok"] == (int(r[2]) in range(1, int(p["lock"]) + 1)) and a[
        "patch_ok"
    ] == (0 <= int(r[3]) <= int(p["patch"]))


def _grade_mask(p, r, a, d):
    return a["value"] == (
        r[2]
        if r[1] in ("MSH10", "ISA09", "ERR2") and r[1] in p["keep"].split("+")
        else p["hide"]
    )


def _grade_codes(p, r, a, d):
    return a["table"] == r[1] and a["allowed"] == (
        (r[2] if p["strict"] == "Y" else r[2].upper()) in TABLES.get(r[1], "").split()
    )


def _grade_notes(p, r, a, d):
    if r[1] != "NTE":
        return a["segment"] == r[1]
    return (
        a["comment"] == r[3]
        and a["sequence"] == int(r[2])
        and (not a["valid"] or a["parent"] is not None)
    )


def _grade_orders(p, r, a, d):
    return a["control"] == r[1] and (
        not a["accepted"] or a["active"] == (r[1] not in p["stop"].split("+"))
    )


def _grade_values(p, r, a, d):
    return [a["unit"], a["reference"], a["flag"]] == r[-3:] and a["valid"] == (
        r[-1] in TABLES[p["flags"]].split()
    )


def _grade_csv(p, r, a, d):
    if r[1] == "OBR":
        return a["order"] == r[2]
    fields = next(csv.reader([a["csv"]]))
    return (
        len(fields) == 7 and fields[:2] == [p["msg"], p["mrn"]] and fields[3:] == r[2:]
    )


def _grade_cx(p, r, a, d):
    return [x["identifier"] for x in a["identifiers"]] == [
        part.split("^")[0] for part in r[1].split("~")
    ]


def _grade_diff(p, r, a, d):
    return a["changed"] == (r[1] != r[2]) and all(
        x in r[1].split(p["repeat"]) for x in a["missing"]
    )


def _grade_queries(p, r, a, d):
    return [a["tag"], a["message"]] == r[2:4] and (
        not a.get("rxa")
        or a["matched"]
        and a["accepted"]
        and a["rxa"] == r[-1].split("+")
    )


GRADERS = dict(
    zip(
        ROUTES,
        [
            _grade_roles,
            _grade_tokens,
            _grade_access,
            _grade_consent,
            _grade_harbor,
            _grade_incidents,
            _grade_risk,
            _grade_fixtures,
            _grade_training,
            _grade_exit,
            _grade_devices,
            _grade_mask,
            _grade_codes,
            _grade_notes,
            _grade_orders,
            _grade_values,
            _grade_csv,
            _grade_cx,
            _grade_diff,
            _grade_queries,
        ],
    )
)


def runtime(brief, output):
    task, header, params, data = brief.splitlines()
    (t,) = [
        t
        for t, (cue, pk, rk) in ROUTES.items()
        if params.startswith(pk + ": ")
        and data.startswith(rk + ": ")
        and task == "Task: " + cue
    ]
    name, stamp = header.split(" | Date: ")
    if not name.startswith("Entity: "):
        raise ValueError
    day = date.fromisoformat(stamp)
    p = dict(pair.split("=", 1) for pair in params.split(": ", 1)[1].split("; "))
    rows = [row.split("|") for row in data.split(": ", 1)[1].split("; ")]
    result = SOLVERS[t](p, rows, day)
    if [a["id"] for a in result] != [r[0] for r in rows]:
        raise ValueError
    digest = hashlib.sha256(
        compact([t, name[8:], stamp, p, rows, result]).encode()
    ).hexdigest()[:16]
    lines = [name, "Date: " + stamp, *map(compact, result), "proof: " + digest]

    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError
        return dict(pairs)

    if json.loads(output, object_pairs_hook=unique) != dict(task_id=t, lines=lines):
        raise ValueError
    return t, p, rows, day, dict(task_id=t, lines=lines)


def grade(case, verified):
    t, p, rows, day, payload = verified
    return compact(case["expected"]) == compact(payload) and all(
        GRADERS[t](p, r, json.loads(line), day)
        for r, line in zip(rows, payload["lines"][2:-1])
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.phase or args.mode
    try:
        if phase not in ("grade", "runtime"):
            raise ValueError
        case = json.loads(Path(args.case).read_text())
        verified = runtime(case["input"], Path(args.output).read_text())
    except Exception:
        print(
            "FIX: match the brief cue and copy every field, identifier and date unchanged before rendering"
        )
        return 1
    if phase == "grade":
        try:
            if not grade(case, verified):
                raise ValueError
        except Exception:
            print("FAIL: check domain constraints and the complete rendered payload")
            return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
