#!/usr/bin/env python3
"""Deterministic renderer for twenty legal and compliance copier briefs.

Reads one two-key copier card, routes on the task_id and the brief's unique line keys, and prints
one canonical compact JSON result with a deterministic proof digest. Pure standard library, read-only.
"""
import argparse
import calendar
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40
TASK_IDS = (
    "leg-escrow-sha256-reconcile",
    "leg-esi-protocol-spec-audit",
    "leg-esign-certificate-verify",
    "leg-espp-blackout-enroll-audit",
    "leg-etf-proration-calc",
    "leg-ethical-wall-acl-audit",
    "leg-euipo-ukipo-opp-window",
    "leg-exclusivity-milestone-guard",
    "leg-exhibit-attachment-parity",
    "leg-export-sanctions-clause",
    "leg-faa-ad-compliance-ledger",
    "leg-faa-maritime-registry-lien",
    "leg-fact-chronology-bates-lint",
    "leg-far-commercial-item-audit",
    "leg-far-dfars-flowdown-audit",
    "leg-fara-lda-lobby-threshold",
    "leg-fca-quitam-60d-seal-clock",
    "leg-fcc-eas-cable-cap-audit",
    "leg-fcc-usf-equipment-filing",
    "leg-fcpa-anticorruption-check",
)

CUES = {
    "leg-escrow-sha256-reconcile": "Escrow hash reconcile",
    "leg-esi-protocol-spec-audit": "ESI protocol audit",
    "leg-esign-certificate-verify": "eSign cert verify",
    "leg-espp-blackout-enroll-audit": "ESPP blackout audit",
    "leg-etf-proration-calc": "ETF proration calc",
    "leg-ethical-wall-acl-audit": "Ethical wall ACL audit",
    "leg-euipo-ukipo-opp-window": "EUIPO UKIPO windows",
    "leg-exclusivity-milestone-guard": "Exclusivity milestone guard",
    "leg-exhibit-attachment-parity": "Exhibit attachment parity",
    "leg-export-sanctions-clause": "Export sanctions clause",
    "leg-faa-ad-compliance-ledger": "FAA AD compliance",
    "leg-faa-maritime-registry-lien": "FAA USCG registry",
    "leg-fact-chronology-bates-lint": "Chronology Bates lint",
    "leg-far-commercial-item-audit": "FAR commercial EULA",
    "leg-far-dfars-flowdown-audit": "FAR DFARS flowdown",
    "leg-fara-lda-lobby-threshold": "LDA LD-2 audit",
    "leg-fca-quitam-60d-seal-clock": "FCA seal clock",
    "leg-fcc-eas-cable-cap-audit": "FCC OPIF audit",
    "leg-fcc-usf-equipment-filing": "FCC USF 499 filing",
    "leg-fcpa-anticorruption-check": "FCPA anti-bribery check",
}

PARAM_KEY = {
    "leg-escrow-sha256-reconcile": "digest",
    "leg-esi-protocol-spec-audit": "spec",
    "leg-esign-certificate-verify": "chain",
    "leg-espp-blackout-enroll-audit": "blackout",
    "leg-etf-proration-calc": "terms",
    "leg-ethical-wall-acl-audit": "wall",
    "leg-euipo-ukipo-opp-window": "rules",
    "leg-exclusivity-milestone-guard": "minimums",
    "leg-exhibit-attachment-parity": "index",
    "leg-export-sanctions-clause": "sanctions",
    "leg-faa-ad-compliance-ledger": "limits",
    "leg-faa-maritime-registry-lien": "registry",
    "leg-fact-chronology-bates-lint": "citations",
    "leg-far-commercial-item-audit": "review",
    "leg-far-dfars-flowdown-audit": "prime",
    "leg-fara-lda-lobby-threshold": "filing",
    "leg-fca-quitam-60d-seal-clock": "seal",
    "leg-fcc-eas-cable-cap-audit": "opif",
    "leg-fcc-usf-equipment-filing": "factor",
    "leg-fcpa-anticorruption-check": "reps",
}

DATA_KEY = {
    "leg-escrow-sha256-reconcile": "artifacts",
    "leg-esi-protocol-spec-audit": "packets",
    "leg-esign-certificate-verify": "signers",
    "leg-espp-blackout-enroll-audit": "enrolls",
    "leg-etf-proration-calc": "prepaid",
    "leg-ethical-wall-acl-audit": "grants",
    "leg-euipo-ukipo-opp-window": "watches",
    "leg-exclusivity-milestone-guard": "sales",
    "leg-exhibit-attachment-parity": "files",
    "leg-export-sanctions-clause": "screens",
    "leg-faa-ad-compliance-ledger": "tails",
    "leg-faa-maritime-registry-lien": "assets",
    "leg-fact-chronology-bates-lint": "events",
    "leg-far-commercial-item-audit": "provisions",
    "leg-far-dfars-flowdown-audit": "subclauses",
    "leg-fara-lda-lobby-threshold": "clients",
    "leg-fca-quitam-60d-seal-clock": "orders",
    "leg-fcc-eas-cable-cap-audit": "ads",
    "leg-fcc-usf-equipment-filing": "revenues",
    "leg-fcpa-anticorruption-check": "elements",
}

FIELDS = {
    "leg-escrow-sha256-reconcile": ("id", "escrow", "manifest", "version"),
    "leg-esi-protocol-spec-audit": ("id", "fmt", "dpi", "enc", "tz"),
    "leg-esign-certificate-verify": ("id", "sent", "viewed", "signed", "email"),
    "leg-espp-blackout-enroll-audit": ("id", "day", "kind"),
    "leg-etf-proration-calc": ("id", "month", "amount"),
    "leg-ethical-wall-acl-audit": ("id", "matter", "perm"),
    "leg-euipo-ukipo-opp-window": ("id", "published", "office"),
    "leg-exclusivity-milestone-guard": ("id", "units", "dollars"),
    "leg-exhibit-attachment-parity": ("id", "ref", "name"),
    "leg-export-sanctions-clause": ("id", "country", "status"),
    "leg-faa-ad-compliance-ledger": ("id", "hours", "cycles", "last_done"),
    "leg-faa-maritime-registry-lien": ("id", "reg_no", "recorded", "kind"),
    "leg-fact-chronology-bates-lint": ("id", "stamp", "citation"),
    "leg-far-commercial-item-audit": ("id", "kind", "value"),
    "leg-far-dfars-flowdown-audit": ("id", "status"),
    "leg-fara-lda-lobby-threshold": ("id", "client", "hours", "expenses"),
    "leg-fca-quitam-60d-seal-clock": ("id", "order_date", "ext_days"),
    "leg-fcc-eas-cable-cap-audit": ("id", "media", "lag"),
    "leg-fcc-usf-equipment-filing": ("id", "class_name", "amount"),
    "leg-fcpa-anticorruption-check": ("id", "element", "status"),
}

SIGNATURE = {task: (PARAM_KEY[task], DATA_KEY[task]) for task in TASK_IDS}

SECTIONS = {
    "leg-escrow-sha256-reconcile": ("artifacts", "counts", "verdict"),
    "leg-esi-protocol-spec-audit": ("packets", "drifts", "counts", "verdict"),
    "leg-esign-certificate-verify": ("signers", "counts", "verdict"),
    "leg-espp-blackout-enroll-audit": ("enrolls", "counts", "verdict"),
    "leg-etf-proration-calc": ("terms", "prepaid", "amounts", "counts", "verdict"),
    "leg-ethical-wall-acl-audit": ("users", "counts", "verdict"),
    "leg-euipo-ukipo-opp-window": ("watches", "counts", "verdict"),
    "leg-exclusivity-milestone-guard": ("quarters", "totals", "counts", "verdict"),
    "leg-exhibit-attachment-parity": ("files", "missing", "extra", "counts", "verdict"),
    "leg-export-sanctions-clause": ("elements", "screens", "counts", "verdict"),
    "leg-faa-ad-compliance-ledger": ("tails", "grounded", "counts", "verdict"),
    "leg-faa-maritime-registry-lien": ("assets", "counts", "verdict"),
    "leg-fact-chronology-bates-lint": ("events", "counts", "verdict"),
    "leg-far-commercial-item-audit": ("provisions", "barred", "counts", "verdict"),
    "leg-far-dfars-flowdown-audit": ("clauses", "missing", "counts", "verdict"),
    "leg-fara-lda-lobby-threshold": ("clients", "totals", "counts", "verdict"),
    "leg-fca-quitam-60d-seal-clock": ("clock", "orders", "counts", "verdict"),
    "leg-fcc-eas-cable-cap-audit": ("quarter", "ads", "counts", "verdict"),
    "leg-fcc-usf-equipment-filing": ("revenues", "classes", "contribution", "counts", "verdict"),
    "leg-fcpa-anticorruption-check": ("elements", "missing", "counts", "verdict"),
}

ENTITY_KEYS = {"entity", "entity_name", "org", "organization", "client", "company", "party"}
DATE_KEYS = {"date", "effective_date", "release_date", "as_of", "as_of_date", "dated", "filing_date", "termination_date"}
ALL_PARAM_KEYS = frozenset(PARAM_KEY.values())
ALL_DATA_KEYS = frozenset(DATA_KEY.values())
ALL_KEYS = ALL_PARAM_KEYS | ALL_DATA_KEYS
ZERO = Decimal(0)
CENT = Decimal("0.01")


class SkillError(Exception):
    """A card that cannot be rendered or checked exactly."""


def _fail(message):
    raise SkillError(message)


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).strip().lower()).strip()


def _key(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _clean(raw):
    line = str(raw).strip()
    while line[:2] in ("- ", "* ", "+ "):
        line = line[2:].strip()
    return line


def _physical(lines):
    out = []
    for item in lines:
        if not isinstance(item, str):
            _fail("lines must be a non-empty array of strings")
        for part in re.split(r"\r\n|\r|\n", item):
            line = _clean(part)
            if not line:
                continue
            if line.startswith("#"):
                line = line.lstrip("#").strip()
                if not line:
                    continue
            if re.fullmatch(r"[`~_*=\-]{2,}", line):
                continue
            out.append(line)
    return out


def _split_pair(part):
    marks = [i for i in (part.find(":"), part.find("=")) if i > 0]
    if not marks:
        return None
    cut = min(marks)
    return part[:cut].strip(), part[cut + 1 :].strip()


def _looks_date(text):
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(text).strip()))


def _parse_day(text, label="date"):
    raw = str(text).strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        _fail(label + " is missing")
    try:
        return date(int(raw[0:4]), int(raw[5:7]), int(raw[8:10]))
    except ValueError:
        _fail(label + " is missing")


def _dec_arg(text, label):
    try:
        value = Decimal(str(text).strip().replace(",", ""))
    except (InvalidOperation, ValueError):
        _fail("bad " + label)
    if not value.is_finite():
        _fail("bad " + label)
    return value


def _int_arg(text, label):
    value = _dec_arg(text, label)
    if value != value.to_integral_value():
        _fail("bad " + label)
    return int(value)


def _fixed(value, places):
    quantum = Decimal(1).scaleb(-places)
    out = Decimal(value).quantize(quantum, ROUND_HALF_UP)
    if out == 0:
        out = abs(out)
    return format(out, "f")


def _money(value):
    return _fixed(value, 2)


def _add_months(day, months):
    total = day.month - 1 + months
    year = day.year + total // 12
    month = total % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _add_years(day, years):
    return _add_months(day, years * 12)


def _hex_ok(text):
    return bool(re.fullmatch(r"[0-9a-fA-F]{8,64}", str(text).strip()))


def _email_ok(text):
    return bool(re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", str(text).strip()))


def _clock_ok(text):
    return bool(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", str(text).strip()))


def _resolve_task(text):
    raw = str(text).strip()
    if raw in TASK_IDS:
        return raw
    low = _norm(raw)
    for task in TASK_IDS:
        if _norm(CUES[task]) == low:
            return task
    return None


def _finish(task_id, doc, body):
    body = dict(body)
    body["task_id"] = task_id
    body["entity"] = doc.entity
    body["date"] = doc.day.isoformat()
    canon = json.dumps(
        {
            "task_id": task_id,
            "entity": doc.entity,
            "date": doc.day.isoformat(),
            "params": doc.params,
            "records": doc.records,
            "out": body,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    body["proof"] = hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]
    return body


class Doc:
    """Entity, as-of date, parameter map and record rows parsed from copied brief lines."""

    def __init__(self, entity, day, params, records):
        self.entity = entity
        self.day = day
        self.params = params
        self.records = records

    def get(self, name, default=None):
        return self.params.get(_key(name), default)

    def need(self, name):
        value = self.get(name)
        if value is None or str(value).strip() == "":
            _fail("missing " + name)
        return str(value)

    def integer(self, name):
        return _int_arg(self.need(name), name)

    def dec(self, name):
        return _dec_arg(self.need(name), name)


def _table(doc, task_id):
    names = FIELDS[task_id]
    rows = []
    for fields in doc.records:
        if len(fields) != len(names):
            _fail("bad record width")
        rows.append(dict(zip(names, fields)))
    if not rows:
        _fail("missing records")
    return rows


def _parse_params(text):
    out = {}
    for part in str(text).split(";"):
        part = part.strip()
        if not part:
            continue
        pair = _split_pair(part)
        if pair is None or not pair[0]:
            _fail("bad parameter line")
        out[_key(pair[0])] = pair[1].strip()
    return out


def _parse_records(text):
    rows = []
    for part in str(text).split(";"):
        part = part.strip()
        if not part:
            continue
        fields = [field.strip() for field in part.split("|")]
        if len(fields) < 2 or not fields[0]:
            _fail("bad record line")
        rows.append(fields)
    if not rows:
        _fail("missing records")
    return rows


def _brief_parts(lines):
    """Return (entity, day, segments, free, named_task) from tolerant physical lines."""
    physical = _physical(lines)
    if not physical:
        _fail("the reply is empty")
    entity = ""
    day = None
    named = None
    segments = []
    free = []
    for line in physical:
        if "<" in line or ">" in line:
            _fail("copy the real lines, not angle-bracket placeholders")
        pair = _split_pair(line)
        key = _key(pair[0]) if pair else ""
        if key in ("task", "task_id", "task id"):
            named = _resolve_task(pair[1]) or named
            continue
        if key in ENTITY_KEYS:
            head = line.split("|")[0].strip()
            head_pair = _split_pair(head)
            entity = head_pair[1].strip() if head_pair else head
            for other in line.split("|")[1:]:
                other = other.strip()
                other_pair = _split_pair(other)
                if other_pair and _key(other_pair[0]) in DATE_KEYS:
                    day = _parse_day(other_pair[1])
                elif _looks_date(other):
                    day = _parse_day(other)
            continue
        if key in DATE_KEYS:
            day = _parse_day(pair[1])
            continue
        if pair is None:
            resolved = _resolve_task(line)
            if resolved is not None:
                named = resolved
                continue
        parts = [part.strip() for part in line.split("|")]
        if len(parts) >= 2:
            first_pair = _split_pair(parts[0])
            date_hit = None
            for part in parts:
                part_pair = _split_pair(part)
                if part_pair and _key(part_pair[0]) in DATE_KEYS:
                    date_hit = _parse_day(part_pair[1])
                elif _looks_date(part):
                    date_hit = _parse_day(part)
            if date_hit is not None and first_pair is None and len(parts) == 2:
                if not entity:
                    entity = parts[0]
                day = date_hit
                continue
            if date_hit is not None and first_pair is not None and _key(first_pair[0]) in ENTITY_KEYS and len(parts) == 2:
                entity = first_pair[1].strip()
                day = date_hit
                continue
        if pair is not None and key in ALL_KEYS:
            segments.append([key, pair[1].strip()])
            continue
        if segments:
            prev_key, prev_text = segments[-1]
            shaped_record = bool(re.match(r"^[A-Za-z0-9_.\-/]+\|", line))
            shaped_param = bool(re.match(r"^[A-Za-z0-9_]+\s*=", line))
            if shaped_record and prev_key in ALL_DATA_KEYS:
                joiner = "" if prev_text.endswith(";") else (" " if prev_text.endswith(",") else "; ")
                segments[-1][1] = prev_text + joiner + line
                continue
            if shaped_param and prev_key in ALL_PARAM_KEYS:
                joiner = "" if prev_text.endswith(";") else "; "
                segments[-1][1] = prev_text + joiner + line
                continue
            if prev_text.endswith(";") or prev_text.endswith(","):
                joiner = "" if prev_text.endswith(";") else " "
                segments[-1][1] = prev_text + joiner + line
                continue
        free.append(line)
    return entity, day, segments, free, named


def _route(raw):
    """Parse one copier card. Returns (card task_id, target task_id, Doc)."""
    if not isinstance(raw, str):
        _fail("the reply is empty")
    text = raw.strip()
    if not text:
        _fail("the reply is empty")
    try:
        card = json.loads(text)
    except (TypeError, ValueError):
        _fail("the reply is not valid JSON")
    if not isinstance(card, dict):
        _fail("the reply must be one JSON object")
    if set(card) != {"task_id", "lines"}:
        _fail("the card must have only task_id and lines")
    card_task = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(card_task, str) or card_task not in TASK_IDS:
        _fail("task_id is not in the task table")
    if not isinstance(lines, list) or not lines:
        _fail("lines must be a non-empty array of strings")
    if not all(isinstance(line, str) for line in lines):
        _fail("lines must be a non-empty array of strings")
    entity, day, segments, free, named = _brief_parts(lines)
    if not entity:
        _fail("the entity line is missing")
    if day is None:
        _fail("the date line is missing")
    keyed = {key for key, _ in segments}
    full = [task for task in TASK_IDS if PARAM_KEY[task] in keyed and DATA_KEY[task] in keyed]
    partial = [task for task in TASK_IDS if (PARAM_KEY[task] in keyed) != (DATA_KEY[task] in keyed)]
    if full:
        if len(full) > 1:
            _fail("the lines mix two task keys")
        target = full[0]
        if card_task != target:
            _fail("set task_id to " + target)
        if named is not None and named != target:
            _fail("set task_id to " + target)
    elif partial:
        if len(partial) > 1:
            _fail("the lines mix two task keys")
        target = partial[0]
        if card_task != target:
            _fail("set task_id to " + target)
        if named is not None and named != target:
            _fail("set task_id to " + target)
    else:
        if named is None:
            _fail("the lines are missing a task key")
        target = named
        if card_task != target:
            _fail("set task_id to " + target)
    param_text = None
    data_text = None
    for key, value in segments:
        if key == PARAM_KEY[target] and param_text is None:
            param_text = value
        if key == DATA_KEY[target] and data_text is None:
            data_text = value
    if param_text is None:
        for line in free:
            if "|" not in line and "=" in line:
                param_text = line
                break
    if data_text is None:
        for line in free:
            if "|" in line:
                data_text = line
                break
    if param_text is None:
        _fail("the parameter line is missing")
    if data_text is None:
        _fail("the data line is missing")
    params = _parse_params(param_text)
    records = _parse_records(data_text)
    return card_task, target, Doc(entity, day, params, records)
def _solve_escrow(doc):
    task = "leg-escrow-sha256-reconcile"
    algo = doc.need("algo").strip().lower()
    count = doc.integer("count")
    if algo != "sha256" or count <= 0:
        _fail("bad digest parameters")
    rows = []
    seen = set()
    match = mismatch = missing = 0
    for rec in _table(doc, task):
        artifact = rec["id"]
        escrow = rec["escrow"].strip().lower()
        manifest = rec["manifest"].strip().lower()
        version = rec["version"].strip()
        if artifact in seen:
            _fail("duplicate artifact")
        seen.add(artifact)
        escrow_ok = _hex_ok(escrow)
        manifest_ok = _hex_ok(manifest)
        if not escrow_ok or not (manifest_ok or manifest == "-") or not re.fullmatch(r"\d+\.\d+\.\d+", version):
            _fail("bad artifact fields")
        if manifest == "-":
            status = "MISSING"
            missing += 1
        elif escrow == manifest:
            status = "MATCH"
            match += 1
        else:
            status = "MISMATCH"
            mismatch += 1
        rows.append(
            {
                "artifact": artifact,
                "escrow_sha": escrow,
                "manifest_sha": manifest,
                "version": version,
                "sha256_ok": escrow_ok and manifest_ok,
                "status": status,
            }
        )
    verdict = "PASS" if match == count and missing == 0 and mismatch == 0 else "FAIL"
    return _finish(
        task,
        doc,
        {
            "artifacts": rows,
            "counts": {"artifacts": len(rows), "match": match, "mismatch": mismatch, "missing": missing},
            "verdict": verdict,
            "tie_out": {
                "count_sum": match + mismatch + missing == len(rows),
                "count_pin": len(rows) == count,
                "ids_unique": len(seen) == len(rows),
                "parity_eval": all(
                    (row["status"] == "MATCH") == (row["escrow_sha"] == row["manifest_sha"])
                    for row in rows
                    if row["manifest_sha"] != "-"
                ),
                "hex_rows": all(row["sha256_ok"] == (row["manifest_sha"] != "-") for row in rows),
            },
        },
    )


def _solve_esi(doc):
    task = "leg-esi-protocol-spec-audit"
    fmt = doc.need("fmt").strip().upper()
    dpi = doc.integer("dpi")
    enc = doc.need("enc").strip().upper()
    tz = doc.need("tz").strip().upper()
    if fmt not in ("TIFF", "XLSX", "PDF") or dpi <= 0 or enc not in ("UTF-8", "UTF8") or tz != "UTC":
        _fail("bad spec")
    required_enc = "UTF-8"
    rows = []
    drifts = []
    for rec in _table(doc, task):
        packet = rec["id"]
        got_fmt = rec["fmt"].strip().upper()
        got_dpi = _int_arg(rec["dpi"], "dpi")
        got_enc = rec["enc"].strip().upper()
        got_tz = rec["tz"].strip().upper()
        enc_norm = "UTF-8" if got_enc in ("UTF-8", "UTF8") else got_enc
        flags = {
            "format_ok": got_fmt == fmt,
            "dpi_ok": got_dpi >= dpi,
            "encoding_ok": enc_norm == required_enc,
            "timezone_ok": got_tz == tz,
        }
        for name, ok in flags.items():
            if not ok:
                drifts.append(packet + ":" + name.split("_")[0])
        rows.append(
            {
                "packet": packet,
                "format": got_fmt,
                "dpi": got_dpi,
                "encoding": enc_norm,
                "timezone": got_tz,
                "format_ok": flags["format_ok"],
                "dpi_ok": flags["dpi_ok"],
                "encoding_ok": flags["encoding_ok"],
                "timezone_ok": flags["timezone_ok"],
            }
        )
    bad_rows = sum(1 for row in rows if not all((row["format_ok"], row["dpi_ok"], row["encoding_ok"], row["timezone_ok"])))
    return _finish(
        task,
        doc,
        {
            "packets": rows,
            "drifts": drifts,
            "counts": {"packets": len(rows), "drifts": len(drifts)},
            "verdict": "PASS" if not drifts else "FAIL",
            "tie_out": {
                "drift_math": bad_rows == len(rows) - sum(
                    1 for row in rows if row["format_ok"] and row["dpi_ok"] and row["encoding_ok"] and row["timezone_ok"]
                ),
                "enum_valid": all(row["format"] in ("TIFF", "XLSX", "PDF") for row in rows),
                "dpi_floor": all(row["dpi"] > 0 for row in rows),
                "utc_rule": all(row["timezone"] == "UTC" for row in rows if row["timezone_ok"]),
            },
        },
    )


def _solve_esign(doc):
    task = "leg-esign-certificate-verify"
    envelope = doc.need("id").strip().upper()
    auth = doc.need("auth").strip().upper()
    if not re.fullmatch(r"ENV-\d{3,6}", envelope) or auth not in ("KBA", "SMS", "CERT"):
        _fail("bad chain parameters")
    rows = []
    valid = 0
    for rec in _table(doc, task):
        signer = rec["id"]
        sent = rec["sent"].strip()
        viewed = rec["viewed"].strip()
        signed = rec["signed"].strip()
        email = rec["email"].strip()
        clocks = all(_clock_ok(item) for item in (sent, viewed, signed))
        chain_ok = clocks and sent < viewed < signed
        mail_ok = _email_ok(email)
        if chain_ok and mail_ok:
            valid += 1
        rows.append(
            {
                "signer": signer,
                "sent": sent,
                "viewed": viewed,
                "signed": signed,
                "email": email,
                "email_ok": mail_ok,
                "chain_ok": chain_ok,
            }
        )
    return _finish(
        task,
        doc,
        {
            "signers": rows,
            "counts": {"signers": len(rows), "valid": valid},
            "verdict": "PASS" if valid == len(rows) else "FAIL",
            "tie_out": {
                "email_eval": all(row["email_ok"] == _email_ok(row["email"]) for row in rows),
                "chain_eval": all(
                    row["chain_ok"]
                    == (
                        _clock_ok(row["sent"])
                        and _clock_ok(row["viewed"])
                        and _clock_ok(row["signed"])
                        and row["sent"] < row["viewed"] < row["signed"]
                    )
                    for row in rows
                ),
                "envelope_shape": bool(re.fullmatch(r"ENV-\d{3,6}", envelope)),
                "auth_enum": auth in ("KBA", "SMS", "CERT"),
            },
        },
    )


def _solve_espp(doc):
    task = "leg-espp-blackout-enroll-audit"
    start = _parse_day(doc.need("start"), "start")
    end = _parse_day(doc.need("end"), "end")
    if start > end:
        _fail("bad blackout window")
    rows = []
    violations = 0
    for rec in _table(doc, task):
        day = _parse_day(rec["day"], "event date")
        kind = rec["kind"].strip().lower()
        if kind not in ("new", "increase", "decrease"):
            _fail("bad enroll kind")
        in_blackout = start <= day <= end
        restricted = kind in ("new", "increase")
        compliant = not (restricted and in_blackout)
        if not compliant:
            violations += 1
        rows.append(
            {
                "enroll": rec["id"],
                "day": day.isoformat(),
                "kind": kind,
                "in_blackout": in_blackout,
                "restricted": restricted,
                "compliant": compliant,
            }
        )
    return _finish(
        task,
        doc,
        {
            "enrolls": rows,
            "counts": {"enrolls": len(rows), "violations": violations},
            "verdict": "PASS" if violations == 0 else "FAIL",
            "tie_out": {
                "violation_math": violations == sum(1 for row in rows if row["restricted"] and row["in_blackout"]),
                "bounds_ordered": start <= end,
                "kind_enum": all(row["kind"] in ("new", "increase", "decrease") for row in rows),
                "decrease_rule": all(row["compliant"] for row in rows if row["kind"] == "decrease"),
            },
        },
    )


def _solve_etf(doc):
    task = "leg-etf-proration-calc"
    start = _parse_day(doc.need("start"), "start")
    end = _parse_day(doc.need("end"), "end")
    impl = doc.dec("impl")
    mrc = doc.dec("mrc")
    pct = doc.dec("pct")
    term = doc.day
    if not (start < term < end) or impl < ZERO or mrc < ZERO or pct < ZERO:
        _fail("bad termination terms")
    total_days = (end - start).days
    elapsed_days = (term - start).days
    remaining_days = (end - term).days
    total_months = (end.year - start.year) * 12 + (end.month - start.month)
    remaining_months = Decimal(remaining_days) * Decimal(total_months) / Decimal(total_days)
    unamortized = (impl * Decimal(remaining_days) / Decimal(total_days)).quantize(CENT, ROUND_HALF_UP)
    etf = (mrc * pct / Decimal(100) * remaining_months).quantize(CENT, ROUND_HALF_UP)
    refund = ZERO
    refunded = 0
    prepaid_rows = []
    for rec in _table(doc, task):
        raw = rec["month"].strip()
        if not re.fullmatch(r"\d{4}-\d{2}", raw):
            _fail("bad prepaid month")
        year = int(raw[0:4])
        month = int(raw[5:7])
        if month < 1 or month > 12:
            _fail("bad prepaid month")
        amount = _dec_arg(rec["amount"], "amount")
        if amount < ZERO:
            _fail("bad prepaid amount")
        if (year, month) > (term.year, term.month):
            share = amount
        elif (year, month) == (term.year, term.month):
            days_in = calendar.monthrange(year, month)[1]
            used = term.day - 1
            share = (amount * Decimal(days_in - used) / Decimal(days_in)).quantize(CENT, ROUND_HALF_UP)
        else:
            share = ZERO
        if share > ZERO:
            refunded += 1
        refund += share
        prepaid_rows.append(
            {
                "receipt": rec["id"],
                "month": raw,
                "amount": _money(amount),
                "refund": _money(share),
            }
        )
    refund = refund.quantize(CENT, ROUND_HALF_UP)
    net = (etf + unamortized - refund).quantize(CENT, ROUND_HALF_UP)
    verdict = "FEE" if net > ZERO else ("REFUND" if net < ZERO else "EVEN")
    return _finish(
        task,
        doc,
        {
            "terms": {
                "start": start.isoformat(),
                "end": end.isoformat(),
                "termination": term.isoformat(),
                "impl": _money(impl),
                "mrc": _money(mrc),
                "pct": _fixed(pct, 2),
                "total_days": total_days,
                "elapsed_days": elapsed_days,
                "remaining_days": remaining_days,
                "total_months": total_months,
                "remaining_months": _fixed(remaining_months, 4),
            },
            "prepaid": prepaid_rows,
            "amounts": {
                "unamortized": _money(unamortized),
                "etf": _money(etf),
                "refund": _money(refund),
                "net_due": _money(net),
            },
            "counts": {"prepaid": len(doc.records), "refunded": refunded},
            "verdict": verdict,
            "tie_out": {
                "day_math": total_days == elapsed_days + remaining_days,
                "month_math": total_months == (end.year - start.year) * 12 + (end.month - start.month),
                "cent_math": net == (etf + unamortized - refund).quantize(CENT, ROUND_HALF_UP),
                "term_window": start < term < end,
            },
        },
    )


def _solve_wall(doc):
    task = "leg-ethical-wall-acl-audit"
    matter = doc.need("matter").strip()
    screened = [name.strip() for name in doc.need("screened").split(",") if name.strip()]
    if not matter or not screened or len(set(screened)) != len(screened):
        _fail("bad wall roster")
    table = _table(doc, task)
    grants = {}
    perms_ok = True
    for rec in table:
        perm = rec["perm"].strip().lower()
        if perm not in ("read", "list", "write", "none"):
            perms_ok = False
        grants.setdefault(rec["id"], []).append({"matter": rec["matter"].strip(), "perm": perm})
    rows = []
    leaked = 0
    for user in screened:
        wall_grants = [grant for grant in grants.get(user, []) if grant["matter"] == matter]
        leaks = [grant["perm"] for grant in wall_grants if grant["perm"] in ("read", "list")]
        leaks = list(dict.fromkeys(leaks))
        if leaks:
            leaked += 1
        rows.append(
            {
                "user": user,
                "wall_grants": len(wall_grants),
                "leak_perms": leaks,
                "clear": not leaks,
            }
        )
    return _finish(
        task,
        doc,
        {
            "users": rows,
            "counts": {"screened": len(screened), "clear": len(screened) - leaked, "leaks": leaked},
            "verdict": "PASS" if leaked == 0 else "FAIL",
            "tie_out": {
                "leak_math": leaked == sum(1 for row in rows if row["leak_perms"]),
                "roster_present": all(user in grants for user in screened),
                "perm_enum": perms_ok,
                "matter_pin": all(grant["matter"] == matter for user in screened for grant in grants.get(user, []) if grant["matter"] == matter),
            },
        },
    )


def _solve_windows(doc):
    task = "leg-euipo-ukipo-opp-window"
    eu = doc.integer("eu")
    uk = doc.integer("uk")
    cool = doc.integer("cool")
    ext = doc.integer("ext")
    if min(eu, uk, cool, ext) <= 0:
        _fail("bad rule months")
    rows = []
    for rec in _table(doc, task):
        published = _parse_day(rec["published"], "publication")
        office = rec["office"].strip().upper()
        if office not in ("EUIPO", "UKIPO"):
            _fail("bad office")
        eu_due = _add_months(published, eu)
        uk_due = _add_months(published, uk)
        cool_due = _add_months(published, cool)
        uk_ext = _add_months(uk_due, ext)
        rows.append(
            {
                "watch": rec["id"],
                "office": office,
                "published": published.isoformat(),
                "euipo_due": eu_due.isoformat(),
                "ukipo_due": uk_due.isoformat(),
                "ukipo_extended": uk_ext.isoformat(),
                "cooling_off": cool_due.isoformat(),
                "deadline": (eu_due if office == "EUIPO" else uk_due).isoformat(),
            }
        )
    return _finish(
        task,
        doc,
        {
            "watches": rows,
            "counts": {
                "watches": len(rows),
                "euipo": sum(1 for row in rows if row["office"] == "EUIPO"),
                "ukipo": sum(1 for row in rows if row["office"] == "UKIPO"),
            },
            "verdict": "PASS" if all(row["deadline"] > row["published"] for row in rows) else "FAIL",
            "tie_out": {
                "month_math": all(
                    row["deadline"]
                    == _add_months(_parse_day(row["published"]), eu if row["office"] == "EUIPO" else uk).isoformat()
                    for row in rows
                ),
                "extension_order": all(row["ukipo_extended"] > row["ukipo_due"] for row in rows),
                "cooling_order": all(row["cooling_off"] >= row["published"] for row in rows),
                "office_enum": all(row["office"] in ("EUIPO", "UKIPO") for row in rows),
            },
        },
    )


def _solve_exclusivity(doc):
    task = "leg-exclusivity-milestone-guard"
    units_min = doc.integer("units")
    dollars_min = doc.dec("dollars")
    conv = doc.integer("conv")
    if units_min <= 0 or dollars_min <= ZERO or not 0 <= conv <= 100:
        _fail("bad minimums")
    rows = []
    total_units = 0
    total_dollars = ZERO
    for rec in _table(doc, task):
        units = _int_arg(rec["units"], "units")
        dollars = _dec_arg(rec["dollars"], "dollars")
        if units < 0 or dollars < ZERO:
            _fail("bad sales row")
        total_units += units
        total_dollars += dollars
        rows.append(
            {
                "quarter": rec["id"],
                "units": units,
                "dollars": _money(dollars),
                "cum_units": total_units,
                "cum_dollars": _money(total_dollars),
                "units_floor": total_units * 100 >= units_min * conv,
                "dollars_floor": total_dollars * 100 >= dollars_min * conv,
            }
        )
    breach = not (total_units * 100 >= units_min * conv and total_dollars * 100 >= dollars_min * conv)
    return _finish(
        task,
        doc,
        {
            "quarters": rows,
            "totals": {"units": total_units, "dollars": _money(total_dollars)},
            "counts": {"quarters": len(rows), "breach": int(breach)},
            "verdict": "CONVERT" if breach else "HOLD",
            "tie_out": {
                "unit_sum": total_units == sum(row["units"] for row in rows),
                "dollar_sum": total_dollars == sum((_dec_arg(row["dollars"], "dollars") for row in rows), ZERO),
                "floor_eval": breach
                == (not (total_units * 100 >= units_min * conv and total_dollars * 100 >= dollars_min * conv)),
                "cum_eval": all(row["cum_units"] == sum(item["units"] for item in rows[: index + 1]) for index, row in enumerate(rows)),
            },
        },
    )


def _refs(text):
    out = []
    seen = set()
    for part in str(text).split(","):
        raw = part.strip()
        if not raw:
            continue
        key = _norm(raw)
        if key and key not in seen:
            seen.add(key)
            out.append((raw, key))
    return out


def _solve_exhibits(doc):
    task = "leg-exhibit-attachment-parity"
    body = _refs(doc.need("body"))
    attached = _refs(doc.need("attached"))
    if not body:
        _fail("bad exhibit index")
    body_keys = {key for _, key in body}
    attached_keys = {key for _, key in attached}
    missing = [raw for raw, key in body if key not in attached_keys]
    extra = [raw for raw, key in attached if key not in body_keys]
    table = _table(doc, task)
    files = []
    for rec in table:
        key = _norm(rec["ref"])
        name = rec["name"].strip()
        ref_ok = key in attached_keys
        files.append(
            {
                "file": rec["id"],
                "ref": rec["ref"].strip(),
                "name": name,
                "ref_ok": ref_ok,
                "name_ok": bool(re.fullmatch(r"[A-Za-z0-9_.-]+\.(?:pdf|PDF)", name)),
            }
        )
    ok = not missing and not extra and all(row["ref_ok"] and row["name_ok"] for row in files)
    return _finish(
        task,
        doc,
        {
            "files": files,
            "missing": missing,
            "extra": extra,
            "counts": {
                "body": len(body),
                "attached": len(attached),
                "files": len(files),
                "missing": len(missing),
                "extra": len(extra),
            },
            "verdict": "PASS" if ok else "FAIL",
            "tie_out": {
                "missing_math": missing == [raw for raw, key in body if key not in attached_keys],
                "extra_math": extra == [raw for raw, key in attached if key not in body_keys],
                "ref_norm": all(_norm(raw) for raw, _ in body + attached),
                "file_grounded": all(row["ref_ok"] == (_norm(row["ref"]) in attached_keys) for row in files),
            },
        },
    )


def _solve_sanctions(doc):
    task = "leg-export-sanctions-clause"
    names = ("ear", "itar", "ofac", "eccn", "term")
    flags = {}
    for name in names:
        value = doc.integer(name)
        if value not in (0, 1):
            _fail("bad clause flag")
        flags[name] = bool(value)
    rows = []
    blocked = 0
    for rec in _table(doc, task):
        country = rec["country"].strip()
        status = rec["status"].strip().upper()
        if not country or status not in ("BLOCKED", "CLEAR"):
            _fail("bad screen row")
        if status == "BLOCKED":
            blocked += 1
        rows.append({"screen": rec["id"], "country": country, "status": status, "restricted": status == "BLOCKED"})
    present = sum(1 for name in names if flags[name])
    return _finish(
        task,
        doc,
        {
            "elements": flags,
            "screens": rows,
            "counts": {"elements": len(names), "present": present, "restricted": blocked},
            "verdict": "PASS" if present == len(names) else "FAIL",
            "tie_out": {
                "element_math": present == sum(1 for name in names if flags[name]),
                "screen_enum": all(row["status"] in ("BLOCKED", "CLEAR") for row in rows),
                "blocked_count": blocked == sum(1 for row in rows if row["status"] == "BLOCKED"),
                "flag_domain": all(isinstance(flags[name], bool) for name in names),
            },
        },
    )
def _solve_faa_ad(doc):
    task = "leg-faa-ad-compliance-ledger"
    hours_limit = doc.integer("hours")
    cycles_limit = doc.integer("cycles")
    days_limit = doc.integer("days")
    if min(hours_limit, cycles_limit, days_limit) <= 0:
        _fail("bad AD limits")
    rows = []
    grounded = []
    for rec in _table(doc, task):
        hours = _int_arg(rec["hours"], "hours")
        cycles = _int_arg(rec["cycles"], "cycles")
        last_done = _parse_day(rec["last_done"], "last done")
        if hours < 0 or cycles < 0:
            _fail("bad tail hours")
        due = last_done + timedelta(days=days_limit)
        remaining_hours = hours_limit - hours
        remaining_cycles = cycles_limit - cycles
        remaining_days = (due - doc.day).days
        overdue = remaining_hours < 0 or remaining_cycles < 0 or remaining_days < 0
        if overdue:
            grounded.append(rec["id"])
        rows.append(
            {
                "tail": rec["id"],
                "hours": hours,
                "cycles": cycles,
                "last_done": last_done.isoformat(),
                "due": due.isoformat(),
                "remaining_hours": remaining_hours,
                "remaining_cycles": remaining_cycles,
                "remaining_days": remaining_days,
                "overdue": overdue,
            }
        )
    return _finish(
        task,
        doc,
        {
            "tails": rows,
            "grounded": grounded,
            "counts": {"tails": len(rows), "grounded": len(grounded)},
            "verdict": "GROUNDED" if grounded else "AIRWORTHY",
            "tie_out": {
                "hours_math": all(row["remaining_hours"] == hours_limit - row["hours"] for row in rows),
                "cycles_math": all(row["remaining_cycles"] == cycles_limit - row["cycles"] for row in rows),
                "calendar_math": all(
                    row["remaining_days"] == (_parse_day(row["due"]) - doc.day).days for row in rows
                ),
                "grounded_math": grounded
                == [row["tail"] for row in rows if (row["remaining_hours"] < 0 or row["remaining_cycles"] < 0 or row["remaining_days"] < 0)],
            },
        },
    )


def _solve_registry(doc):
    task = "leg-faa-maritime-registry-lien"
    faa = doc.integer("faa")
    uscg = doc.integer("uscg")
    if faa <= 0 or uscg <= 0:
        _fail("bad renewal years")
    rows = []
    for rec in _table(doc, task):
        kind = rec["kind"].strip().lower()
        if kind not in ("air", "sea"):
            _fail("bad asset kind")
        reg_no = rec["reg_no"].strip().upper()
        recorded = _parse_day(rec["recorded"], "recorded")
        if kind == "air":
            reg_ok = bool(re.fullmatch(r"N\d{3,5}[A-Z]?", reg_no))
            renewal = _add_years(recorded, faa)
        else:
            reg_ok = bool(re.fullmatch(r"US-\d{6}", reg_no))
            renewal = _add_years(recorded, uscg)
        rows.append(
            {
                "asset": rec["id"],
                "reg_no": reg_no,
                "kind": kind,
                "recorded": recorded.isoformat(),
                "renewal": renewal.isoformat(),
                "days_to_renewal": (renewal - doc.day).days,
                "priority": recorded.isoformat(),
                "reg_ok": reg_ok,
                "renewal_ok": renewal > recorded,
            }
        )
    return _finish(
        task,
        doc,
        {
            "assets": rows,
            "counts": {
                "assets": len(rows),
                "air": sum(1 for row in rows if row["kind"] == "air"),
                "sea": sum(1 for row in rows if row["kind"] == "sea"),
            },
            "verdict": "PASS" if all(row["reg_ok"] for row in rows) else "FAIL",
            "tie_out": {
                "faa_math": all(
                    row["renewal"] == _add_years(_parse_day(row["recorded"]), faa).isoformat()
                    for row in rows
                    if row["kind"] == "air"
                ),
                "uscg_math": all(
                    row["renewal"] == _add_years(_parse_day(row["recorded"]), uscg).isoformat()
                    for row in rows
                    if row["kind"] == "sea"
                ),
                "pattern_eval": all(
                    row["reg_ok"]
                    == (
                        bool(re.fullmatch(r"N\d{3,5}[A-Z]?", row["reg_no"]))
                        if row["kind"] == "air"
                        else bool(re.fullmatch(r"US-\d{6}", row["reg_no"]))
                    )
                    for row in rows
                ),
                "priority_order": all(row["priority"] == row["recorded"] for row in rows),
            },
        },
    )


def _solve_chronology(doc):
    task = "leg-fact-chronology-bates-lint"
    bates = doc.need("bates").strip().upper()
    depo = doc.need("depo").strip()
    if not bates or not depo:
        _fail("bad citation scope")
    table = _table(doc, task)
    rows = []
    for rec in table:
        stamp = rec["stamp"].strip()
        try:
            moment = datetime.fromisoformat(stamp)
        except ValueError:
            _fail("bad event stamp")
        citation = rec["citation"].strip()
        bates_ok = bool(re.fullmatch(r"[A-Z]{2,5}-\d{4}", citation)) and citation.split("-")[0] == bates
        depo_ok = bool(re.fullmatch(r"[A-Z][a-z]+ \d{1,3}:\d{1,3}", citation)) and citation.split(" ")[0] == depo
        rows.append(
            {
                "event": rec["id"],
                "stamp": moment.isoformat(timespec="minutes"),
                "citation": citation,
                "citation_ok": bates_ok or depo_ok,
            }
        )
    rows.sort(key=lambda row: (row["stamp"], row["event"]))
    counts = {}
    for row in rows:
        counts[row["stamp"]] = counts.get(row["stamp"], 0) + 1
    for index, row in enumerate(rows):
        row["seq"] = index + 1
        row["conflict"] = counts[row["stamp"]] > 1
    conflicts = len(rows) - len(counts)
    cited = sum(1 for row in rows if row["citation_ok"])
    return _finish(
        task,
        doc,
        {
            "events": rows,
            "counts": {"events": len(rows), "cited": cited, "conflicts": conflicts},
            "verdict": "PASS" if cited == len(rows) and conflicts == 0 else "FAIL",
            "tie_out": {
                "sort_math": all(rows[index - 1]["stamp"] <= rows[index]["stamp"] for index in range(1, len(rows))),
                "citation_eval": cited
                == sum(
                    1
                    for row in rows
                    if (
                        bool(re.fullmatch(r"[A-Z]{2,5}-\d{4}", row["citation"]))
                        and row["citation"].split("-")[0] == bates
                    )
                    or (
                        bool(re.fullmatch(r"[A-Z][a-z]+ \d{1,3}:\d{1,3}", row["citation"]))
                        and row["citation"].split(" ")[0] == depo
                    )
                ),
                "conflict_math": conflicts == len(rows) - len(counts),
                "seq_math": all(row["seq"] == index + 1 for index, row in enumerate(rows)),
            },
        },
    )


def _solve_eula(doc):
    task = "leg-far-commercial-item-audit"
    venue = doc.need("venue").strip().upper()
    gsa = doc.integer("gsa")
    far = doc.need("far").strip()
    if not venue or gsa not in (0, 1):
        _fail("bad review parameters")
    rows = []
    barred = []
    for rec in _table(doc, task):
        kind = rec["kind"].strip().lower()
        value = rec["value"].strip()
        if kind not in ("indemnity", "arbitration", "fee", "venue"):
            _fail("bad clause type")
        is_barred = (
            (kind == "indemnity" and value.lower() == "automatic")
            or (kind == "arbitration" and value.lower() == "binding")
            or (kind == "fee" and value.lower() == "unilateral")
            or (kind == "venue" and value.upper() != venue)
        )
        if is_barred:
            barred.append(rec["id"])
        rows.append({"provision": rec["id"], "type": kind, "value": value, "barred": is_barred})
    return _finish(
        task,
        doc,
        {
            "provisions": rows,
            "barred": barred,
            "counts": {"provisions": len(rows), "barred": len(barred)},
            "verdict": "PASS" if not barred else "FAIL",
            "tie_out": {
                "barred_math": len(barred) == sum(1 for row in rows if row["barred"]),
                "type_enum": all(row["type"] in ("indemnity", "arbitration", "fee", "venue") for row in rows),
                "venue_pin": all(
                    row["barred"] == (row["value"].upper() != venue) for row in rows if row["type"] == "venue"
                ),
                "far_citation": far == "12.212",
            },
        },
    )


def _clause_norm(text):
    return re.sub(r"[^a-z0-9]+", "", str(text).strip().lower())


def _solve_flowdown(doc):
    task = "leg-far-dfars-flowdown-audit"
    required = [item.strip() for item in doc.need("clauses").split(",") if item.strip()]
    if not required or len({_clause_norm(item) for item in required}) != len(required):
        _fail("bad prime clause list")
    rows = []
    present = set()
    for rec in _table(doc, task):
        clause = rec["id"].strip()
        status = rec["status"].strip().lower()
        if status not in ("present", "absent") or not clause:
            _fail("bad subclause row")
        key = _clause_norm(clause)
        if status == "present":
            present.add(key)
        rows.append({"clause": clause, "required": key in {_clause_norm(item) for item in required}, "present": status == "present"})
    missing = [item for item in required if _clause_norm(item) not in present]
    present_required = len(required) - len(missing)
    coverage = _fixed(Decimal(present_required) * Decimal(100) / Decimal(len(required)), 1)
    return _finish(
        task,
        doc,
        {
            "clauses": rows,
            "missing": missing,
            "counts": {"prime": len(required), "covered": present_required, "missing": len(missing)},
            "verdict": "PASS" if not missing else "FAIL",
            "tie_out": {
                "coverage_math": coverage == _fixed(Decimal(present_required) * Decimal(100) / Decimal(len(required)), 1),
                "missing_math": missing == [item for item in required if _clause_norm(item) not in present],
                "clause_norm": all(_clause_norm(item) for item in required),
                "prime_unique": len({_clause_norm(item) for item in required}) == len(required),
            },
        },
    )


def _quarter_end(year, quarter):
    month = quarter * 3
    return date(year, month, calendar.monthrange(year, month)[1])


def _solve_lda(doc):
    task = "leg-fara-lda-lobby-threshold"
    quarter = doc.integer("q")
    year = doc.integer("year")
    pct = doc.dec("pct")
    small = doc.dec("small")
    big = doc.dec("big")
    if quarter not in (1, 2, 3, 4) or year < 2000 or pct < ZERO or not small < big:
        _fail("bad filing parameters")
    table = _table(doc, task)
    total_hours = sum(_int_arg(rec["hours"], "hours") for rec in table)
    if total_hours <= 0:
        _fail("bad lobbying hours")
    total_expenses = sum((_dec_arg(rec["expenses"], "expenses") for rec in table), ZERO)
    rows = []
    file_count = 0
    large = 0
    for rec in table:
        hours = _int_arg(rec["hours"], "hours")
        expenses = _dec_arg(rec["expenses"], "expenses")
        if hours < 0 or expenses < ZERO:
            _fail("bad client row")
        share = Decimal(hours) * Decimal(100) / Decimal(total_hours)
        must_file = share >= pct or expenses >= small
        is_large = expenses >= big
        if must_file:
            file_count += 1
        if is_large:
            large += 1
        rows.append(
            {
                "account": rec["id"],
                "client": rec["client"].strip(),
                "hours": hours,
                "expenses": _money(expenses),
                "share": _fixed(share, 2),
                "file": must_file,
                "large": is_large,
            }
        )
    due = _quarter_end(year, quarter) + timedelta(days=20)
    return _finish(
        task,
        doc,
        {
            "clients": rows,
            "totals": {"hours": total_hours, "expenses": _money(total_expenses)},
            "counts": {"clients": len(rows), "file": file_count, "large": large},
            "verdict": "FILE" if file_count else "NO_FILING",
            "tie_out": {
                "sum_hours": total_hours == sum(row["hours"] for row in rows),
                "sum_expenses": total_expenses == sum((_dec_arg(row["expenses"], "expenses") for row in rows), ZERO),
                "share_math": all(
                    _fixed(Decimal(row["hours"]) * Decimal(100) / Decimal(total_hours), 2) == row["share"]
                    for row in rows
                ),
                "due_math": due == _quarter_end(year, quarter) + timedelta(days=20),
            },
        },
    )


def _solve_fca(doc):
    task = "leg-fca-quitam-60d-seal-clock"
    days = doc.integer("days")
    base = doc.need("base").strip().lower()
    if days <= 0 or base != "serve":
        _fail("bad seal parameters")
    filed = doc.day
    statutory = filed + timedelta(days=days)
    deadline = statutory
    table = _table(doc, task)
    orders = []
    for rec in table:
        orders.append(
            {
                "order": rec["id"],
                "order_date": _parse_day(rec["order_date"], "order date"),
                "ext_days": _int_arg(rec["ext_days"], "extension days"),
            }
        )
    orders.sort(key=lambda item: (item["order_date"], item["order"]))
    rows = []
    effective_count = 0
    for item in orders:
        if item["ext_days"] < 0:
            _fail("bad extension days")
        effective = item["order_date"] <= deadline
        if effective:
            effective_count += 1
            deadline = deadline + timedelta(days=item["ext_days"])
        rows.append(
            {
                "order": item["order"],
                "order_date": item["order_date"].isoformat(),
                "ext_days": item["ext_days"],
                "effective": effective,
                "deadline_after": deadline.isoformat(),
            }
        )
    remaining = (deadline - filed).days
    return _finish(
        task,
        doc,
        {
            "clock": {
                "filed": filed.isoformat(),
                "statutory_deadline": statutory.isoformat(),
                "active_deadline": deadline.isoformat(),
                "remaining_days": remaining,
            },
            "orders": rows,
            "counts": {"orders": len(rows), "effective": effective_count},
            "verdict": "SEALED" if remaining > 0 else "UNSEALED",
            "tie_out": {
                "statutory_math": statutory == filed + timedelta(days=days),
                "monotonic": all(
                    _parse_day(rows[index - 1]["deadline_after"]) <= _parse_day(rows[index]["deadline_after"])
                    for index in range(1, len(rows))
                ),
                "effective_eval": all(
                    row["effective"]
                    == (
                        _parse_day(row["order_date"]) <= _parse_day(rows[index - 1]["deadline_after"])
                        if index
                        else _parse_day(row["order_date"]) <= statutory
                    )
                    for index, row in enumerate(rows)
                ),
                "service_rule": base == "serve",
            },
        },
    )


def _solve_opif(doc):
    task = "leg-fcc-eas-cable-cap-audit"
    quarter_end = _parse_day(doc.need("qend"), "quarter end")
    filed = _parse_day(doc.need("filed"), "filed")
    days = doc.integer("days")
    hours = doc.integer("hours")
    if days < 0 or hours < 0:
        _fail("bad OPIF window")
    deadline = quarter_end + timedelta(days=days)
    late_quarter = filed > deadline
    rows = []
    late_ads = 0
    for rec in _table(doc, task):
        media = rec["media"].strip().lower()
        lag = _int_arg(rec["lag"], "lag")
        if media not in ("radio", "tv", "cable") or lag < 0:
            _fail("bad political ad row")
        within = lag <= hours
        if not within:
            late_ads += 1
        rows.append({"ad": rec["id"], "media": media, "lag": lag, "within_24h": within})
    return _finish(
        task,
        doc,
        {
            "quarter": {
                "end": quarter_end.isoformat(),
                "deadline": deadline.isoformat(),
                "filed": filed.isoformat(),
                "late": late_quarter,
            },
            "ads": rows,
            "counts": {"ads": len(rows), "late_ads": late_ads, "quarter_late": int(late_quarter)},
            "verdict": "PASS" if not late_quarter and late_ads == 0 else "FAIL",
            "tie_out": {
                "deadline_math": deadline == quarter_end + timedelta(days=days),
                "late_eval": late_quarter == (filed > deadline),
                "ads_math": all(row["within_24h"] == (row["lag"] <= hours) for row in rows),
                "media_enum": all(row["media"] in ("radio", "tv", "cable") for row in rows),
            },
        },
    )


def _solve_usf(doc):
    task = "leg-fcc-usf-equipment-filing"
    usf = doc.dec("usf")
    quarter = doc.integer("q")
    year = doc.integer("year")
    if usf < ZERO or quarter not in (1, 2, 3, 4) or year < 2000:
        _fail("bad factor parameters")
    totals = {"interstate": ZERO, "international": ZERO, "nontelecom": ZERO}
    rows = []
    for rec in _table(doc, task):
        class_name = rec["class_name"].strip().lower()
        amount = _dec_arg(rec["amount"], "amount")
        if class_name not in totals or amount < ZERO:
            _fail("bad revenue row")
        totals[class_name] += amount
        rows.append({"revenue": rec["id"], "class": class_name, "amount": _money(amount)})
    base = totals["interstate"] + totals["international"]
    contribution_cents = (base * usf).quantize(Decimal(1), ROUND_HALF_UP)
    due_month = quarter + 1
    due_year = year
    if due_month > 12:
        due_month = 1
        due_year += 1
    due_q = date(due_year, due_month, 1)
    due_a = date(year, 4, 1)
    return _finish(
        task,
        doc,
        {
            "revenues": rows,
            "classes": {
                "interstate": _money(totals["interstate"]),
                "international": _money(totals["international"]),
                "nontelecom": _money(totals["nontelecom"]),
            },
            "contribution": {
                "base": _money(base),
                "factor_pct": _fixed(usf, 2),
                "cents": int(contribution_cents),
                "dollars": _money(contribution_cents / Decimal(100)),
            },
            "counts": {"revenues": len(rows), "classes": len({row["class"] for row in rows})},
            "verdict": "DUE" if contribution_cents > ZERO else "NO_DUE",
            "tie_out": {
                "class_sum": base == totals["interstate"] + totals["international"],
                "exclude_math": totals["interstate"] + totals["international"] + totals["nontelecom"]
                == sum((_dec_arg(row["amount"], "amount") for row in rows), ZERO),
                "cents_math": int(contribution_cents) == int((base * usf).quantize(Decimal(1), ROUND_HALF_UP)),
                "due_math": due_q == date(due_year, due_month, 1) and due_a == date(year, 4, 1),
            },
        },
    )


def _solve_fcpa(doc):
    task = "leg-fcpa-anticorruption-check"
    names = ("fcpa", "ukba", "gifts", "books", "term")
    required = {}
    for name in names:
        value = doc.integer(name)
        if value not in (0, 1):
            _fail("bad rep flag")
        required[name] = bool(value)
    if not any(required.values()):
        _fail("bad rep scope")
    rows = []
    present = set()
    for rec in _table(doc, task):
        element = rec["element"].strip().lower()
        status = rec["status"].strip().lower()
        if element not in names or status not in ("present", "absent"):
            _fail("bad element row")
        if status == "present":
            present.add(element)
        rows.append({
            "rep": rec["id"],
            "element": element,
            "required": required[element],
            "status": status,
            "ok": (not required[element]) or status == "present",
        })
    missing = [name for name in names if required[name] and name not in present]
    required_count = sum(1 for name in names if required[name])
    coverage = _fixed(Decimal(required_count - len(missing)) * Decimal(100) / Decimal(required_count), 1)
    return _finish(
        task,
        doc,
        {
            "elements": rows,
            "missing": missing,
            "counts": {"elements": len(rows), "required": required_count, "missing": len(missing)},
            "verdict": "PASS" if not missing else "FAIL",
            "tie_out": {
                "coverage_math": coverage
                == _fixed(Decimal(required_count - len(missing)) * Decimal(100) / Decimal(required_count), 1),
                "missing_math": missing == [name for name in names if required[name] and name not in present],
                "element_enum": all(row["element"] in names for row in rows),
                "required_count": required_count == sum(1 for name in names if required[name]),
            },
        },
    )


SOLVERS = {
    "leg-escrow-sha256-reconcile": _solve_escrow,
    "leg-esi-protocol-spec-audit": _solve_esi,
    "leg-esign-certificate-verify": _solve_esign,
    "leg-espp-blackout-enroll-audit": _solve_espp,
    "leg-etf-proration-calc": _solve_etf,
    "leg-ethical-wall-acl-audit": _solve_wall,
    "leg-euipo-ukipo-opp-window": _solve_windows,
    "leg-exclusivity-milestone-guard": _solve_exclusivity,
    "leg-exhibit-attachment-parity": _solve_exhibits,
    "leg-export-sanctions-clause": _solve_sanctions,
    "leg-faa-ad-compliance-ledger": _solve_faa_ad,
    "leg-faa-maritime-registry-lien": _solve_registry,
    "leg-fact-chronology-bates-lint": _solve_chronology,
    "leg-far-commercial-item-audit": _solve_eula,
    "leg-far-dfars-flowdown-audit": _solve_flowdown,
    "leg-fara-lda-lobby-threshold": _solve_lda,
    "leg-fca-quitam-60d-seal-clock": _solve_fca,
    "leg-fcc-eas-cable-cap-audit": _solve_opif,
    "leg-fcc-usf-equipment-filing": _solve_usf,
    "leg-fcpa-anticorruption-check": _solve_fcpa,
}
def render(raw):
    _card_task, target, doc = _route(raw)
    return SOLVERS[target](doc)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("FIX: the card file could not be read")
        return 1
    try:
        result = render(raw)
    except SkillError as exc:
        print("FIX: " + str(exc))
        return 1
    except Exception:
        print("FIX: the card cannot be rendered")
        return 1
    print(json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
