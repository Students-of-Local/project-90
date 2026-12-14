#!/usr/bin/env python3
"""Deterministic renderer for the twenty-task legal and compliance card engine.

Reads one two-key card (task_id plus the copied brief lines), parses the brief with a tolerant
line reader, dispatches on task_id to one dedicated solver, and prints one canonical compact
JSON result with a deterministic proof digest. Pure standard library, read-only.
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

TASK_IDS = (
    "leg-pci-asv-quarterly-scan",
    "leg-pci-cde-segmentation-audit",
    "leg-pci-req10-log-ntp-audit",
    "leg-pci-req8-iam-90d-audit",
    "leg-pci-saq-eligibility-tree",
    "leg-pct-international-timeline",
    "leg-pdf-hidden-text-redaction",
    "leg-pdf-metadata-scrub-audit",
    "leg-pecr-soft-optin-audit",
    "leg-pentest-retest-closure-map",
    "leg-pentest-rules-engagement",
    "leg-personnel-vetting-flowdown",
    "leg-pharma-quality-agreement",
    "leg-pii-pci-passport-redact",
    "leg-piia-invention-carveout",
    "leg-pinpoint-quote-verifier",
    "leg-placeholder-remnant-scan",
    "leg-plant-pvp-deposit-audit",
    "leg-playbook-tier-grader",
    "leg-poc-autoconvert-guard",
)

CUE = {
    "leg-pci-asv-quarterly-scan": "asv quarterly scan",
    "leg-pci-cde-segmentation-audit": "cde segmentation",
    "leg-pci-req10-log-ntp-audit": "log retention ntp",
    "leg-pci-req8-iam-90d-audit": "iam mfa idle audit",
    "leg-pci-saq-eligibility-tree": "saq eligibility tree",
    "leg-pct-international-timeline": "pct filing timeline",
    "leg-pdf-hidden-text-redaction": "pdf hidden text",
    "leg-pdf-metadata-scrub-audit": "metadata scrub audit",
    "leg-pecr-soft-optin-audit": "pecr soft optin",
    "leg-pentest-retest-closure-map": "pentest retest closure",
    "leg-pentest-rules-engagement": "rules engagement scope",
    "leg-personnel-vetting-flowdown": "vetting flowdown terms",
    "leg-pharma-quality-agreement": "quality agreement recall",
    "leg-pii-pci-passport-redact": "pii redaction tokens",
    "leg-piia-invention-carveout": "piia carveout notice",
    "leg-pinpoint-quote-verifier": "pinpoint quote drift",
    "leg-placeholder-remnant-scan": "placeholder remnant scan",
    "leg-plant-pvp-deposit-audit": "plant pvp deposit",
    "leg-playbook-tier-grader": "playbook tier grade",
    "leg-poc-autoconvert-guard": "poc auto convert",
}

PARAM_KEY = {
    "leg-pci-asv-quarterly-scan": "Scan",
    "leg-pci-cde-segmentation-audit": "Zone",
    "leg-pci-req10-log-ntp-audit": "Retain",
    "leg-pci-req8-iam-90d-audit": "Policy",
    "leg-pci-saq-eligibility-tree": "Flow",
    "leg-pct-international-timeline": "Pct",
    "leg-pdf-hidden-text-redaction": "Redact",
    "leg-pdf-metadata-scrub-audit": "Scrub",
    "leg-pecr-soft-optin-audit": "Campaign",
    "leg-pentest-retest-closure-map": "Gate",
    "leg-pentest-rules-engagement": "Window",
    "leg-personnel-vetting-flowdown": "Vendor",
    "leg-pharma-quality-agreement": "Agreement",
    "leg-pii-pci-passport-redact": "Mask",
    "leg-piia-invention-carveout": "Notice",
    "leg-pinpoint-quote-verifier": "Cite",
    "leg-placeholder-remnant-scan": "Limits",
    "leg-plant-pvp-deposit-audit": "Dossier",
    "leg-playbook-tier-grader": "Playbook",
    "leg-poc-autoconvert-guard": "Trial",
}

RECORD_KEY = {
    "leg-pci-asv-quarterly-scan": "Ext",
    "leg-pci-cde-segmentation-audit": "Rules",
    "leg-pci-req10-log-ntp-audit": "Logs",
    "leg-pci-req8-iam-90d-audit": "Users",
    "leg-pci-saq-eligibility-tree": "Touches",
    "leg-pct-international-timeline": "States",
    "leg-pdf-hidden-text-redaction": "Runs",
    "leg-pdf-metadata-scrub-audit": "Docs",
    "leg-pecr-soft-optin-audit": "Recip",
    "leg-pentest-retest-closure-map": "Items",
    "leg-pentest-rules-engagement": "Targets",
    "leg-personnel-vetting-flowdown": "Roles",
    "leg-pharma-quality-agreement": "Lots",
    "leg-pii-pci-passport-redact": "Cases",
    "leg-piia-invention-carveout": "Firms",
    "leg-pinpoint-quote-verifier": "Quotes",
    "leg-placeholder-remnant-scan": "Lines",
    "leg-plant-pvp-deposit-audit": "Bars",
    "leg-playbook-tier-grader": "Clauses",
    "leg-poc-autoconvert-guard": "Terms",
}

ZERO = Decimal(0)
ONE = Decimal(1)
CENT = Decimal("0.01")
CVSS_FLOOR = Decimal("4.0")
SCAN_DAYS = Decimal(90)
DAY_DENOMINATOR = Decimal(365)

ANGLE = re.compile(r"<[^<>\n]+>")
TASK_LINE = re.compile(r"(?i)^task\s*[:=]\s*(.+)$")
ED_MAIN = re.compile(
    r"(?i)^\s*entity\s*[:=]\s*(?P<ent>.+?)\s*[|;]\s*(?:date|release\s+date|as\s+of)\s*[:=]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$"
)
ED_BARE = re.compile(
    r"(?i)^(?P<ent>[^|;]+?)\s*[|;]\s*(?:date|release\s+date|as\s+of)\s*[:=]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$"
)
ED_NODATE = re.compile(r"^(?P<ent>[^|;]+?)\s*[|;]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$")
DATE_ONLY = re.compile(r"(?i)^(?:date|release\s+date|as\s+of)\s*[:=]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$")
ENTITY_ONLY = re.compile(r"(?i)^entity\s*[:=]\s*(?P<ent>[^|;]+?)\s*$")
LABEL = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]{0,30}?)\s*[:=]\s*(.+)$")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
CONTINUATION = re.compile(r"^[A-Za-z][A-Za-z0-9_]*\s*=")
SSN = re.compile(r"^\d{3}-\d{2}-\d{4}$")
PASSPORT = re.compile(r"^[A-Z][0-9]{8}$")
DOMAIN = re.compile(r"^[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$")


class SkillError(Exception):
    """A card that cannot be rendered from its own lines."""


class Misroute(SkillError):
    """The copied key signature belongs to a different task."""


def _fail(message):
    raise SkillError(message)


def _norm_label(text):
    return re.sub(r"[^a-z0-9]+", "", str(text).lower())


_PARAM_OWNER = {_norm_label(key): tid for tid, key in PARAM_KEY.items()}
_RECORD_OWNER = {_norm_label(key): tid for tid, key in RECORD_KEY.items()}
_CUE_OWNER = {_norm_label(cue): tid for tid, cue in CUE.items()}
_ID_OWNER = {_norm_label(tid): tid for tid in TASK_IDS}


def _owner(label):
    if label is None:
        return None
    key = _norm_label(label)
    if key in _PARAM_OWNER:
        return "param", _PARAM_OWNER[key]
    if key in _RECORD_OWNER:
        return "record", _RECORD_OWNER[key]
    return None


def _strip_bullet(line):
    text = line.strip()
    while text[:2] in ("- ", "* ", "+ ", "\u2022 "):
        text = text[2:].strip()
    return text


def _dec(raw, label):
    if raw is None:
        _fail("missing " + label)
    text = str(raw).replace(",", "").replace("$", "").replace("%", "").strip()
    match = NUMBER.search(text)
    if match is None:
        _fail("bad " + label)
    return Decimal(match.group(0))


def _int(raw, label):
    return int(_dec(raw, label))


def _money(value):
    return str(Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP))


def _num(value, places):
    step = Decimal(1).scaleb(-places)
    return str(Decimal(value).quantize(step, rounding=ROUND_HALF_UP))


def _flag(raw, label):
    text = str(raw).strip().lower()
    if text in ("yes", "y", "true", "t", "1"):
        return True
    if text in ("no", "n", "false", "f", "0"):
        return False
    _fail("bad yes or no value for " + label)


def _date(raw, label):
    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError:
        _fail("bad date for " + label)


def _pairs(body):
    out = {}
    for chunk in re.split(r"[;|]", body):
        piece = chunk.strip()
        if not piece:
            continue
        cut = [index for index in (piece.find("="), piece.find(":")) if index > 0]
        if not cut:
            _fail("bad key value pair")
        at = min(cut)
        key = piece[:at].strip().lower()
        val = piece[at + 1 :].strip()
        if not key or not val:
            _fail("bad key value pair")
        out[key] = val
    return out


def _rows(body):
    rows = []
    for chunk in body.split(";"):
        piece = chunk.strip()
        if not piece:
            continue
        row = {}
        position = 0
        for field in piece.split("|"):
            item = field.strip()
            if not item:
                continue
            if "=" in item:
                key, val = item.split("=", 1)
                row[key.strip().lower()] = val.strip()
            else:
                position += 1
                row["p" + str(position)] = item
                row.setdefault("id", item)
        if row:
            rows.append(row)
    return rows


def _add_months(day, months):
    index = day.month - 1 + months
    year = day.year + index // 12
    month = index % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def _ipv4(raw, label):
    parts = str(raw).strip().split(".")
    if len(parts) != 4:
        _fail("bad address for " + label)
    value = 0
    for part in parts:
        if not part.isdigit() or len(part) > 3 or int(part) > 255:
            _fail("bad address for " + label)
        value = value * 256 + int(part)
    return value


def _cidr(raw, label):
    text = str(raw).strip()
    if "/" not in text:
        _fail("bad cidr for " + label)
    address, _, prefix = text.partition("/")
    if not prefix.isdigit() or int(prefix) > 32:
        _fail("bad cidr for " + label)
    bits = int(prefix)
    base = _ipv4(address, label) & ((0xFFFFFFFF << (32 - bits)) & 0xFFFFFFFF if bits else 0)
    size = 1 << (32 - bits)
    return base, base + size - 1


def _overlaps(left, right):
    return left[0] <= right[1] and right[0] <= left[1]


def _valid_cidr(raw):
    try:
        _cidr(raw, "cidr")
        return True
    except SkillError:
        return False


def _span(box, start, stop):
    return max(0, min(box[1], stop) - max(box[0], start))


def _luhn(text):
    digits = [int(ch) for ch in text if ch.isdigit()]
    total = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return len(digits) in (15, 16) and total % 10 == 0


def _iban_ok(text):
    stripped = re.sub(r"[^A-Za-z0-9]", "", text).upper()
    if not 15 <= len(stripped) <= 34:
        return False
    if not stripped[:2].isalpha() or not stripped[2:4].isdigit():
        return False
    remainder = 0
    for ch in stripped[4:] + stripped[:4]:
        if ch.isdigit():
            remainder = (remainder * 10 + int(ch)) % 97
        else:
            remainder = (remainder * 100 + ord(ch) - 55) % 97
    return remainder == 1


class Doc:
    __slots__ = ("entity", "date", "params", "rows", "cue", "task")

    def __init__(self, entity, day, cue, params, rows, task=None):
        self.entity = entity
        self.date = day
        self.cue = cue
        self.params = params
        self.rows = rows
        self.task = task

    def p(self, key):
        if key not in self.params:
            _fail("missing " + key)
        return self.params[key]

    def row_id(self, row):
        return row.get("id", "")


def _stitch(data, text):
    if data and (data[-1][1].rstrip().endswith((";", ",")) or (
        "|" not in data[-1][1] and "|" not in text and CONTINUATION.match(text) is not None and "=" in data[-1][1]
    )):
        label, body = data[-1]
        data[-1] = (label, body.rstrip() + " " + text)
        return
    data.append((None, text))


def parse_brief(lines, task_id=None):
    cleaned = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail("every line must be a string")
        for part in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            text = _strip_bullet(part)
            if not text:
                continue
            if ANGLE.search(text):
                _fail("angle-bracket placeholders are not allowed")
            cleaned.append(text)
    if not cleaned:
        _fail("the brief is empty")
    cue = ""
    entity = ""
    day = ""
    data = []
    labels = []
    for text in cleaned:
        task_match = TASK_LINE.match(text)
        if task_match is not None:
            cue = task_match.group(1).strip()
            continue
        if text.startswith("#"):
            continue
        ed = ED_MAIN.match(text) or ED_BARE.match(text) or ED_NODATE.match(text)
        if ed is not None and "=" not in text.split("|", 1)[0] and not CONTINUATION.match(text):
            entity = ed.group("ent").strip()
            day = ed.group("day").strip()
            continue
        date_only = DATE_ONLY.match(text)
        if date_only is not None:
            day = date_only.group("day").strip()
            continue
        entity_only = ENTITY_ONLY.match(text)
        if entity_only is not None and "=" not in entity_only.group("ent"):
            entity = entity_only.group("ent").strip()
            continue
        label_match = LABEL.match(text)
        if label_match is not None and _owner(label_match.group(1)) is not None:
            labels.append(label_match.group(1))
            data.append((label_match.group(1), label_match.group(2).strip()))
            continue
        if "=" not in text:
            continue
        _stitch(data, text)
    if not entity or not day:
        _fail("the entity and date header is missing")
    try:
        date.fromisoformat(day)
    except ValueError:
        _fail("the date is not YYYY-MM-DD")
    known = [owner for owner in (_owner(label) for label in labels) if owner is not None]
    owners = sorted({tid for _, tid in known})
    if len(owners) > 1:
        _fail("the brief mixes two task key sets")
    cue_key = _norm_label(cue) if cue else ""
    cue_owner = _CUE_OWNER.get(cue_key) or _ID_OWNER.get(cue_key)
    if task_id is not None:
        if cue_owner is not None and cue_owner != task_id:
            raise Misroute("set task_id to " + cue_owner)
        if owners and owners[0] != task_id:
            raise Misroute("set task_id to " + owners[0])
    if not data:
        _fail("the params and records lines are missing")
    params_body = None
    record_bodies = []
    for label, body in data:
        owner = _owner(label)
        if owner is not None:
            if owner[0] == "param" and params_body is None:
                params_body = body
            else:
                record_bodies.append(body)
        elif "|" in body:
            record_bodies.append(body)
        elif params_body is None:
            params_body = body
        else:
            record_bodies.append(body)
    if params_body is None:
        _fail("the params line is missing")
    if not record_bodies:
        _fail("the records line is missing")
    params = _pairs(params_body)
    rows = []
    for body in record_bodies:
        rows.extend(_rows(body))
    if not params:
        _fail("the params line is empty")
    if not rows:
        _fail("the records line is empty")
    detected = owners[0] if owners else cue_owner
    return Doc(entity, day, cue, params, rows, detected)


def _solve_asv(doc):
    first = _date(doc.p("first"), "first")
    last = _date(doc.p("last"), "last")
    runs = _int(doc.p("runs"), "runs")
    if runs < 2:
        _fail("runs must be at least two")
    interval = Decimal((last - first).days) / Decimal(runs - 1)
    rows = []
    failing = 0
    gaps = []
    for row in doc.rows:
        ident = doc.row_id(row)
        scope = _flag(row.get("s"), "s")
        score = _dec(row.get("c"), "c")
        disputed = _flag(row.get("d"), "d")
        if not scope:
            status = "out_of_scope"
            gaps.append(ident)
        elif disputed:
            status = "disputed"
        elif score >= CVSS_FLOOR:
            status = "fail"
            failing += 1
        else:
            status = "pass"
        rows.append({"id": ident, "cvss": _num(score, 1), "status": status})
    cadence_ok = interval <= SCAN_DAYS
    return {
        "interval_days": _num(interval, 1),
        "cadence_ok": cadence_ok,
        "rows": rows,
        "failing": failing,
        "scope_gaps": gaps,
        "clean": cadence_ok and failing == 0 and not gaps,
    }


def _solve_segment(doc):
    corp = _cidr(doc.p("corp"), "corp")
    dev = _cidr(doc.p("dev"), "dev")
    cde = _cidr(doc.p("cde"), "cde")
    rules = []
    corp_paths = []
    dev_paths = []
    for row in doc.rows:
        ident = doc.row_id(row)
        src_raw = row.get("p2", "")
        dst_raw = row.get("p3", "")
        src = _cidr(src_raw, "src")
        dst = _cidr(dst_raw, "dst")
        reaches = _overlaps(dst, cde)
        if reaches and _overlaps(src, corp):
            corp_paths.append(ident)
        if reaches and _overlaps(src, dev):
            dev_paths.append(ident)
        rules.append({"id": ident, "src": src_raw, "dst": dst_raw, "reaches_cde": reaches})
    return {
        "rules": rules,
        "corp_paths": corp_paths,
        "dev_paths": dev_paths,
        "violations": len(corp_paths) + len(dev_paths),
        "segmented": not corp_paths and not dev_paths,
    }


def _solve_retention(doc):
    online = _int(doc.p("online"), "online")
    archive = _int(doc.p("archive"), "archive")
    limit = _dec(doc.p("drift"), "drift")
    hosts = []
    online_fail = 0
    archive_fail = 0
    drift_fail = 0
    for row in doc.rows:
        ident = doc.row_id(row)
        on_days = _int(row.get("p2"), "online days")
        arch_days = _int(row.get("p3"), "archive days")
        drift = _dec(row.get("p4"), "drift")
        on_ok = on_days >= online
        arch_ok = arch_days >= archive
        drift_ok = drift < limit
        if not on_ok:
            online_fail += 1
        if not arch_ok:
            archive_fail += 1
        if not drift_ok:
            drift_fail += 1
        hosts.append(
            {
                "id": ident,
                "online": on_days,
                "archive": arch_days,
                "drift": _num(drift, 1),
                "ok": on_ok and arch_ok and drift_ok,
            }
        )
    return {
        "hosts": hosts,
        "online_fail": online_fail,
        "archive_fail": archive_fail,
        "drift_fail": drift_fail,
        "compliant": online_fail == 0 and archive_fail == 0 and drift_fail == 0,
    }


def _solve_iam(doc):
    pwd_max = _int(doc.p("pwd_max"), "pwd_max")
    idle_max = _int(doc.p("idle_max"), "idle_max")
    mfa_required = _flag(doc.p("mfa"), "mfa")
    users = []
    flagged = []
    counts = {"mfa": 0, "pwd": 0, "idle": 0, "shared": 0}
    for row in doc.rows:
        ident = doc.row_id(row)
        mfa = _flag(row.get("mfa"), "mfa")
        pwd = _int(row.get("pwd"), "pwd")
        idle = _int(row.get("idle"), "idle")
        shared = _flag(row.get("sh", "0"), "sh")
        issues = []
        if mfa != mfa_required:
            issues.append("mfa")
            counts["mfa"] += 1
        if pwd > pwd_max:
            issues.append("pwd")
            counts["pwd"] += 1
        if idle > idle_max:
            issues.append("idle")
            counts["idle"] += 1
        if shared:
            issues.append("shared")
            counts["shared"] += 1
        users.append({"id": ident, "issues": issues, "ok": not issues})
        if issues:
            flagged.append(ident)
    return {"users": users, "flagged": flagged, "compliant": not flagged, "counts": counts}


SAQ_RANK = {"A": 0, "A-EP": 1, "D": 2}


def _solve_saq(doc):
    hosted = _flag(doc.p("hosted"), "hosted")
    redirect = _flag(doc.p("redirect"), "redirect")
    direct = _flag(doc.p("direct"), "direct")
    store = _flag(doc.p("store"), "store")
    rows = []
    disqualifiers = []
    strictest = ""
    best = -1
    for row in doc.rows:
        ident = doc.row_id(row)
        pan = _flag(row.get("pan"), "pan")
        row_store = _flag(row.get("st", "0"), "st")
        if not pan:
            level = "A"
        elif row_store or store:
            level = "D"
            disqualifiers.append("pan_stored:" + ident)
        elif direct:
            level = "A-EP"
        elif hosted or redirect:
            level = "A"
        else:
            level = "D"
            disqualifiers.append("unclassified:" + ident)
        if SAQ_RANK[level] > best:
            best = SAQ_RANK[level]
            strictest = ident
        rows.append({"id": ident, "saq": level})
    saq = next(name for name, rank in SAQ_RANK.items() if rank == best)
    return {
        "rows": rows,
        "saq": saq,
        "strictest": strictest,
        "disqualifiers": disqualifiers,
        "eligible": not disqualifiers,
    }


def _solve_pct(doc):
    priority = _date(doc.p("priority"), "priority")
    chapter2 = _flag(doc.p("chapter2"), "chapter2")
    national_m = 31 if chapter2 else 30
    fees = ZERO
    rows = []
    mismatched = []
    for row in doc.rows:
        ident = doc.row_id(row)
        fee = _dec(row.get("fee"), "fee")
        months = _int(row.get("months"), "months")
        fees += fee
        if months != national_m:
            mismatched.append(ident)
        rows.append({"id": ident, "fee": _money(fee), "months": months, "ok": months == national_m})
    return {
        "isr_16m": _add_months(priority, 16).isoformat(),
        "publish_18m": _add_months(priority, 18).isoformat(),
        "demand_19m": _add_months(priority, 19).isoformat(),
        "demand_22m": _add_months(priority, 22).isoformat(),
        "national_m": national_m,
        "national_date": _add_months(priority, national_m).isoformat(),
        "rows": rows,
        "fee_total": _money(fees),
        "mismatched": mismatched,
    }


def _solve_hidden(doc):
    box = (
        _int(doc.p("x0"), "x0"),
        _int(doc.p("y0"), "y0"),
        _int(doc.p("x1"), "x1"),
        _int(doc.p("y1"), "y1"),
    )
    if box[2] <= box[0] or box[3] <= box[1]:
        _fail("the redaction box is empty")
    area = (box[2] - box[0]) * (box[3] - box[1])
    runs = []
    leaked = 0
    leaked_area = 0
    for row in doc.rows:
        ident = doc.row_id(row)
        rect = (
            _int(row.get("p2"), "x0"),
            _int(row.get("p3"), "y0"),
            _int(row.get("p4"), "x1"),
            _int(row.get("p5"), "y1"),
        )
        kind = row.get("p6", "")
        if rect[2] <= rect[0] or rect[3] <= rect[1]:
            _fail("a text run box is empty")
        overlap = _span((rect[0], rect[2]), box[0], box[2]) * _span((rect[1], rect[3]), box[1], box[3])
        leaked_area += overlap
        if overlap > 0:
            leaked += 1
        runs.append({"id": ident, "kind": kind, "leaked": overlap > 0})
    return {
        "runs": runs,
        "leaked": leaked,
        "clean": leaked == 0,
        "area_ratio": _num(Decimal(leaked_area) / Decimal(area), 4),
    }


def _solve_metadata(doc):
    allow_author = _flag(doc.p("auth"), "auth")
    max_rev = _int(doc.p("rev"), "rev")
    allow_gps = _flag(doc.p("gps"), "gps")
    docs = []
    tags = []
    dirty = 0
    for row in doc.rows:
        ident = doc.row_id(row)
        author = _flag(row.get("auth"), "auth")
        rev = _int(row.get("rev"), "rev")
        gps = _flag(row.get("gps"), "gps")
        found = []
        if author and not allow_author:
            found.append("author")
        if rev > max_rev:
            found.append("revisions")
        if gps and not allow_gps:
            found.append("gps")
        if found:
            dirty += 1
            for tag in found:
                if tag not in tags:
                    tags.append(tag)
        docs.append({"id": ident, "dirty": bool(found), "tags": found})
    return {"docs": docs, "dirty": dirty, "clean": dirty == 0, "tags": tags}


def _solve_pecr(doc):
    listed = _int(doc.p("listed"), "listed")
    sent = _int(doc.p("sent"), "sent")
    recip = []
    valid = 0
    blocked = []
    for row in doc.rows:
        ident = doc.row_id(row)
        sale = _flag(row.get("sale"), "sale")
        optout = _flag(row.get("optout"), "optout")
        similar = _flag(row.get("similar"), "similar")
        missing = []
        if not sale:
            missing.append("sale")
        if not optout:
            missing.append("optout")
        if not similar:
            missing.append("similar")
        if missing:
            blocked.append(ident)
        else:
            valid += 1
        recip.append({"id": ident, "ok": not missing, "missing": missing})
    bijection = listed == sent == len(doc.rows)
    return {
        "recip": recip,
        "valid": valid,
        "blocked": blocked,
        "bijection": bijection,
        "compliant": not blocked and bijection,
    }


def _solve_closure(doc):
    window = _int(doc.p("window"), "window")
    items = []
    closed = 0
    late = 0
    open_items = []
    for row in doc.rows:
        ident = doc.row_id(row)
        severity = row.get("sev", "")
        fixed = _date(row.get("fix"), "fix")
        retested = _date(row.get("ret"), "ret")
        gap = (retested - fixed).days
        is_closed = gap > 0
        if is_closed:
            closed += 1
        else:
            open_items.append(ident)
        if gap > window:
            late += 1
        items.append({"id": ident, "sev": severity, "gap_days": gap, "closed": is_closed})
    total = len(items)
    ratio = Decimal(closed) / Decimal(total) if total else ZERO
    return {
        "items": items,
        "closed": closed,
        "open": open_items,
        "late": late,
        "closure_ratio": _num(ratio, 4),
        "complete": closed == total,
    }


def _solve_roe(doc):
    start = _date(doc.p("start"), "start")
    end = _date(doc.p("end"), "end")
    if end < start:
        _fail("the window ends before it starts")
    targets = []
    authorized = 0
    soc_excluded = 0
    all_valid = True
    for row in doc.rows:
        ident = doc.row_id(row)
        cidr = row.get("cidr")
        domain = row.get("dom")
        if cidr is not None:
            kind = "cidr"
            valid = _valid_cidr(cidr)
        elif domain is not None:
            kind = "domain"
            valid = DOMAIN.match(domain.lower()) is not None and "/" not in domain
        else:
            kind = "other"
            valid = False
        social = _flag(row.get("soc", "0"), "soc")
        if valid:
            authorized += 1
        else:
            all_valid = False
        if social:
            soc_excluded += 1
        targets.append({"id": ident, "kind": kind, "valid": valid, "soc": social})
    return {
        "targets": targets,
        "window_days": (end - start).days + 1,
        "authorized": authorized,
        "soc_excluded": soc_excluded,
        "valid": all_valid,
    }


def _solve_vetting(doc):
    min_years = _int(doc.p("cr_min"), "cr_min")
    drug_required = _flag(doc.p("drug"), "drug")
    roles = []
    shortfall = 0
    parity_ok = True
    max_years = 0
    for row in doc.rows:
        ident = doc.row_id(row)
        years = _int(row.get("cr"), "cr")
        drug = _flag(row.get("drug"), "drug")
        sub = _flag(row.get("sub", "0"), "sub")
        short = max(0, min_years - years)
        drug_ok = drug or not drug_required
        max_years = max(max_years, years)
        if short:
            shortfall += 1
        parity = not sub or (short == 0 and drug_ok)
        if sub and not parity:
            parity_ok = False
        roles.append({"id": ident, "short": short, "drug_ok": drug_ok, "parity": parity})
    compliant = shortfall == 0 and all(role["drug_ok"] for role in roles)
    return {
        "roles": roles,
        "compliant": compliant,
        "shortfall": shortfall,
        "parity_ok": parity_ok,
        "max_years": max_years,
    }


def _solve_pharma(doc):
    notice_h = _int(doc.p("notice_h"), "notice_h")
    retain_y = _int(doc.p("retain_y"), "retain_y")
    audit_d = _int(doc.p("audit_d"), "audit_d")
    lots = []
    breaches = 0
    worst_notice = 0
    for row in doc.rows:
        ident = doc.row_id(row)
        notice = _int(row.get("notice"), "notice")
        retain = _int(row.get("retain"), "retain")
        audit = _int(row.get("audit"), "audit")
        notice_ok = notice <= notice_h
        retain_ok = retain >= retain_y
        audit_ok = audit >= audit_d
        worst_notice = max(worst_notice, notice)
        if not (notice_ok and retain_ok and audit_ok):
            breaches += 1
        lots.append(
            {
                "id": ident,
                "notice_ok": notice_ok,
                "retain_ok": retain_ok,
                "audit_ok": audit_ok,
                "ok": notice_ok and retain_ok and audit_ok,
            }
        )
    return {"lots": lots, "breaches": breaches, "compliant": breaches == 0, "worst_notice": worst_notice}


MASK_KINDS = ("pan", "iban", "ssn", "pass")


def _solve_redact(doc):
    enabled = {kind: _flag(doc.p(kind), kind) for kind in MASK_KINDS}
    rows = []
    masked_total = 0
    invalid = []
    leaks = 0
    for row in doc.rows:
        ident = doc.row_id(row)
        tokens = []
        bad = []
        for kind in MASK_KINDS:
            raw = row.get(kind)
            if raw is None:
                continue
            if not enabled[kind]:
                leaks += 1
                continue
            clean = re.sub(r"[^A-Za-z0-9]", "", raw)
            if kind == "pan":
                good = _luhn(raw)
            elif kind == "iban":
                good = _iban_ok(raw)
            elif kind == "ssn":
                good = SSN.match(raw) is not None
            else:
                good = PASSPORT.match(raw) is not None
            if good:
                masked_total += 1
                tokens.append("[" + kind.upper() + "#" + clean[-4:] + "]")
            else:
                bad.append(kind)
                invalid.append(ident + ":" + kind)
        rows.append({"id": ident, "tokens": tokens, "invalid": bad})
    return {
        "rows": rows,
        "masked_total": masked_total,
        "invalid": invalid,
        "leak_count": leaks,
        "zero_leak": leaks == 0,
    }


CITES = {
    "CA": "Lab Code 2870",
    "WA": "RCW 49.44.140",
    "IL": "765 ILCS 1060",
    "MN": "Minn. Stat. 181.78",
    "DE": "19 Del. C. 805",
    "NC": "N.C. Gen. Stat. 66-57.1",
    "KS": "Kan. Stat. 44-130",
}


def _solve_piia(doc):
    gov = doc.p("gov").strip().upper()
    sched_required = _flag(doc.p("sched"), "sched")
    firms = []
    missing = []
    covered = 0
    for row in doc.rows:
        ident = doc.row_id(row).strip().upper()
        state = re.sub(r"[^A-Z]", "", ident)
        notice = _flag(row.get("notice"), "notice")
        sched = _flag(row.get("sched"), "sched")
        cite = CITES.get(state, "unknown")
        known = cite != "unknown"
        if known:
            covered += 1
        notice_ok = notice
        sched_ok = sched or not sched_required
        if not notice_ok or not known:
            missing.append(ident)
        firms.append(
            {
                "id": ident,
                "cite": cite,
                "notice_ok": notice_ok,
                "sched_ok": sched_ok,
                "ok": known and notice_ok and sched_ok,
            }
        )
    compliant = gov in CITES and not missing and all(firm["sched_ok"] for firm in firms)
    return {
        "firms": firms,
        "covered": covered,
        "missing": missing,
        "required": sched_required,
        "compliant": compliant,
    }


def _solve_quote(doc):
    page = _int(doc.p("page"), "page")
    max_drift = _int(doc.p("max_drift"), "max_drift")
    quotes = []
    exact = 0
    altered = 0
    clean = True
    for row in doc.rows:
        ident = doc.row_id(row)
        quoted = Counter(row.get("q", "").split("-"))
        source = Counter(row.get("s", "").split("-"))
        added = sum((quoted - source).values())
        dropped = sum((source - quoted).values())
        drift = added + dropped
        if drift == 0:
            exact += 1
        else:
            altered += 1
        if drift > max_drift:
            clean = False
        quotes.append({"id": ident, "added": added, "missing": dropped, "drift": drift, "ok": drift <= max_drift})
    return {"quotes": quotes, "exact": exact, "altered": altered, "clean": clean, "page": page}


def _solve_placeholder(doc):
    allowed = {
        "tbd": _int(doc.p("tbd"), "tbd"),
        "blank": _int(doc.p("blank"), "blank"),
        "xx": _int(doc.p("xx"), "xx"),
    }
    lines = []
    by_type = {"tbd": 0, "blank": 0, "xx": 0}
    blockers = 0
    worst_line = 0
    for row in doc.rows:
        ident = doc.row_id(row)
        counts = {
            "tbd": _int(row.get("tbd", "0"), "tbd"),
            "blank": _int(row.get("blank", "0"), "blank"),
            "xx": _int(row.get("xx", "0"), "xx"),
        }
        over = 0
        for kind, value in counts.items():
            by_type[kind] += value
            over += max(0, value - allowed[kind])
        blockers += over
        if over:
            number = _int(ident, "line number")
            if worst_line == 0 or number < worst_line:
                worst_line = number
        lines.append({"id": ident, "count": sum(counts.values()), "clean": over == 0})
    return {
        "lines": lines,
        "blockers": blockers,
        "clean": blockers == 0,
        "worst_line": worst_line,
        "by_type": by_type,
    }


def _solve_plant(doc):
    filed = _date(doc.p("filed"), "filed")
    commercial = _date(doc.p("comm"), "comm")
    deposit = _flag(doc.p("dep"), "dep")
    latin = doc.p("latin")
    parts = re.split(r"[ -]", latin)
    latin_ok = len(parts) == 2 and parts[0][:1].isupper() and parts[1][:1].islower()
    bars = []
    barred = []
    for row in doc.rows:
        ident = doc.row_id(row).upper()
        comm = _date(row.get("comm"), "comm")
        months = 12 if ident == "US" else 48
        cutoff = _add_months(filed, -months)
        is_barred = comm < cutoff
        if is_barred:
            barred.append(ident)
        bars.append({"id": ident, "days": (filed - comm).days, "barred": is_barred})
    return {
        "bars": bars,
        "latin_ok": latin_ok,
        "deposit_ok": deposit,
        "eligible": not barred and latin_ok and deposit,
        "barred": barred,
    }


def _solve_playbook(doc):
    pref = _int(doc.p("pref"), "pref")
    fall1 = _int(doc.p("fall1"), "fall1")
    fall2 = _int(doc.p("fall2"), "fall2")
    if not pref < fall1 < fall2:
        _fail("the playbook tiers are not ordered")
    clauses = []
    counts = {"Preferred": 0, "Fallback-1": 0, "Fallback-2": 0, "Escalate": 0}
    escalate = []
    preferred = []
    for row in doc.rows:
        ident = doc.row_id(row)
        days = _int(row.get("days"), "days")
        if days <= pref:
            tier = "Preferred"
            rule = "days<=pref"
            preferred.append(ident)
        elif days <= fall1:
            tier = "Fallback-1"
            rule = "days<=fall1"
        elif days <= fall2:
            tier = "Fallback-2"
            rule = "days<=fall2"
        else:
            tier = "Escalate"
            rule = "days>fall2"
            escalate.append(ident)
        counts[tier] += 1
        clauses.append({"id": ident, "days": days, "tier": tier, "rule": rule})
    return {"clauses": clauses, "counts": counts, "escalate": escalate, "preferred": preferred}


def _solve_poc(doc):
    term = _int(doc.p("term"), "term")
    notice = _int(doc.p("notice"), "notice")
    purge = _int(doc.p("purge"), "purge")
    convert = _flag(doc.p("convert"), "convert")
    expiry = _date(doc.date, "date") + timedelta(days=term)
    rows = []
    traps = 0
    compliant = True
    purge_max = 0
    for row in doc.rows:
        ident = doc.row_id(row)
        row_term = _int(row.get("term"), "term")
        row_notice = _int(row.get("notice"), "notice")
        row_purge = _int(row.get("purge"), "purge")
        term_ok = row_term <= term
        notice_ok = row_notice >= notice
        purge_ok = row_purge <= purge
        if convert and not notice_ok:
            traps += 1
        if not (term_ok and notice_ok and purge_ok):
            compliant = False
        purge_max = max(purge_max, row_purge)
        rows.append({"id": ident, "ok": term_ok and notice_ok and purge_ok, "term_ok": term_ok, "purge_ok": purge_ok})
    return {
        "expiry": expiry.isoformat(),
        "rows": rows,
        "traps": traps,
        "compliant": compliant,
        "purge_max": purge_max,
    }


SOLVERS = {
    "leg-pci-asv-quarterly-scan": _solve_asv,
    "leg-pci-cde-segmentation-audit": _solve_segment,
    "leg-pci-req10-log-ntp-audit": _solve_retention,
    "leg-pci-req8-iam-90d-audit": _solve_iam,
    "leg-pci-saq-eligibility-tree": _solve_saq,
    "leg-pct-international-timeline": _solve_pct,
    "leg-pdf-hidden-text-redaction": _solve_hidden,
    "leg-pdf-metadata-scrub-audit": _solve_metadata,
    "leg-pecr-soft-optin-audit": _solve_pecr,
    "leg-pentest-retest-closure-map": _solve_closure,
    "leg-pentest-rules-engagement": _solve_roe,
    "leg-personnel-vetting-flowdown": _solve_vetting,
    "leg-pharma-quality-agreement": _solve_pharma,
    "leg-pii-pci-passport-redact": _solve_redact,
    "leg-piia-invention-carveout": _solve_piia,
    "leg-pinpoint-quote-verifier": _solve_quote,
    "leg-placeholder-remnant-scan": _solve_placeholder,
    "leg-plant-pvp-deposit-audit": _solve_plant,
    "leg-playbook-tier-grader": _solve_playbook,
    "leg-poc-autoconvert-guard": _solve_poc,
}


def _digest(payload):
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def output_object(task_id, entity, day, result):
    payload = {"task_id": task_id, "entity": entity, "date": day, "result": result}
    return dict(payload, proof=_digest(payload))


def load_card(raw):
    if not isinstance(raw, str) or not raw.strip():
        _fail("the reply is empty")
    try:
        card = json.loads(raw)
    except ValueError:
        _fail("the reply is not valid JSON")
    if not isinstance(card, dict):
        _fail("the reply must be one JSON object")
    if set(card) != {"task_id", "lines"}:
        _fail("the card must have only task_id and lines")
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        _fail("task_id is not one of the twenty listed values")
    if not isinstance(lines, list) or not 2 <= len(lines) <= 16:
        _fail("lines must be an array of two to sixteen lines")
    if not all(isinstance(line, str) for line in lines):
        _fail("every line must be a string")
    return task_id, lines


def render(raw):
    task_id, lines = load_card(raw)
    doc = parse_brief(lines, task_id)
    result = SOLVERS[task_id](doc)
    return output_object(task_id, doc.entity, doc.date, result)


# === END ENGINE ===


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("FIX: the card could not be read")
        return 1
    try:
        obj = render(raw)
    except SkillError as exc:
        print("FIX: " + str(exc))
        return 1
    except Exception:
        print("FIX: the card cannot be rendered")
        return 1
    print(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
