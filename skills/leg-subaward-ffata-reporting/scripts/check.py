#!/usr/bin/env python3
"""Two-layer checker for the twenty-task legal and compliance card engine.

Runtime: reads only the brief and recomputes the whole result with the same Decimal rules,
then compares every copied header, record identifier and amount plus the proof digest.
Grade: reruns runtime and applies one dedicated per-task grader that checks the exact
tie-out and domain invariants against the expected card. Pure standard library, read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from calendar import monthrange
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

TASK_IDS = (
    "leg-subaward-ffata-reporting",
    "leg-subcontracting-flowdown",
    "leg-subcontractor-isa-flowdown",
    "leg-subpoena-cloud-tenant-audit",
    "leg-subpoena-request-matrix",
    "leg-subprocessor-list-diff",
    "leg-subsidiary-bank-sig-rbac",
    "leg-sunshine-open-meetings-chk",
    "leg-supercap-carveout-extract",
    "leg-supply-modern-slavery-check",
    "leg-support-access-pam-check",
    "leg-support-tier-eol-extract",
    "leg-survival-clause-audit",
    "leg-take-or-pay-trueup",
    "leg-talent-release-rights-qa",
    "leg-tar-elusion-binomial-calc",
    "leg-tax-court-90day-petition",
    "leg-tax-lien-redemption-calc",
    "leg-tax-withholding-grossup",
    "leg-tcf-gpp-string-decode",
)

CUE = {
    "leg-subaward-ffata-reporting": "subaward ffata filing",
    "leg-subcontracting-flowdown": "subcontract consent flowdown",
    "leg-subcontractor-isa-flowdown": "fourth party parity",
    "leg-subpoena-cloud-tenant-audit": "ediscovery export parity",
    "leg-subpoena-request-matrix": "request bates matrix",
    "leg-subprocessor-list-diff": "subprocessor notice diff",
    "leg-subsidiary-bank-sig-rbac": "bank signer parity",
    "leg-sunshine-open-meetings-chk": "sunshine agenda audit",
    "leg-supercap-carveout-extract": "liability cap carveout",
    "leg-supply-modern-slavery-check": "forced labor audit",
    "leg-support-access-pam-check": "pam consent gate",
    "leg-support-tier-eol-extract": "support sla eol",
    "leg-survival-clause-audit": "survival section audit",
    "leg-take-or-pay-trueup": "take or pay trueup",
    "leg-talent-release-rights-qa": "talent likeness release",
    "leg-tar-elusion-binomial-calc": "tar elusion bound",
    "leg-tax-court-90day-petition": "tax court petition",
    "leg-tax-lien-redemption-calc": "tax lien redemption",
    "leg-tax-withholding-grossup": "withholding grossup clause",
    "leg-tcf-gpp-string-decode": "tcf vendor bits",
}

PARAM_KEY = {
    "leg-subaward-ffata-reporting": "FFATA",
    "leg-subcontracting-flowdown": "Flowdown",
    "leg-subcontractor-isa-flowdown": "Prime",
    "leg-subpoena-cloud-tenant-audit": "Subpoena",
    "leg-subpoena-request-matrix": "RequestLog",
    "leg-subprocessor-list-diff": "Notice",
    "leg-subsidiary-bank-sig-rbac": "Board",
    "leg-sunshine-open-meetings-chk": "Sunshine",
    "leg-supercap-carveout-extract": "Cap",
    "leg-supply-modern-slavery-check": "Program",
    "leg-support-access-pam-check": "Access",
    "leg-support-tier-eol-extract": "SLA",
    "leg-survival-clause-audit": "Survival",
    "leg-take-or-pay-trueup": "Commit",
    "leg-talent-release-rights-qa": "Release",
    "leg-tar-elusion-binomial-calc": "Validation",
    "leg-tax-court-90day-petition": "Petition",
    "leg-tax-lien-redemption-calc": "Lien",
    "leg-tax-withholding-grossup": "TaxTerms",
    "leg-tcf-gpp-string-decode": "TCF",
}

RECORD_KEY = {
    "leg-subaward-ffata-reporting": "Awards",
    "leg-subcontracting-flowdown": "Subcontracts",
    "leg-subcontractor-isa-flowdown": "FourthParty",
    "leg-subpoena-cloud-tenant-audit": "Manifest",
    "leg-subpoena-request-matrix": "Requests",
    "leg-subprocessor-list-diff": "Subprocessors",
    "leg-subsidiary-bank-sig-rbac": "Signers",
    "leg-sunshine-open-meetings-chk": "Votes",
    "leg-supercap-carveout-extract": "Carveouts",
    "leg-supply-modern-slavery-check": "Suppliers",
    "leg-support-access-pam-check": "Sessions",
    "leg-support-tier-eol-extract": "Tiers",
    "leg-survival-clause-audit": "Sections",
    "leg-take-or-pay-trueup": "Usage",
    "leg-talent-release-rights-qa": "Talent",
    "leg-tar-elusion-binomial-calc": "Counts",
    "leg-tax-court-90day-petition": "Notices",
    "leg-tax-lien-redemption-calc": "Lots",
    "leg-tax-withholding-grossup": "Terms",
    "leg-tcf-gpp-string-decode": "Vendors",
}

SIGNATURE = {tid: (PARAM_KEY[tid], RECORD_KEY[tid]) for tid in TASK_IDS}

ZERO = Decimal(0)
ONE = Decimal(1)
CENT = Decimal("0.01")
DAY_DENOMINATOR = Decimal(365)
B64URL = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
KNOWN_TZ = ("UTC", "ET", "CT", "MT", "PT")

ANGLE = re.compile(r"<[^<>\n]+>")
TASK_LINE = re.compile(r"(?i)^task\s*[:=]\s*(.+)$")
ED_MAIN = re.compile(
    r"(?i)^\s*entity\s*[:=]\s*(?P<ent>.+?)\s*[|;]\s*(?:date|release\s+date|as\s+of)\s*[:=]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$"
)
ED_BARE = re.compile(
    r"(?i)^(?P<ent>[^|;=]+?)\s*[|;]\s*(?:date|release\s+date|as\s+of)?\s*[:=]?\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$"
)
ENTITY_ONLY = re.compile(r"(?i)^entity\s*[:=]\s*(.+)$")
DATE_ONLY = re.compile(r"(?i)^(?:date|release\s+date|as\s+of)\s*[:=]\s*(\d{4}-\d{2}-\d{2})$")
LABEL = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]{0,32}?)\s*[:=]\s*(.+)$")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
ROW_START = re.compile(r"^[A-Za-z0-9_.-]+\|")
PAIR_START = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\s*=")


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
_TASK_OWNER = {_norm_label(tid): tid for tid in TASK_IDS}


def _resolve_token(text):
    if text is None:
        return None
    key = _norm_label(text)
    if key in _TASK_OWNER:
        return _TASK_OWNER[key]
    return _CUE_OWNER.get(key)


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


def _is_structure(text):
    if TASK_LINE.match(text) or ED_MAIN.match(text) or ED_BARE.match(text):
        return True
    if ENTITY_ONLY.match(text) or DATE_ONLY.match(text):
        return True
    return False


def _has_top_key(text):
    match = LABEL.match(text)
    if match is None:
        return False
    key = _norm_label(match.group(1))
    return _owner(match.group(1)) is not None or key in ("task", "entity", "date")


def _continues(previous, text):
    if _is_structure(text) or text.startswith("#"):
        return False
    if _is_structure(previous):
        return False
    if _has_top_key(text):
        return False
    if not (("=" in previous) or ("|" in previous)):
        return False
    if previous.rstrip().endswith((";", ",")):
        return True
    if ROW_START.match(text) or PAIR_START.match(text):
        return True
    return False


def _stitch(raw):
    out = []
    for text in raw:
        if out and _continues(out[-1], text):
            previous = out[-1].rstrip()
            separator = "" if previous.endswith((";", ",")) else ";"
            out[-1] = previous + separator + text
        else:
            out.append(text)
    return out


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


def _dt(raw, label):
    text = str(raw).strip()
    for fmt in ("%Y-%m-%dT%H", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    _fail("bad timestamp for " + label)


def _add_days(day, days):
    return day + timedelta(days=days)


def _add_months(day, months):
    total = day.month - 1 + months
    year = day.year + total // 12
    month = total % 12 + 1
    last = monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def _last_day_next_month(day):
    return _add_months(date(day.year, day.month, 1), 2) - timedelta(days=1)


def _pairs(body):
    out = {}
    for chunk in body.split(";"):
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
        for field in piece.split("|"):
            item = field.strip()
            if not item:
                continue
            if "=" in item:
                key, val = item.split("=", 1)
                row[key.strip().lower()] = val.strip()
            elif ":" in item and not item.startswith(("http", "203")):
                key, val = item.split(":", 1)
                row[key.strip().lower()] = val.strip()
            else:
                row.setdefault("id", item)
        if row:
            rows.append(row)
    return rows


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


def parse_brief(lines, task_id=None):
    raw = []
    for item in lines:
        if not isinstance(item, str):
            _fail("every line must be a string")
        for piece in re.split(r"\r\n|\r|\n", item):
            text = _strip_bullet(piece)
            if not text:
                continue
            if text.startswith("#"):
                continue
            if ANGLE.search(text):
                _fail("angle-bracket placeholders are not allowed")
            raw.append(text)
    if not raw:
        _fail("the brief is empty")
    raw = _stitch(raw)
    cue_value = ""
    entity = ""
    day = ""
    data = []
    for text in raw:
        match = TASK_LINE.match(text)
        if match is not None:
            cue_value = match.group(1).strip()
            continue
        match = ED_MAIN.match(text) or ED_BARE.match(text)
        if match is not None:
            entity = match.group("ent").strip()
            day = match.group("day").strip()
            continue
        if "=" not in text and "|" not in text and ":" not in text:
            if _resolve_token(text) is not None:
                cue_value = text
            continue
        match = DATE_ONLY.match(text)
        if match is not None:
            day = match.group(1).strip()
            continue
        match = ENTITY_ONLY.match(text)
        if match is not None and "|" not in text and "=" not in text:
            entity = match.group(1).strip()
            continue
        label_match = LABEL.match(text)
        label = label_match.group(1).strip() if label_match is not None else None
        body = label_match.group(2).strip() if label_match is not None else text
        if label is not None and _owner(label) is None:
            if "=" not in body and "|" not in body:
                continue
            label = None
        data.append((label, body))
    if not entity or not day:
        _fail("the entity and date header is missing")
    try:
        date.fromisoformat(day)
    except ValueError:
        _fail("the date is not YYYY-MM-DD")
    votes = []
    for label, body in data:
        owner = _owner(label)
        if owner is not None:
            votes.append(owner[1])
    cue_task = _resolve_token(cue_value) if cue_value else None
    if task_id is not None:
        foreign = [tid for tid in votes if tid != task_id]
        if foreign:
            raise Misroute("set task_id to " + foreign[0])
        if cue_task is not None and cue_task != task_id:
            raise Misroute("set task_id to " + cue_task)
        detected = task_id
    else:
        detected = None
        for label, body in data:
            owner = _owner(label)
            if owner is not None and owner[0] == "param":
                detected = owner[1]
                break
        if detected is None:
            for label, body in data:
                owner = _owner(label)
                if owner is not None:
                    detected = owner[1]
                    break
        if detected is None:
            detected = cue_task
    if detected not in TASK_IDS:
        _fail("the brief does not name one of the twenty tasks")
    params_body = None
    record_bodies = []
    for label, body in data:
        owner = _owner(label)
        if owner is not None and owner[1] == detected:
            if owner[0] == "param" and params_body is None:
                params_body = body
                continue
            if owner[0] == "record":
                record_bodies.append(body)
                continue
        if params_body is None and "|" not in body:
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
    return Doc(entity, day, cue_value, params, rows, detected)


# ENGINE-END


def _solve_ffata(doc):
    threshold = _dec(doc.p("thr"), "thr")
    rows = []
    total = ZERO
    for row in doc.rows:
        amount = _dec(row.get("amt"), "amt")
        oblig = _date(row.get("obl"), "obl")
        if amount < threshold:
            continue
        rows.append(
            {
                "id": doc.row_id(row),
                "amount": _money(amount),
                "due": _last_day_next_month(oblig).isoformat(),
            }
        )
        total += amount
    first_due = min((item["due"] for item in rows), default="")
    return {"rows": rows, "reported": len(rows), "total": _money(total), "first_due": first_due}


def _solve_flowdown(doc):
    limit = _dec(doc.p("limit"), "limit")
    required = _int(doc.p("req"), "req")
    rows = []
    consent_required = 0
    notice_only = 0
    unaddressed = 0
    for row in doc.rows:
        value = _dec(row.get("v"), "v")
        consent = _flag(row.get("c"), "c")
        notice = _flag(row.get("n"), "n")
        flow = _int(row.get("f"), "f")
        must = value > limit
        if consent:
            status = "consent"
        elif notice:
            status = "notice"
        else:
            status = "unaddressed"
        if must:
            consent_required += 1
            status_ok = consent
        else:
            notice_only += 1
            status_ok = notice or consent
        if status == "unaddressed":
            unaddressed += 1
        compliant = status_ok and flow >= required
        rows.append({"id": doc.row_id(row), "value": _money(value), "status": status, "compliant": compliant})
    return {
        "rows": rows,
        "consent_required": consent_required,
        "notice_only": notice_only,
        "unaddressed": unaddressed,
        "overall": all(item["compliant"] for item in rows),
    }


def _solve_fourthparty(doc):
    prime_enc = _int(doc.p("enc"), "enc")
    prime_breach = _dec(doc.p("breach"), "breach")
    prime_audit = _flag(doc.p("audit"), "audit")
    rows = []
    parity = 0
    for row in doc.rows:
        gaps = []
        if _int(row.get("enc"), "enc") < prime_enc:
            gaps.append("enc")
        if _dec(row.get("breach"), "breach") > prime_breach:
            gaps.append("breach")
        if prime_audit and not _flag(row.get("audit"), "audit"):
            gaps.append("audit")
        ok = not gaps
        if ok:
            parity += 1
        rows.append({"id": doc.row_id(row), "gaps": gaps, "parity": ok})
    return {"rows": rows, "parity": parity, "checked": len(rows), "overall": parity == len(rows)}


def _solve_export(doc):
    wanted = _int(doc.p("n"), "n")
    start = _date(doc.p("f"), "f")
    end = _date(doc.p("t"), "t")
    teams = _flag(doc.p("tm"), "tm")
    drive = _flag(doc.p("dr"), "dr")
    rows = []
    matched = 0
    missing = []
    seen = set()
    scope_ok = start <= end
    sha_ok = True
    for row in doc.rows:
        custodian = row.get("u", "").strip()
        if custodian in seen:
            scope_ok = False
        seen.add(custodian)
        ok_flags = _flag(row.get("tm", "no"), "tm") == teams and _flag(row.get("dr", "no"), "dr") == drive
        digest = row.get("h", "").strip().lower()
        ok_sha = re.fullmatch(r"[0-9a-f]{4,8}", digest) is not None
        if not ok_flags:
            scope_ok = False
        if not ok_sha:
            sha_ok = False
        ok = ok_flags and ok_sha
        if ok:
            matched += 1
        else:
            missing.append(doc.row_id(row))
        rows.append({"id": doc.row_id(row), "ok": ok})
    return {
        "rows": rows,
        "matched": matched,
        "custodian_count": len(seen),
        "scope_ok": scope_ok,
        "sha_ok": sha_ok,
        "missing": missing,
        "overall": matched == len(rows) and len(seen) == wanted and scope_ok,
    }


def _solve_requests(doc):
    count = _int(doc.p("count"), "count")
    start = _int(doc.p("start"), "start")
    entries = []
    for row in doc.rows:
        entries.append(
            {
                "id": doc.row_id(row),
                "num": _int(doc.row_id(row), "request number"),
                "obj": row.get("o", "").strip().lower(),
                "scope": row.get("s", "").strip(),
                "from": _int(row.get("f"), "f"),
                "to": _int(row.get("t"), "t"),
            }
        )
    entries.sort(key=lambda item: item["num"])
    bijection = [item["num"] for item in entries] == list(range(1, count + 1))
    valid = all(item["from"] <= item["to"] for item in entries)
    answered = sum(1 for item in entries if item["scope"] and item["from"] <= item["to"])
    objected = [item["id"] for item in entries if item["obj"] not in ("", "none")]
    contiguous = bijection and valid and bool(entries) and entries[0]["from"] == start
    if contiguous:
        for previous, current in zip(entries, entries[1:]):
            if current["from"] != previous["to"] + 1:
                contiguous = False
                break
    bates_first = min((item["from"] for item in entries), default=0)
    bates_last = max((item["to"] for item in entries), default=0)
    return {
        "answered": answered,
        "objected": objected,
        "bates_first": bates_first,
        "bates_last": bates_last,
        "contiguous": contiguous,
        "overall": bijection and valid and contiguous and answered == count,
    }


def _solve_subprocessors(doc):
    notice = _date(doc.p("date"), "date")
    short = _int(doc.p("s"), "s")
    long = _int(doc.p("l"), "l")
    rows = []
    added = 0
    removed = 0
    changed = 0
    for row in doc.rows:
        old = _flag(row.get("o"), "o")
        new = _flag(row.get("n"), "n")
        first = row.get("a", "").strip().upper()
        second = row.get("b", "").strip().upper()
        if not old and new:
            change = "added"
            added += 1
            deadline = _add_days(notice, long)
        elif old and not new:
            change = "removed"
            removed += 1
            deadline = _add_days(notice, short)
        elif old and new and first != second:
            change = "region"
            changed += 1
            deadline = _add_days(notice, long)
        else:
            change = "unchanged"
            deadline = None
        rows.append(
            {
                "id": doc.row_id(row),
                "change": change,
                "deadline": deadline.isoformat() if deadline is not None else "",
            }
        )
    return {
        "rows": rows,
        "added": added,
        "removed": removed,
        "changed": changed,
        "short_deadline": _add_days(notice, short).isoformat(),
        "long_deadline": _add_days(notice, long).isoformat(),
    }


def _solve_signers(doc):
    cap = _dec(doc.p("cap"), "cap")
    dual = _int(doc.p("dual"), "dual")
    banks = {}
    for row in doc.rows:
        bank = row.get("b", "").strip().upper()
        if not bank:
            _fail("missing bank code")
        entry = banks.setdefault(bank, {"bank": bank, "active": 0, "over_limit": []})
        if _flag(row.get("res", "no"), "res"):
            entry["active"] += 1
        if _dec(row.get("lim"), "lim") > cap:
            entry["over_limit"].append(doc.row_id(row))
    rows = [banks[code] for code in sorted(banks)]
    for entry in rows:
        entry["dual_ok"] = entry["active"] >= dual
    gaps = sum(1 for entry in rows if not entry["dual_ok"]) + sum(len(entry["over_limit"]) for entry in rows)
    return {"rows": rows, "banks": len(rows), "gaps": gaps, "overall": gaps == 0}


def _solve_sunshine(doc):
    minimum = _dec(doc.p("min"), "min")
    posted = _dt(doc.p("posted"), "posted")
    gavel = _dt(doc.p("gavel"), "gavel")
    seconds = Decimal(int((gavel - posted).total_seconds()))
    lead = seconds / Decimal(3600)
    agenda_ok = lead >= minimum
    rows = []
    tally_ok = True
    for row in doc.rows:
        ayes = _int(row.get("a"), "a")
        nays = _int(row.get("n"), "n")
        absent = _int(row.get("x"), "x")
        seats = _int(row.get("s"), "s")
        ok = ayes + nays + absent == seats
        tally_ok = tally_ok and ok
        rows.append({"id": doc.row_id(row), "tally_ok": ok})
    return {
        "lead_hours": _num(lead, 1),
        "agenda_ok": agenda_ok,
        "rows": rows,
        "tally_ok": tally_ok,
        "overall": agenda_ok and tally_ok,
    }


def _solve_cap(doc):
    fixed = _dec(doc.p("fixed"), "fixed")
    months = _int(doc.p("mo"), "mo")
    fee = _dec(doc.p("fee"), "fee")
    mult = _dec(doc.p("mult"), "mult")
    general = max(fixed, Decimal(months) * fee)
    supercap = general * mult
    uncapped = sorted(
        row.get("kind", "").strip() for row in doc.rows if _flag(row.get("uncapped"), "uncapped")
    )
    return {"general": _money(general), "super": _money(supercap), "uncapped": uncapped, "count": len(uncapped)}


def _solve_slavery(doc):
    minimum = _int(doc.p("min_controls"), "min_controls")
    year = _int(doc.p("year"), "year")
    rows = []
    compliant = 0
    missing = []
    for row in doc.rows:
        controls = 0
        for key in ("l", "f", "a"):
            if _flag(row.get(key, "no"), key):
                controls += 1
        cert_ok = _int(row.get("c"), "c") == year
        ok = controls >= minimum and cert_ok
        if ok:
            compliant += 1
        else:
            missing.append(doc.row_id(row))
        rows.append({"id": doc.row_id(row), "controls": controls, "cert_ok": cert_ok, "compliant": ok})
    return {"rows": rows, "compliant": compliant, "missing": missing, "overall": compliant == len(rows)}


def _solve_pam(doc):
    limit = _dec(doc.p("max"), "max")
    required = _int(doc.p("controls"), "controls")
    rows = []
    valid = 0
    violations = []
    for row in doc.rows:
        controls = 0
        for key in ("c", "j", "r", "b"):
            if _flag(row.get(key, "no"), key):
                controls += 1
        minutes = _dec(row.get("m"), "m")
        ok = controls >= required and minutes <= limit
        if ok:
            valid += 1
        else:
            violations.append(doc.row_id(row))
        rows.append({"id": doc.row_id(row), "controls": controls, "valid": ok})
    return {"rows": rows, "valid": valid, "violations": violations, "overall": valid == len(rows)}


def _solve_sla(doc):
    timezone = doc.p("tz").strip().upper()
    eol_months = _int(doc.p("eol_months"), "eol_months")
    end = _date(doc.p("end"), "end")
    rows = []
    for row in doc.rows:
        rows.append(
            {
                "tier": doc.row_id(row),
                "resp": _int(row.get("r"), "r"),
                "work": _int(row.get("w"), "w"),
            }
        )
    rows.sort(key=lambda item: item["tier"])
    monotonic = True
    for previous, current in zip(rows, rows[1:]):
        if current["resp"] < previous["resp"] or current["work"] < previous["work"]:
            monotonic = False
    p1_resp = rows[0]["resp"] if rows else 0
    return {
        "rows": rows,
        "monotonic": monotonic,
        "eol_notice": _add_months(end, -eol_months).isoformat(),
        "timezone": timezone,
        "p1_resp": p1_resp,
        "tz_known": timezone in KNOWN_TZ,
    }


def _solve_survival(doc):
    years = _int(doc.p("years"), "years")
    refs = [_int(part, "ref") for part in doc.p("refs").split(",") if part.strip()]
    sections = {}
    for row in doc.rows:
        sections[_int(doc.row_id(row), "section")] = row.get("title", "").strip().lower()
    missing_refs = [number for number in refs if number not in sections]
    surviving_titles = [sections[number] for number in refs if number in sections]
    required = ("confidentiality", "indemnity", "liability")
    missing_topics = [topic for topic in required if topic not in surviving_titles]
    return {
        "missing_refs": missing_refs,
        "missing_topics": missing_topics,
        "surviving": len(refs) - len(missing_refs),
        "years": years,
        "overall": not missing_refs and not missing_topics,
    }


def _solve_takeorpay(doc):
    floor = _int(doc.p("floor"), "floor")
    rate_cents = _int(doc.p("rate_cents"), "rate_cents")
    units = [_int(row.get("u"), "u") for row in doc.rows]
    total = sum(units)
    shortfall = max(0, floor - total)
    invoice_cents = shortfall * rate_cents
    average = int((Decimal(total) / Decimal(len(units))).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return {
        "usage_total": total,
        "shortfall": shortfall,
        "invoice_cents": invoice_cents,
        "average": average,
        "meets_floor": total >= floor,
    }


def _solve_talent(doc):
    term_years = _int(doc.p("term_years"), "term_years")
    ai_required = _flag(doc.p("ai_required"), "ai_required")
    rows = []
    cleared = 0
    minor_count = 0
    for row in doc.rows:
        perpetual = _flag(row.get("per"), "per")
        ai = _flag(row.get("ai"), "ai")
        minor = _flag(row.get("minor"), "minor")
        guardian = _flag(row.get("g"), "g")
        if perpetual:
            expiration = "perpetual"
        else:
            expiration = _add_months(_date(doc.date, "date"), term_years * 12).isoformat()
        ai_ok = ai if ai_required else True
        minor_ok = (not minor) or guardian
        ok = ai_ok and minor_ok
        if ok:
            cleared += 1
        if minor:
            minor_count += 1
        rows.append({"id": doc.row_id(row), "expiration": expiration, "ok": ok})
    return {"rows": rows, "cleared": cleared, "minor_count": minor_count, "overall": cleared == len(rows)}


def _binom_cdf(k, n, p):
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 0.0 if k < n else 1.0
    total = 0.0
    q = 1.0 - p
    for index in range(k + 1):
        total += math.comb(n, index) * (p ** index) * (q ** (n - index))
    return total


def _cp_upper(k, n, tail):
    if n <= 0:
        return 1.0
    if k >= n:
        return 1.0
    low = 0.0
    high = 1.0
    for _ in range(200):
        mid = (low + high) / 2.0
        if _binom_cdf(k, n, mid) > tail:
            low = mid
        else:
            high = mid
    return high


def _solve_tar(doc):
    confidence = _dec(doc.p("alpha_pct"), "alpha_pct") / Decimal(100)
    tail = float(1 - confidence)
    row = doc.rows[0]
    tp = _int(row.get("tp"), "tp")
    fp = _int(row.get("fp"), "fp")
    fn = _int(row.get("fn"), "fn")
    tn = _int(row.get("tn"), "tn")
    relevant = tp + fn
    retrieved = tp + fp
    if relevant <= 0 or retrieved <= 0:
        _fail("the confusion matrix is empty")
    recall = Decimal(tp) / Decimal(relevant)
    precision = Decimal(tp) / Decimal(retrieved)
    f1 = Decimal(2 * tp) / Decimal(2 * tp + fp + fn)
    elusion = Decimal(fn) / Decimal(relevant)
    upper = _cp_upper(fn, relevant, tail)
    return {
        "recall": _num(recall, 4),
        "precision": _num(precision, 4),
        "f1": _num(f1, 4),
        "elusion": _num(elusion, 4),
        "upper": _num(Decimal(str(upper)), 4),
    }


def _solve_petition(doc):
    default_days = _int(doc.p("dom"), "dom")
    abroad_days = _int(doc.p("abroad"), "abroad")
    holidays = {_date(part, "holiday") for part in doc.p("hol").split(",") if part.strip()}
    rows = []
    adjusted = 0
    abroad_count = 0
    for row in doc.rows:
        mailed = _date(row.get("sent"), "sent")
        overseas = _flag(row.get("abroad"), "abroad")
        days = abroad_days if overseas else default_days
        if overseas:
            abroad_count += 1
        due = _add_days(mailed, days)
        while due.weekday() >= 5 or due in holidays:
            due = _add_days(due, 1)
            adjusted += 1
        rows.append({"id": doc.row_id(row), "due": due.isoformat(), "days": days})
    earliest = min((item["due"] for item in rows), default="")
    return {"rows": rows, "adjusted": adjusted, "earliest": earliest, "abroad_count": abroad_count}


def _solve_lien(doc):
    penalty_pct = _dec(doc.p("pen"), "pen")
    rate_pct = _dec(doc.p("rate"), "rate")
    payoff = _date(doc.p("payoff"), "payoff")
    months = _int(doc.p("mo"), "mo")
    rows = []
    for row in doc.rows:
        face = _dec(row.get("face"), "face")
        paid = _date(row.get("paid"), "paid")
        days = (payoff - paid).days
        if days < 0:
            _fail("the payoff date is before the lien date")
        per_diem_cents = int((face * rate_pct / DAY_DENOMINATOR * Decimal(100)).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        interest_cents = per_diem_cents * days
        penalty = face * penalty_pct / Decimal(100)
        total = face + penalty + Decimal(interest_cents) / Decimal(100)
        rows.append(
            {
                "id": doc.row_id(row),
                "penalty": _money(penalty),
                "interest": _money(Decimal(interest_cents) / Decimal(100)),
                "total": _money(total),
                "expires": _add_months(paid, months).isoformat(),
                "days": days,
            }
        )
    return {"rows": rows, "lots": len(rows), "payoff": payoff.isoformat()}


def _solve_withholding(doc):
    window = _int(doc.p("window"), "window")
    rate = _dec(doc.p("rate"), "rate")
    terms = {}
    for row in doc.rows:
        key = row.get("key", "").strip().lower()
        terms[key] = row.get("val", "").strip().lower()
    vat = terms.get("vat", "")
    grossup = terms.get("grossup", "")
    residency = terms.get("residency", "")
    required = rate > ZERO
    grossup_ok = (grossup == "yes") == required
    compliant = grossup_ok and vat in ("inclusive", "exclusive") and residency in ("w8ben", "w9")
    return {
        "vat": vat,
        "grossup": grossup,
        "residency": residency,
        "deadline": _add_days(_date(doc.date, "date"), window).isoformat(),
        "compliant": compliant,
        "window_days": window,
    }


def _b64url_bits(token):
    accumulator = 0
    width = 0
    for char in token.strip():
        if char == "=":
            continue
        index = B64URL.find(char)
        if index < 0:
            _fail("bad token")
        accumulator = (accumulator << 6) | index
        width += 6
    if width == 0:
        _fail("empty token")
    total = (width // 8) * 8
    return format(accumulator >> (width - total), "0{}b".format(total))


def _solve_tcf(doc):
    bits = _b64url_bits(doc.p("token"))
    rows = []
    agreed = 0
    drift = []
    for row in doc.rows:
        bit = _int(row.get("bit"), "bit")
        perm = _flag(row.get("perm"), "perm")
        consent = bit < len(bits) and bits[bit] == "1"
        ok = consent == perm
        if ok:
            agreed += 1
        else:
            drift.append(doc.row_id(row))
        rows.append({"id": doc.row_id(row), "bit": bit, "consent": consent, "agree": ok})
    return {"rows": rows, "bits": bits, "agreed": agreed, "drift": drift, "overall": not drift}


SOLVERS = {
    "leg-subaward-ffata-reporting": _solve_ffata,
    "leg-subcontracting-flowdown": _solve_flowdown,
    "leg-subcontractor-isa-flowdown": _solve_fourthparty,
    "leg-subpoena-cloud-tenant-audit": _solve_export,
    "leg-subpoena-request-matrix": _solve_requests,
    "leg-subprocessor-list-diff": _solve_subprocessors,
    "leg-subsidiary-bank-sig-rbac": _solve_signers,
    "leg-sunshine-open-meetings-chk": _solve_sunshine,
    "leg-supercap-carveout-extract": _solve_cap,
    "leg-supply-modern-slavery-check": _solve_slavery,
    "leg-support-access-pam-check": _solve_pam,
    "leg-support-tier-eol-extract": _solve_sla,
    "leg-survival-clause-audit": _solve_survival,
    "leg-take-or-pay-trueup": _solve_takeorpay,
    "leg-talent-release-rights-qa": _solve_talent,
    "leg-tar-elusion-binomial-calc": _solve_tar,
    "leg-tax-court-90day-petition": _solve_petition,
    "leg-tax-lien-redemption-calc": _solve_lien,
    "leg-tax-withholding-grossup": _solve_withholding,
    "leg-tcf-gpp-string-decode": _solve_tcf,
}


def _digest(payload):
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def output_object(task_id, doc, result):
    payload = {
        "task_id": task_id,
        "entity": doc.entity,
        "date": doc.date,
        "params": doc.params,
        "rows": doc.rows,
        "result": result,
    }
    return {"task_id": task_id, "entity": doc.entity, "date": doc.date, "result": result, "proof": _digest(payload)}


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
    return output_object(task_id, doc, result)

# --- checker layer -----------------------------------------------------------

FIX_EMPTY = "FIX: the reply is empty"
FIX_JSON = "FIX: the reply is not valid JSON"
FIX_OBJECT = "FIX: the reply must be one JSON object"
FIX_KEYS = "FIX: the result must have exactly task_id, entity, date, result and proof"
FIX_TASK = "FIX: output task_id does not match the brief"
FIX_ENTITY = "FIX: entity must copy the brief header exactly"
FIX_DATE = "FIX: date must copy the brief header exactly"
FIX_RESULT = "FIX: result does not match the brief lines"
FIX_PROOF = "FIX: proof digest does not match the result"
FIX_BRIEF = "FIX: the brief lines cannot be read"
FIX_CASE = "FIX: the case has no usable brief and expected result"


def _issue(issues, message):
    if message not in issues:
        issues.append(message)


def _dec_value(value):
    return Decimal(str(value))


def _sum_values(values):
    total = ZERO
    for value in values:
        total += _dec_value(value)
    return total


def _brief_lines(case_input):
    if isinstance(case_input, str):
        text = case_input
    elif isinstance(case_input, (dict, list)):
        text = json.dumps(case_input, ensure_ascii=False)
    else:
        return []
    stripped = text.strip()
    if stripped.startswith("{"):
        try:
            card = json.loads(stripped)
        except ValueError:
            card = None
        if isinstance(card, dict) and isinstance(card.get("lines"), list):
            return [item for item in card["lines"] if isinstance(item, str)]
    return text.splitlines()


def _doc(case_input):
    return parse_brief(_brief_lines(case_input), None)


def check_runtime(case_input, output_text):
    """Rule-only FIX lines for a result that disagrees with the brief. Empty means pass."""
    text = output_text.strip() if isinstance(output_text, str) else ""
    if not text:
        return [FIX_EMPTY]
    try:
        obj = json.loads(text)
    except ValueError:
        return [FIX_JSON]
    if not isinstance(obj, dict):
        return [FIX_OBJECT]
    try:
        doc = _doc(case_input)
        task = doc.task
        if task not in SOLVERS:
            return [FIX_BRIEF]
        want = output_object(task, doc, SOLVERS[task](doc))
    except SkillError:
        return [FIX_BRIEF]
    issues = []
    if set(obj) != set(want):
        _issue(issues, FIX_KEYS)
    if obj.get("task_id") != task:
        _issue(issues, FIX_TASK)
    if obj.get("entity") != doc.entity:
        _issue(issues, FIX_ENTITY)
    if obj.get("date") != doc.date:
        _issue(issues, FIX_DATE)
    if obj.get("result") != want["result"]:
        _issue(issues, FIX_RESULT)
    if obj.get("proof") != want["proof"]:
        _issue(issues, FIX_PROOF)
    return issues


def _grade_core(obj, expected):
    issues = []
    for key in ("task_id", "entity", "date", "result", "proof"):
        if obj.get(key) != expected.get(key):
            _issue(issues, "FIX: " + key + " differs from the expected result")
    if set(obj) != set(expected):
        _issue(issues, "FIX: top-level keys differ from the expected result")
    return issues


def _row_map(doc):
    return {doc.row_id(row): row for row in doc.rows}


def _grade_ffata(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    threshold = _dec_value(doc.p("thr"))
    rows = result.get("rows") or []
    if result.get("reported") != len(rows):
        _issue(issues, "FIX: reported count must follow the qualifying rows")
    if _sum_values([row.get("amount") for row in rows]) != _dec_value(result.get("total")):
        _issue(issues, "FIX: reported amounts must sum to the total")
    for row in rows:
        if _dec_value(row.get("amount")) < threshold:
            _issue(issues, "FIX: a reported subaward is below the threshold")
    if result.get("first_due") != min((row.get("due") for row in rows), default=""):
        _issue(issues, "FIX: first due date must be the earliest reporting date")
    return issues


def _grade_flowdown(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    rows = result.get("rows") or []
    if result.get("consent_required") + result.get("notice_only") != len(doc.rows):
        _issue(issues, "FIX: consent and notice counts must cover every subcontract")
    if result.get("unaddressed") != sum(1 for row in rows if row.get("status") == "unaddressed"):
        _issue(issues, "FIX: unaddressed count must follow the statuses")
    if result.get("overall") != all(row.get("compliant") for row in rows):
        _issue(issues, "FIX: overall flag must follow every subcontract verdict")
    return issues


def _grade_fourthparty(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    rows = result.get("rows") or []
    if result.get("checked") != len(doc.rows):
        _issue(issues, "FIX: checked count must equal the fourth parties")
    if result.get("parity") != sum(1 for row in rows if row.get("parity")):
        _issue(issues, "FIX: parity count must follow the per-party verdicts")
    if result.get("overall") != (result.get("parity") == len(doc.rows)):
        _issue(issues, "FIX: overall flag must follow the parity count")
    for row in rows:
        if row.get("parity") != (not row.get("gaps")):
            _issue(issues, "FIX: a party with control gaps cannot reach parity")
    return issues


def _grade_export(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    rows = result.get("rows") or []
    if result.get("custodian_count") != len(rows):
        _issue(issues, "FIX: custodian count must equal the manifest rows")
    if result.get("matched") != sum(1 for row in rows if row.get("ok")):
        _issue(issues, "FIX: matched count must follow the manifest verdicts")
    if sorted(result.get("missing") or []) != sorted(row.get("id") for row in rows if not row.get("ok")):
        _issue(issues, "FIX: missing list must name every failed manifest row")
    if result.get("sha_ok") and not all(re.fullmatch(r"[0-9a-f]{4,8}", row.get("h", "").strip().lower()) for row in doc.rows):
        _issue(issues, "FIX: sha flag must follow the manifest hashes")
    return issues


def _grade_requests(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    entries = sorted((_int(row.get("f"), "f"), _int(row.get("t"), "t")) for row in doc.rows)
    if result.get("bates_first") != min((entry[0] for entry in entries), default=0):
        _issue(issues, "FIX: the first Bates number must be the lowest produced number")
    if result.get("bates_last") != max((entry[1] for entry in entries), default=0):
        _issue(issues, "FIX: the last Bates number must be the highest produced number")
    if result.get("contiguous"):
        for (start, end), (next_start, _next_end) in zip(entries, entries[1:]):
            if next_start != end + 1:
                _issue(issues, "FIX: a contiguous production has no gap between ranges")
                break
    if result.get("answered") + len(result.get("objected") or []) < len(doc.rows):
        _issue(issues, "FIX: every request is answered or objected")
    return issues


def _grade_subprocessors(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    notice = _date(doc.p("date"), "date")
    short = _add_days(notice, _int(doc.p("s"), "s")).isoformat()
    long = _add_days(notice, _int(doc.p("l"), "l")).isoformat()
    if result.get("short_deadline") != short:
        _issue(issues, "FIX: short objection deadline must be the notice date plus the short window")
    if result.get("long_deadline") != long:
        _issue(issues, "FIX: long objection deadline must be the notice date plus the long window")
    rows = result.get("rows") or []
    if result.get("added") + result.get("removed") + result.get("changed") > len(rows):
        _issue(issues, "FIX: change counts cannot exceed the subprocessor rows")
    for row in rows:
        if row.get("change") in ("added", "region") and row.get("deadline") != long:
            _issue(issues, "FIX: an added or moved subprocessor gets the long objection window")
        if row.get("change") == "removed" and row.get("deadline") != short:
            _issue(issues, "FIX: a removed subprocessor gets the short objection window")
        if row.get("change") == "unchanged" and row.get("deadline") != "":
            _issue(issues, "FIX: an unchanged subprocessor has no objection window")
    return issues


def _grade_signers(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    banks = result.get("rows") or []
    if result.get("banks") != len(banks):
        _issue(issues, "FIX: bank count must equal the signer matrix banks")
    gap_total = 0
    for entry in banks:
        gap_total += len(entry.get("over_limit") or [])
        if not entry.get("dual_ok"):
            gap_total += 1
    if result.get("gaps") != gap_total:
        _issue(issues, "FIX: gaps must count dual-control failures and over-limit signers")
    if result.get("overall") != (result.get("gaps") == 0):
        _issue(issues, "FIX: overall flag must follow the gap count")
    return issues


def _grade_sunshine(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    posted = _dt(doc.p("posted"), "posted")
    gavel = _dt(doc.p("gavel"), "gavel")
    lead = Decimal(int((gavel - posted).total_seconds())) / Decimal(3600)
    if abs(_dec_value(result.get("lead_hours")) - lead) > Decimal("0.1"):
        _issue(issues, "FIX: lead hours must equal the gavel minus the posting time")
    if result.get("agenda_ok") != (lead >= _dec_value(doc.p("min"))):
        _issue(issues, "FIX: agenda flag must follow the statutory lead hours")
    if result.get("tally_ok") != all(row.get("tally_ok") for row in result.get("rows") or []):
        _issue(issues, "FIX: tally flag must follow every roll-call vote")
    return issues


def _grade_cap(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    general = max(_dec_value(doc.p("fixed")), Decimal(_int(doc.p("mo"), "mo")) * _dec_value(doc.p("fee")))
    if _dec_value(result.get("general")) != general:
        _issue(issues, "FIX: the general cap must be the greater of the fixed cap and the fee multiple")
    if _dec_value(result.get("super")) != general * _dec_value(doc.p("mult")):
        _issue(issues, "FIX: the super cap must be the general cap times the multiplier")
    if result.get("count") != len(result.get("uncapped") or []):
        _issue(issues, "FIX: carve-out count must follow the uncapped kinds")
    return issues


def _grade_slavery(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    rows = result.get("rows") or []
    if result.get("compliant") != sum(1 for row in rows if row.get("compliant")):
        _issue(issues, "FIX: compliant count must follow the supplier verdicts")
    if sorted(result.get("missing") or []) != sorted(row.get("id") for row in rows if not row.get("compliant")):
        _issue(issues, "FIX: missing list must name every noncompliant supplier")
    for row in rows:
        if row.get("compliant") and row.get("controls") < _int(doc.p("min_controls"), "min_controls"):
            _issue(issues, "FIX: a supplier below the control floor cannot be compliant")
        if row.get("compliant") and not row.get("cert_ok"):
            _issue(issues, "FIX: a supplier without the annual certification cannot be compliant")
    return issues


def _grade_pam(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    rows = result.get("rows") or []
    if result.get("valid") != sum(1 for row in rows if row.get("valid")):
        _issue(issues, "FIX: valid count must follow the session verdicts")
    if sorted(result.get("violations") or []) != sorted(row.get("id") for row in rows if not row.get("valid")):
        _issue(issues, "FIX: violations must name every failed session")
    if not all(0 <= row.get("controls", 0) <= 4 for row in rows):
        _issue(issues, "FIX: a session cannot hold more than four controls")
    return issues


def _grade_sla(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    rows = result.get("rows") or []
    if result.get("p1_resp") != (rows[0].get("resp") if rows else 0):
        _issue(issues, "FIX: the P1 response time must lead the tier table")
    values = [(row.get("resp"), row.get("work")) for row in rows]
    monotonic = all(later[0] >= earlier[0] and later[1] >= earlier[1] for earlier, later in zip(values, values[1:]))
    if result.get("monotonic") != monotonic:
        _issue(issues, "FIX: monotonic flag must follow the tier response and workaround minutes")
    if result.get("eol_notice") != _add_months(_date(doc.p("end"), "end"), -_int(doc.p("eol_months"), "eol_months")).isoformat():
        _issue(issues, "FIX: the EOL notice date must precede support end by the notice months")
    return issues


def _grade_survival(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    refs = [_int(part, "ref") for part in doc.p("refs").split(",") if part.strip()]
    sections = {_int(doc.row_id(row), "section") for row in doc.rows}
    missing = [number for number in refs if number not in sections]
    if result.get("missing_refs") != missing:
        _issue(issues, "FIX: missing section references must not exist in the agreement")
    if result.get("surviving") != len(refs) - len(missing):
        _issue(issues, "FIX: surviving count must equal the resolvable section references")
    if result.get("years") != _int(doc.p("years"), "years"):
        _issue(issues, "FIX: survival years must copy the clause term")
    return issues


def _grade_takeorpay(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    total = sum(_int(row.get("u"), "u") for row in doc.rows)
    floor = _int(doc.p("floor"), "floor")
    rate = _int(doc.p("rate_cents"), "rate_cents")
    if result.get("usage_total") != total:
        _issue(issues, "FIX: usage total must sum every monthly meter row")
    if result.get("shortfall") != max(0, floor - total):
        _issue(issues, "FIX: shortfall must be the annual floor minus metered usage")
    if result.get("invoice_cents") != max(0, floor - total) * rate:
        _issue(issues, "FIX: the true-up invoice must price the shortfall in cents")
    if result.get("meets_floor") != (total >= floor):
        _issue(issues, "FIX: the floor flag must follow the usage total")
    return issues


def _grade_talent(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    rows = result.get("rows") or []
    if result.get("cleared") != sum(1 for row in rows if row.get("ok")):
        _issue(issues, "FIX: cleared count must follow the rights verdicts")
    if result.get("minor_count") != sum(1 for row in doc.rows if _flag(row.get("minor", "no"), "minor")):
        _issue(issues, "FIX: minor count must follow the talent records")
    for row in rows:
        if row.get("expiration") == "perpetual":
            continue
        expected_end = _add_months(_date(doc.date, "date"), _int(doc.p("term_years"), "term_years") * 12).isoformat()
        if row.get("expiration") != expected_end:
            _issue(issues, "FIX: a term grant expires at the release date plus the term years")
    return issues


def _grade_tar(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    row = doc.rows[0]
    tp = _int(row.get("tp"), "tp")
    fp = _int(row.get("fp"), "fp")
    fn = _int(row.get("fn"), "fn")
    relevant = tp + fn
    retrieved = tp + fp
    if relevant <= 0 or retrieved <= 0:
        _issue(issues, "FIX: the confusion matrix needs relevant and retrieved documents")
        return issues
    if abs(_dec_value(result.get("elusion")) - Decimal(fn) / Decimal(relevant)) > Decimal("0.0001"):
        _issue(issues, "FIX: elusion must be missed relevant over all relevant documents")
    upper = _dec_value(result.get("upper"))
    if upper < _dec_value(result.get("elusion")) or upper > ONE:
        _issue(issues, "FIX: the binomial upper bound must sit above the elusion and at or below one")
    if result.get("recall") and abs(_dec_value(result.get("recall")) * relevant - Decimal(tp)) > Decimal("0.5"):
        _issue(issues, "FIX: recall must equal true positives over relevant documents")
    return issues


def _grade_petition(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    holidays = {_date(part, "holiday") for part in doc.p("hol").split(",") if part.strip()}
    rows = result.get("rows") or []
    for row, source in zip(rows, doc.rows):
        due = _date(row.get("due"), "due")
        if due.weekday() >= 5 or due in holidays:
            _issue(issues, "FIX: a petition deadline cannot fall on a weekend or listed holiday")
        mailed = _date(source.get("sent"), "sent")
        days = _int(doc.p("abroad"), "abroad") if _flag(source.get("abroad"), "abroad") else _int(doc.p("dom"), "dom")
        if (due - mailed).days < days:
            _issue(issues, "FIX: a petition deadline cannot precede the statutory period")
    if result.get("abroad_count") != sum(1 for source in doc.rows if _flag(source.get("abroad"), "abroad")):
        _issue(issues, "FIX: abroad count must follow the notices")
    return issues


def _grade_lien(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    rows = result.get("rows") or []
    if result.get("lots") != len(rows):
        _issue(issues, "FIX: lot count must equal the redemption rows")
    for row in rows:
        parts = _sum_values([row.get("penalty"), row.get("interest")])
        source = next((item for item in doc.rows if doc.row_id(item) == row.get("id")), None)
        if source is None:
            _issue(issues, "FIX: every redemption row must copy a lot id")
            continue
        face = _dec_value(source.get("face"))
        if abs(_dec_value(row.get("total")) - (face + parts)) > Decimal("0.01"):
            _issue(issues, "FIX: a redemption total must be the face amount plus penalty and interest")
        if row.get("expires") != _add_months(_date(source.get("paid"), "paid"), _int(doc.p("mo"), "mo")).isoformat():
            _issue(issues, "FIX: redemption must expire at the lien date plus the statutory months")
    return issues


def _grade_withholding(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    if result.get("deadline") != _add_days(_date(doc.date, "date"), _int(doc.p("window"), "window")).isoformat():
        _issue(issues, "FIX: the exemption window deadline must follow the contract date")
    if result.get("window_days") != _int(doc.p("window"), "window"):
        _issue(issues, "FIX: the window must copy the tax clause days")
    required = _dec_value(doc.p("rate")) > ZERO
    if result.get("compliant") and (result.get("grossup") == "yes") != required:
        _issue(issues, "FIX: gross-up compliance must follow the withholding rate")
    if result.get("vat") not in ("inclusive", "exclusive"):
        _issue(issues, "FIX: the VAT term must be inclusive or exclusive")
    return issues


def _grade_tcf(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    bits = result.get("bits") or ""
    if len(bits) % 8 != 0 or any(char not in "01" for char in bits):
        _issue(issues, "FIX: the decoded token must be whole bytes of bits")
    rows = result.get("rows") or []
    sources = {doc.row_id(item): item for item in doc.rows}
    for row in rows:
        index = row.get("bit")
        if not isinstance(index, int) or index < 0 or index >= len(bits):
            _issue(issues, "FIX: a vendor bit index must fall inside the decoded token")
            continue
        if row.get("consent") != (bits[index] == "1"):
            _issue(issues, "FIX: a vendor consent flag must copy its token bit")
        source = sources.get(row.get("id"))
        if source is not None and row.get("agree") != (row.get("consent") == _flag(source.get("perm"), "perm")):
            _issue(issues, "FIX: a vendor verdict must compare the token bit with the permission flag")
    if result.get("agreed") != sum(1 for row in rows if row.get("agree")):
        _issue(issues, "FIX: agreed count must follow the vendor verdicts")
    if sorted(result.get("drift") or []) != sorted(row.get("id") for row in rows if not row.get("agree")):
        _issue(issues, "FIX: drift must name every vendor whose bit disagrees")
    return issues


GRADERS = {
    "leg-subaward-ffata-reporting": _grade_ffata,
    "leg-subcontracting-flowdown": _grade_flowdown,
    "leg-subcontractor-isa-flowdown": _grade_fourthparty,
    "leg-subpoena-cloud-tenant-audit": _grade_export,
    "leg-subpoena-request-matrix": _grade_requests,
    "leg-subprocessor-list-diff": _grade_subprocessors,
    "leg-subsidiary-bank-sig-rbac": _grade_signers,
    "leg-sunshine-open-meetings-chk": _grade_sunshine,
    "leg-supercap-carveout-extract": _grade_cap,
    "leg-supply-modern-slavery-check": _grade_slavery,
    "leg-support-access-pam-check": _grade_pam,
    "leg-support-tier-eol-extract": _grade_sla,
    "leg-survival-clause-audit": _grade_survival,
    "leg-take-or-pay-trueup": _grade_takeorpay,
    "leg-talent-release-rights-qa": _grade_talent,
    "leg-tar-elusion-binomial-calc": _grade_tar,
    "leg-tax-court-90day-petition": _grade_petition,
    "leg-tax-lien-redemption-calc": _grade_lien,
    "leg-tax-withholding-grossup": _grade_withholding,
    "leg-tcf-gpp-string-decode": _grade_tcf,
}


def check_grade(case, output_text):
    """FIX lines for a result that disagrees with the case expected card."""
    if not isinstance(case, dict):
        return [FIX_CASE]
    issues = check_runtime(case.get("input"), output_text)
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return issues + [FIX_CASE]
    text = output_text.strip() if isinstance(output_text, str) else ""
    try:
        obj = json.loads(text)
    except ValueError:
        return issues or [FIX_JSON]
    if not isinstance(obj, dict):
        return issues or [FIX_OBJECT]
    task = expected.get("task_id")
    if task not in GRADERS:
        return issues or [FIX_CASE]
    try:
        doc = _doc(case.get("input"))
    except SkillError:
        return issues or [FIX_BRIEF]
    for line in _grade_core(obj, expected):
        _issue(issues, line)
    try:
        extra = GRADERS[task](obj, expected, doc)
    except Exception:
        extra = [FIX_RESULT]
    for line in extra:
        _issue(issues, line)
    return issues


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    phase = ""
    if args and not args[0].startswith("-"):
        phase = args[0]
        args = args[1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    parsed = parser.parse_args(args)
    if not phase:
        phase = parsed.mode or ""
    if phase not in ("runtime", "grade"):
        print("FIX: phase must be runtime or grade")
        return 1
    try:
        case = json.loads(Path(parsed.case).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        print("FIX: the case file could not be read")
        return 1
    try:
        output = Path(parsed.output).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("FIX: the output file could not be read")
        return 1
    try:
        issues = check_runtime(case.get("input"), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: the output cannot be checked")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
