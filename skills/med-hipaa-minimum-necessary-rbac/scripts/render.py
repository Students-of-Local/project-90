"""Synthetic privacy and HL7 extracts. Every row begins with an opaque ID.

The source has already joined active rosters, inventories and account logs.
A dash denotes missing data. Dates and thresholds come from the local brief.
Fields following the ID, in route order:

Grants: role, field-group letters (one letter per permission).
Subjects: table, synthetic subject, study, observed token. The public exercise
salt keys HMAC-SHA256 of study:subject, shortened to width hex digits.
Copies: request date, documented extension count, flat or labor+supplies,
charged cents. Compare outstanding requests as of the header date.
Forms: verified core element digits and clause letters. Digits 1 through 6
mean information, discloser, recipient, purpose, expiry, dated signature.
R, C and D mean revocation, conditioning and redisclosure.
Exports: annotated type, residual value or note fragment. ZIP prefixes are
prequalified upstream. Text patterns only flag recognizable formats.
Tickets: intake date, disposition, sign-off. Assets: likelihood, impact,
owner, due date for an open mitigation. Fixtures: identifier type, value.
Staff: role, hire date, latest completion. Accounts: termination and disable
hours in YYYYMMDDHH. Devices: encryption product, lock minutes, patch age.
Snippets: segment or field tag, value. Codes: table, code in the supported
interface subset below. Segments: tag and payload, or NTE, ordinal, text.
Orders: control, placer, filler, test, specimen. Values: type, value, unit,
reference range, flag. Events: OBR and code, or OBX and code, value, unit,
range. CSV records use the most recent OBR and envelope identifiers.
Tuples: repeating CX field. Fields: before and after transform.
Messages: Q, query tag, control ID or R, response tag, acknowledged ID,
acknowledgment code, query status, plus-separated RXA values.
"""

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


def parse(card):
    task = card["task_id"]
    lines = card["lines"]
    if (
        set(card) != {"task_id", "lines"}
        or task not in ROUTES
        or not isinstance(lines, list)
        or not 2 <= len(lines) <= 16
    ):
        raise ValueError
    cue, pk, rk = ROUTES[task]
    fields = {}
    owners = {key.casefold(): t for t, keys in ROUTES.items() for key in [t, *keys]}
    for raw in "\n".join(lines).replace("\\n", "\n").replace("\\r", "\n").splitlines():
        line = re.sub(r"^(?:[-*•]+\s*|#+\s*)", "", raw.strip()).strip()
        if re.search(r"<[^>]*>", line):
            raise ValueError
        if not line:
            continue
        key, sep, val = (
            re.split(r"([:=])", line, maxsplit=1)
            if re.search("[:=]", line)
            else ("", "", "")
        )
        key = key.strip().casefold()
        val = val.strip()
        owner = owners.get(line.casefold()) or owners.get(key)
        if key == "task":
            owner = owners.get(val.casefold())
        if owner and owner != task:
            raise RouteError(owner)
        if line.casefold() in owners or key == "task" and owner:
            continue
        if key == "task" and val:
            raise ValueError
        if key in (pk.lower(), rk.lower()):
            field = key
        elif key in ("date", "release date"):
            fields["date"] = val
            continue
        elif key == "entity" or re.fullmatch(
            r"[^|]+\s*\|\s*(?:(?:release )?date\s*[:=]\s*)?\d{4}-\d{2}-\d{2}",
            line,
            re.I,
        ):
            name, bar, stamp = (val if key == "entity" else line).partition("|")
            fields["entity"] = name.strip()
            if bar:
                fields["date"] = re.sub(
                    r"^(?:release )?date\s*[:=]\s*", "", stamp.strip(), flags=re.I
                )
            continue
        elif "|" in line:
            field, val = rk.lower(), line
        elif sep == "=":
            field, val = pk.lower(), line
        elif fields.get(rk.lower(), "").endswith((";", ",")):
            field, val = rk.lower(), line
        else:
            continue
        prior = fields.get(field, "")
        fields[field] = (
            prior + (";" if prior and not prior.endswith((";", ",")) else "") + val
        )

    def parts(k):
        return [s.strip() for s in re.split("[;,]", fields[k.lower()]) if s.strip()]

    params = dict(x.split("=", 1) for x in parts(pk))
    records = [x.split("|") for x in parts(rk)]
    if not fields["entity"] or not records or any(not r[0] for r in records):
        raise ValueError
    return fields["entity"], date.fromisoformat(fields["date"]), params, records


class RouteError(ValueError):
    pass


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


def render(card):
    entity, day, params, records = parse(card)
    t = card["task_id"]
    result = SOLVERS[t](params, records, day)
    proof = hashlib.sha256(
        compact([t, entity, str(day), params, records, result]).encode()
    ).hexdigest()[:16]
    return dict(
        task_id=t,
        lines=[
            "Entity: " + entity,
            "Date: " + str(day),
            *map(compact, result),
            "proof: " + proof,
        ],
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    try:
        print(compact(render(json.loads(Path(parser.parse_args().input).read_text()))))
    except RouteError as error:
        print("FIX: set task_id to " + str(error))
        return 1
    except Exception:
        print("FIX: copy the complete brief with its original labels and field values")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
