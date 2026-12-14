"""Deterministic engine for the twenty-task legal and government compliance card set.

Parses one two-key card (task_id plus the copied brief lines) with a tolerant, prefix-agnostic
line reader, dispatches on task_id to one dedicated solver, and returns one canonical result
with a deterministic proof digest. Pure standard library, read-only.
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

TASK_IDS = (
    "leg-gov-closeout-release-audit",
    "leg-gov-foia-carveout-clause",
    "leg-gov-ip-data-rights-legend",
    "leg-gov-lease-gsa-escalation",
    "leg-gov-option-year-exercise",
    "leg-gov-surplus-auction-audit",
    "leg-gov-tax-exempt-cert-audit",
    "leg-gov-trademark-anti-spoof",
    "leg-governing-law-venue-card",
    "leg-gpc-optout-header-audit",
    "leg-grant-single-audit-screen",
    "leg-gsa-naspo-price-ceiling",
    "leg-h1b-paf-wage-posting-qa",
    "leg-hague-design-view-audit",
    "leg-hardware-rma-media-sanitize",
    "leg-hipaa-accounting-disclose",
    "leg-hipaa-basa-flowdown-audit",
    "leg-hipaa-breach-4factor-score",
    "leg-hipaa-safeguard-eval-lint",
    "leg-hipaa-safeharbor-csv-audit",
)

CUE = {
    "leg-gov-closeout-release-audit": "far closeout",
    "leg-gov-foia-carveout-clause": "records carveout check",
    "leg-gov-ip-data-rights-legend": "dfars legend",
    "leg-gov-lease-gsa-escalation": "gsa lease escalation",
    "leg-gov-option-year-exercise": "option notice dates",
    "leg-gov-surplus-auction-audit": "surplus auction audit",
    "leg-gov-tax-exempt-cert-audit": "exempt cert",
    "leg-gov-trademark-anti-spoof": "lookalike domain takedown",
    "leg-governing-law-venue-card": "venue clause",
    "leg-gpc-optout-header-audit": "gpc signal audit",
    "leg-grant-single-audit-screen": "single audit threshold",
    "leg-gsa-naspo-price-ceiling": "schedule price ceiling",
    "leg-h1b-paf-wage-posting-qa": "h1b posting audit",
    "leg-hague-design-view-audit": "design view sequence",
    "leg-hardware-rma-media-sanitize": "rma drive retention",
    "leg-hipaa-accounting-disclose": "disclosure lookback",
    "leg-hipaa-basa-flowdown-audit": "basa flowdown parity",
    "leg-hipaa-breach-4factor-score": "breach risk scoring",
    "leg-hipaa-safeguard-eval-lint": "safeguard matrix lint",
    "leg-hipaa-safeharbor-csv-audit": "safe harbor scan",
}

PARAM_KEY = {
    "leg-gov-closeout-release-audit": "Closeout",
    "leg-gov-foia-carveout-clause": "Records",
    "leg-gov-ip-data-rights-legend": "Legend",
    "leg-gov-lease-gsa-escalation": "Lease",
    "leg-gov-option-year-exercise": "Option",
    "leg-gov-surplus-auction-audit": "Sale",
    "leg-gov-tax-exempt-cert-audit": "Cert",
    "leg-gov-trademark-anti-spoof": "Brand",
    "leg-governing-law-venue-card": "Venue",
    "leg-gpc-optout-header-audit": "GPC",
    "leg-grant-single-audit-screen": "Grants",
    "leg-gsa-naspo-price-ceiling": "Order",
    "leg-h1b-paf-wage-posting-qa": "H1B",
    "leg-hague-design-view-audit": "Views",
    "leg-hardware-rma-media-sanitize": "RMA",
    "leg-hipaa-accounting-disclose": "Lookback",
    "leg-hipaa-basa-flowdown-audit": "BASA",
    "leg-hipaa-breach-4factor-score": "Incident",
    "leg-hipaa-safeguard-eval-lint": "Matrix",
    "leg-hipaa-safeharbor-csv-audit": "Harbor",
}

RECORD_KEY = {
    "leg-gov-closeout-release-audit": "Checklist",
    "leg-gov-foia-carveout-clause": "Provisions",
    "leg-gov-ip-data-rights-legend": "Deliverables",
    "leg-gov-lease-gsa-escalation": "Escalations",
    "leg-gov-option-year-exercise": "Terms",
    "leg-gov-surplus-auction-audit": "Lots",
    "leg-gov-tax-exempt-cert-audit": "Certs",
    "leg-gov-trademark-anti-spoof": "Domains",
    "leg-governing-law-venue-card": "Clauses",
    "leg-gpc-optout-header-audit": "Beacons",
    "leg-grant-single-audit-screen": "Awards",
    "leg-gsa-naspo-price-ceiling": "Lines",
    "leg-h1b-paf-wage-posting-qa": "Posts",
    "leg-hague-design-view-audit": "Sheets",
    "leg-hardware-rma-media-sanitize": "Drives",
    "leg-hipaa-accounting-disclose": "Logs",
    "leg-hipaa-basa-flowdown-audit": "Subs",
    "leg-hipaa-breach-4factor-score": "Factors",
    "leg-hipaa-safeguard-eval-lint": "Specs",
    "leg-hipaa-safeharbor-csv-audit": "Columns",
}

SIGNATURE = {tid: (PARAM_KEY[tid], RECORD_KEY[tid]) for tid in TASK_IDS}

ZERO = Decimal(0)
ONE = Decimal(1)
CENT = Decimal("0.01")
HUNDRED = Decimal(100)
NOTICE_DAYS = 10
HHS_DAYS = 60
MEDIA_RESIDENTS = 500
RISK_CUTOFF = 6
RISK_HIGH = 9

ANGLE = re.compile(r"<[^<>\n]+>")
TASK_LINE = re.compile(r"(?i)^task\s*[:=]\s*(.+)$")
DATE_LABEL = r"(?:date|release\s+date|as\s+of|dated)"
DAY = r"\d{4}-\d{2}-\d{2}"
ED_MAIN = re.compile(r"(?i)^\s*entity\s*[:=]\s*(?P<ent>.+?)\s*[|;]\s*" + DATE_LABEL + r"\s*[:=]\s*(?P<day>" + DAY + r")\s*$")
ED_BARE = re.compile(r"(?i)^\s*(?P<ent>[^|;]+?)\s*[|;]\s*" + DATE_LABEL + r"\s*[:=]\s*(?P<day>" + DAY + r")\s*$")
ED_DAY_ONLY = re.compile(r"(?i)^\s*(?P<ent>[^|;]+?)\s*[|;]\s*(?P<day>" + DAY + r")\s*$")
ED_DATE_ONLY = re.compile(r"(?i)^\s*" + DATE_LABEL + r"\s*[:=]\s*(?P<day>" + DAY + r")\s*$")
ED_ENT_ONLY = re.compile(r"(?i)^\s*entity\s*[:=]\s*(?P<ent>[^|;]+?)\s*$")
LABEL = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]{0,30}?)\s*[:=]\s*(.+)$")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
FIVE_DIGIT = re.compile(r"^\d{5}$")
SHORT_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CITATION = re.compile(r"^\d+\.\d+$")
SECTION = re.compile(r"^\d{3}$")


class SkillError(Exception):
    """A card that cannot be rendered from its own lines."""


class Misroute(SkillError):
    """The copied key signature belongs to a different task."""


def _fail(message):
    raise SkillError(message)


def _norm(text):
    return re.sub(r"[^a-z0-9]+", "", str(text).lower())


_PARAM_OWNER = {_norm(key): tid for tid, key in PARAM_KEY.items()}
_RECORD_OWNER = {_norm(key): tid for tid, key in RECORD_KEY.items()}
_CUE_OWNER = {_norm(cue): tid for tid, cue in CUE.items()}


def _owner(label):
    if label is None:
        return None
    key = _norm(label)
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


def _add_years(day, years):
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def _business_days(start, end):
    total = 0
    cursor = start
    while cursor < end:
        cursor += timedelta(days=1)
        if cursor.weekday() < 5:
            total += 1
    return total


def _add_business_days(start, days):
    cursor = start
    count = 0
    while count < days:
        cursor += timedelta(days=1)
        if cursor.weekday() < 5:
            count += 1
    return cursor


def _edit_distance(left, right):
    a = str(left).lower()
    b = str(right).lower()
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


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
        slot = 0
        for field in piece.split("|"):
            item = field.strip()
            if not item:
                continue
            if "=" in item:
                key, val = item.split("=", 1)
                row[key.strip().lower()] = val.strip()
            elif ":" in item:
                key, val = item.split(":", 1)
                row[key.strip().lower()] = val.strip()
            else:
                slot += 1
                if slot == 1:
                    row.setdefault("id", item)
                else:
                    row.setdefault("f" + str(slot - 1), item)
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


def _field(row, *names):
    for name in names:
        value = row.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    _fail("missing record field")


def parse_brief(lines, task_id=None):
    cleaned = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail("every line must be a string")
        text = raw.replace("\\r\\n", "\n").replace("\\r", "\n").replace("\\n", "\n")
        for part in text.splitlines():
            piece = _strip_bullet(part)
            if not piece:
                continue
            if ANGLE.search(piece):
                _fail("angle-bracket placeholders are not allowed")
            cleaned.append(piece)
    if not cleaned:
        _fail("the brief is empty")
    cue = ""
    entity = ""
    day = ""
    data = []
    for text in cleaned:
        task_match = TASK_LINE.match(text)
        if task_match is not None:
            cue = task_match.group(1).strip()
            continue
        if text.startswith("#"):
            continue
        matched = ED_MAIN.match(text) or ED_BARE.match(text) or ED_DAY_ONLY.match(text)
        if matched is not None:
            entity = matched.group("ent").strip()
            day = matched.group("day").strip()
            continue
        only_day = ED_DATE_ONLY.match(text)
        if only_day is not None:
            day = only_day.group("day").strip()
            continue
        only_entity = ED_ENT_ONLY.match(text)
        if only_entity is not None:
            entity = only_entity.group("ent").strip()
            continue
        label_match = LABEL.match(text)
        if label_match is not None:
            label = label_match.group(1).strip()
            body = label_match.group(2).strip()
            owns = _owner(label)
            shaped = ("=" in body) or ("|" in body) or (";" in body)
            if owns is not None or shaped:
                if owns is None and data and re.match(r"^[a-z][a-z0-9_]*\s*=", text):
                    previous_label, previous_body = data[-1]
                    previous_owns = _owner(previous_label)
                    previous_kind = previous_owns[0] if previous_owns else ("record" if "|" in previous_body.split(";")[0] else "param")
                    if previous_kind == "param":
                        data[-1][1] = previous_body + "; " + text
                        continue
                data.append([label, body])
                continue
            if data and ("=" in text or "|" in text):
                data[-1][1] = data[-1][1] + "; " + text
                continue
            continue
        if not (("=" in text) or ("|" in text) or (";" in text)):
            continue
        if data and (text[:1] in ";," or re.match(r"^[A-Za-z][A-Za-z0-9_]*\s*=", text)):
            data[-1][1] = data[-1][1] + "; " + text.lstrip(";,").strip()
            continue
        data.append([None, text])
    if not entity or not day:
        _fail("the entity and date header is missing")
    try:
        date.fromisoformat(day)
    except ValueError:
        _fail("the date is not YYYY-MM-DD")
    known = [owner for owner in (_owner(label) for label, _ in data) if owner is not None]
    cue_task = _CUE_OWNER.get(_norm(cue)) if cue else None
    if cue_task is None and cue in TASK_IDS:
        cue_task = cue
    if task_id is not None:
        if cue_task is not None and cue_task != task_id:
            raise Misroute("set task_id to " + cue_task)
        foreign = [tid for _, tid in known if tid != task_id]
        if foreign:
            raise Misroute("set task_id to " + foreign[0])
    if not data:
        _fail("the params and records lines are missing")
    params_body = None
    record_bodies = []
    for label, body in data:
        owns = _owner(label)
        if owns is not None and (task_id is None or owns[1] == task_id):
            kind = owns[0]
        elif owns is not None:
            kind = owns[0]
        else:
            kind = "record" if "|" in body.split(";")[0] else "param"
        if kind == "param":
            params_body = body if params_body is None else params_body + "; " + body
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
    if known:
        detected = known[0][1]
    else:
        detected = cue_task
    return Doc(entity, day, cue, params, rows, detected)


def _solve_closeout(doc):
    billed = _dec(doc.p("billed"), "billed")
    settled = _dec(doc.p("settled"), "settled")
    voucher = _dec(doc.p("vou"), "vou")
    paid = _dec(doc.p("pay"), "pay")
    delta = settled - billed
    if delta > ZERO:
        direction = "contractor"
    elif delta < ZERO:
        direction = "government"
    else:
        direction = "even"
    balance = voucher - paid
    zero = balance == ZERO
    items = []
    done = 0
    open_items = 0
    for row in doc.rows:
        item = _field(row, "item", "f1").lower()
        status = _field(row, "status", "f2").lower()
        items.append({"id": doc.row_id(row), "item": item, "status": status})
        if status == "done":
            done += 1
        else:
            open_items += 1
    return {
        "billed": _money(billed),
        "settled": _money(settled),
        "delta": _money(delta),
        "direction": direction,
        "voucher": _money(voucher),
        "paid": _money(paid),
        "balance": _money(balance),
        "zero_balance": zero,
        "items": items,
        "done": done,
        "open": open_items,
        "ready": zero and open_items == 0,
    }


def _solve_foia(doc):
    statute = doc.p("statute").strip()
    max_term = _int(doc.p("max"), "max")
    notice = _int(doc.p("notice"), "notice")
    clauses = []
    compliant = 0
    defective = 0
    for row in doc.rows:
        kind = _field(row, "type", "f1").lower()
        marked = _flag(_field(row, "mark", "f2"), "mark")
        term = _field(row, "term", "f3").lower()
        reasons = []
        if kind == "blanket" and not marked:
            reasons.append("blanket")
        if kind == "trade" and not marked:
            reasons.append("marking")
        if kind == "public" and marked:
            reasons.append("overmark")
        if term == "perpetual":
            reasons.append("term")
        else:
            if _int(term, "term") > max_term:
                reasons.append("term")
        if kind not in ("blanket", "trade", "public"):
            reasons.append("type")
        if reasons:
            defective += 1
        else:
            compliant += 1
        clauses.append({"id": doc.row_id(row), "type": kind, "compliant": not reasons, "reasons": reasons})
    return {
        "statute": statute,
        "notice": notice,
        "max_term": max_term,
        "clauses": clauses,
        "compliant": compliant,
        "defective": defective,
        "enforceable": defective == 0,
    }


def _solve_legend(doc):
    contract = doc.p("contract").strip()
    firm = doc.p("firm").strip()
    clause = doc.p("clause").strip()
    clause_ok = clause.endswith("7013")
    deliverables = []
    compliant = 0
    defective = 0
    for row in doc.rows:
        rights = _field(row, "rights", "f1").lower()
        number_ok = _flag(_field(row, "num", "f2"), "num")
        name_ok = _flag(_field(row, "name", "f3"), "name")
        gaps = []
        if rights in ("limited", "restricted"):
            if not number_ok:
                gaps.append("contract")
            if not name_ok:
                gaps.append("name")
        elif rights == "gpr":
            if number_ok != name_ok:
                gaps.append("legend")
        else:
            gaps.append("rights")
        if gaps:
            defective += 1
        else:
            compliant += 1
        deliverables.append({"id": doc.row_id(row), "rights": rights, "compliant": not gaps, "gaps": gaps})
    return {
        "contract": contract,
        "firm": firm,
        "clause": clause,
        "clause_ok": clause_ok,
        "deliverables": deliverables,
        "compliant": compliant,
        "defective": defective,
        "audit_ok": clause_ok and defective == 0,
    }


def _solve_lease(doc):
    base = _dec(doc.p("base"), "base")
    share = _dec(doc.p("share"), "share")
    cap = _dec(doc.p("cap"), "cap")
    rows = []
    annual = ZERO
    capped_count = 0
    for row in doc.rows:
        cpi = _dec(_field(row, "cpi", "f1"), "cpi")
        tax = _dec(_field(row, "tax", "f2"), "tax")
        applied = min(cpi, cap)
        escalation = _money(base * applied / HUNDRED)
        tax_share = _money(tax * share / HUNDRED)
        rent = _money(base + Decimal(escalation) + Decimal(tax_share))
        annual += Decimal(rent)
        capped = cpi > cap
        if capped:
            capped_count += 1
        rows.append(
            {
                "id": doc.row_id(row),
                "cpi": _num(cpi, 2),
                "applied": _num(applied, 2),
                "escalation": escalation,
                "tax_share": tax_share,
                "rent": rent,
                "capped": capped,
            }
        )
    return {
        "base": _money(base),
        "share": _num(share, 2),
        "cap": _num(cap, 2),
        "rows": rows,
        "annual_total": _money(annual),
        "capped_count": capped_count,
    }


def _solve_option(doc):
    notice = _int(doc.p("notice"), "notice")
    short = _int(doc.p("short"), "short")
    base = _dec(doc.p("base"), "base")
    cap = _dec(doc.p("cap"), "cap")
    start = _date(doc.date, "date")
    previous = base
    cursor = start
    rows = []
    capped_count = 0
    for row in doc.rows:
        pct = _dec(_field(row, "pct", "f1"), "pct")
        applied = min(pct, cap)
        ceiling = _money(previous * (ONE + applied / HUNDRED))
        term_start = cursor
        term_end = _add_years(term_start, 1) - timedelta(days=1)
        notice_day = term_end - timedelta(days=notice)
        last_call = term_end - timedelta(days=short)
        capped = pct > cap
        if capped:
            capped_count += 1
        rows.append(
            {
                "id": doc.row_id(row),
                "pct": _num(pct, 2),
                "start": term_start.isoformat(),
                "end": term_end.isoformat(),
                "notice": notice_day.isoformat(),
                "last_call": last_call.isoformat(),
                "ceiling": ceiling,
                "capped": capped,
            }
        )
        previous = Decimal(ceiling)
        cursor = term_end + timedelta(days=1)
    return {
        "start": start.isoformat(),
        "notice_days": notice,
        "short_days": short,
        "rows": rows,
        "final_ceiling": _money(previous),
        "capped_count": capped_count,
    }


def _solve_surplus(doc):
    min_days = _int(doc.p("days"), "days")
    reserve = _dec(doc.p("res"), "res")
    fee = _dec(doc.p("fee"), "fee")
    treasury = _dec(doc.p("tre"), "tre")
    lots = []
    net_total = ZERO
    for row in doc.rows:
        ad_days = _int(_field(row, "ad", "f1"), "ad")
        bid = _dec(_field(row, "bid", "f2"), "bid")
        conflict = _flag(_field(row, "conflict", "f3"), "conflict")
        faults = []
        if ad_days < min_days:
            faults.append("ad_days")
        if bid < reserve:
            faults.append("reserve")
        if conflict:
            faults.append("conflict")
        eligible = not faults
        net = _money(bid * (HUNDRED - fee) / HUNDRED) if eligible else _money(ZERO)
        if eligible:
            net_total += Decimal(net)
        lots.append({"id": doc.row_id(row), "ad_days": ad_days, "bid": _money(bid), "net": net, "eligible": eligible, "faults": faults})
    return {
        "lots": lots,
        "net_total": _money(net_total),
        "treasury": _money(treasury),
        "reconciled": net_total == treasury,
        "min_days": min_days,
        "reserve": _money(reserve),
        "fee": _num(fee, 2),
    }


def _solve_cert(doc):
    prefix = doc.p("pre").strip()
    digits = _int(doc.p("digits"), "digits")
    statute = doc.p("cite").strip()
    invoice = _date(doc.date, "date")
    citation_ok = CITATION.match(statute) is not None
    certs = []
    compliant = 0
    defective = 0
    for row in doc.rows:
        number = _field(row, "no", "f1").strip()
        expiry = _date(_field(row, "exp", "f2"), "exp")
        name_ok = _flag(_field(row, "name", "f3"), "name")
        body = number[len(prefix) :] if number.startswith(prefix) else ""
        format_ok = number.startswith(prefix) and len(body) == digits and body.isdigit()
        expired = expiry < invoice
        reasons = []
        if not format_ok:
            reasons.append("format")
        if expired:
            reasons.append("expired")
        if not name_ok:
            reasons.append("name")
        if not citation_ok:
            reasons.append("citation")
        if reasons:
            defective += 1
        else:
            compliant += 1
        certs.append({"id": doc.row_id(row), "no": number, "exp": expiry.isoformat(), "format_ok": format_ok, "expired": expired, "name_ok": name_ok, "compliant": not reasons, "reasons": reasons})
    return {
        "prefix": prefix,
        "digits": digits,
        "statute": statute,
        "citation_ok": citation_ok,
        "invoice": invoice.isoformat(),
        "certs": certs,
        "compliant": compliant,
        "defective": defective,
    }


def _solve_brand(doc):
    brand = doc.p("domain").strip().lower()
    limit = _int(doc.p("dist"), "dist")
    domains = []
    takedowns = 0
    monitors = 0
    clean = 0
    for row in doc.rows:
        host = _field(row, "host", "f1").strip().lower()
        authenticated = _flag(_field(row, "auth", "f2"), "auth")
        distance = _edit_distance(host, brand)
        lookalike = 1 <= distance <= limit
        if lookalike and authenticated:
            action = "takedown"
            takedowns += 1
        elif lookalike:
            action = "monitor"
            monitors += 1
        else:
            action = "ignore"
            clean += 1
        domains.append({"id": doc.row_id(row), "domain": host, "distance": distance, "authenticated": authenticated, "lookalike": lookalike, "action": action})
    return {
        "brand": brand,
        "max_distance": limit,
        "domains": domains,
        "takedowns": takedowns,
        "monitors": monitors,
        "clean": clean,
        "overall": takedowns == 0,
    }


def _solve_venue(doc):
    law = doc.p("law").strip().upper()
    forum = doc.p("forum").strip().lower()
    seat = doc.p("seat").strip()
    clauses = []
    compliant = 0
    selected = "none"
    for row in doc.rows:
        row_law = _field(row, "law", "f1").strip().upper()
        row_forum = _field(row, "forum", "f2").strip().lower()
        jury = _field(row, "jury", "f3").strip().lower()
        fees = _field(row, "fees", "f4").strip().lower()
        reasons = []
        if row_law != law:
            reasons.append("law")
        if row_forum != forum:
            reasons.append("forum")
        if jury != "waived":
            reasons.append("jury")
        if fees != "prevailing":
            reasons.append("fees")
        if not reasons:
            compliant += 1
            if selected == "none":
                selected = doc.row_id(row)
        clauses.append({"id": doc.row_id(row), "law": row_law, "forum": row_forum, "jury": jury, "fees": fees, "compliant": not reasons, "reasons": reasons})
    jury_waiver = False
    fee_shifting = False
    for clause in clauses:
        if clause["id"] == selected:
            jury_waiver = clause["jury"] == "waived"
            fee_shifting = clause["fees"] == "prevailing"
    return {
        "law": law,
        "forum": forum,
        "seat": seat,
        "clauses": clauses,
        "compliant": compliant,
        "selected": selected,
        "jury_waiver": jury_waiver,
        "fee_shifting": fee_shifting,
    }


def _solve_gpc(doc):
    signal = doc.p("signal").strip()
    exempt = doc.p("exempt").strip()
    exempt_set = {token.strip().lower() for token in exempt.split(",") if token.strip()}
    beacons = []
    violations = 0
    suppressed = 0
    for row in doc.rows:
        kind = _field(row, "kind", "f1").lower()
        action = _field(row, "action", "f2").lower()
        fired = action == "fired"
        violation = fired and kind not in exempt_set
        if violation:
            violations += 1
        if action == "blocked":
            suppressed += 1
        beacons.append({"id": doc.row_id(row), "kind": kind, "action": action, "violation": violation})
    signal_ok = signal == "1"
    return {
        "signal": signal,
        "signal_ok": signal_ok,
        "exempt": sorted(exempt_set),
        "beacons": beacons,
        "violations": violations,
        "suppressed": suppressed,
        "compliant": signal_ok and violations == 0,
    }


def _solve_grants(doc):
    threshold = _dec(doc.p("thr"), "thr")
    high = _dec(doc.p("high"), "high")
    fiscal_year = _int(doc.p("fy"), "fy")
    subs = []
    triggers = 0
    total = ZERO
    for row in doc.rows:
        first = _dec(_field(row, "a", "f1"), "a")
        second = _dec(_field(row, "b", "f2"), "b")
        award = first + second
        total += award
        if award >= high:
            tier = "high"
            cadence = "quarterly"
        elif award >= threshold:
            tier = "trigger"
            cadence = "annual"
        else:
            tier = "below"
            cadence = "desk"
        if tier != "below":
            triggers += 1
        subs.append({"id": doc.row_id(row), "award": _money(award), "tier": tier, "cadence": cadence})
    return {
        "fiscal_year": fiscal_year,
        "threshold": _money(threshold),
        "high_threshold": _money(high),
        "subrecipients": subs,
        "triggers": triggers,
        "total_award": _money(total),
    }


def _solve_price(doc):
    iff = _dec(doc.p("iff"), "iff")
    sin = doc.p("sin").strip()
    sin_ok = FIVE_DIGIT.match(sin) is not None
    lines = []
    overcharge_total = ZERO
    iff_total = ZERO
    compliant = 0
    defective = 0
    for row in doc.rows:
        price = _dec(_field(row, "price", "f1"), "price")
        ceiling = _dec(_field(row, "ceiling", "f2"), "ceiling")
        qty = _int(_field(row, "qty", "f3"), "qty")
        over = max(ZERO, price - ceiling) * qty
        fee = price * qty * iff / HUNDRED
        overcharge_total += over
        iff_total += fee
        ok = price <= ceiling
        if ok:
            compliant += 1
        else:
            defective += 1
        lines.append({"id": doc.row_id(row), "price": _money(price), "ceiling": _money(ceiling), "qty": qty, "over": _money(over), "iff": _money(fee), "compliant": ok})
    return {
        "sin": sin,
        "sin_ok": sin_ok,
        "iff_pct": _num(iff, 2),
        "lines": lines,
        "overcharge_total": _money(overcharge_total),
        "iff_total": _money(iff_total),
        "compliant": compliant,
        "defective": defective,
        "overall": defective == 0 and sin_ok,
    }


def _solve_h1b(doc):
    prevailing = _dec(doc.p("prev"), "prev")
    filed = _date(doc.p("filed"), "filed")
    posts = []
    compliant = 0
    defective = 0
    for row in doc.rows:
        wage = _dec(_field(row, "wage", "f1"), "wage")
        posted = _date(_field(row, "posted", "f2"), "posted")
        paf = _flag(_field(row, "paf", "f3"), "paf")
        wage_ok = wage >= prevailing
        lag = _business_days(filed, posted) if posted >= filed else 0
        window_end = _add_business_days(posted, NOTICE_DAYS)
        ok = wage_ok and paf and posted >= filed
        if ok:
            compliant += 1
        else:
            defective += 1
        posts.append({"id": doc.row_id(row), "wage": _money(wage), "wage_ok": wage_ok, "posted": posted.isoformat(), "lag_business": lag, "window_end": window_end.isoformat(), "paf_ok": paf, "compliant": ok})
    return {
        "prevailing_wage": _money(prevailing),
        "filed": filed.isoformat(),
        "notice_days": NOTICE_DAYS,
        "posts": posts,
        "compliant": compliant,
        "defective": defective,
        "overall": defective == 0,
    }


def _solve_design(doc):
    expected = _int(doc.p("views"), "views")
    step = _dec(doc.p("step"), "step")
    sheets = []
    total = 0
    contiguous = True
    previous_to = None
    first_from = None
    last_to = None
    disclaimer_ok = True
    pair_ok = False
    for index, row in enumerate(doc.rows):
        start = _dec(_field(row, "from", "f1"), "from")
        end = _dec(_field(row, "to", "f2"), "to")
        disclaimer = _flag(_field(row, "disc", "f3"), "disc")
        count = 0
        if end >= start:
            count = int(((end - start) / step)) + 1
        total += count
        if previous_to is not None and start != previous_to + step:
            contiguous = False
        if first_from is None:
            first_from = start
        if index == 0 and start == Decimal("1.1") and end >= Decimal("1.2"):
            pair_ok = True
        previous_to = end
        last_to = end
        if not disclaimer:
            disclaimer_ok = False
        sheets.append({"id": doc.row_id(row), "from": _num(start, 1), "to": _num(end, 1), "views": count, "disclaimer": disclaimer})
    expected_last = ONE + Decimal(expected - 1) * step
    return {
        "expected_views": expected,
        "sheets": sheets,
        "total_views": total,
        "contiguous": contiguous,
        "first_ok": first_from == Decimal("1.1"),
        "last_ok": last_to == expected_last,
        "pair_ok": pair_ok,
        "disclaimer_ok": disclaimer_ok,
        "compliant": contiguous and first_from == Decimal("1.1") and last_to == expected_last and pair_ok and disclaimer_ok and total == expected,
    }


def _solve_rma(doc):
    sla = _int(doc.p("sla"), "sla")
    cap = _int(doc.p("cap"), "cap")
    kyhd = _flag(doc.p("kyhd"), "kyhd")
    drives = []
    compliant = 0
    defective = 0
    for row in doc.rows:
        dtype = _field(row, "type", "f1").lower()
        state = _field(row, "state", "f2").lower()
        action = _field(row, "action", "f3").lower()
        wiped = _flag(_field(row, "wiped", "f4"), "wiped")
        faults = []
        if kyhd and state == "failed" and action == "return":
            faults.append("kyhd")
        if state == "failed" and action == "resale" and (dtype == "ssd" or not wiped):
            faults.append("sanitize")
        if state == "failed" and action == "keep" and not wiped:
            faults.append("wipe")
        if faults:
            defective += 1
        else:
            compliant += 1
        drives.append({"id": doc.row_id(row), "type": dtype, "state": state, "action": action, "wiped": wiped, "compliant": not faults, "faults": faults})
    sla_ok = sla <= cap
    return {
        "sla_hours": sla,
        "sla_cap": cap,
        "sla_ok": sla_ok,
        "kyhd": kyhd,
        "drives": drives,
        "compliant": compliant,
        "defective": defective,
        "overall": sla_ok and defective == 0,
    }


def _solve_accounting(doc):
    years = _int(doc.p("years"), "years")
    basis = doc.p("basis").strip()
    asof = _date(doc.date, "date")
    window_start = _add_years(asof, -years)
    disclosures = []
    included = 0
    excluded = 0
    for row in doc.rows:
        when = _date(_field(row, "date", "f1"), "date")
        purpose = _field(row, "purpose", "f2").strip().lower()
        tpo = _flag(_field(row, "tpo", "f3"), "tpo")
        in_window = window_start <= when <= asof
        if tpo:
            reason = "tpo"
        elif not in_window:
            reason = "outside"
        else:
            reason = "included"
        keep = reason == "included"
        if keep:
            included += 1
        else:
            excluded += 1
        disclosures.append({"id": doc.row_id(row), "date": when.isoformat(), "purpose": purpose, "tpo": tpo, "included": keep, "reason": reason})
    return {
        "lookback_years": years,
        "basis": basis,
        "asof": asof.isoformat(),
        "window_start": window_start.isoformat(),
        "disclosures": disclosures,
        "included": included,
        "excluded": excluded,
    }


def _solve_basa(doc):
    prime = _int(doc.p("prime"), "prime")
    required = _int(doc.p("flow"), "flow")
    subs = []
    compliant = 0
    defective = 0
    for row in doc.rows:
        days = _int(_field(row, "days", "f1"), "days")
        safeguard = _flag(_field(row, "safeguard", "f2"), "safeguard")
        termination = _flag(_field(row, "termination", "f3"), "termination")
        faults = []
        if days > prime:
            faults.append("breach")
        if not safeguard:
            faults.append("safeguard")
        if not termination:
            faults.append("termination")
        if faults:
            defective += 1
        else:
            compliant += 1
        subs.append({"id": doc.row_id(row), "breach_days": days, "safeguard": safeguard, "termination": termination, "compliant": not faults, "faults": faults})
    return {
        "prime_days": prime,
        "required_flowdowns": required,
        "subs": subs,
        "compliant": compliant,
        "defective": defective,
        "overall": defective == 0,
    }


def _solve_breach(doc):
    residents = _int(doc.p("res"), "res")
    encrypted = _flag(doc.p("enc"), "enc")
    mitigation = _flag(doc.p("mitig"), "mitig")
    discovered = _date(doc.date, "date")
    points = {"low": 1, "med": 2, "high": 3}
    factors = []
    score = 0
    for row in doc.rows:
        name = _field(row, "factor", "f1").lower()
        level = _field(row, "level", "f2").lower()
        if level not in points:
            _fail("bad risk level")
        score += points[level]
        factors.append({"id": doc.row_id(row), "factor": name, "level": level})
    if not mitigation:
        score += 2
    if score >= RISK_HIGH:
        risk = "high"
    elif score >= RISK_CUTOFF:
        risk = "medium"
    else:
        risk = "low"
    hhs = discovered + timedelta(days=HHS_DAYS)
    media_required = residents > MEDIA_RESIDENTS
    safe_harbor = encrypted
    return {
        "residents": residents,
        "encrypted": encrypted,
        "mitigation": mitigation,
        "discovered": discovered.isoformat(),
        "factors": factors,
        "score": score,
        "risk": risk,
        "safe_harbor": safe_harbor,
        "reportable": (not safe_harbor) and score >= RISK_CUTOFF,
        "hhs_notice": hhs.isoformat(),
        "media_required": media_required,
        "media_notice": hhs.isoformat() if media_required else "none",
    }


def _solve_matrix(doc):
    prefix = doc.p("prefix").strip()
    declared = _int(doc.p("total"), "total")
    specs = []
    required_count = 0
    addressable_count = 0
    compliant = 0
    defective = 0
    for row in doc.rows:
        section = _field(row, "section", "f1").strip()
        spec_type = _field(row, "type", "f2").lower()
        status = _field(row, "status", "f3").lower()
        rationale = _flag(_field(row, "rationale", "f4"), "rationale")
        faults = []
        if SECTION.match(section) is None or not section.startswith(prefix):
            faults.append("section")
        if spec_type == "required":
            required_count += 1
            if status != "met":
                faults.append("required")
        elif spec_type == "addressable":
            addressable_count += 1
            if status == "missing" and not rationale:
                faults.append("rationale")
        else:
            faults.append("type")
        if faults:
            defective += 1
        else:
            compliant += 1
        specs.append({"id": doc.row_id(row), "section": section, "type": spec_type, "status": status, "rationale": rationale, "compliant": not faults, "faults": faults})
    return {
        "prefix": prefix,
        "spec_count": declared,
        "required_count": required_count,
        "addressable_count": addressable_count,
        "specs": specs,
        "compliant": compliant,
        "defective": defective,
        "overall": defective == 0 and declared == len(specs),
    }


def _solve_harbor(doc):
    zip3 = doc.p("zip3").strip()
    cap = _int(doc.p("cap"), "cap")
    columns = []
    violations = 0
    compliant_count = 0
    for row in doc.rows:
        kind = _field(row, "kind", "f1").lower()
        sample = _field(row, "sample", "f2").strip()
        reasons = []
        if kind == "zip":
            if FIVE_DIGIT.match(sample) and not sample.startswith(zip3):
                reasons.append("zip")
        elif kind == "age":
            if sample.isdigit() and int(sample) > cap:
                reasons.append("age")
        elif kind == "date":
            if SHORT_DATE.match(sample):
                reasons.append("date")
        elif kind == "mrn":
            reasons.append("mrn")
        elif kind == "serial":
            reasons.append("serial")
        else:
            reasons.append("unknown")
        if reasons:
            violations += 1
        else:
            compliant_count += 1
        columns.append({"id": doc.row_id(row), "kind": kind, "sample": sample, "compliant": not reasons, "reasons": reasons})
    return {
        "zip3": zip3,
        "age_cap": cap,
        "columns": columns,
        "violations": violations,
        "compliant_count": compliant_count,
        "overall": violations == 0,
    }


SOLVERS = {
    "leg-gov-closeout-release-audit": _solve_closeout,
    "leg-gov-foia-carveout-clause": _solve_foia,
    "leg-gov-ip-data-rights-legend": _solve_legend,
    "leg-gov-lease-gsa-escalation": _solve_lease,
    "leg-gov-option-year-exercise": _solve_option,
    "leg-gov-surplus-auction-audit": _solve_surplus,
    "leg-gov-tax-exempt-cert-audit": _solve_cert,
    "leg-gov-trademark-anti-spoof": _solve_brand,
    "leg-governing-law-venue-card": _solve_venue,
    "leg-gpc-optout-header-audit": _solve_gpc,
    "leg-grant-single-audit-screen": _solve_grants,
    "leg-gsa-naspo-price-ceiling": _solve_price,
    "leg-h1b-paf-wage-posting-qa": _solve_h1b,
    "leg-hague-design-view-audit": _solve_design,
    "leg-hardware-rma-media-sanitize": _solve_rma,
    "leg-hipaa-accounting-disclose": _solve_accounting,
    "leg-hipaa-basa-flowdown-audit": _solve_basa,
    "leg-hipaa-breach-4factor-score": _solve_breach,
    "leg-hipaa-safeguard-eval-lint": _solve_matrix,
    "leg-hipaa-safeharbor-csv-audit": _solve_harbor,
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
    return {
        "task_id": task_id,
        "entity": doc.entity,
        "date": doc.date,
        "result": result,
        "proof": _digest(payload),
    }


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
FIX_GROUND = "FIX: every record id must be copied into the result"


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
    blob = json.dumps(obj.get("result"), sort_keys=True, ensure_ascii=True)
    if any(row.get("id") and row.get("id") not in blob for row in doc.rows):
        _issue(issues, FIX_GROUND)
    return issues


def _grade_core(obj, expected):
    issues = []
    for key in ("task_id", "entity", "date", "result", "proof"):
        if obj.get(key) != expected.get(key):
            _issue(issues, "FIX: " + key + " differs from the expected result")
    if set(obj) != set(expected):
        _issue(issues, "FIX: top level keys differ from the expected result")
    return issues


def _grade_closeout(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    if _dec_value(result.get("delta")) != _dec_value(result.get("settled")) - _dec_value(result.get("billed")):
        _issue(issues, "FIX: settlement delta must equal settled minus billed indirect cost")
    if _dec_value(result.get("balance")) != _dec_value(result.get("voucher")) - _dec_value(result.get("paid")):
        _issue(issues, "FIX: voucher balance must equal the final voucher minus the amount paid")
    items = result.get("items") or []
    if (result.get("done") or 0) + (result.get("open") or 0) != len(items):
        _issue(issues, "FIX: done and open counts must cover every checklist item")
    if bool(result.get("zero_balance")) != (_dec_value(result.get("balance")) == ZERO):
        _issue(issues, "FIX: zero balance must follow the voucher balance")
    if bool(result.get("ready")) != (bool(result.get("zero_balance")) and result.get("open") == 0):
        _issue(issues, "FIX: closeout readiness must follow the balance and open items")
    return issues


def _grade_foia(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    clauses = result.get("clauses") or []
    if (result.get("compliant") or 0) + (result.get("defective") or 0) != len(clauses):
        _issue(issues, "FIX: compliant and defective counts must cover every clause")
    if bool(result.get("enforceable")) != (result.get("defective") == 0):
        _issue(issues, "FIX: enforceability must follow the defective count")
    for clause in clauses:
        if bool(clause.get("compliant")) != (not clause.get("reasons")):
            _issue(issues, "FIX: a clause with defects cannot be compliant")
    if _dec_value(doc.p("max")) < 0:
        _issue(issues, "FIX: the maximum confidentiality term cannot be negative")
    return issues


def _grade_legend(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    deliverables = result.get("deliverables") or []
    if (result.get("compliant") or 0) + (result.get("defective") or 0) != len(deliverables):
        _issue(issues, "FIX: compliant and defective counts must cover every deliverable")
    for item, source in zip(deliverables, doc.rows):
        rights = item.get("rights")
        number_ok = _flag(source.get("f2"), "num")
        name_ok = _flag(source.get("f3"), "name")
        want = []
        if rights in ("limited", "restricted"):
            if not number_ok:
                want.append("contract")
            if not name_ok:
                want.append("name")
        elif rights == "gpr":
            if number_ok != name_ok:
                want.append("legend")
        if list(item.get("gaps") or []) != want:
            _issue(issues, "FIX: legend gaps must follow the rights marking and the two exact fields")
        if bool(item.get("compliant")) != (not want):
            _issue(issues, "FIX: a marked deliverable with gaps cannot be compliant")
    if bool(result.get("audit_ok")) != (bool(result.get("clause_ok")) and result.get("defective") == 0):
        _issue(issues, "FIX: audit status must follow the clause and the defective count")
    return issues


def _grade_lease(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    base = _dec_value(result.get("base"))
    share = _dec_value(doc.p("share"))
    cap = _dec_value(result.get("cap"))
    rows = result.get("rows") or []
    total = ZERO
    capped = 0
    for row, source in zip(rows, doc.rows):
        escalation = _dec_value(row.get("escalation"))
        tax_share = _dec_value(row.get("tax_share"))
        if escalation != _dec_value(_money(base * min(_dec_value(row.get("cpi")), cap) / HUNDRED)):
            _issue(issues, "FIX: escalation must apply the capped CPI to the base operating cost")
        if tax_share != _dec_value(_money(_dec_value(source.get("f2")) * share / HUNDRED)):
            _issue(issues, "FIX: tax share must follow the lease share percentage")
        if _dec_value(row.get("rent")) != _dec_value(_money(base + escalation + tax_share)):
            _issue(issues, "FIX: rent must tie to base plus escalation plus tax share")
        total += _dec_value(row.get("rent"))
        if row.get("capped"):
            capped += 1
    if _dec_value(result.get("annual_total")) != _dec_value(_money(total)):
        _issue(issues, "FIX: annual total must sum every year rent")
    if (result.get("capped_count") or 0) != capped:
        _issue(issues, "FIX: capped count must follow the capped years")
    return issues


def _grade_option(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    previous = _dec_value(doc.p("base"))
    cap = _dec_value(doc.p("cap"))
    cursor = _date(doc.date, "date")
    for row in result.get("rows") or []:
        pct = _dec_value(row.get("pct"))
        want = _dec_value(_money(previous * (ONE + min(pct, cap) / HUNDRED)))
        if _dec_value(row.get("ceiling")) != want:
            _issue(issues, "FIX: each option ceiling must compound the capped percentage")
        term_start = _date(row.get("start"), "start")
        if term_start != cursor:
            _issue(issues, "FIX: option terms must run back to back")
        term_end = _date(row.get("end"), "end")
        if term_end != _add_years(term_start, 1) - timedelta(days=1):
            _issue(issues, "FIX: option terms must cover twelve months")
        if _date(row.get("notice"), "notice") != term_end - timedelta(days=_int(doc.p("notice"), "notice")):
            _issue(issues, "FIX: notice date must sit the notice days before term end")
        if _date(row.get("last_call"), "last_call") != term_end - timedelta(days=_int(doc.p("short"), "short")):
            _issue(issues, "FIX: last call date must sit the short notice days before term end")
        previous = _dec_value(row.get("ceiling"))
        cursor = term_end + timedelta(days=1)
    if _dec_value(result.get("final_ceiling")) != previous:
        _issue(issues, "FIX: final ceiling must equal the last option ceiling")
    return issues


def _grade_surplus(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    fee = _dec_value(doc.p("fee"))
    total = ZERO
    for row in result.get("lots") or []:
        if bool(row.get("eligible")) != (not row.get("faults")):
            _issue(issues, "FIX: a lot with faults cannot be eligible")
        want = _dec_value(_money(_dec_value(row.get("bid")) * (HUNDRED - fee) / HUNDRED)) if row.get("eligible") else ZERO
        if _dec_value(row.get("net")) != want:
            _issue(issues, "FIX: net proceeds must follow the commission on eligible lots")
        total += _dec_value(row.get("net"))
    if _dec_value(result.get("net_total")) != _dec_value(_money(total)):
        _issue(issues, "FIX: net total must sum every lot net")
    if bool(result.get("reconciled")) != (_dec_value(result.get("net_total")) == _dec_value(result.get("treasury"))):
        _issue(issues, "FIX: reconciliation must compare the net total with the treasury deposit")
    return issues


def _grade_cert(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    prefix = result.get("prefix") or ""
    digits = result.get("digits") or 0
    invoice = _date(result.get("invoice"), "invoice")
    for item in result.get("certs") or []:
        body = item.get("no", "")[len(prefix) :]
        format_ok = str(item.get("no", "")).startswith(prefix) and len(body) == digits and body.isdigit()
        if bool(item.get("format_ok")) != format_ok:
            _issue(issues, "FIX: certificate format must follow the prefix and digit count")
        if bool(item.get("expired")) != (_date(item.get("exp"), "exp") < invoice):
            _issue(issues, "FIX: expiry must be compared with the invoice date")
        if bool(item.get("compliant")) != (not item.get("reasons")):
            _issue(issues, "FIX: a certificate with defects cannot be compliant")
    return issues


def _grade_brand(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    brand = result.get("brand") or ""
    limit = result.get("max_distance") or 0
    for item in result.get("domains") or []:
        distance = _edit_distance(item.get("domain", ""), brand)
        if item.get("distance") != distance:
            _issue(issues, "FIX: edit distance must be measured against the brand domain")
        if bool(item.get("lookalike")) != (1 <= distance <= limit):
            _issue(issues, "FIX: lookalike must follow the edit distance limit")
        if item.get("lookalike") and item.get("authenticated"):
            if item.get("action") != "takedown":
                _issue(issues, "FIX: an authenticated lookalike needs a takedown")
        elif item.get("lookalike") and item.get("action") != "monitor":
            _issue(issues, "FIX: an unauthenticated lookalike is monitored")
    return issues


def _grade_venue(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    clauses = result.get("clauses") or []
    selected = "none"
    for clause in clauses:
        if bool(clause.get("compliant")) != (not clause.get("reasons")):
            _issue(issues, "FIX: a clause with defects cannot be compliant")
        if clause.get("compliant") and selected == "none":
            selected = clause.get("id")
    if result.get("selected") != selected:
        _issue(issues, "FIX: the selected clause must be the first compliant one")
    if bool(result.get("jury_waiver")) != any(clause.get("id") == selected and clause.get("jury") == "waived" for clause in clauses):
        _issue(issues, "FIX: the jury waiver must come from the selected clause")
    if bool(result.get("fee_shifting")) != any(clause.get("id") == selected and clause.get("fees") == "prevailing" for clause in clauses):
        _issue(issues, "FIX: fee shifting must come from the selected clause")
    return issues


def _grade_gpc(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    exempt = {str(value).strip().lower() for value in result.get("exempt") or []}
    violations = 0
    for beacon in result.get("beacons") or []:
        want = beacon.get("action") == "fired" and beacon.get("kind") not in exempt
        if bool(beacon.get("violation")) != want:
            _issue(issues, "FIX: a beacon is a violation only when it fires outside the exempt list")
        if want:
            violations += 1
    if (result.get("violations") or 0) != violations:
        _issue(issues, "FIX: violation count must follow the beacon rows")
    if bool(result.get("signal_ok")) != (str(result.get("signal")) == "1"):
        _issue(issues, "FIX: the signal flag must follow the header value")
    if bool(result.get("compliant")) != (bool(result.get("signal_ok")) and violations == 0):
        _issue(issues, "FIX: compliance needs the signal and no violations")
    return issues


def _grade_grants(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    threshold = _dec_value(result.get("threshold"))
    high = _dec_value(result.get("high_threshold"))
    triggers = 0
    total = ZERO
    for sub in result.get("subrecipients") or []:
        award = _dec_value(sub.get("award"))
        total += award
        if award >= high:
            want_tier, want_cadence = "high", "quarterly"
        elif award >= threshold:
            want_tier, want_cadence = "trigger", "annual"
        else:
            want_tier, want_cadence = "below", "desk"
        if sub.get("tier") != want_tier or sub.get("cadence") != want_cadence:
            _issue(issues, "FIX: tier and cadence must follow the award thresholds")
        if want_tier != "below":
            triggers += 1
    if (result.get("triggers") or 0) != triggers:
        _issue(issues, "FIX: trigger count must follow the subrecipient tiers")
    if _dec_value(result.get("total_award")) != _dec_value(_money(total)):
        _issue(issues, "FIX: total award must sum every subrecipient")
    return issues


def _grade_price(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    over_total = ZERO
    iff_total = ZERO
    defective = 0
    iff = _dec_value(result.get("iff_pct"))
    for line in result.get("lines") or []:
        price = _dec_value(line.get("price"))
        ceiling = _dec_value(line.get("ceiling"))
        qty = line.get("qty") or 0
        want_over = _dec_value(_money(max(ZERO, price - ceiling) * qty))
        want_iff = _dec_value(_money(price * qty * iff / HUNDRED))
        if _dec_value(line.get("over")) != want_over:
            _issue(issues, "FIX: overcharge must follow the ceiling difference and quantity")
        if _dec_value(line.get("iff")) != want_iff:
            _issue(issues, "FIX: industrial funding fee must follow the price and quantity")
        if bool(line.get("compliant")) != (price <= ceiling):
            _issue(issues, "FIX: a line above the ceiling is not compliant")
        over_total += want_over
        iff_total += want_iff
        if price > ceiling:
            defective += 1
    if _dec_value(result.get("overcharge_total")) != _dec_value(_money(over_total)):
        _issue(issues, "FIX: total overcharge must sum every line")
    if _dec_value(result.get("iff_total")) != _dec_value(_money(iff_total)):
        _issue(issues, "FIX: total fee must sum every line fee")
    if (result.get("defective") or 0) != defective:
        _issue(issues, "FIX: defective count must follow the line prices")
    if bool(result.get("overall")) != (defective == 0 and bool(result.get("sin_ok"))):
        _issue(issues, "FIX: overall status needs clean lines and a valid SIN")
    return issues


def _grade_h1b(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    prevailing = _dec_value(result.get("prevailing_wage"))
    filed = _date(result.get("filed"), "filed")
    for post in result.get("posts") or []:
        if bool(post.get("wage_ok")) != (_dec_value(post.get("wage")) >= prevailing):
            _issue(issues, "FIX: wage status must compare the offered wage with the prevailing wage")
        posted = _date(post.get("posted"), "posted")
        if post.get("lag_business") != (_business_days(filed, posted) if posted >= filed else 0):
            _issue(issues, "FIX: lag must count business days after filing")
        if _date(post.get("window_end"), "window_end") != _add_business_days(posted, NOTICE_DAYS):
            _issue(issues, "FIX: the notice window must add ten business days to posting")
        want = bool(post.get("wage_ok")) and bool(post.get("paf_ok")) and posted >= filed
        if bool(post.get("compliant")) != want:
            _issue(issues, "FIX: posting compliance needs the wage, the file and a valid date")
    return issues


def _grade_design(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    step = _dec_value(doc.p("step"))
    total = 0
    previous = None
    contiguous = True
    first = None
    last = None
    disclaimer = True
    for sheet in result.get("sheets") or []:
        start = _dec_value(sheet.get("from"))
        end = _dec_value(sheet.get("to"))
        count = int((end - start) / step) + 1 if end >= start else 0
        if sheet.get("views") != count:
            _issue(issues, "FIX: sheet view count must cover the numbered span")
        if previous is not None and start != previous + step:
            contiguous = False
        if first is None:
            first = start
        previous = end
        last = end
        if not sheet.get("disclaimer"):
            disclaimer = False
        total += count
    if (result.get("total_views") or 0) != total:
        _issue(issues, "FIX: total views must sum every sheet")
    if bool(result.get("contiguous")) != contiguous:
        _issue(issues, "FIX: the contiguous flag must follow the sheet numbering")
    if bool(result.get("first_ok")) != (first == Decimal("1.1")):
        _issue(issues, "FIX: the first view must be 1.1")
    expected_last = ONE + Decimal((result.get("expected_views") or 0) - 1) * step
    if bool(result.get("last_ok")) != (last == expected_last):
        _issue(issues, "FIX: the last view must close the expected span")
    if bool(result.get("disclaimer_ok")) != disclaimer:
        _issue(issues, "FIX: the disclaimer flag must cover every sheet")
    if bool(result.get("compliant")) != (bool(result.get("contiguous")) and bool(result.get("first_ok")) and bool(result.get("last_ok")) and bool(result.get("pair_ok")) and bool(result.get("disclaimer_ok"))):
        _issue(issues, "FIX: design compliance needs numbering, pairs and the disclaimer")
    return issues


def _grade_rma(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    kyhd = bool(result.get("kyhd"))
    for drive in result.get("drives") or []:
        faults = []
        if kyhd and drive.get("state") == "failed" and drive.get("action") == "return":
            faults.append("kyhd")
        if drive.get("state") == "failed" and drive.get("action") == "resale" and (drive.get("type") == "ssd" or not drive.get("wiped")):
            faults.append("sanitize")
        if drive.get("state") == "failed" and drive.get("action") == "keep" and not drive.get("wiped"):
            faults.append("wipe")
        if list(drive.get("faults") or []) != faults:
            _issue(issues, "FIX: drive faults must follow the retention and sanitization rules")
        if bool(drive.get("compliant")) != (not faults):
            _issue(issues, "FIX: a drive with faults cannot be compliant")
    if bool(result.get("sla_ok")) != ((result.get("sla_hours") or 0) <= (result.get("sla_cap") or 0)):
        _issue(issues, "FIX: SLA status must compare the promised hours with the cap")
    if bool(result.get("overall")) != (bool(result.get("sla_ok")) and result.get("defective") == 0):
        _issue(issues, "FIX: overall status needs the SLA and every drive")
    return issues


def _grade_accounting(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    years = result.get("lookback_years") or 0
    asof = _date(result.get("asof"), "asof")
    start = _add_years(asof, -years)
    if _date(result.get("window_start"), "window_start") != start:
        _issue(issues, "FIX: the lookback window must start the years before the request date")
    included = 0
    excluded = 0
    for item in result.get("disclosures") or []:
        when = _date(item.get("date"), "date")
        in_window = start <= when <= asof
        if item.get("tpo"):
            want = "tpo"
        elif not in_window:
            want = "outside"
        else:
            want = "included"
        if item.get("reason") != want:
            _issue(issues, "FIX: disclosure reasons must follow the window and TPO exclusion")
        if bool(item.get("included")) != (want == "included"):
            _issue(issues, "FIX: inclusion must follow the reason")
        if want == "included":
            included += 1
        else:
            excluded += 1
    if (result.get("included") or 0) != included or (result.get("excluded") or 0) != excluded:
        _issue(issues, "FIX: included and excluded counts must cover every disclosure")
    return issues


def _grade_basa(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    prime = result.get("prime_days") or 0
    for sub in result.get("subs") or []:
        faults = []
        if (sub.get("breach_days") or 0) > prime:
            faults.append("breach")
        if not sub.get("safeguard"):
            faults.append("safeguard")
        if not sub.get("termination"):
            faults.append("termination")
        if list(sub.get("faults") or []) != faults:
            _issue(issues, "FIX: downstream faults must follow the deadline and flowdown flags")
        if bool(sub.get("compliant")) != (not faults):
            _issue(issues, "FIX: a subcontractor with faults cannot be compliant")
    return issues


def _grade_breach(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    points = {"low": 1, "med": 2, "high": 3}
    score = 0
    for factor in result.get("factors") or []:
        level = factor.get("level")
        if level not in points:
            _issue(issues, "FIX: every factor needs a low, med or high level")
            continue
        score += points[level]
    if not result.get("mitigation"):
        score += 2
    if (result.get("score") or 0) != score:
        _issue(issues, "FIX: the risk score must sum the four factors")
    discovered = _date(result.get("discovered"), "discovered")
    if _date(result.get("hhs_notice"), "hhs_notice") != discovered + timedelta(days=HHS_DAYS):
        _issue(issues, "FIX: the HHS notice date must sit sixty days after discovery")
    if bool(result.get("reportable")) != ((not bool(result.get("safe_harbor"))) and score >= RISK_CUTOFF):
        _issue(issues, "FIX: reportability needs the score cutoff and no safe harbor")
    if bool(result.get("media_required")) != ((result.get("residents") or 0) > MEDIA_RESIDENTS):
        _issue(issues, "FIX: media notice is required above five hundred residents")
    return issues


def _grade_matrix(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    required = 0
    addressable = 0
    for spec in result.get("specs") or []:
        if spec.get("type") == "required":
            required += 1
        elif spec.get("type") == "addressable":
            addressable += 1
        faults = []
        if not str(spec.get("section", "")).isdigit() or not str(spec.get("section", "")).startswith(str(result.get("prefix", ""))):
            faults.append("section")
        if spec.get("type") == "required" and spec.get("status") != "met":
            faults.append("required")
        if spec.get("type") == "addressable" and spec.get("status") == "missing" and not spec.get("rationale"):
            faults.append("rationale")
        if spec.get("type") not in ("required", "addressable"):
            faults.append("type")
        if list(spec.get("faults") or []) != faults:
            _issue(issues, "FIX: spec faults must follow the security rule matrix")
    if (result.get("required_count") or 0) != required or (result.get("addressable_count") or 0) != addressable:
        _issue(issues, "FIX: required and addressable counts must cover every spec")
    if (result.get("spec_count") or 0) != len(result.get("specs") or []):
        _issue(issues, "FIX: the declared spec count must match the rows")
    return issues


def _grade_harbor(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    zip3 = result.get("zip3") or ""
    cap = result.get("age_cap") or 0
    violations = 0
    for column in result.get("columns") or []:
        kind = column.get("kind")
        sample = str(column.get("sample", ""))
        want = False
        if kind == "zip":
            want = bool(FIVE_DIGIT.match(sample)) and not sample.startswith(zip3)
        elif kind == "age":
            want = sample.isdigit() and int(sample) > cap
        elif kind == "date":
            want = bool(SHORT_DATE.match(sample))
        elif kind in ("mrn", "serial", "unknown"):
            want = True
        if bool(column.get("compliant")) != (not want):
            _issue(issues, "FIX: column compliance must follow the safe harbor identifier rules")
        if want:
            violations += 1
    if (result.get("violations") or 0) != violations:
        _issue(issues, "FIX: violation count must follow the scanned columns")
    return issues


GRADERS = {
    "leg-gov-closeout-release-audit": _grade_closeout,
    "leg-gov-foia-carveout-clause": _grade_foia,
    "leg-gov-ip-data-rights-legend": _grade_legend,
    "leg-gov-lease-gsa-escalation": _grade_lease,
    "leg-gov-option-year-exercise": _grade_option,
    "leg-gov-surplus-auction-audit": _grade_surplus,
    "leg-gov-tax-exempt-cert-audit": _grade_cert,
    "leg-gov-trademark-anti-spoof": _grade_brand,
    "leg-governing-law-venue-card": _grade_venue,
    "leg-gpc-optout-header-audit": _grade_gpc,
    "leg-grant-single-audit-screen": _grade_grants,
    "leg-gsa-naspo-price-ceiling": _grade_price,
    "leg-h1b-paf-wage-posting-qa": _grade_h1b,
    "leg-hague-design-view-audit": _grade_design,
    "leg-hardware-rma-media-sanitize": _grade_rma,
    "leg-hipaa-accounting-disclose": _grade_accounting,
    "leg-hipaa-basa-flowdown-audit": _grade_basa,
    "leg-hipaa-breach-4factor-score": _grade_breach,
    "leg-hipaa-safeguard-eval-lint": _grade_matrix,
    "leg-hipaa-safeharbor-csv-audit": _grade_harbor,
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
