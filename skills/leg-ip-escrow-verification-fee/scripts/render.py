#!/usr/bin/env python3
"""Deterministic renderer for the twenty-task legal IP and tax compliance card engine.

Reads one two-key card (task_id plus four copied brief lines), parses the brief with a
prefix-agnostic tolerant reader, dispatches on the unique key signature to one dedicated
solver, and prints one canonical compact JSON card with the answer rows and a proof digest.
Pure standard library, read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

# CORE-BEGIN
TASK_IDS = (
    "leg-ip-escrow-verification-fee",
    "leg-ip-exfiltration-repo-dlp",
    "leg-ip-exit-interview-attest",
    "leg-ip-geo-truncation-audit",
    "leg-ip-litigation-hold-repo-qa",
    "leg-ir-privilege-segregation",
    "leg-ir-tabletop-action-tracker",
    "leg-ira-info-rights-sla-cal",
    "leg-irc409a-fmv-strike-audit",
    "leg-irc83b-30day-postmark-ics",
    "leg-irs-1099b-3921-3922-tie",
    "leg-irs-990-sched-a-support",
    "leg-irs-form-5471-5472-gate",
    "leg-irs-form-8832-checkthebox",
    "leg-irs-w8ben-w9-vendor-tax-qa",
    "leg-isa-control-parity-check",
    "leg-iso-100k-exercisability",
    "leg-iso-capa-closure-tracker",
    "leg-iso13485-dhf-capa-trace",
    "leg-iso27001-2013-2022-map",
)

CUES = {
    "leg-ip-escrow-verification-fee": "escrow verification",
    "leg-ip-exfiltration-repo-dlp": "exfiltration dlp window",
    "leg-ip-exit-interview-attest": "exit interview gates",
    "leg-ip-geo-truncation-audit": "geo truncation",
    "leg-ip-litigation-hold-repo-qa": "litigation hold qa",
    "leg-ir-privilege-segregation": "privilege segregation map",
    "leg-ir-tabletop-action-tracker": "tabletop action tracker",
    "leg-ira-info-rights-sla-cal": "investor rights calendar",
    "leg-irc409a-fmv-strike-audit": "409a strike audit",
    "leg-irc83b-30day-postmark-ics": "83b postmark deadline",
    "leg-irs-1099b-3921-3922-tie": "3921 3922 tie",
    "leg-irs-990-sched-a-support": "990 public support",
    "leg-irs-form-5471-5472-gate": "5471 5472 gate",
    "leg-irs-form-8832-checkthebox": "8832 election window",
    "leg-irs-w8ben-w9-vendor-tax-qa": "w8 w9 vendor tax",
    "leg-isa-control-parity-check": "isa control parity",
    "leg-iso-100k-exercisability": "100k exercisability",
    "leg-iso-capa-closure-tracker": "capa closure tracker",
    "leg-iso13485-dhf-capa-trace": "dhf capa trace",
    "leg-iso27001-2013-2022-map": "27001 crosswalk",
}

PARAM_KEY = {
    "leg-ip-escrow-verification-fee": "Escrow",
    "leg-ip-exfiltration-repo-dlp": "Policy",
    "leg-ip-exit-interview-attest": "Exit",
    "leg-ip-geo-truncation-audit": "Geo",
    "leg-ip-litigation-hold-repo-qa": "Hold",
    "leg-ir-privilege-segregation": "Privilege",
    "leg-ir-tabletop-action-tracker": "Drill",
    "leg-ira-info-rights-sla-cal": "Ira",
    "leg-irc409a-fmv-strike-audit": "Val409a",
    "leg-irc83b-30day-postmark-ics": "Rule83b",
    "leg-irs-1099b-3921-3922-tie": "Forms",
    "leg-irs-990-sched-a-support": "Support",
    "leg-irs-form-5471-5472-gate": "Form5471",
    "leg-irs-form-8832-checkthebox": "Election",
    "leg-irs-w8ben-w9-vendor-tax-qa": "Tax",
    "leg-isa-control-parity-check": "Baseline",
    "leg-iso-100k-exercisability": "Iso",
    "leg-iso-capa-closure-tracker": "Capa",
    "leg-iso13485-dhf-capa-trace": "Trace",
    "leg-iso27001-2013-2022-map": "Map",
}

RECORD_KEY = {
    "leg-ip-escrow-verification-fee": "Deposits",
    "leg-ip-exfiltration-repo-dlp": "GitLogs",
    "leg-ip-exit-interview-attest": "Engineers",
    "leg-ip-geo-truncation-audit": "Events",
    "leg-ip-litigation-hold-repo-qa": "Repos",
    "leg-ir-privilege-segregation": "Artifacts",
    "leg-ir-tabletop-action-tracker": "Actions",
    "leg-ira-info-rights-sla-cal": "Investors",
    "leg-irc409a-fmv-strike-audit": "Grants",
    "leg-irc83b-30day-postmark-ics": "Transfers",
    "leg-irs-1099b-3921-3922-tie": "Exercises",
    "leg-irs-990-sched-a-support": "Years",
    "leg-irs-form-5471-5472-gate": "Subs",
    "leg-irs-form-8832-checkthebox": "Filings",
    "leg-irs-w8ben-w9-vendor-tax-qa": "Payees",
    "leg-isa-control-parity-check": "Controls",
    "leg-iso-100k-exercisability": "Tranches",
    "leg-iso-capa-closure-tracker": "Findings",
    "leg-iso13485-dhf-capa-trace": "Matrix",
    "leg-iso27001-2013-2022-map": "Crosswalk",
}

ZERO = Decimal(0)
ONE = Decimal(1)
CENT = Decimal("0.01")
PCT = Decimal(100)

ANGLE = re.compile(r"<[^<>\n]+>")
TASK_RE = re.compile(r"(?i)^task\s*[:=]\s*(.+)$")
ENTITY_FULL = re.compile(
    r"(?i)^entity\s*[:=]\s*(?P<name>.+?)\s*[|;]\s*(?:release\s+date|date|as\s+of)\s*[:=]?\s*(?P<day>\d{4}-\d{2}-\d{2})$"
)
ENTITY_BARE = re.compile(
    r"(?i)^(?P<name>[^|;]+?)\s*[|;]\s*(?:release\s+date|date|as\s+of)?\s*[:=]?\s*(?P<day>\d{4}-\d{2}-\d{2})$"
)
ENTITY_ONLY = re.compile(r"(?i)^entity\s*[:=]\s*(?P<name>.+)$")
DATE_ONLY = re.compile(r"(?i)^(?:release\s+date|date|as\s+of)\s*[:=]\s*(?P<day>\d{4}-\d{2}-\d{2})$")
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]{0,30}?)\s*[:=]\s*(.+)$")
BULLET_RE = re.compile(r"^(?:-[ \t]+|\*[ \t]+|\+[ \t]+|\u2022[ \t]+)")
KV_START_RE = re.compile(r"^[A-Za-z0-9_.-]+=")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
SKIP_LABELS = {"task", "task id", "task_id"}
DATE_LABELS = {"date", "release date", "as of"}


class CardError(Exception):
    """A card that cannot be rendered from its own lines."""


class Misroute(CardError):
    """The copied key signature belongs to a different task."""


def _fail(message):
    raise CardError(message)


def _norm(text):
    return re.sub(r"[^a-z0-9]+", "", str(text).lower())


_PARAM_OWNER = {_norm(key): tid for tid, key in PARAM_KEY.items()}
_RECORD_OWNER = {_norm(key): tid for tid, key in RECORD_KEY.items()}
_CUE_OWNER = {_norm(cue): tid for tid, cue in CUES.items()}


def _dec(raw, label):
    if raw is None:
        _fail("missing " + label)
    text = str(raw).replace(",", "").replace("$", "").replace("%", "").strip()
    match = NUMBER_RE.search(text)
    if match is None:
        _fail("bad " + label)
    try:
        return Decimal(match.group(0))
    except Exception:
        _fail("bad " + label)


def _int(raw, label):
    value = _dec(raw, label)
    if value != value.to_integral_value():
        _fail(label + " must be whole")
    return int(value)


def _num(value, places):
    step = Decimal(1).scaleb(-places)
    return str(Decimal(value).quantize(step, rounding=ROUND_HALF_UP))


def _money(value):
    return _num(value, 2)


def _flag(raw, label):
    text = str(raw).strip().lower()
    if text in ("yes", "y", "true", "t", "1"):
        return True
    if text in ("no", "n", "false", "f", "0"):
        return False
    _fail("bad yes or no value for " + label)


def _iso(raw, label):
    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError:
        _fail("bad date for " + label)


def _strip_bullet(line):
    text = line.strip()
    while True:
        match = BULLET_RE.match(text)
        if match is None:
            return text
        text = text[match.end() :].strip()


def _owner(label):
    key = _norm(label)
    if key in _PARAM_OWNER:
        return "param", _PARAM_OWNER[key]
    if key in _RECORD_OWNER:
        return "record", _RECORD_OWNER[key]
    return None


def _pair_body(body):
    out = {}
    for chunk in body.split(";"):
        piece = chunk.strip()
        if not piece:
            continue
        if "=" not in piece:
            _fail("a params line needs key=value pairs")
        key, value = piece.split("=", 1)
        key = key.strip().lower()
        value = value.strip()
        if not key or not value or key in out:
            _fail("a params line needs one filled value per key")
        out[key] = value
    if not out:
        _fail("the params line is empty")
    return out


def _row_body(body):
    rows = []
    seen = set()
    for chunk in body.split(";"):
        piece = chunk.strip()
        if not piece:
            continue
        fields = [field.strip() for field in piece.split("|")]
        if len(fields) < 2 or any(field == "" for field in fields):
            _fail("every records row needs filled pipe fields")
        if fields[0] in seen:
            _fail("every records row needs a unique id")
        seen.add(fields[0])
        rows.append(fields)
    if not rows:
        _fail("the records line is empty")
    return rows


class Doc:
    __slots__ = ("entity", "date", "task", "params", "rows", "cue")

    def __init__(self, entity, day, task, params, rows, cue):
        self.entity = entity
        self.date = day
        self.task = task
        self.params = params
        self.rows = rows
        self.cue = cue

    def p(self, key):
        if key not in self.params:
            _fail("missing " + key)
        return self.params[key]

    def ids(self):
        return ",".join(row[0] for row in self.rows)


def _flatten(lines):
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list) or not 1 <= len(lines) <= 40:
        _fail("lines must be a list of one to forty strings")
    flat = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail("every line must be a string")
        for part in raw.splitlines():
            text = _strip_bullet(part)
            if not text:
                continue
            if ANGLE.search(text):
                _fail("angle-bracket placeholders are not allowed")
            flat.append(text)
    if not flat:
        _fail("the card is empty")
    return flat


def _stitch(flat):
    stitched = []
    for entry in flat:
        if not stitched:
            stitched.append(entry)
            continue
        previous = stitched[-1].rstrip()
        wrapped = entry[0] in ";,"
        if not wrapped and previous[-1:] in ";,":
            if KV_START_RE.match(entry) is not None:
                wrapped = True
            elif "|" in entry and ":" not in entry:
                wrapped = True
        if wrapped:
            stitched[-1] = previous + " " + entry
        else:
            stitched.append(entry)
    return stitched


def _split_entries(stitched):
    cue = ""
    entity = ""
    day = ""
    keyed = []
    spares = []
    for entry in stitched:
        if entry.startswith("#"):
            continue
        task_match = TASK_RE.match(entry)
        if task_match is not None:
            cue = task_match.group(1).strip()
            continue
        full = ENTITY_FULL.match(entry)
        if full is not None:
            entity = full.group("name").strip()
            day = full.group("day")
            continue
        date_only = DATE_ONLY.match(entry)
        if date_only is not None:
            day = date_only.group("day")
            continue
        bare = ENTITY_BARE.match(entry)
        if bare is not None:
            entity = bare.group("name").strip()
            prefix = re.match(r"(?i)^entity\s*[:=]\s*(.+)$", entity)
            if prefix is not None:
                entity = prefix.group(1).strip()
            day = bare.group("day")
            continue
        entity_only = ENTITY_ONLY.match(entry)
        if entity_only is not None:
            entity = entity_only.group("name").strip()
            continue
        if ":" not in entry and "=" not in entry and "|" not in entry:
            if _norm(entry) in _CUE_OWNER:
                cue = entry
            elif entry in TASK_IDS:
                cue = entry
            continue
        key_match = KEY_RE.match(entry)
        if key_match is not None:
            label = key_match.group(1).strip()
            body = key_match.group(2).strip()
            if _norm(label) in SKIP_LABELS:
                continue
            owner = _owner(label)
            if owner is not None:
                keyed.append((owner[0], owner[1], body))
                continue
            if "=" in body or "|" in body:
                spares.append(entry)
            continue
        if "=" in entry or "|" in entry:
            spares.append(entry)
    return cue, entity, day, keyed, spares


def parse_brief(lines, task_id=None):
    cue, entity, day, keyed, spares = _split_entries(_stitch(_flatten(lines)))
    if not entity or not day:
        _fail("the entity and date header is missing")
    if "|" in entity:
        _fail("the entity name is malformed")
    _iso(day, "date")
    cue_text = cue.strip()
    cue_owner = None
    if cue_text:
        cue_owner = _CUE_OWNER.get(_norm(cue_text))
        if cue_owner is None and cue_text in TASK_IDS:
            cue_owner = cue_text
    owners = []
    for kind, owner, body in keyed:
        if owner not in owners:
            owners.append(owner)
    if task_id is not None and task_id not in TASK_IDS:
        _fail("task_id is not one of the twenty supported ids")
    if task_id is not None:
        for owner in owners:
            if owner != task_id:
                raise Misroute("set task_id to " + owner)
        if cue_owner is not None and cue_owner != task_id:
            raise Misroute("set task_id to " + cue_owner)
        active = task_id
    elif cue_owner is not None:
        active = cue_owner
        for owner in owners:
            if owner != active:
                raise Misroute("set task_id to " + owner)
    elif len(owners) == 1:
        active = owners[0]
    else:
        _fail("the brief does not name a supported task")
    params_body = None
    record_bodies = []
    for kind, owner, body in keyed:
        if owner != active:
            continue
        if kind == "param" and params_body is None:
            params_body = body
        elif kind == "record":
            record_bodies.append(body)
    spare = list(spares)
    if params_body is None:
        found = [item for item in spare if "=" in item and "|" not in item]
        if len(found) == 1:
            params_body = found[0]
            spare.remove(found[0])
    if not record_bodies:
        found = [item for item in spare if "|" in item]
        if len(found) == 1:
            record_bodies = [found[0]]
    if params_body is None:
        _fail("the params line is missing")
    if not record_bodies:
        _fail("the records line is missing")
    params = _pair_body(params_body)
    rows = []
    for body in record_bodies:
        rows.extend(_row_body(body))
    if not rows:
        _fail("the records line is empty")
    return Doc(entity, day, active, params, rows, cue_text)


def _recs(doc, width):
    for row in doc.rows:
        if len(row) != width:
            _fail("a records row has the wrong number of fields")
    return doc.rows


def _v4_bad(text, bits):
    parts = str(text).strip().split(".")
    if len(parts) != 4:
        _fail("bad IPv4 value")
    value = 0
    for part in parts:
        if not part.isdigit():
            _fail("bad IPv4 value")
        octet = int(part)
        if octet > 255:
            _fail("bad IPv4 value")
        value = (value << 8) | octet
    host = 32 - bits
    return (value & ((1 << host) - 1)) != 0


def _v6_bad(text, bits):
    raw = str(text).strip().lower()
    if raw.count("::") > 1:
        _fail("bad IPv6 value")
    if "::" in raw:
        left, right = raw.split("::")
        head = [part for part in left.split(":") if part]
        tail = [part for part in right.split(":") if part]
        gaps = 8 - len(head) - len(tail)
        if gaps < 1:
            _fail("bad IPv6 value")
        groups = head + ["0"] * gaps + tail
    else:
        groups = raw.split(":")
    if len(groups) != 8:
        _fail("bad IPv6 value")
    words = []
    for group in groups:
        if not group or len(group) > 4:
            _fail("bad IPv6 value")
        try:
            words.append(int(group, 16))
        except ValueError:
            _fail("bad IPv6 value")
    host = 128 - bits
    index = 7
    while host > 0:
        take = 16 if host >= 16 else host
        mask = (1 << take) - 1
        if words[index] & mask:
            return True
        host -= take
        index -= 1
    return False


def _months_between(start, end):
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return months


def _solve_escrow(doc):
    cadence = _int(doc.p("cadence"), "cadence")
    grace = _int(doc.p("grace"), "grace")
    party = doc.p("party").strip().lower()
    vd = _int(doc.p("vd"), "vd")
    if cadence <= 0 or grace < 0 or vd < 0 or party not in ("escrow", "seller", "buyer"):
        _fail("bad escrow policy")
    total = 0
    within = 0
    late = 0
    overdue = 0
    rows = _recs(doc, 4)
    for index, row in enumerate(rows):
        offset = _int(row[1], "deposit")
        amount = _int(row[2], "deposit")
        verified = _int(row[3], "deposit")
        if offset < 0 or amount <= 0 or verified < offset:
            _fail("bad deposit row")
        if offset - index * cadence <= grace:
            within += 1
        else:
            late += 1
        if verified - offset > vd:
            overdue += 1
        total += amount
    fee = Decimal(total) * Decimal("1.5") / PCT
    fee_to_escrow = _money(fee) if party == "escrow" else "0.00"
    verdict = "PASS" if late == 0 and party == "escrow" and overdue == 0 else "FAIL"
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("deposits", str(len(rows))),
        ("within_n", str(within)),
        ("late_n", str(late)),
        ("total", str(total)),
        ("fee", fee_to_escrow),
        ("fee_party", party),
        ("overdue", str(overdue)),
        ("verdict", verdict),
        ("ids", doc.ids()),
    ]


def _solve_dlp(doc):
    window = _int(doc.p("window"), "window")
    bulk = _int(doc.p("bulk"), "bulk")
    key_allow = _int(doc.p("keys"), "keys")
    if window <= 0 or bulk <= 0 or key_allow < 0:
        _fail("bad dlp policy")
    hits = 0
    bulk_n = 0
    keys = 0
    risky = 0
    rows = _recs(doc, 5)
    for row in rows:
        kind = row[1].strip().lower()
        when = _int(row[2], "event")
        size = _int(row[3], "event")
        personal = _flag(row[4], "event")
        if kind not in ("clone", "zip", "archive", "key") or when < 0 or size < 0:
            _fail("bad event row")
        in_window = when <= window
        is_bulk = kind in ("clone", "zip", "archive") and size >= bulk
        is_key = kind == "key" and personal and key_allow == 0
        hits += 1 if in_window else 0
        bulk_n += 1 if is_bulk else 0
        keys += 1 if is_key else 0
        if in_window and (is_bulk or is_key):
            risky += 1
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("events", str(len(rows))),
        ("window_hits", str(hits)),
        ("bulk", str(bulk_n)),
        ("keys", str(keys)),
        ("risky", str(risky)),
        ("verdict", "PASS" if risky == 0 else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_exit(doc):
    need = {
        "sig": _flag(doc.p("sig"), "sig"),
        "wipe": _flag(doc.p("wipe"), "wipe"),
        "key": _flag(doc.p("key"), "key"),
    }
    rows = _recs(doc, 4)
    cleared = 0
    missing = {"sig": 0, "wipe": 0, "key": 0}
    for row in rows:
        flags = {
            "sig": _flag(row[1], "engineer"),
            "wipe": _flag(row[2], "engineer"),
            "key": _flag(row[3], "engineer"),
        }
        ok = True
        for name in ("sig", "wipe", "key"):
            if need[name] and not flags[name]:
                missing[name] += 1
                ok = False
        if ok:
            cleared += 1
    held = len(rows) - cleared
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("engineers", str(len(rows))),
        ("cleared", str(cleared)),
        ("held", str(held)),
        ("sig_missing", str(missing["sig"])),
        ("wipe_missing", str(missing["wipe"])),
        ("key_missing", str(missing["key"])),
        ("verdict", "PASS" if held == 0 else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_geo(doc):
    v4_bits = _int(doc.p("v4"), "v4")
    v6_bits = _int(doc.p("v6"), "v6")
    dp = _int(doc.p("dp"), "dp")
    if not 0 <= v4_bits <= 32 or not 0 <= v6_bits <= 128 or dp < 0:
        _fail("bad geo policy")
    v4_bad = 0
    v6_bad = 0
    gps_bad = 0
    rows = _recs(doc, 4)
    for row in rows:
        if _v4_bad(row[1], v4_bits):
            v4_bad += 1
        if _v6_bad(row[2], v6_bits):
            v6_bad += 1
        pair = row[3].split(",")
        if len(pair) != 2:
            _fail("bad gps pair")
        step = Decimal(1).scaleb(-dp)
        for raw in pair:
            value = _dec(raw, "gps")
            if value != value.quantize(step, rounding=ROUND_HALF_UP):
                gps_bad += 1
    ok = v4_bad == 0 and v6_bad == 0 and gps_bad == 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("events", str(len(rows))),
        ("v4_bad", str(v4_bad)),
        ("v6_bad", str(v6_bad)),
        ("gps_bad", str(gps_bad)),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_hold(doc):
    need = {
        "del": _flag(doc.p("del"), "del"),
        "force": _flag(doc.p("force"), "force"),
        "reflog": _flag(doc.p("reflog"), "reflog"),
    }
    rows = _recs(doc, 5)
    gaps = {"del": 0, "force": 0, "reflog": 0}
    compliant = 0
    for row in rows:
        flags = {
            "del": _flag(row[2], "repo"),
            "force": _flag(row[3], "repo"),
            "reflog": _flag(row[4], "repo"),
        }
        good = True
        for name in ("del", "force", "reflog"):
            if need[name] and not flags[name]:
                gaps[name] += 1
                good = False
        if good:
            compliant += 1
    total_gaps = gaps["del"] + gaps["force"] + gaps["reflog"]
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("repos", str(len(rows))),
        ("compliant", str(compliant)),
        ("gaps", str(total_gaps)),
        ("delete_gaps", str(gaps["del"])),
        ("force_gaps", str(gaps["force"])),
        ("reflog_gaps", str(gaps["reflog"])),
        ("verdict", "PASS" if total_gaps == 0 else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_privilege(doc):
    counsel_need = _flag(doc.p("counsel"), "counsel")
    external_need = _flag(doc.p("external"), "external")
    rows = _recs(doc, 4)
    privileged = 0
    operational = 0
    mixed = 0
    outside = 0
    for row in rows:
        counsel = _flag(row[1], "artifact")
        external = _flag(row[2], "artifact")
        routine = _flag(row[3], "artifact")
        if counsel and external and not routine:
            privileged += 1
        elif routine and not (counsel and external):
            operational += 1
        elif counsel and external and routine:
            mixed += 1
        else:
            outside += 1
    ok = mixed == 0 and (not counsel_need or privileged > 0) and (not external_need or privileged > 0)
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("artifacts", str(len(rows))),
        ("privileged", str(privileged)),
        ("operational", str(operational)),
        ("mixed", str(mixed)),
        ("outside", str(outside)),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_tabletop(doc):
    start = _iso(doc.date, "date") + timedelta(days=_int(doc.p("date"), "date"))
    exec_ok = _flag(doc.p("exec"), "exec")
    legal_ok = _flag(doc.p("legal"), "legal")
    pr_ok = _flag(doc.p("pr"), "pr")
    days_since = (date.fromisoformat(doc.date) - start).days
    rows = _recs(doc, 4)
    open_n = 0
    late = 0
    for row in rows:
        priority = row[1].strip().upper()
        due = _int(row[2], "action")
        closed = row[3].strip().lower()
        if priority not in ("P0", "P1", "P2"):
            _fail("bad action priority")
        if closed == "none":
            open_n += 1
            late += 1
            continue
        done = _int(closed, "action")
        if done > due:
            late += 1
    within = 0 <= days_since <= 365
    roles = 1 if (exec_ok and legal_ok and pr_ok) else 0
    ok = within and roles == 1 and late == 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("days_since", str(days_since)),
        ("within_year", "yes" if within else "no"),
        ("roles_ok", "yes" if roles else "no"),
        ("actions", str(len(rows))),
        ("open_n", str(open_n)),
        ("late_n", str(late)),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_ira(doc):
    threshold = _dec(doc.p("threshold"), "threshold")
    q_days = _int(doc.p("q"), "q")
    a_major = _int(doc.p("am"), "am")
    a_minor = _int(doc.p("an"), "an")
    budget_days = _int(doc.p("bd"), "bd")
    base = date.fromisoformat(doc.date)
    rows = _recs(doc, 4)
    major = 0
    minor = 0
    first_q = []
    first_a = []
    last_a = []
    budget = []
    for row in rows:
        pct = _dec(row[2], "investor")
        end = base + timedelta(days=_int(row[3], "investor"))
        if pct < 0:
            _fail("bad investor percent")
        is_major = pct >= threshold
        major += 1 if is_major else 0
        minor += 0 if is_major else 1
        first_q.append(end + timedelta(days=q_days))
        annual = end + timedelta(days=a_major if is_major else a_minor)
        first_a.append(annual)
        last_a.append(annual)
        budget.append(end + timedelta(days=budget_days))
    ok = major + minor == len(rows) and len(rows) > 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("investors", str(len(rows))),
        ("major_n", str(major)),
        ("minor_n", str(minor)),
        ("first_q", min(first_q).isoformat()),
        ("first_a", min(first_a).isoformat()),
        ("last_a", max(last_a).isoformat()),
        ("budget", min(budget).isoformat()),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_409a(doc):
    fmv = _dec(doc.p("fmv"), "fmv")
    val_offset = _int(doc.p("vd"), "vd")
    months = _int(doc.p("months"), "months")
    term_offset = _int(doc.p("term"), "term")
    asof = date.fromisoformat(doc.date)
    val_date = asof + timedelta(days=val_offset)
    age = (asof - val_date).days
    val_ok = 0 <= age <= months * 30
    rows = _recs(doc, 4)
    below = 0
    stale = 0
    for row in rows:
        kind = row[1].strip().upper()
        strike = _dec(row[2], "grant")
        grant_offset = _int(row[3], "grant")
        if kind not in ("ISO", "NSO") or strike < 0:
            _fail("bad grant row")
        if strike < fmv:
            below += 1
        if grant_offset > term_offset:
            stale += 1
    ok = below == 0 and stale == 0 and val_ok and fmv > 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("grants", str(len(rows))),
        ("below_fmv", str(below)),
        ("stale", str(stale)),
        ("val_age_days", str(age)),
        ("val_ok", "yes" if val_ok else "no"),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_83b(doc):
    days = _int(doc.p("days"), "days")
    holidays = set()
    for token in doc.p("hol").split("|"):
        piece = token.strip()
        if piece:
            holidays.add(_iso(piece, "hol"))
    base = date.fromisoformat(doc.date)
    rows = _recs(doc, 4)
    late = 0
    proof_missing = 0
    cutoffs = []
    for row in rows:
        transfer = base + timedelta(days=_int(row[1], "transfer"))
        mailed = base + timedelta(days=_int(row[2], "transfer"))
        cutoff = transfer + timedelta(days=days)
        while cutoff.weekday() >= 5 or cutoff in holidays:
            cutoff += timedelta(days=1)
        cutoffs.append(cutoff)
        if mailed > cutoff:
            late += 1
        if not _flag(row[3], "transfer"):
            proof_missing += 1
    ok = late == 0 and proof_missing == 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("grants", str(len(rows))),
        ("last_cutoff", max(cutoffs).isoformat()),
        ("late", str(late)),
        ("proof_missing", str(proof_missing)),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_3921(doc):
    strike = _dec(doc.p("strike"), "strike")
    base = date.fromisoformat(doc.date)
    rows = _recs(doc, 7)
    form_bad = 0
    fmv_bad = 0
    share_gap = 0
    late = 0
    for row in rows:
        form = row[1].strip()
        year = _int(row[2], "exercise")
        fmv = _dec(row[3], "exercise")
        shares = _int(row[4], "exercise")
        ledger = _int(row[5], "exercise")
        filed = base + timedelta(days=_int(row[6], "exercise"))
        if not 2000 <= year <= 2100 or shares <= 0 or ledger < 0:
            _fail("bad exercise row")
        if form not in ("3921", "3922"):
            form_bad += 1
        if fmv < strike or fmv < 0:
            fmv_bad += 1
        if shares != ledger:
            share_gap += 1
        due = date(year + 1, 2, 28)
        if filed > due:
            late += 1
    ok = form_bad == 0 and fmv_bad == 0 and share_gap == 0 and late == 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("rows", str(len(rows))),
        ("form_bad", str(form_bad)),
        ("fmv_bad", str(fmv_bad)),
        ("share_gap", str(share_gap)),
        ("late", str(late)),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_990(doc):
    pct = _dec(doc.p("pct"), "pct")
    facts = _dec(doc.p("facts"), "facts")
    cap = _dec(doc.p("cap"), "cap")
    facts_ok = _flag(doc.p("ok"), "ok")
    rows = _recs(doc, 4)
    gifts = 0
    support = 0
    for row in rows:
        donors = _int(row[1], "year")
        gift = _int(row[2], "year")
        total = _int(row[3], "year")
        if donors <= 0 or gift < 0 or total <= 0:
            _fail("bad year row")
        gifts += gift
        support += total
    cap_each = Decimal(support) * cap / PCT
    excess = ZERO
    for row in rows:
        donors = Decimal(_int(row[1], "year"))
        gift = Decimal(_int(row[2], "year"))
        excess += donors * max(ZERO, gift / donors - cap_each)
    public = Decimal(gifts) - excess
    ratio = public * PCT / Decimal(support)
    if ratio >= pct:
        tier = "33"
    elif ratio >= facts and facts_ok:
        tier = "10"
    else:
        tier = "FAIL"
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("years", str(len(rows))),
        ("gifts", str(gifts)),
        ("support", str(support)),
        ("excess", _num(excess, 2)),
        ("ratio", _num(ratio, 2)),
        ("tier", tier),
        ("verdict", "PASS" if tier != "FAIL" else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_5471(doc):
    us = _dec(doc.p("us"), "us")
    control = _dec(doc.p("ctl"), "ctl")
    foreign = _dec(doc.p("frn"), "frn")
    pen = _int(doc.p("pen"), "pen")
    rows = _recs(doc, 4)
    cat1 = 0
    cat4 = 0
    f5472 = 0
    risk = 0
    for row in rows:
        pct = _dec(row[1], "sub")
        foreign_pct = _dec(row[2], "sub")
        txn = _int(row[3], "sub")
        if pct < 0 or foreign_pct < 0 or txn < 0:
            _fail("bad subsidiary row")
        if pct >= control:
            cat4 += 1
        elif pct >= us:
            cat1 += 1
        if foreign_pct >= foreign and txn > 0:
            f5472 += 1
            if txn >= pen:
                risk += 1
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("subs", str(len(rows))),
        ("cat1", str(cat1)),
        ("cat4", str(cat4)),
        ("f5472", str(f5472)),
        ("penalty_risk", str(risk)),
        ("verdict", "PASS" if risk == 0 else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_8832(doc):
    prior = _int(doc.p("prior"), "prior")
    post = _int(doc.p("post"), "post")
    lock = _int(doc.p("lock"), "lock")
    base = date.fromisoformat(doc.date)
    rows = _recs(doc, 4)
    window_bad = 0
    lock_bad = 0
    span = []
    for row in rows:
        effective = base + timedelta(days=_int(row[1], "election"))
        filed = base + timedelta(days=_int(row[2], "election"))
        days_before = (filed - effective).days
        span.append(days_before)
        if days_before > prior or days_before < -post:
            window_bad += 1
        prior_text = row[3].strip().lower()
        if prior_text != "none":
            prior_date = _iso(row[3], "election")
            if _months_between(prior_date, filed) < lock:
                lock_bad += 1
    ok = window_bad == 0 and lock_bad == 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("elections", str(len(rows))),
        ("window_bad", str(window_bad)),
        ("lock_bad", str(lock_bad)),
        ("min_days", str(min(span))),
        ("max_days", str(max(span))),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_w8(doc):
    dom = _int(doc.p("dom"), "dom")
    frn = _int(doc.p("frn"), "frn")
    years = _int(doc.p("yrs"), "yrs")
    base = date.fromisoformat(doc.date)
    rows = _recs(doc, 5)
    invalid = 0
    expired = 0
    rate_bad = 0
    withhold = 0
    for row in rows:
        form = row[1].strip().upper()
        tin = row[2].strip()
        signed = _int(row[3], "payee")
        rate = _int(row[4], "payee")
        if form not in ("W9", "W8BEN", "W8BENE"):
            _fail("bad payee form")
        if form == "W9":
            valid = len(tin) == 9 and tin.isdigit()
        else:
            valid = len(tin) >= 12 and tin.isalnum()
        if not valid:
            invalid += 1
        if form in ("W8BEN", "W8BENE"):
            if base > date(signed + years, 12, 31):
                expired += 1
            expected = frn
        else:
            expected = dom
        if rate not in (0, dom, frn) or (rate != 0 and rate != expected):
            rate_bad += 1
        if rate in (dom, frn):
            withhold += 1
    ok = invalid == 0 and expired == 0 and rate_bad == 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("payees", str(len(rows))),
        ("invalid_tin", str(invalid)),
        ("expired", str(expired)),
        ("rate_bad", str(rate_bad)),
        ("withhold_n", str(withhold)),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_isa(doc):
    base = {
        "aes": _dec(doc.p("aes"), "aes"),
        "tls": _dec(doc.p("tls"), "tls"),
        "mfa": _flag(doc.p("mfa"), "mfa"),
    }
    pentest = _flag(doc.p("pt"), "pt")
    logs = _flag(doc.p("logs"), "logs")
    rows = _recs(doc, 4)
    below = 0
    off = 0
    seen = set()
    for row in rows:
        control = row[1].strip().lower()
        value = _dec(row[2], "control")
        present = _flag(row[3], "control")
        if control not in ("aes", "tls", "mfa") or control in seen:
            _fail("bad control row")
        seen.add(control)
        if control == "mfa":
            if base[control] and not present:
                off += 1
        elif value < base[control]:
            below += 1
    missing = sum(1 for name in ("aes", "tls", "mfa") if name not in seen)
    off += 0 if pentest else 1
    off += 0 if logs else 1
    gaps = missing + below + off
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("controls", str(len(rows))),
        ("gaps", str(gaps)),
        ("missing", str(missing)),
        ("below", str(below)),
        ("off", str(off)),
        ("verdict", "PASS" if gaps == 0 else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_100k(doc):
    cap = _int(doc.p("cap"), "cap") * 1000
    fmv = _dec(doc.p("fmv"), "fmv")
    if cap <= 0 or fmv <= 0:
        _fail("bad iso cap")
    rows = _recs(doc, 3)
    per_year = {}
    for row in rows:
        year = _int(row[1], "tranche")
        shares = _int(row[2], "tranche") * 1000
        if shares < 0 or not 2000 <= year <= 2100:
            _fail("bad tranche row")
        per_year[year] = per_year.get(year, 0) + shares
    allowed = int(Decimal(cap) / fmv)
    iso_total = 0
    nso_total = 0
    worst = None
    worst_value = 0
    for year in sorted(per_year):
        shares = per_year[year]
        iso = min(shares, allowed)
        nso = shares - iso
        iso_total += iso
        nso_total += nso
        excess = max(0, int(Decimal(shares) * fmv) - cap)
        if excess >= worst_value:
            worst_value = excess
            worst = year
    ok = nso_total == 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("tranches", str(len(rows))),
        ("iso_shares", str(iso_total)),
        ("nso_shares", str(nso_total)),
        ("years", str(len(per_year))),
        ("worst_year", str(worst)),
        ("excess_value", str(worst_value)),
        ("verdict", "PASS" if ok else "SPLIT"),
        ("ids", doc.ids()),
    ]


def _solve_capa(doc):
    sla = _int(doc.p("sla"), "sla")
    rows = _recs(doc, 7)
    major = 0
    minor = 0
    missing_root = 0
    missing_owner = 0
    late = 0
    unverified = 0
    for row in rows:
        grade = row[1].strip().lower()
        found = _int(row[2], "finding")
        closed = _int(row[3], "finding")
        has_root = _flag(row[4], "finding")
        has_owner = _flag(row[5], "finding")
        verified = _flag(row[6], "finding")
        if grade not in ("major", "minor"):
            _fail("bad finding grade")
        if grade == "major":
            major += 1
        else:
            minor += 1
        missing_root += 0 if has_root else 1
        missing_owner += 0 if has_owner else 1
        if closed < 0 or closed > found + sla:
            late += 1
        unverified += 0 if verified else 1
    ok = missing_root == 0 and missing_owner == 0 and late == 0 and unverified == 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("findings", str(len(rows))),
        ("major", str(major)),
        ("minor", str(minor)),
        ("missing_root", str(missing_root)),
        ("missing_owner", str(missing_owner)),
        ("late", str(late)),
        ("unverified", str(unverified)),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_dhf(doc):
    needs = _int(doc.p("needs"), "needs")
    inputs = _int(doc.p("inputs"), "inputs")
    protocols = _int(doc.p("protocols"), "protocols")
    rows = _recs(doc, 4)
    need_set = set()
    input_set = set()
    protocol_set = set()
    dup = 0
    ineffective = 0
    for row in rows:
        need, inp, proto = row[0].strip(), row[1].strip(), row[2].strip()
        for value, pool in ((need, need_set), (inp, input_set), (proto, protocol_set)):
            if value in pool:
                dup += 1
            pool.add(value)
        if not _flag(row[3], "matrix"):
            ineffective += 1
    gaps = max(0, needs - len(need_set)) + max(0, inputs - len(input_set)) + max(0, protocols - len(protocol_set))
    ok = gaps == 0 and dup == 0 and ineffective == 0
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("rows", str(len(rows))),
        ("needs", str(len(need_set))),
        ("inputs", str(len(input_set))),
        ("protocols", str(len(protocol_set))),
        ("gaps", str(gaps)),
        ("dup", str(dup)),
        ("ineffective", str(ineffective)),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


def _solve_27001(doc):
    themes = _int(doc.p("themes"), "themes")
    rows = _recs(doc, 3)
    prefix = {"org": "5", "people": "6", "phys": "7", "tech": "8"}
    seen = set()
    bad = 0
    counts = {"org": 0, "people": 0, "phys": 0, "tech": 0}
    for row in rows:
        theme = row[1].strip().lower()
        target = row[2].strip()
        if theme not in prefix:
            bad += 1
            continue
        seen.add(theme)
        counts[theme] += 1
        head = target.split(".", 1)[0]
        if not re.match(r"^\d+\.\d+$", target) or head != prefix[theme]:
            bad += 1
    ok = bad == 0 and len(seen) >= themes
    return [
        ("entity", doc.entity),
        ("date", doc.date),
        ("controls", str(len(rows))),
        ("themes_n", str(len(seen))),
        ("org", str(counts["org"])),
        ("people", str(counts["people"])),
        ("phys", str(counts["phys"])),
        ("tech", str(counts["tech"])),
        ("bad_target", str(bad)),
        ("verdict", "PASS" if ok else "FAIL"),
        ("ids", doc.ids()),
    ]


SOLVERS = {
    "leg-ip-escrow-verification-fee": _solve_escrow,
    "leg-ip-exfiltration-repo-dlp": _solve_dlp,
    "leg-ip-exit-interview-attest": _solve_exit,
    "leg-ip-geo-truncation-audit": _solve_geo,
    "leg-ip-litigation-hold-repo-qa": _solve_hold,
    "leg-ir-privilege-segregation": _solve_privilege,
    "leg-ir-tabletop-action-tracker": _solve_tabletop,
    "leg-ira-info-rights-sla-cal": _solve_ira,
    "leg-irc409a-fmv-strike-audit": _solve_409a,
    "leg-irc83b-30day-postmark-ics": _solve_83b,
    "leg-irs-1099b-3921-3922-tie": _solve_3921,
    "leg-irs-990-sched-a-support": _solve_990,
    "leg-irs-form-5471-5472-gate": _solve_5471,
    "leg-irs-form-8832-checkthebox": _solve_8832,
    "leg-irs-w8ben-w9-vendor-tax-qa": _solve_w8,
    "leg-isa-control-parity-check": _solve_isa,
    "leg-iso-100k-exercisability": _solve_100k,
    "leg-iso-capa-closure-tracker": _solve_capa,
    "leg-iso13485-dhf-capa-trace": _solve_dhf,
    "leg-iso27001-2013-2022-map": _solve_27001,
}


def proof_of(task_id, lines):
    canonical = json.dumps({"lines": list(lines), "task_id": task_id}, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()[:16]


def answer_of(doc):
    pairs = SOLVERS[doc.task](doc)
    lines = [label + ": " + value for label, value in pairs]
    return {"task_id": doc.task, "lines": lines, "proof": proof_of(doc.task, lines)}


def render(raw):
    if not isinstance(raw, str) or not raw.strip():
        _fail("the card is empty")
    try:
        card = json.loads(raw)
    except ValueError:
        _fail("the card is not valid JSON")
    if not isinstance(card, dict):
        _fail("the card must be one JSON object")
    if set(card) != {"task_id", "lines"}:
        _fail("the card must have exactly task_id and lines")
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        _fail("task_id is not one of the twenty supported ids")
    if not isinstance(lines, list) or not 1 <= len(lines) <= 40:
        _fail("lines must be a list of one to forty strings")
    doc = parse_brief(lines, task_id)
    return json.dumps(answer_of(doc), ensure_ascii=True, sort_keys=True, separators=(",", ":"))
# CORE-END


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("FIX: the card file could not be read")
        return 1
    try:
        output = render(raw)
    except Misroute as exc:
        print("FIX: " + str(exc))
        return 1
    except CardError as exc:
        print("FIX: " + str(exc))
        return 1
    except Exception:
        print("FIX: the card cannot be rendered")
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
