#!/usr/bin/env python3
"""Recompute from the original brief in the isolated checker process.

P90 stages this file alone. Grade adds task-specific reconciliations and the hidden answer.
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

TASK_IDS = (
    "leg-telemetry-pii-scrub-clause",
    "leg-terraform-state-secret-lint",
    "leg-tia-country-risk-checklist",
    "leg-tila-regz-apr-tolerance",
    "leg-tls-cert-ct-log-monitor",
    "leg-tm-abandon-revival-2mo-ics",
    "leg-tm-geographical-indication",
    "leg-trade-secret-access-tier",
    "leg-trade-secret-print-dlp-qa",
    "leg-trade-secret-vendor-nda-map",
    "leg-trademark-appstore-clone",
    "leg-trademark-coexistence-map",
    "leg-trademark-dupont-triage",
    "leg-trademark-social-handle-qa",
    "leg-transition-assistance-terms",
    "leg-travel-rule-payload-lint",
    "leg-trial-exhibit-status-tie",
    "leg-ucc1-name-continuation-qa",
    "leg-udrp-badfaith-evidence",
    "leg-ufcmjra-apostille-checklist",
)

CUE = {
    "leg-telemetry-pii-scrub-clause": "telemetry scrub clause",
    "leg-terraform-state-secret-lint": "terraform state secret lint",
    "leg-tia-country-risk-checklist": "tia six step checklist",
    "leg-tila-regz-apr-tolerance": "reg z apr tolerance",
    "leg-tls-cert-ct-log-monitor": "ct log rogue cert",
    "leg-tm-abandon-revival-2mo-ics": "tm revival window",
    "leg-tm-geographical-indication": "gi origin audit",
    "leg-trade-secret-access-tier": "trade secret acl tier",
    "leg-trade-secret-print-dlp-qa": "print dlp alert",
    "leg-trade-secret-vendor-nda-map": "vendor nda gate",
    "leg-trademark-appstore-clone": "app store clone",
    "leg-trademark-coexistence-map": "coexistence boundary",
    "leg-trademark-dupont-triage": "dupont confusion triage",
    "leg-trademark-social-handle-qa": "social handle qa",
    "leg-transition-assistance-terms": "exit assistance terms",
    "leg-travel-rule-payload-lint": "travel rule lint",
    "leg-trial-exhibit-status-tie": "trial exhibit tie",
    "leg-ucc1-name-continuation-qa": "ucc name continuation",
    "leg-udrp-badfaith-evidence": "udrp bad faith",
    "leg-ufcmjra-apostille-checklist": "apostille checklist",
}

PARAM_KEY = {
    "leg-telemetry-pii-scrub-clause": "Scrub",
    "leg-terraform-state-secret-lint": "State",
    "leg-tia-country-risk-checklist": "Tia",
    "leg-tila-regz-apr-tolerance": "Apr",
    "leg-tls-cert-ct-log-monitor": "Ct",
    "leg-tm-abandon-revival-2mo-ics": "Revival",
    "leg-tm-geographical-indication": "Gi",
    "leg-trade-secret-access-tier": "Acl",
    "leg-trade-secret-print-dlp-qa": "Print",
    "leg-trade-secret-vendor-nda-map": "Vendor",
    "leg-trademark-appstore-clone": "Store",
    "leg-trademark-coexistence-map": "Coexist",
    "leg-trademark-dupont-triage": "Dupont",
    "leg-trademark-social-handle-qa": "Handle",
    "leg-transition-assistance-terms": "Exit",
    "leg-travel-rule-payload-lint": "Travel",
    "leg-trial-exhibit-status-tie": "Exhibit",
    "leg-ucc1-name-continuation-qa": "Ucc",
    "leg-udrp-badfaith-evidence": "Udrp",
    "leg-ufcmjra-apostille-checklist": "Apostille",
}

RECORD_KEY = {
    "leg-telemetry-pii-scrub-clause": "Streams",
    "leg-terraform-state-secret-lint": "Resources",
    "leg-tia-country-risk-checklist": "Steps",
    "leg-tila-regz-apr-tolerance": "Flows",
    "leg-tls-cert-ct-log-monitor": "Certs",
    "leg-tm-abandon-revival-2mo-ics": "Notices",
    "leg-tm-geographical-indication": "Skus",
    "leg-trade-secret-access-tier": "Grants",
    "leg-trade-secret-print-dlp-qa": "Jobs",
    "leg-trade-secret-vendor-nda-map": "NdAs",
    "leg-trademark-appstore-clone": "Listings",
    "leg-trademark-coexistence-map": "Clauses",
    "leg-trademark-dupont-triage": "Hits",
    "leg-trademark-social-handle-qa": "Owners",
    "leg-transition-assistance-terms": "Terms",
    "leg-travel-rule-payload-lint": "Transfers",
    "leg-trial-exhibit-status-tie": "Exhibits",
    "leg-ucc1-name-continuation-qa": "Filings",
    "leg-udrp-badfaith-evidence": "Domains",
    "leg-ufcmjra-apostille-checklist": "Fields",
}

ZERO = Decimal(0)
ONE = Decimal(1)
CENT = Decimal("0.01")

ANGLE = re.compile(r"<[^<>\n]+>")
TASK_LINE = re.compile(r"(?i)^task\s*[:=]\s*(.+)$")
ED_MAIN = re.compile(
    r"(?i)^entity\s*[:=]\s*(?P<ent>.+?)\s*[|;]\s*(?:date|release\s+date|as\s+of)\s*[:=]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$"
)
ED_BARE = re.compile(
    r"(?i)^(?P<ent>[^|;]+?)\s*[|;]\s*(?:date|release\s+date|as\s+of)\s*[:=]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$"
)
ED_PIPE = re.compile(r"(?i)^(?P<ent>[^|;]+?)\s*[|;]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$")
ED_NAME = re.compile(r"(?i)^entity\s*[:=]\s*(?P<ent>.+)$")
ED_DATE = re.compile(r"(?i)^(?:date|release\s+date|as\s+of)\s*[:=]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$")
LABEL = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]{0,30}?)\s*[:=]\s*(.+)$")
KEY_START = re.compile(r"^[A-Za-z][A-Za-z0-9_]*\s*=")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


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
    while text[:2] in ("- ", "* ", "+ ", "\u2022 ", "\u25cf "):
        text = text[2:].strip()
    return text


def _dec(raw, label):
    if raw is None:
        _fail("missing " + label)
    text = str(raw).replace(",", "").replace("$", "").replace("%", "").strip()
    match = NUMBER.fullmatch(text)
    if match is None:
        _fail("bad " + label)
    return Decimal(match.group(0))


def _int(raw, label):
    value = _dec(raw, label)
    if value < 0 or value != int(value):
        _fail("use a nonnegative whole number for " + label)
    return int(value)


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


def _month_add(day, months):
    total = day.year * 12 + (day.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def _year_add(day, years):
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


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
        if not key or not val or key in out:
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
                _fail("missing record value")
            if "=" in item:
                key, val = item.split("=", 1)
                row[key.strip().lower()] = val.strip()
            elif ":" in item and not item[:1].isdigit() and not item.lower().startswith("http"):
                key, val = item.split(":", 1)
                row[key.strip().lower()] = val.strip()
            else:
                slot += 1
                row["id" if slot == 1 else "f%d" % (slot - 1)] = item
        if row:
            rows.append(row)
    return rows


def _f(row, index):
    key = "f%d" % index
    if key not in row:
        _fail("missing row field " + str(index))
    return row[key]


class Doc:
    __slots__ = ("entity", "day", "params", "rows", "cue", "task")

    def __init__(self, entity, day, cue, params, rows, task=None):
        self.entity = entity
        self.day = day
        self.cue = cue
        self.params = params
        self.rows = rows
        self.task = task

    def p(self, key):
        if key not in self.params:
            _fail("missing " + key)
        return self.params[key]

    def asof(self):
        return _date(self.day, "date")

    def row_id(self, row):
        return row.get("id", "")


def _split_raw(lines):
    out = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail("every line must be a string")
        for part in re.split(r"[\r\n]+", raw):
            text = _strip_bullet(part)
            if text:
                out.append(text)
    return out


def parse_brief(lines, task_id=None):
    entity = day = cue = ""
    bodies = {}
    active = None
    for text in _split_raw(lines):
        if ANGLE.search(text):
            _fail("replace placeholders with the original values")
        match = TASK_LINE.match(text)
        hint = match[1] if match else text
        owner = _CUE_OWNER.get(_norm_label(hint)) or (hint if hint in TASK_IDS else None)
        if owner:
            if task_id and task_id != owner:
                raise Misroute("set task_id to " + owner)
            cue = owner
            continue
        if match or text.startswith("#") or text.endswith(":"):
            continue
        header = ED_MAIN.match(text) or ED_BARE.match(text) or ED_PIPE.match(text)
        if header:
            entity = re.sub(r"(?i)^entity\s*[:=]\s*", "", header["ent"]).strip()
            day = header["day"]
            continue
        if ED_NAME.match(text):
            entity = ED_NAME.match(text)[1].strip()
            continue
        if ED_DATE.match(text):
            day = ED_DATE.match(text)[1]
            continue
        label = LABEL.match(text)
        signature = _owner(label[1]) if label else None
        if signature:
            active, route = signature
            if task_id and route != task_id:
                raise Misroute("set task_id to " + route)
            task_id = route
            text = label[2].strip()
        elif "|" in text:
            active = "record"
        elif KEY_START.match(text):
            active = "param"
        elif not active or not bodies[active].endswith((";", ",")):
            continue
        prior = bodies.get(active, "")
        joiner = ";" if prior and not prior.endswith((";", ",")) else ""
        bodies[active] = prior + joiner + text
    if not entity or not day or not task_id or (cue and cue != task_id):
        _fail("check the task and entity header")
    _date(day, "date")
    params = _pairs(re.sub(r",\s*(?=\w+\s*=)", ";", bodies.get("param", "")))
    rows = _rows(re.sub(r",\s*(?=\w+\|)", ";", bodies.get("record", "")))
    if not params or not rows or len({row["id"] for row in rows}) != len(rows):
        _fail("copy parameters and distinct record identifiers")
    return Doc(entity, day, cue, params, rows, task_id)


def _solve_telemetry(doc):
    ban = {item.strip().lower() for item in doc.p("ban").split(",") if item.strip()}
    scrub_min = _int(doc.p("min"), "min")
    keep_max = _int(doc.p("days"), "days")
    streams = []
    banned = 0
    scrub_bad = 0
    expiry_bad = 0
    for row in doc.rows:
        pii = _f(row, 1).strip().lower()
        lag = _int(_f(row, 2), "lag")
        keep = _int(_f(row, 3), "keep")
        is_banned = pii in ban
        scrub_ok = lag <= scrub_min
        expiry_ok = keep <= keep_max
        banned += 1 if is_banned else 0
        scrub_bad += 0 if scrub_ok else 1
        expiry_bad += 0 if expiry_ok else 1
        streams.append(
            {
                "id": doc.row_id(row),
                "pii": pii,
                "banned": is_banned,
                "scrub_ok": scrub_ok,
                "expiry_ok": expiry_ok,
            }
        )
    expiry = doc.asof() + timedelta(days=keep_max)
    return {
        "streams": streams,
        "banned": banned,
        "scrub_violations": scrub_bad,
        "expiry_violations": expiry_bad,
        "expiry_date": expiry.isoformat(),
        "guarantee_ok": banned == 0 and scrub_bad == 0 and expiry_bad == 0,
    }


def _solve_terraform(doc):
    tol = _int(doc.p("tol"), "tol")
    admin = doc.p("admin")
    resources = []
    unencrypted = 0
    plaintext = 0
    public = 0
    for row in doc.rows:
        enc = _flag(_f(row, 1), "enc")
        secret = _flag(_f(row, 2), "secret")
        cidr = _f(row, 3).strip()
        is_public = cidr == admin
        unencrypted += 0 if enc else 1
        plaintext += 1 if secret else 0
        public += 1 if is_public else 0
        resources.append(
            {
                "id": doc.row_id(row),
                "encrypted": enc,
                "plaintext_secret": secret,
                "public_ingress": is_public,
            }
        )
    score = plaintext * 3 + public * 2 + unencrypted
    return {
        "resources": resources,
        "unencrypted": unencrypted,
        "plaintext": plaintext,
        "public_rules": public,
        "risk_score": score,
        "pass": score <= tol,
    }


TIA_STEPS = ("mapping", "transfer", "laws", "measures", "contract", "review")


def _solve_tia(doc):
    need = _int(doc.p("need"), "need")
    quote_min = _int(doc.p("quote"), "quote")
    months = _int(doc.p("months"), "months")
    done = set()
    grounded_set = set()
    steps = []
    for row in doc.rows:
        covers = [part.strip().lower() for part in _f(row, 1).split("+") if part.strip()]
        is_done = _flag(_f(row, 2), "done")
        quote = _int(_f(row, 3), "quote")
        grounded = is_done and quote >= quote_min
        for step in covers:
            if step in TIA_STEPS:
                if is_done:
                    done.add(step)
                if grounded:
                    grounded_set.add(step)
        steps.append(
            {
                "id": doc.row_id(row),
                "covers": len([step for step in covers if step in TIA_STEPS]),
                "done": is_done,
                "grounded": grounded,
            }
        )
    complete = len(done)
    gaps = [step for step in TIA_STEPS if step not in done]
    score = (Decimal(complete) * Decimal(100) / Decimal(need)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "steps": steps,
        "complete": complete,
        "required": need,
        "score": str(score),
        "gaps": gaps,
        "grounded": len(grounded_set),
        "attested": complete == need and len(grounded_set) == need,
        "re_eval_due": _month_add(doc.asof(), months).isoformat(),
    }


def _irr_monthly(flows):
    def curve(rate):
        total = ZERO
        for at, cash in flows:
            total += cash / ((ONE + rate) ** at)
        return total

    low = Decimal("-0.9999")
    high = Decimal("10")
    at_low = curve(low)
    at_high = curve(high)
    if at_low == ZERO:
        return low
    if (at_low > ZERO) == (at_high > ZERO):
        _fail("no internal rate in range")
    for _ in range(160):
        mid = (low + high) / 2
        value = curve(mid)
        if (value > ZERO) == (at_low > ZERO):
            low = mid
            at_low = value
        else:
            high = mid
    return (low + high) / 2


def _solve_apr(doc):
    amount = _dec(doc.p("amount"), "amount")
    disclosed = _dec(doc.p("disc"), "disc")
    tol = _dec(doc.p("tol"), "tol")
    flows = []
    payment_sum = ZERO
    for row in doc.rows:
        at = _int(_f(row, 1), "at")
        cash = _dec(_f(row, 2), "cf")
        flows.append((at, cash))
        if cash > ZERO:
            payment_sum += cash
    financed = -sum((cash for _, cash in flows if cash < ZERO), ZERO)
    if amount <= 0 or flows[0] != (0, -amount) or any(at <= 0 or cash <= 0 for at, cash in flows[1:]):
        _fail("use a single advance followed by positive payments")
    if financed != amount:
        _fail("the advanced amount does not match the flows")
    monthly = _irr_monthly(flows)
    apr = monthly * 12 * Decimal(100)
    delta = abs(apr - disclosed)
    if abs(delta - tol) < Decimal("1e-32"):
        delta = tol
    return {
        "apr": _num(apr, 4),
        "disclosed": _num(disclosed, 4),
        "delta": _num(delta, 4),
        "tolerance": _num(tol, 4),
        "within": delta <= tol,
        "finance_charge": _money(payment_sum - financed),
        "payment_sum": _money(payment_sum),
    }


def _solve_ct(doc):
    zone = doc.p("zone").strip().lower()
    ca = doc.p("ca").strip().lower()
    inventory = set(doc.p("csr").split(","))
    seen = {}
    certs = []
    rogue = 0
    in_zone = 0
    conflicts = 0
    for row in doc.rows:
        domain = _f(row, 1).strip().lower()
        issuer = _f(row, 2).strip()
        serial = _f(row, 3).strip()
        inside = domain == zone or domain.endswith("." + zone)
        ca_ok = issuer.lower() == ca
        conflict = serial in seen and seen[serial] != issuer.lower()
        if conflict:
            conflicts += 1
        seen.setdefault(serial, issuer.lower())
        bad = (not inside) or (not ca_ok) or conflict or serial not in inventory
        rogue += 1 if bad else 0
        in_zone += 1 if inside else 0
        certs.append(
            {
                "id": doc.row_id(row),
                "in_zone": inside,
                "ca_ok": ca_ok,
                "serial_conflict": conflict,
                "known": serial in inventory,
                "rogue": bad,
            }
        )
    return {
        "certs": certs,
        "rogue": rogue,
        "in_zone": in_zone,
        "serial_conflicts": conflicts,
        "clean": rogue == 0,
    }


def _solve_revival(doc):
    mailed = _date(doc.p("mail"), "mail")
    known = _date(doc.p("know"), "know")
    intent = _flag(doc.p("intent"), "intent")
    two_month = _month_add(mailed, 2)
    six_month = _month_add(known, 6)
    deadline = six_month if _flag(doc.p("late"), "late") else two_month
    notices = []
    latest = max(mailed, doc.asof())
    for row in doc.rows:
        mark = _f(row, 1).strip()
        noticed = _date(_f(row, 2), "notice")
        latest = max(latest, noticed)
        notices.append({"id": doc.row_id(row), "mark": mark, "notice": noticed.isoformat()})
    window = (deadline - latest).days
    return {
        "two_month": two_month.isoformat(),
        "six_month": six_month.isoformat(),
        "deadline": deadline.isoformat(),
        "latest": latest.isoformat(),
        "window_days": window,
        "intent_ok": intent,
        "barred": window < 0,
        "notices": notices,
    }


GI_REGISTER = {
    "champagne": ("FR", "PDO"),
    "parmigiano": ("IT", "PDO"),
    "feta": ("GR", "PDO"),
    "roquefort": ("FR", "PDO"),
    "prosecco": ("IT", "PDO"),
    "tokaji": ("HU", "PDO"),
}


def _solve_gi(doc):
    scheme = doc.p("scheme").strip().upper()
    countries = {item.strip().upper() for item in doc.p("countries").split(",") if item.strip()}
    strict = _flag(doc.p("strict"), "strict")
    skus = []
    registered = 0
    bad = 0
    for row in doc.rows:
        term = _f(row, 1).strip()
        origin = _f(row, 2).strip().upper()
        cert = _f(row, 3).strip().upper()
        listed = term.lower() in GI_REGISTER
        registered += 1 if listed else 0
        home, home_scheme = GI_REGISTER.get(term.lower(), ("", ""))
        origin_ok = bool(home) and origin == home
        scheme_ok = cert == scheme and (not strict or home_scheme == scheme)
        allowed = origin in countries
        good = origin_ok and scheme_ok and allowed
        bad += 0 if good else 1
        skus.append(
            {
                "id": doc.row_id(row),
                "term": term,
                "origin_ok": origin_ok,
                "scheme_ok": scheme_ok,
                "allowed": allowed,
            }
        )
    return {
        "skus": skus,
        "registered": registered,
        "noncompliant": bad,
        "pass": bad == 0,
    }


def _solve_acl(doc):
    days = _int(doc.p("days"), "days")
    cap = _int(doc.p("cap"), "cap")
    asof = doc.asof()
    users = []
    violations = 0
    stale = 0
    for row in doc.rows:
        nda = _flag(_f(row, 1), "nda")
        active = _flag(_f(row, 2), "active")
        reviewed = _date(_f(row, 3), "review")
        review_ok = 0 <= (asof - reviewed).days <= days
        good = nda and active and review_ok
        violations += 0 if good else 1
        stale += 0 if review_ok else 1
        users.append(
            {
                "id": doc.row_id(row),
                "nda_ok": nda,
                "active_ok": active,
                "review_ok": review_ok,
            }
        )
    return {
        "users": users,
        "violations": violations,
        "stale_reviews": stale,
        "pass": violations == 0 and len(users) <= cap,
    }


def _solve_print(doc):
    pages_min = _int(doc.p("pages"), "pages")
    after = doc.p("after").strip()
    wanted = {item.strip().lower() for item in doc.p("tag").split(",") if item.strip()}
    jobs = []
    alerts = 0
    uncollected = 0
    for row in doc.rows:
        pages = _int(_f(row, 1), "pages")
        tag = _f(row, 2).strip()
        collected = _flag(_f(row, 3), "collected")
        stamp = _f(row, 4).strip()
        mass = pages >= pages_min
        sensitive = tag.lower() in wanted
        off_hours = stamp >= after
        alert = sensitive and (not collected or (mass and off_hours))
        alerts += 1 if alert else 0
        uncollected += 0 if collected else 1
        jobs.append(
            {
                "id": doc.row_id(row),
                "mass": mass,
                "sensitive": sensitive,
                "off_hours": off_hours,
                "collected": collected,
                "sensitive": sensitive,
                "mass": mass,
                "off_hours": off_hours,
                "alert": alert,
            }
        )
    return {"jobs": jobs, "alerts": alerts, "uncollected": uncollected, "pass": alerts == 0}


def _solve_vendor(doc):
    asof = _date(doc.p("asof"), "asof")
    need_isa = _flag(doc.p("isa"), "isa")
    vendors = []
    blocked = 0
    cleared = 0
    for row in doc.rows:
        expiry = _date(_f(row, 1), "nda")
        isa = _flag(_f(row, 2), "isa")
        active = _flag(_f(row, 3), "active")
        nda_valid = expiry >= asof
        isa_ok = isa or not need_isa
        contract_ok = nda_valid and isa_ok
        good = contract_ok and active
        blocked += 0 if good else 1
        cleared += 1 if good else 0
        vendors.append(
            {
                "id": doc.row_id(row),
                "nda_valid": nda_valid,
                "isa_ok": isa_ok,
                "active_ok": active,
                "cleared": good,
            }
        )
    return {"vendors": vendors, "blocked": blocked, "cleared": cleared, "pass": blocked == 0}


def _solve_store(doc):
    bundle = doc.p("bundle").strip().lower()
    dev = doc.p("dev").strip().lower()
    cert = doc.p("cert").strip().upper()
    token = bundle.split(".")[-1]
    listings = []
    official = 0
    suspect = 0
    for row in doc.rows:
        row_bundle = _f(row, 1).strip().lower()
        row_dev = _f(row, 2).strip().lower()
        row_cert = _f(row, 3).strip().upper()
        is_official = row_bundle == bundle and row_dev == dev and row_cert == cert
        is_suspect = (not is_official) and (token in row_bundle or token in row_dev)
        official += 1 if is_official else 0
        suspect += 1 if is_suspect else 0
        listings.append({"id": doc.row_id(row), "official": is_official, "suspect": is_suspect})
    return {"listings": listings, "official": official, "suspect": suspect, "pass": suspect == 0}


def _solve_coexist(doc):
    classes = {_int(item, "class") for item in doc.p("classes").split(",") if item.strip()}
    geos = {item.strip().upper() for item in doc.p("geos").split(",") if item.strip()}
    style = doc.p("style").strip().lower()
    clauses = []
    permitted = 0
    violations = 0
    for row in doc.rows:
        cls = _int(_f(row, 1), "class")
        geo = _f(row, 2).strip().upper()
        row_style = _f(row, 3).strip().lower()
        class_ok = cls in classes
        geo_ok = geo in geos
        style_ok = row_style == style
        good = class_ok and geo_ok and style_ok
        permitted += 1 if good else 0
        violations += 0 if good else 1
        clauses.append(
            {
                "id": doc.row_id(row),
                "class_ok": class_ok,
                "geo_ok": geo_ok,
                "style_ok": style_ok,
                "permitted": good,
            }
        )
    return {"clauses": clauses, "permitted": permitted, "violations": violations, "pass": violations == 0}


def _distance(left, right):
    a = "".join(ch for ch in str(left).lower() if ch.isalnum())
    b = "".join(ch for ch in str(right).lower() if ch.isalnum())
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (0 if ca == cb else 1)))
        previous = current
    return previous[-1]


def _solve_dupont(doc):
    target = doc.p("target").strip().lower()
    classes = {_int(item, "class") for item in doc.p("classes").split(",") if item.strip()}
    limit = _int(doc.p("max"), "max")
    hits = []
    high = 0
    medium = 0
    watch = 0
    for row in doc.rows:
        mark = _f(row, 1).strip()
        cls = _int(_f(row, 2), "class")
        status = _f(row, 3).strip().lower()
        dist = _distance(target, mark.lower())
        overlap = cls in classes
        if status != "live":
            bucket = "ignore"
        elif overlap and dist <= 1:
            bucket = "high"
        elif overlap and dist <= limit:
            bucket = "medium"
        elif dist <= limit:
            bucket = "low"
        else:
            bucket = "none"
        high += 1 if bucket == "high" else 0
        medium += 1 if bucket == "medium" else 0
        watch += 1 if bucket in ("low", "none") else 0
        hits.append({"id": doc.row_id(row), "distance": dist, "overlap": overlap, "bucket": bucket})
    return {"hits": hits, "high": high, "medium": medium, "watch": watch, "pass": high == 0}


def _solve_handle(doc):
    brand = doc.p("brand").strip().lower()
    need_mfa = _flag(doc.p("mfa"), "mfa")
    domain = doc.p("domain").strip().lower()
    handles = []
    unprotected = 0
    platforms = set()
    for row in doc.rows:
        platform = _f(row, 1).strip().lower()
        handle = _f(row, 2).strip().lower()
        mfa = _flag(_f(row, 3), "mfa")
        email = _f(row, 4).strip().lower()
        exact = handle == brand
        mfa_ok = mfa or not need_mfa
        email_ok = email.endswith("@" + domain)
        verified = _flag(_f(row, 5), "verified")
        protected = exact and mfa_ok and email_ok and verified
        unprotected += 0 if protected else 1
        platforms.add(platform)
        handles.append(
            {
                "id": doc.row_id(row),
                "platform": platform,
                "exact": exact,
                "mfa_ok": mfa_ok,
                "email_ok": email_ok,
                "protected": protected,
                "verified": verified,
            }
        )
    return {
        "handles": handles,
        "unprotected": unprotected,
        "platforms": len(platforms),
        "pass": unprotected == 0,
    }


def _solve_exit(doc):
    window = _int(doc.p("window"), "window")
    cap = _int(doc.p("cap"), "cap")
    rate = _dec(doc.p("rate"), "rate")
    wanted = {item.strip().upper() for item in doc.p("formats").split(",") if item.strip()}
    terms = []
    found = {}
    for row in doc.rows:
        item = _f(row, 1).strip().lower()
        value = _f(row, 2).strip()
        extra = row.get("f3")
        terms.append({"id": doc.row_id(row), "item": item, "value": value})
        found[item] = (value, extra)
    offered_window = _int(found.get("window", ("0", None))[0], "window")
    offered_formats = {part.strip().upper() for part in found.get("formats", ("", None))[0].split(",") if part.strip()}
    coop = _int(found.get("coop", ("0", None))[0], "coop")
    offered_rate = found.get("coop", ("0", None))[1]
    window_ok = offered_window >= window
    formats_ok = wanted <= offered_formats
    hours_ok = coop <= cap
    rate_ok = offered_rate is not None and _dec(offered_rate, "rate") == rate
    return {
        "terms": terms,
        "window_ok": window_ok,
        "formats_ok": formats_ok,
        "hours_ok": hours_ok,
        "rate_ok": rate_ok,
        "gap_days": max(0, window - offered_window),
        "pass": window_ok and formats_ok and hours_ok and rate_ok,
    }


def _solve_travel(doc):
    threshold = _dec(doc.p("threshold"), "threshold")
    eur = _dec(doc.p("eur"), "eur")
    transfers = []
    incomplete = 0
    exempt = 0
    for row in doc.rows:
        amount = _dec(_f(row, 1), "amount")
        currency = _f(row, 2).strip().upper()
        present = _f(row, 3).strip().upper()
        usd = amount * eur if currency == "EUR" else amount
        required = usd >= threshold
        missing = []
        if required:
            for letter, name in (("O", "originator"), ("B", "beneficiary"), ("L", "lei")):
                if letter not in present:
                    missing.append(name)
        complete = not missing
        if required:
            incomplete += 0 if complete else 1
        else:
            exempt += 1
        transfers.append(
            {
                "id": doc.row_id(row),
                "usd": _money(usd),
                "required": required,
                "complete": complete,
                "missing": missing,
            }
        )
    return {
        "transfers": transfers,
        "incomplete": incomplete,
        "exempt": exempt,
        "pass": incomplete == 0,
    }


def _solve_exhibit(doc):
    offered = _int(doc.p("offered"), "offered")
    minutes = _int(doc.p("minutes"), "minutes")
    statuses = ("admitted", "objection", "withdrawn")
    exhibits = []
    admitted = 0
    objections = 0
    withdrawn = 0
    unmatched = 0
    for row in doc.rows:
        status = _f(row, 1).strip().lower()
        minute = _int(_f(row, 2), "minute")
        matched = status in statuses and 0 < minute <= minutes
        admitted += 1 if status == "admitted" else 0
        objections += 1 if status == "objection" else 0
        withdrawn += 1 if status == "withdrawn" else 0
        unmatched += 0 if matched else 1
        exhibits.append(
            {
                "id": doc.row_id(row),
                "status": status,
                "minute": minute,
                "matched": matched,
            }
        )
    drops = unmatched + max(0, offered - len(exhibits))
    return {
        "exhibits": exhibits,
        "offered": offered,
        "admitted": admitted,
        "objections": objections,
        "withdrawn": withdrawn,
        "drops": drops,
        "pass": drops == 0,
    }


def _solve_ucc(doc):
    debtor = doc.p("debtor").strip()
    state = doc.p("jur").strip().upper()
    asof = doc.asof()
    filings = []
    mismatches = 0
    due = 0
    for row in doc.rows:
        name = _f(row, 1).strip()
        row_state = _f(row, 2).strip().upper()
        filed = _date(_f(row, 3), "filed")
        exact = name == debtor and row_state == state
        lapse = _year_add(filed, 5)
        start = _month_add(lapse, -6)
        in_window = start <= asof <= lapse
        mismatches += 0 if exact else 1
        due += 1 if in_window else 0
        filings.append(
            {
                "id": doc.row_id(row),
                "exact": exact,
                "lapse": lapse.isoformat(),
                "window_start": start.isoformat(),
                "due": in_window,
            }
        )
    return {
        "filings": filings,
        "mismatches": mismatches,
        "due": due,
        "pass": mismatches == 0,
    }


def _solve_udrp(doc):
    mark = "".join(ch for ch in doc.p("mark").lower() if ch.isalnum())
    registered = _date(doc.p("reg"), "reg")
    need = _int(doc.p("evid"), "evid")
    domains = []
    prongs = 0
    marked = 0
    evidence_complete = 0
    for row in doc.rows:
        domain = _f(row, 1).strip().lower()
        created = _date(_f(row, 2), "created")
        evidence = _int(_f(row, 3), "evid")
        label = "".join(ch for ch in domain.split(".")[0] if ch.isalnum())
        priority_ok = registered < created
        confusing = bool(mark) and mark in label
        evidence_ok = evidence >= need
        good = priority_ok and confusing and evidence_ok
        prongs += 1 if good else 0
        marked += 1 if priority_ok else 0
        evidence_complete += 1 if evidence_ok else 0
        domains.append(
            {
                "id": doc.row_id(row),
                "priority_ok": priority_ok,
                "confusing": confusing,
                "evidence_ok": evidence_ok,
            }
        )
    return {
        "domains": domains,
        "prongs": prongs,
        "marked": marked,
        "evidence_complete": evidence_complete,
        "pass": prongs == len(domains),
    }


APOSTILLE_ITEMS = (
    "country",
    "name",
    "capacity",
    "authority",
    "place",
    "date",
    "certifying",
    "number",
    "seal",
    "signature",
)


def _solve_apostille(doc):
    required = _int(doc.p("items"), "items")
    translated = _flag(doc.p("translated"), "translated")
    if required != len(APOSTILLE_ITEMS):
        _fail("use the complete apostille checklist")
    fields = []
    met = set()
    for row in doc.rows:
        group = _f(row, 1).split("+")
        ok = _flag(_f(row, 2), "ok")
        for number in group:
            if not 1 <= int(number) <= required:
                _fail("check the numbered fields")
            field = APOSTILLE_ITEMS[int(number) - 1]
            if ok:
                met.add(field)
            fields.append({"id": doc.row_id(row), "field": field, "ok": ok})
    ok_count = len(met)
    missing = [item for item in APOSTILLE_ITEMS[:required] if item not in met]
    final = _flag(doc.p("final"), "final")
    conclusive = ok_count == required and translated and final
    return {
        "fields": fields,
        "ok_count": ok_count,
        "required": required,
        "missing": missing,
        "translation_ok": translated,
        "final": final,
        "conclusive": conclusive,
    }


SOLVERS = {
    "leg-telemetry-pii-scrub-clause": _solve_telemetry,
    "leg-terraform-state-secret-lint": _solve_terraform,
    "leg-tia-country-risk-checklist": _solve_tia,
    "leg-tila-regz-apr-tolerance": _solve_apr,
    "leg-tls-cert-ct-log-monitor": _solve_ct,
    "leg-tm-abandon-revival-2mo-ics": _solve_revival,
    "leg-tm-geographical-indication": _solve_gi,
    "leg-trade-secret-access-tier": _solve_acl,
    "leg-trade-secret-print-dlp-qa": _solve_print,
    "leg-trade-secret-vendor-nda-map": _solve_vendor,
    "leg-trademark-appstore-clone": _solve_store,
    "leg-trademark-coexistence-map": _solve_coexist,
    "leg-trademark-dupont-triage": _solve_dupont,
    "leg-trademark-social-handle-qa": _solve_handle,
    "leg-transition-assistance-terms": _solve_exit,
    "leg-travel-rule-payload-lint": _solve_travel,
    "leg-trial-exhibit-status-tie": _solve_exhibit,
    "leg-ucc1-name-continuation-qa": _solve_ucc,
    "leg-udrp-badfaith-evidence": _solve_udrp,
    "leg-ufcmjra-apostille-checklist": _solve_apostille,
}


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def output_object(doc):
    result = SOLVERS[doc.task](doc)
    lines = ["entity=" + doc.entity, "date=" + doc.day,
             "params=" + compact(doc.params), "records=" + compact(doc.rows),
             "result=" + compact(result)]
    proof = hashlib.sha256(compact([doc.task, lines]).encode()).hexdigest()[:16]
    return {"task_id": doc.task, "lines": lines + ["proof=" + proof]}


def _issue(issues, message):
    if message not in issues:
        issues.append(message)


def _dec_value(value):
    return Decimal(str(value))


def _doc(text):
    lines = text.splitlines()
    if len(lines) != 4:
        _fail("invalid brief")
    task = _PARAM_OWNER[_norm_label(lines[2].split(":")[0])]
    if _RECORD_OWNER[_norm_label(lines[3].split(":")[0])] != task:
        _fail("mixed labels")
    return parse_brief(lines, task)


def check_runtime(case_input, output_text):
    doc = _doc(case_input)
    if json.loads(output_text) != output_object(doc):
        return ["FIX: copy the matching cue, header, parameters and every record exactly"]
    return []


def _grade_telemetry(result, doc):
    streams = result.get("streams") or []
    issues = []
    if result.get("banned") != sum(1 for row in streams if row.get("banned")):
        _issue(issues, "FIX: banned count must follow the stream kinds against the banned list")
    if result.get("scrub_violations") != sum(1 for row in streams if not row.get("scrub_ok")):
        _issue(issues, "FIX: scrub violations must count streams slower than the scrubbing SLA")
    if result.get("expiry_violations") != sum(1 for row in streams if not row.get("expiry_ok")):
        _issue(issues, "FIX: expiry violations must count streams kept beyond the retention cap")
    days = _int(doc.p("days"), "days")
    if result.get("expiry_date") != (doc.asof() + timedelta(days=days)).isoformat():
        _issue(issues, "FIX: expiry date must be the brief date plus the retention days")
    want = result.get("banned") == 0 and result.get("scrub_violations") == 0 and result.get("expiry_violations") == 0
    if result.get("guarantee_ok") != want:
        _issue(issues, "FIX: guarantee flag must follow the three violation counts")
    return issues


def _grade_terraform(result, doc):
    resources = result.get("resources") or []
    issues = []
    if result.get("unencrypted") != sum(1 for row in resources if not row.get("encrypted")):
        _issue(issues, "FIX: unencrypted count must follow the encryption flags")
    if result.get("plaintext") != sum(1 for row in resources if row.get("plaintext_secret")):
        _issue(issues, "FIX: plaintext count must follow the secret flags")
    if result.get("public_rules") != sum(1 for row in resources if row.get("public_ingress")):
        _issue(issues, "FIX: public rule count must follow the ingress ranges")
    want = result.get("plaintext", 0) * 3 + result.get("public_rules", 0) * 2 + result.get("unencrypted", 0)
    if result.get("risk_score") != want:
        _issue(issues, "FIX: risk score must weight plaintext three, public two and unencrypted one")
    if result.get("pass") != (result.get("risk_score") <= _int(doc.p("tol"), "tol")):
        _issue(issues, "FIX: pass flag must follow the tolerance against the risk score")
    return issues


def _grade_tia(result, doc):
    steps = result.get("steps") or []
    issues = []
    done = set()
    for row in doc.rows:
        covers = [part.strip().lower() for part in _f(row, 1).split("+") if part.strip()]
        if _flag(_f(row, 2), "done"):
            for step in covers:
                if step in TIA_STEPS:
                    done.add(step)
    if result.get("complete") != len(done):
        _issue(issues, "FIX: complete count must follow the covered steps marked done")
    if result.get("required") != _int(doc.p("need"), "need"):
        _issue(issues, "FIX: required count must copy the checklist size")
    if len(result.get("gaps") or []) != result.get("required", 0) - result.get("complete", 0):
        _issue(issues, "FIX: gaps must list every required step that is not done")
    if result.get("attested") != (result.get("complete") == result.get("required") and result.get("grounded") == result.get("required")):
        _issue(issues, "FIX: attested flag must require full coverage and grounded quotes")
    if result.get("grounded", 0) > result.get("complete", 0):
        _issue(issues, "FIX: grounded steps cannot exceed complete steps")
    return issues


def _grade_apr(result, doc):
    issues = []
    apr = _dec_value(result.get("apr"))
    disclosed = _dec_value(result.get("disclosed"))
    tol = _dec_value(result.get("tolerance"))
    if abs(_dec_value(result.get("delta")) - abs(apr - disclosed)) > Decimal("0.0002"):
        _issue(issues, "FIX: delta must be the absolute gap between computed and disclosed APR")
    if abs(abs(apr - disclosed) - tol) > Decimal("0.00005") and result.get("within") != (abs(apr - disclosed) <= tol):
        _issue(issues, "FIX: within flag must compare the APR gap to the tolerance")
    if _dec_value(result.get("finance_charge")) + _dec_value(doc.p("amount")) != _dec_value(result.get("payment_sum")):
        _issue(issues, "FIX: finance charge plus amount financed must equal the payment sum")
    return issues


def _grade_ct(result, doc):
    certs = result.get("certs") or []
    issues = []
    if result.get("rogue") != sum(1 for row in certs if row.get("rogue")):
        _issue(issues, "FIX: rogue count must follow the per certificate verdicts")
    if result.get("in_zone") != sum(1 for row in certs if row.get("in_zone")):
        _issue(issues, "FIX: zone count must follow the domain suffixes")
    if result.get("serial_conflicts") != sum(1 for row in certs if row.get("serial_conflict")):
        _issue(issues, "FIX: serial conflicts must count one serial issued by two authorities")
    if result.get("clean") != (result.get("rogue") == 0):
        _issue(issues, "FIX: clean flag must follow the rogue count")
    for row in certs:
        want = not (row.get("in_zone") and row.get("ca_ok") and row.get("known") and not row.get("serial_conflict"))
        if row.get("rogue") != want:
            _issue(issues, "FIX: a certificate is rogue when zone, authority or serial fails")
    return issues


def _grade_revival(result, doc):
    issues = []
    mailed = _date(doc.p("mail"), "mail")
    known = _date(doc.p("know"), "know")
    if result.get("two_month") != _month_add(mailed, 2).isoformat():
        _issue(issues, "FIX: the two month window must run from the notice mailing date")
    if result.get("six_month") != _month_add(known, 6).isoformat():
        _issue(issues, "FIX: the six month window must run from the knowledge date")
    if result.get("deadline") != result["six_month" if _flag(doc.p("late"), "late") else "two_month"]:
        _issue(issues, "FIX: the deadline must be the selected notice window")
    if result.get("barred") != (result.get("window_days", 0) < 0):
        _issue(issues, "FIX: barred flag must follow the remaining window")
    return issues


def _grade_gi(result, doc):
    skus = result.get("skus") or []
    issues = []
    if result.get("noncompliant") != sum(1 for row in skus if not (row.get("origin_ok") and row.get("scheme_ok") and row.get("allowed"))):
        _issue(issues, "FIX: noncompliant count must follow origin, scheme and allowlist checks")
    if result.get("pass") != (result.get("noncompliant") == 0):
        _issue(issues, "FIX: pass flag must follow the noncompliant count")
    if result.get("registered", 0) > len(skus):
        _issue(issues, "FIX: registered terms cannot exceed the audited products")
    return issues


def _grade_acl(result, doc):
    users = result.get("users") or []
    issues = []
    if result.get("violations") != sum(1 for row in users if not (row.get("nda_ok") and row.get("active_ok") and row.get("review_ok"))):
        _issue(issues, "FIX: violations must count users lacking NDA, status or review")
    if result.get("stale_reviews") != sum(1 for row in users if not row.get("review_ok")):
        _issue(issues, "FIX: stale reviews must count reviews older than the review window")
    want = result.get("violations") == 0 and len(users) <= _int(doc.p("cap"), "cap")
    if result.get("pass") != want:
        _issue(issues, "FIX: pass flag must follow violations and the access cap")
    return issues


def _grade_print(result, doc):
    jobs = result.get("jobs") or []
    issues = []
    if result.get("alerts") != sum(1 for row in jobs if row.get("alert")):
        _issue(issues, "FIX: alert count must follow the per job verdicts")
    if result.get("uncollected") != sum(1 for row in jobs if not row.get("collected")):
        _issue(issues, "FIX: uncollected count must follow the collected flags")
    if result.get("pass") != (result.get("alerts") == 0):
        _issue(issues, "FIX: pass flag must follow the alert count")
    for row in jobs:
        if row["alert"] != (row["sensitive"] and (not row["collected"] or (row["off_hours"] and row["mass"]))):
            _issue(issues, "FIX: check release status and sensitive after-hours volume")
    return issues


def _grade_vendor(result, doc):
    vendors = result.get("vendors") or []
    issues = []
    if result.get("cleared") != sum(1 for row in vendors if row.get("cleared")):
        _issue(issues, "FIX: cleared count must follow the per vendor verdicts")
    if result.get("blocked", 0) + result.get("cleared", 0) != len(vendors):
        _issue(issues, "FIX: blocked and cleared counts must cover every vendor")
    if result.get("pass") != (result.get("blocked") == 0):
        _issue(issues, "FIX: pass flag must follow the blocked count")
    for row in vendors:
        if row.get("cleared") and not (row.get("nda_valid") and row.get("isa_ok") and row.get("active_ok")):
            _issue(issues, "FIX: a cleared vendor needs a live NDA, a signed ISA and active status")
    return issues


def _grade_store(result, doc):
    listings = result.get("listings") or []
    issues = []
    if result.get("official") != sum(1 for row in listings if row.get("official")):
        _issue(issues, "FIX: official count must follow the exact bundle, developer and certificate match")
    if result.get("suspect") != sum(1 for row in listings if row.get("suspect")):
        _issue(issues, "FIX: suspect count must follow the brand token use")
    if result.get("pass") != (result.get("suspect") == 0):
        _issue(issues, "FIX: pass flag must follow the suspect count")
    for row in listings:
        if row.get("official") and row.get("suspect"):
            _issue(issues, "FIX: an official listing cannot be a suspect clone")
    return issues


def _grade_coexist(result, doc):
    clauses = result.get("clauses") or []
    issues = []
    if result.get("permitted") != sum(1 for row in clauses if row.get("permitted")):
        _issue(issues, "FIX: permitted count must follow the boundary matrix verdicts")
    if result.get("permitted", 0) + result.get("violations", 0) != len(clauses):
        _issue(issues, "FIX: permitted and violations must cover every clause")
    if result.get("pass") != (result.get("violations") == 0):
        _issue(issues, "FIX: pass flag must follow the violations")
    for row in clauses:
        want = bool(row.get("class_ok") and row.get("geo_ok") and row.get("style_ok"))
        if row.get("permitted") != want:
            _issue(issues, "FIX: a clause is permitted only inside class, geo and style bounds")
    return issues


def _grade_dupont(result, doc):
    hits = result.get("hits") or []
    issues = []
    live = [row for row in hits if row.get("bucket") != "ignore"]
    if result.get("high") != sum(1 for row in hits if row.get("bucket") == "high"):
        _issue(issues, "FIX: high count must follow the confusing live hits")
    if result.get("medium") != sum(1 for row in hits if row.get("bucket") == "medium"):
        _issue(issues, "FIX: medium count must follow the near live hits")
    if result.get("watch") != sum(1 for row in hits if row.get("bucket") in ("low", "none")):
        _issue(issues, "FIX: watch count must follow the low and distant live hits")
    if result.get("pass") != (result.get("high") == 0):
        _issue(issues, "FIX: pass flag must follow the high bucket")
    if result.get("high", 0) + result.get("medium", 0) + result.get("watch", 0) != len(live):
        _issue(issues, "FIX: the three buckets must cover every live hit")
    return issues


def _grade_handle(result, doc):
    handles = result.get("handles") or []
    issues = []
    if result.get("unprotected") != sum(1 for row in handles if not row.get("protected")):
        _issue(issues, "FIX: unprotected count must follow the per handle verdicts")
    if result.get("platforms") != len({row.get("platform") for row in handles}):
        _issue(issues, "FIX: platform count must be the number of distinct platforms")
    if result.get("pass") != (result.get("unprotected") == 0):
        _issue(issues, "FIX: pass flag must follow the unprotected count")
    for row in handles:
        if row.get("exact") and row.get("protected") and not (row.get("mfa_ok") and row.get("email_ok")):
            _issue(issues, "FIX: an exact brand handle needs MFA and an org email domain")
    return issues


def _grade_exit(result, doc):
    terms = result.get("terms") or []
    issues = []
    if result.get("gap_days") != max(0, _int(doc.p("window"), "window") - _int(_find_term(terms, "window"), "window")):
        _issue(issues, "FIX: gap days must measure the export window shortfall")
    want = result.get("window_ok") and result.get("formats_ok") and result.get("hours_ok") and result.get("rate_ok")
    if result.get("pass") != want:
        _issue(issues, "FIX: pass flag must follow the four term checks")
    for row in terms:
        if not row.get("value"):
            _issue(issues, "FIX: every extracted term needs its value")
    return issues


def _find_term(terms, name):
    for row in terms:
        if row.get("item") == name:
            return row.get("value")
    _fail("missing term " + name)


def _grade_travel(result, doc):
    transfers = result.get("transfers") or []
    issues = []
    if result.get("incomplete") != sum(1 for row in transfers if row.get("required") and not row.get("complete")):
        _issue(issues, "FIX: incomplete count must follow the required transfers")
    if result.get("exempt") != sum(1 for row in transfers if not row.get("required")):
        _issue(issues, "FIX: exempt count must follow the transfers below the threshold")
    if result.get("pass") != (result.get("incomplete") == 0):
        _issue(issues, "FIX: pass flag must follow the incomplete count")
    for row in transfers:
        if row.get("required") and row.get("complete") and row.get("missing"):
            _issue(issues, "FIX: a complete transfer cannot list missing fields")
    return issues


def _grade_exhibit(result, doc):
    exhibits = result.get("exhibits") or []
    issues = []
    if result.get("admitted") != sum(1 for row in exhibits if row.get("status") == "admitted"):
        _issue(issues, "FIX: admitted count must follow the statuses")
    if result.get("objections") != sum(1 for row in exhibits if row.get("status") == "objection"):
        _issue(issues, "FIX: objection count must follow the statuses")
    if result.get("withdrawn") != sum(1 for row in exhibits if row.get("status") == "withdrawn"):
        _issue(issues, "FIX: withdrawn count must follow the statuses")
    unmatched = sum(1 for row in exhibits if not row.get("matched"))
    want = unmatched + max(0, _int(doc.p("offered"), "offered") - len(exhibits))
    if result.get("drops") != want:
        _issue(issues, "FIX: drops must count unmatched rows and exhibits missing from the list")
    if result.get("pass") != (result.get("drops") == 0):
        _issue(issues, "FIX: pass flag must follow the drop count")
    return issues


def _grade_ucc(result, doc):
    filings = result.get("filings") or []
    issues = []
    if result.get("mismatches") != sum(1 for row in filings if not row.get("exact")):
        _issue(issues, "FIX: mismatches must count name and state parity failures")
    if result.get("due") != sum(1 for row in filings if row.get("due")):
        _issue(issues, "FIX: due count must follow the continuation windows")
    if result.get("pass") != (result.get("mismatches") == 0):
        _issue(issues, "FIX: pass flag must follow the exact name parity")
    for row in filings:
        if row.get("due") and not (row.get("window_start", "") <= doc.day <= row.get("lapse", "")):
            _issue(issues, "FIX: a due filing must sit inside its continuation window")
    return issues


def _grade_udrp(result, doc):
    domains = result.get("domains") or []
    issues = []
    if result.get("prongs") != sum(1 for row in domains if row.get("priority_ok") and row.get("confusing") and row.get("evidence_ok")):
        _issue(issues, "FIX: the three prong count must follow priority, confusion and evidence")
    if result.get("marked") != sum(1 for row in domains if row.get("priority_ok")):
        _issue(issues, "FIX: mark priority count must follow the registration date check")
    if result.get("evidence_complete") != sum(1 for row in domains if row.get("evidence_ok")):
        _issue(issues, "FIX: evidence completeness must follow the evidence index")
    if result.get("pass") != (result.get("prongs") == len(domains)):
        _issue(issues, "FIX: pass flag must require every domain to meet all three prongs")
    return issues


def _grade_apostille(result, doc):
    fields = result.get("fields") or []
    issues = []
    if result.get("ok_count") != len({row["field"] for row in fields if row["ok"]}):
        _issue(issues, "FIX: ok count must follow the certified items")
    if result.get("ok_count", 0) + len(result.get("missing") or []) != result.get("required"):
        _issue(issues, "FIX: certified and missing items must cover the required count")
    if result.get("conclusive") != (result.get("ok_count") == result.get("required") and result.get("translation_ok") and result.get("final")):
        _issue(issues, "FIX: conclusive flag must require every item and the translation affidavit")
    return issues


GRADERS = {
    "leg-telemetry-pii-scrub-clause": _grade_telemetry,
    "leg-terraform-state-secret-lint": _grade_terraform,
    "leg-tia-country-risk-checklist": _grade_tia,
    "leg-tila-regz-apr-tolerance": _grade_apr,
    "leg-tls-cert-ct-log-monitor": _grade_ct,
    "leg-tm-abandon-revival-2mo-ics": _grade_revival,
    "leg-tm-geographical-indication": _grade_gi,
    "leg-trade-secret-access-tier": _grade_acl,
    "leg-trade-secret-print-dlp-qa": _grade_print,
    "leg-trade-secret-vendor-nda-map": _grade_vendor,
    "leg-trademark-appstore-clone": _grade_store,
    "leg-trademark-coexistence-map": _grade_coexist,
    "leg-trademark-dupont-triage": _grade_dupont,
    "leg-trademark-social-handle-qa": _grade_handle,
    "leg-transition-assistance-terms": _grade_exit,
    "leg-travel-rule-payload-lint": _grade_travel,
    "leg-trial-exhibit-status-tie": _grade_exhibit,
    "leg-ucc1-name-continuation-qa": _grade_ucc,
    "leg-udrp-badfaith-evidence": _grade_udrp,
    "leg-ufcmjra-apostille-checklist": _grade_apostille,
}


def check_grade(case, output_text):
    issues = check_runtime(case["input"], output_text)
    if issues:
        return issues
    obj = json.loads(output_text)
    if obj != case["expected"]:
        return ["FIX: the graded payload differs"]
    doc = _doc(case["input"])
    result = json.loads(obj["lines"][-2].split("=", 1)[1])
    return GRADERS[doc.task](result, doc)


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
