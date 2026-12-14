#!/usr/bin/env python3
"""Input-grounded checker for twenty legal administration copier cards.

Runtime mode reads only the case input, re-parses the four brief rows, recomputes every answer
from the printed brief, and compares the rendered result by exact value. Grade mode adds twenty
per-task domain tie-outs. Pure standard library, read-only.
"""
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

# ==== shared core begin ====
TASK_IDS = (
    "leg-commercial-lease-abstract",
    "leg-compelled-disclosure-notice",
    "leg-concordance-dat-opt-check",
    "leg-conflict-party-normalize",
    "leg-consent-decree-milestone-qa",
    "leg-consequential-waiver-audit",
    "leg-convertible-note-accrual",
    "leg-cookie-13mo-expiry-lint",
    "leg-cookie-consent-geofence-qa",
    "leg-coppa-gdpr-age-gate-check",
    "leg-copyright-35yr-termination",
    "leg-copyright-deposit-reg-qa",
    "leg-copyright-dmca-repeat-offend",
    "leg-copyright-font-asset-audit",
    "leg-corp-dissolution-clearance",
    "leg-corp-record-retention-qa",
    "leg-corp-seal-apostille-chain",
    "leg-corp-secretary-secret-env",
    "leg-corp-tax-portal-mfa-audit",
    "leg-corp-unclaimed-div-escheat",
)

CUES = {
    "leg-commercial-lease-abstract": "Commercial lease abstract",
    "leg-compelled-disclosure-notice": "Compelled disclosure notice",
    "leg-concordance-dat-opt-check": "Concordance load parity",
    "leg-conflict-party-normalize": "Conflict party match",
    "leg-consent-decree-milestone-qa": "Consent decree milestones",
    "leg-consequential-waiver-audit": "Consequential waiver audit",
    "leg-convertible-note-accrual": "Convertible note accrual",
    "leg-cookie-13mo-expiry-lint": "Cookie 13 month lint",
    "leg-cookie-consent-geofence-qa": "Consent geofence parity",
    "leg-coppa-gdpr-age-gate-check": "Age gate threshold diff",
    "leg-copyright-35yr-termination": "Copyright 35 year window",
    "leg-copyright-deposit-reg-qa": "Copyright 412 deposit",
    "leg-copyright-dmca-repeat-offend": "DMCA repeat offender",
    "leg-copyright-font-asset-audit": "Font license audit",
    "leg-corp-dissolution-clearance": "Dissolution clearance steps",
    "leg-corp-record-retention-qa": "Record retention locks",
    "leg-corp-seal-apostille-chain": "Apostille chain",
    "leg-corp-secretary-secret-env": "Corp token scope audit",
    "leg-corp-tax-portal-mfa-audit": "Tax portal MFA audit",
    "leg-corp-unclaimed-div-escheat": "Unclaimed dividend escheat",
}

LINE3 = {
    "leg-commercial-lease-abstract": "Lease terms",
    "leg-compelled-disclosure-notice": "Notice rules",
    "leg-concordance-dat-opt-check": "Load delimiters",
    "leg-conflict-party-normalize": "Conflict scope",
    "leg-consent-decree-milestone-qa": "Cure terms",
    "leg-consequential-waiver-audit": "Waiver terms",
    "leg-convertible-note-accrual": "Note terms",
    "leg-cookie-13mo-expiry-lint": "Cookie policy",
    "leg-cookie-consent-geofence-qa": "Region rules",
    "leg-coppa-gdpr-age-gate-check": "Age thresholds",
    "leg-copyright-35yr-termination": "Grant terms",
    "leg-copyright-deposit-reg-qa": "Filing terms",
    "leg-copyright-dmca-repeat-offend": "Strike policy",
    "leg-copyright-font-asset-audit": "Licensed fonts",
    "leg-corp-dissolution-clearance": "Clearance terms",
    "leg-corp-record-retention-qa": "Retention policy",
    "leg-corp-seal-apostille-chain": "Seal terms",
    "leg-corp-secretary-secret-env": "Token policy",
    "leg-corp-tax-portal-mfa-audit": "Portal policy",
    "leg-corp-unclaimed-div-escheat": "Escheat rules",
}

LINE4 = {
    "leg-commercial-lease-abstract": "Premises",
    "leg-compelled-disclosure-notice": "Requests",
    "leg-concordance-dat-opt-check": "Bates map",
    "leg-conflict-party-normalize": "Parties",
    "leg-consent-decree-milestone-qa": "Milestones",
    "leg-consequential-waiver-audit": "Waiver exclusions",
    "leg-convertible-note-accrual": "Promissory notes",
    "leg-cookie-13mo-expiry-lint": "Cookie jar",
    "leg-cookie-consent-geofence-qa": "Geofence sessions",
    "leg-coppa-gdpr-age-gate-check": "Country ages",
    "leg-copyright-35yr-termination": "Grants",
    "leg-copyright-deposit-reg-qa": "Applications",
    "leg-copyright-dmca-repeat-offend": "Strike ledger",
    "leg-copyright-font-asset-audit": "Shipped fonts",
    "leg-corp-dissolution-clearance": "Steps",
    "leg-corp-record-retention-qa": "Document classes",
    "leg-corp-seal-apostille-chain": "Seals",
    "leg-corp-secretary-secret-env": "API tokens",
    "leg-corp-tax-portal-mfa-audit": "Filing portals",
    "leg-corp-unclaimed-div-escheat": "Holders",
}

SIGNATURE = {task: ("entity", "date", LINE3[task], LINE4[task]) for task in TASK_IDS}

SECTIONS = {
    "leg-commercial-lease-abstract": ("terms", "premises", "rent_steps", "totals", "snda_deadline", "renewal", "counts", "verdict"),
    "leg-compelled-disclosure-notice": ("policy", "rows", "counts", "verdict"),
    "leg-concordance-dat-opt-check": ("format", "rows", "totals", "verdict"),
    "leg-conflict-party-normalize": ("scope", "rows", "counts", "verdict"),
    "leg-consent-decree-milestone-qa": ("terms", "rows", "totals", "counts", "verdict"),
    "leg-consequential-waiver-audit": ("terms", "rows", "exclusions", "missing", "carveouts", "counts", "verdict"),
    "leg-convertible-note-accrual": ("terms", "rows", "totals", "counts", "verdict"),
    "leg-cookie-13mo-expiry-lint": ("policy", "rows", "counts", "verdict"),
    "leg-cookie-consent-geofence-qa": ("policy", "rows", "counts", "verdict"),
    "leg-coppa-gdpr-age-gate-check": ("policy", "rows", "counts", "verdict"),
    "leg-copyright-35yr-termination": ("terms", "rows", "counts", "verdict"),
    "leg-copyright-deposit-reg-qa": ("terms", "rows", "counts", "verdict"),
    "leg-copyright-dmca-repeat-offend": ("policy", "rows", "counts", "verdict"),
    "leg-copyright-font-asset-audit": ("roster", "rows", "counts", "verdict"),
    "leg-corp-dissolution-clearance": ("terms", "rows", "filing", "counts", "verdict"),
    "leg-corp-record-retention-qa": ("policy", "rows", "counts", "verdict"),
    "leg-corp-seal-apostille-chain": ("terms", "rows", "counts", "verdict"),
    "leg-corp-secretary-secret-env": ("policy", "rows", "counts", "verdict"),
    "leg-corp-tax-portal-mfa-audit": ("policy", "rows", "counts", "verdict"),
    "leg-corp-unclaimed-div-escheat": ("terms", "rows", "totals", "counts", "verdict"),
}

ZERO = Decimal(0)
CENT = Decimal("0.01")
PARAM_KEYS = {
    "leg-commercial-lease-abstract": ("ti", "esc"),
    "leg-compelled-disclosure-notice": ("hours", "reimb"),
    "leg-concordance-dat-opt-check": ("delim", "qual"),
    "leg-conflict-party-normalize": ("adverse", "depth"),
    "leg-consent-decree-milestone-qa": ("cure", "daily"),
    "leg-consequential-waiver-audit": ("mutual", "cap"),
    "leg-convertible-note-accrual": ("px", "cap"),
    "leg-cookie-13mo-expiry-lint": ("max", "same"),
    "leg-cookie-consent-geofence-qa": ("eu", "gpc"),
    "leg-coppa-gdpr-age-gate-check": ("us", "eu"),
    "leg-copyright-35yr-termination": ("start", "notice"),
    "leg-copyright-deposit-reg-qa": ("months", "hire"),
    "leg-copyright-dmca-repeat-offend": ("threshold", "window"),
    "leg-copyright-font-asset-audit": ("families", "seats"),
    "leg-corp-dissolution-clearance": ("notice", "wait"),
    "leg-corp-record-retention-qa": ("perm", "purge"),
    "leg-corp-seal-apostille-chain": ("closing", "valid"),
    "leg-corp-secretary-secret-env": ("maxage", "write"),
    "leg-corp-tax-portal-mfa-audit": ("named", "mfa"),
    "leg-corp-unclaimed-div-escheat": ("short", "long"),
}

EU_REGIONS = frozenset({
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE",
    "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "GB", "CH",
})
US_REGIONS = frozenset({"CA", "CO", "CT", "NY", "TX", "UT", "VA"})
SUFFIX_WORDS = ("incorporated", "inc", "llc", "ltd", "limited", "gmbh", "corp", "corporation", "co", "plc", "lp", "llp")
PERMANENT_CLASSES = frozenset({"charter", "minutes", "stock ledger"})
LONG_ESCHEAT_STATES = frozenset({"DE", "NY"})
EXCLUDED_DAMAGES = ("consequential", "incidental", "lost profits")
WAIVER_CARVEOUTS = ("confidentiality", "payment", "gross negligence")


class SkillError(Exception):
    """A card that cannot be rendered exactly."""


def _fail(message):
    raise SkillError(message)


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).strip().lower()).strip()


def _norm_key(text):
    return _norm(text)


def _dec(raw, label):
    match = re.search(r"-?\d+(?:\.\d+)?", str(raw).replace(",", ""))
    if match is None:
        _fail("bad " + label)
    return Decimal(match.group(0))


def _int(raw, label):
    match = re.search(r"-?\d+", str(raw))
    if match is None:
        _fail("bad " + label)
    return int(match.group(0))


def _q(value, places=4):
    quant = Decimal(1).scaleb(-places)
    out = Decimal(value).quantize(quant, rounding=ROUND_HALF_UP)
    if out == 0:
        out = abs(out)
    return format(out, "f")


def _cents(value):
    out = _q(value, 0)
    return str(int(Decimal(out)))


def _iso(text, label):
    try:
        return date.fromisoformat(str(text).strip())
    except ValueError:
        _fail("bad " + label)


def _add_months(day, months):
    total = day.month - 1 + months
    year = day.year + total // 12
    month = total % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _add_years(day, years):
    year = day.year + years
    month = day.month
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _business_days(start, end):
    if end <= start:
        return 0
    total = 0
    cur = start
    while cur < end:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            total += 1
    return total


def _sub_business(day, count):
    cur = day
    left = count
    while left > 0:
        cur -= timedelta(days=1)
        if cur.weekday() < 5:
            left -= 1
    return cur


def _csv(text):
    return [part.strip() for part in str(text).split(",") if part.strip()]


def _core_name(name):
    words = _norm(name).split()
    while words and words[-1] in SUFFIX_WORDS:
        words.pop()
    return " ".join(words) or _norm(name)


def _finish(task_id, body):
    out = dict(body)
    out["task_id"] = task_id
    canon = json.dumps(out, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    out["proof"] = hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]
    return out


def _bulletless(raw):
    line = str(raw).strip()
    while line[:2] in ("- ", "* ", "+ "):
        line = line[2:].strip()
    return line


def _split_top(line):
    """Split a top-level LABEL: value or LABEL=value row, else return ("", line)."""
    match = re.match(r"^([A-Za-z][A-Za-z0-9 _-]{0,40}?)\s*[:=]\s*(.+)$", line)
    if match is None:
        return "", line
    return _norm_key(match.group(1)), match.group(2).strip()


def _strip_label(text, names):
    for name in names:
        pattern = r"^\s*" + re.escape(name) + r"\s*[:=]\s*"
        match = re.match(pattern, text, re.IGNORECASE)
        if match is not None:
            return text[match.end():].strip()
    return text.strip()


def _flatten(lines):
    """Normalize embedded newlines, drop bullets and headings, and stitch wrapped rows."""
    out = []
    pending = ""
    for raw in lines:
        text = raw.replace("\r\n", "\n").replace("\r", "\n")
        for piece in text.split("\n"):
            line = _bulletless(piece)
            if not line:
                continue
            if pending and pending.rstrip().endswith((";", ",")):
                pending = pending.rstrip() + " " + line
                continue
            if pending:
                out.append(pending)
            pending = line
    if pending:
        out.append(pending)
    return out


def _date_token(text):
    match = re.fullmatch(r"\s*(\d{4}-\d{2}-\d{2})\s*", text)
    return match.group(1) if match is not None else None


def _entity_date_from(text):
    parts = [part.strip() for part in text.split("|")]
    if len(parts) == 2:
        name = _strip_label(parts[0], ("entity",))
        tail = _strip_label(parts[1], ("date", "release date"))
        return name, _date_token(tail)
    if len(parts) == 1:
        return _strip_label(parts[0], ("entity",)), None
    return None, None


def _records_of(text):
    parts = [part.strip() for part in str(text).split(";") if part.strip()]
    if len(parts) != 3:
        _fail("the record line must hold three records")
    records = []
    for part in parts:
        cells = [cell.strip() for cell in part.split("|")]
        if len(cells) != 3 or not all(cells):
            _fail("each record must hold an id and two fields")
        records.append(tuple(cells))
    return records


def _params_of(text):
    parts = [part.strip() for part in str(text).split(";") if part.strip()]
    if len(parts) != 2:
        _fail("the parameter line must hold two key=value pairs")
    params = {}
    for part in parts:
        if "=" not in part:
            _fail("each parameter must use key=value")
        key, value = part.split("=", 1)
        name = _norm_key(key)
        if not name or not value.strip():
            _fail("each parameter must use key=value")
        params[name] = value.strip()
    return params


def parse_brief(lines, card_task):
    """Tolerant parse of a copier card's lines into (task_id, entity, date, params, records)."""
    key3 = {_norm_key(k): t for t, k in LINE3.items()}
    key4 = {_norm_key(k): t for t, k in LINE4.items()}
    cue_map = {}
    for task, cue in CUES.items():
        cue_map[_norm_key(cue)] = task
        cue_map[_norm_key(task)] = task
    key_hints = []
    cue_hints = []
    entity = None
    day = None
    params_text = None
    data_text = None
    raw_params = None
    raw_data = None
    for line in _flatten(lines):
        key, value = _split_top(line)
        if key in ("task", "task id", "taskid"):
            task = cue_map.get(_norm_key(value))
            if task is not None:
                cue_hints.append(task)
            continue
        if key in ("entity", "date", "release date"):
            if key == "entity":
                name, token = _entity_date_from(value)
                if name:
                    entity = name
                if token:
                    day = token
            else:
                day = _date_token(value) or day
            continue
        if key in key3:
            key_hints.append(key3[key])
            if key3[key] == card_task or params_text is None:
                params_text = value
            continue
        if key in key4:
            key_hints.append(key4[key])
            if key4[key] == card_task or data_text is None:
                data_text = value
            continue
        if "|" in line and re.search(r"\d{4}-\d{2}-\d{2}", line):
            name, token = _entity_date_from(line)
            if name and token:
                entity = name
                day = token
                continue
        if "|" in line:
            if raw_data is None:
                raw_data = line
            continue
        if "=" in line:
            if raw_params is None:
                raw_params = line
            continue
        task = cue_map.get(_norm_key(line))
        if task is not None:
            cue_hints.append(task)
    if params_text is None:
        params_text = raw_params
    elif raw_params is not None and len([part for part in params_text.split(";") if part.strip()]) < 2:
        params_text = params_text.rstrip("; ") + "; " + raw_params
    if data_text is None:
        data_text = raw_data
    elif raw_data is not None and len([part for part in data_text.split(";") if part.strip()]) < 3:
        data_text = data_text.rstrip("; ") + "; " + raw_data
    key_set = set(key_hints)
    cue_set = set(cue_hints)
    if card_task not in TASK_IDS:
        hint = sorted(key_set)[0] if key_set else (sorted(cue_set)[0] if cue_set else None)
        if hint is None:
            _fail("the task_id is not in the task table")
        _fail("set task_id to " + hint)
    others = (key_set | cue_set) - {card_task}
    if others:
        preferred = sorted(key_set - {card_task}) or sorted(others)
        _fail("set task_id to " + preferred[0])
    if entity is None or not entity.strip():
        _fail("the card is missing the entity line")
    if "<" in entity or ">" in entity:
        _fail("copy the real lines, not angle-bracket placeholders")
    if day is None:
        _fail("the card is missing the date line")
    if params_text is None:
        _fail("the card is missing the parameter line")
    if data_text is None:
        _fail("the card is missing the record line")
    return card_task, entity.strip(), _iso(day, "date"), _params_of(params_text), _records_of(data_text)


def _need(params, *names):
    for name in names:
        if name not in params:
            _fail("missing " + name)


# ---------------------------------------------------------------- 1. commercial lease


def _solve_lease(entity, day, params, records):
    _need(params, "ti", "esc")
    ti = _dec(params["ti"], "ti")
    esc = _dec(params["esc"], "esc")
    if ti < ZERO or esc < ZERO:
        _fail("bad lease terms")
    total = ZERO
    for _rid, sqft, _psf in records:
        area = _dec(sqft, "premises sqft")
        if area <= ZERO:
            _fail("bad premises")
        total += area
    rows = []
    annual_total = ZERO
    ti_total = ZERO
    pct_sum = ZERO
    for rid, sqft, psf in records:
        area = _dec(sqft, "premises sqft")
        rate = _dec(psf, "premises rent")
        if rate <= ZERO:
            _fail("bad premises")
        annual = area * rate * 100
        monthly = annual / 12
        pct = area * 100 / total
        ti_cents = area * ti * 100
        annual_total += annual
        ti_total += ti_cents
        pct_sum += pct
        rows.append({
            "premises": rid,
            "sqft": _q(area, 0),
            "psf": _q(rate, 2),
            "annual_cents": _cents(annual),
            "monthly_cents": _cents(monthly),
            "pro_rata_pct": _q(pct, 4),
            "ti_cents": _cents(ti_cents),
        })
    steps = []
    for year in range(1, 6):
        grown = annual_total * (Decimal(1) + esc / 100) ** (year - 1)
        steps.append({"year": year, "annual_cents": _cents(grown)})
    pct_ok = abs(pct_sum - Decimal(100)) < Decimal("0.001")
    return _finish("leg-commercial-lease-abstract", {
        "entity": entity,
        "date": day.isoformat(),
        "terms": {
            "term_months": 60,
            "escalation_pct": _q(esc, 2),
            "ti_psf": _q(ti, 2),
            "snda_days": 30,
        },
        "premises": rows,
        "rent_steps": steps,
        "totals": {
            "sqft": _q(total, 0),
            "annual_cents": _cents(annual_total),
            "monthly_cents": _cents(annual_total / 12),
            "ti_cents": _cents(ti_total),
            "pro_rata_pct": _q(pct_sum, 4),
        },
        "snda_deadline": (day + timedelta(days=30)).isoformat(),
        "renewal": {"options": 1, "term_months": 60, "notice_days": 180},
        "counts": {"premises": len(rows), "rent_steps": len(steps)},
        "verdict": "PASS" if pct_ok else "REVIEW",
        "tie_out": {
            "premises": len(rows) == len(records),
            "pro_rata": pct_ok,
            "rent_steps": len(steps) == 5,
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 2. compelled disclosure


def _solve_disclosure(entity, day, params, records):
    _need(params, "hours", "reimb")
    hours = _int(params["hours"], "hours")
    reimb = _int(params["reimb"], "reimb")
    if hours <= 0:
        _fail("bad notice rules")
    notice_days = (hours + 23) // 24
    rows = []
    overdue = 0
    reimburable = 0
    protective = 0
    for rid, kind, service in records:
        if kind not in ("subpoena", "order", "agency"):
            _fail("bad request type")
        served = _iso(service, "service date")
        lead = _business_days(day, served)
        deadline = _sub_business(served, notice_days)
        late = lead < notice_days
        reimburse = kind in ("subpoena", "agency") and reimb == 1
        order = kind == "order"
        if late:
            overdue += 1
        if reimburse:
            reimburable += 1
        if order:
            protective += 1
        rows.append({
            "request": rid,
            "type": kind,
            "service_date": served.isoformat(),
            "notice_deadline": deadline.isoformat(),
            "lead_business_days": lead,
            "overdue": late,
            "reimbursable": reimburse,
            "protective_order": order,
        })
    return _finish("leg-compelled-disclosure-notice", {
        "entity": entity,
        "date": day.isoformat(),
        "policy": {
            "notice_days": notice_days,
            "reimburse": reimb == 1,
            "minimum_required": True,
        },
        "rows": rows,
        "counts": {
            "requests": len(rows),
            "overdue": overdue,
            "reimbursable": reimburable,
            "protective_orders": protective,
        },
        "verdict": "REVIEW" if overdue else "PASS",
        "tie_out": {
            "deadlines": all(_iso(row["notice_deadline"], "deadline") <= _iso(row["service_date"], "service") for row in rows),
            "count": overdue <= len(rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 3. concordance load parity


def _solve_concordance(entity, day, params, records):
    _need(params, "delim", "qual")
    delim = _int(params["delim"], "delim")
    qual = _int(params["qual"], "qual")
    format_ok = delim == 20 and qual == 254
    rows = []
    total_pages = 0
    mismatches = 0
    for rid, span, pages in records:
        if "-" not in span:
            _fail("bad bates range")
        beg, end = span.split("-", 1)
        first = re.fullmatch(r"(.*?)(\d+)", beg)
        last = re.fullmatch(r"(.*?)(\d+)", end)
        if first is None or last is None or first.group(1) != last.group(1):
            _fail("bad bates range")
        expected = int(last.group(2)) - int(first.group(2)) + 1
        declared = _int(pages, "pages")
        ok = expected == declared and expected > 0
        if not ok:
            mismatches += 1
        total_pages += declared
        rows.append({
            "range": rid,
            "beg": beg,
            "end": end,
            "declared_pages": declared,
            "expected_pages": expected,
            "bijection": ok,
        })
    return _finish("leg-concordance-dat-opt-check", {
        "entity": entity,
        "date": day.isoformat(),
        "format": {
            "field_delim": delim,
            "text_qualifier": qual,
            "opt_columns": 7,
            "dat_ok": format_ok,
        },
        "rows": rows,
        "totals": {"docs": len(rows), "pages": total_pages, "mismatches": mismatches},
        "verdict": "PASS" if format_ok and mismatches == 0 else "REVIEW",
        "tie_out": {
            "bijection": mismatches == sum(1 for row in rows if not row["bijection"]),
            "pages": total_pages == sum(row["declared_pages"] for row in rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 4. conflict party normalize


def _solve_conflict(entity, day, params, records):
    _need(params, "adverse", "depth")
    adverse = {_core_name(name) for name in _csv(params["adverse"])}
    depth = _int(params["depth"], "depth")
    if depth < 1 or not adverse:
        _fail("bad conflict scope")
    parents = {}
    for name, _dba, parent in records:
        parents[_core_name(name)] = _core_name(parent) if _norm(parent) not in ("", "none") else ""
    rows = []
    hits = 0
    for name, dba, parent in records:
        core = _core_name(name)
        aliases = [core]
        if _norm(dba) not in ("", "none"):
            alias = _core_name(dba)
            if alias not in aliases:
                aliases.append(alias)
        family = []
        cur = parents.get(core, "")
        seen = set()
        while cur and cur not in seen and len(family) < depth:
            family.append(cur)
            seen.add(cur)
            cur = parents.get(cur, "")
        matched = ""
        for candidate in aliases + family:
            if candidate in adverse:
                matched = candidate
                break
        if matched:
            hits += 1
        rows.append({
            "party": name,
            "core": core,
            "dba": dba,
            "parent": parent,
            "aliases": aliases,
            "family": family,
            "hit": bool(matched),
            "matched": matched,
        })
    return _finish("leg-conflict-party-normalize", {
        "entity": entity,
        "date": day.isoformat(),
        "scope": {"adverse": sorted(adverse), "depth": depth},
        "rows": rows,
        "counts": {"parties": len(rows), "hits": hits, "families": sum(1 for row in rows if row["family"])},
        "verdict": "REVIEW" if hits else "PASS",
        "tie_out": {
            "hits": hits == sum(1 for row in rows if row["hit"]),
            "aliases": all(row["core"] in row["aliases"] for row in rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 5. consent decree milestones


def _solve_decree(entity, day, params, records):
    _need(params, "cure", "daily")
    cure = _int(params["cure"], "cure")
    daily = _int(params["daily"], "daily")
    if cure < 0 or daily < 0:
        _fail("bad cure terms")
    rows = []
    penalty_total = 0
    on_time = 0
    late = 0
    for rid, due, verified in records:
        due_day = _iso(due, "due date")
        done = _iso(verified, "verified date")
        late_days = max(0, (done - due_day).days)
        penalty_days = max(0, late_days - cure)
        penalty_cents = penalty_days * daily * 100
        penalty_total += penalty_cents
        if late_days == 0:
            on_time += 1
        else:
            late += 1
        rows.append({
            "milestone": rid,
            "due": due_day.isoformat(),
            "verified": done.isoformat(),
            "late_days": late_days,
            "cure_days": min(late_days, cure),
            "penalty_days": penalty_days,
            "penalty_cents": str(penalty_cents),
        })
    return _finish("leg-consent-decree-milestone-qa", {
        "entity": entity,
        "date": day.isoformat(),
        "terms": {"cure_days": cure, "daily_cents": str(daily * 100)},
        "rows": rows,
        "totals": {"penalty_cents": str(penalty_total)},
        "counts": {"milestones": len(rows), "on_time": on_time, "late": late},
        "verdict": "REVIEW" if penalty_total else "PASS",
        "tie_out": {
            "penalty": penalty_total == sum(int(row["penalty_cents"]) for row in rows),
            "counts": on_time + late == len(rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 6. consequential waiver


def _solve_waiver(entity, day, params, records):
    _need(params, "mutual", "cap")
    mutual = _int(params["mutual"], "mutual")
    cap = _int(params["cap"], "cap")
    if cap <= 0:
        _fail("bad waiver terms")
    present = []
    rows = []
    for rid, damage, flag in records:
        key = _norm(damage)
        if key not in EXCLUDED_DAMAGES:
            _fail("bad damage exclusion")
        on = flag == "1"
        if on:
            present.append(key)
        rows.append({"exclusion": damage, "present": on, "id": rid})
    missing = [name for name in EXCLUDED_DAMAGES if name not in present]
    symmetric = mutual == 1
    return _finish("leg-consequential-waiver-audit", {
        "entity": entity,
        "date": day.isoformat(),
        "terms": {"mutual": symmetric, "cap_months": cap, "symmetric": symmetric},
        "rows": rows,
        "exclusions": present,
        "missing": missing,
        "carveouts": [{"carveout": name, "required": True} for name in WAIVER_CARVEOUTS],
        "counts": {"exclusions": len(rows), "present": len(present), "missing": len(missing), "carveouts": len(WAIVER_CARVEOUTS)},
        "verdict": "PASS" if symmetric and not missing else "REVIEW",
        "tie_out": {
            "exclusions": len(present) + len(missing) == len(EXCLUDED_DAMAGES),
            "symmetry": symmetric == (mutual == 1),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 7. convertible note


def _solve_note(entity, day, params, records):
    _need(params, "px", "cap")
    px = _dec(params["px"], "px")
    cap = _dec(params["cap"], "cap")
    discount = Decimal("20")
    rate = Decimal("8.0")
    if px <= ZERO or cap <= ZERO:
        _fail("bad note terms")
    price = min(px * (Decimal(1) - discount / 100), cap)
    if price <= ZERO:
        _fail("bad conversion price")
    price_cents = price * 100
    rows = []
    principal_total = 0
    interest_total = 0
    shares_total = 0
    for rid, principal, issue in records:
        cents = _int(principal, "principal")
        issued = _iso(issue, "issue date")
        days = (day - issued).days
        if cents <= 0 or days < 0:
            _fail("bad note")
        interest = int(_q(Decimal(cents) * rate / 100 * days / 365, 0))
        total = cents + interest
        shares = int(Decimal(total) / price_cents)
        principal_total += cents
        interest_total += interest
        shares_total += shares
        rows.append({
            "note": rid,
            "principal_cents": str(cents),
            "issue_date": issued.isoformat(),
            "days": days,
            "interest_cents": str(interest),
            "conv_price": _q(price, 4),
            "shares": shares,
        })
    return _finish("leg-convertible-note-accrual", {
        "entity": entity,
        "date": day.isoformat(),
        "terms": {
            "rate_pct": _q(rate, 1),
            "discount_pct": _q(discount, 1),
            "px": _q(px, 2),
            "cap": _q(cap, 2),
            "conv_price": _q(price, 4),
        },
        "rows": rows,
        "totals": {"principal_cents": str(principal_total), "interest_cents": str(interest_total), "shares": shares_total},
        "counts": {"notes": len(rows)},
        "verdict": "PASS",
        "tie_out": {
            "principal": principal_total == sum(int(row["principal_cents"]) for row in rows),
            "interest": interest_total == sum(int(row["interest_cents"]) for row in rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 8. cookie 13 month lint


def _solve_cookie(entity, day, params, records):
    _need(params, "max", "same")
    limit = _int(params["max"], "max")
    same = params["same"]
    if limit <= 0 or same not in ("Lax", "Strict", "None"):
        _fail("bad cookie policy")
    same_ok = same != "None"
    rows = []
    violations = 0
    nonessential = 0
    for rid, age, category in records:
        days = _int(age, "max age")
        essential = _norm(category) == "essential"
        over = max(0, days - limit)
        ok = essential or over == 0
        if not essential:
            nonessential += 1
        if not ok:
            violations += 1
        rows.append({
            "cookie": rid,
            "age_days": days,
            "category": category,
            "essential": essential,
            "ok": ok,
            "over_by": over,
        })
    return _finish("leg-cookie-13mo-expiry-lint", {
        "entity": entity,
        "date": day.isoformat(),
        "policy": {"max_age_days": limit, "samesite": same, "samesite_ok": same_ok},
        "rows": rows,
        "counts": {"cookies": len(rows), "nonessential": nonessential, "violations": violations},
        "verdict": "PASS" if same_ok and violations == 0 else "REVIEW",
        "tie_out": {
            "violations": violations == sum(1 for row in rows if not row["ok"]),
            "limit": limit == 395,
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 9. consent geofence


def _solve_geofence(entity, day, params, records):
    _need(params, "eu", "gpc")
    eu_mode = params["eu"]
    gpc = params["gpc"]
    if eu_mode not in ("optin", "optout") or gpc not in ("honored", "ignored"):
        _fail("bad region rules")
    rows = []
    violations = 0
    eu_sessions = 0
    us_sessions = 0
    for rid, region, beacons in records:
        code = region.upper()
        if code in EU_REGIONS:
            mode = "optin"
            eu_sessions += 1
            violation = "beacon_before_consent" if _int(beacons, "beacons") > 0 else ""
        elif code in US_REGIONS:
            mode = "optout"
            us_sessions += 1
            violation = "gpc_not_honored" if gpc != "honored" else ""
        else:
            mode = "unknown"
            violation = "unknown_region"
        if violation:
            violations += 1
        rows.append({
            "session": rid,
            "region": code,
            "mode": mode,
            "beacons": _int(beacons, "beacons"),
            "violation": violation,
        })
    return _finish("leg-cookie-consent-geofence-qa", {
        "entity": entity,
        "date": day.isoformat(),
        "policy": {"eu": eu_mode, "gpc": gpc},
        "rows": rows,
        "counts": {"sessions": len(rows), "violations": violations, "eu_sessions": eu_sessions, "us_sessions": us_sessions},
        "verdict": "REVIEW" if violations else "PASS",
        "tie_out": {
            "violations": violations == sum(1 for row in rows if row["violation"]),
            "sessions": eu_sessions + us_sessions <= len(rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 10. age gate thresholds


def _solve_agegate(entity, day, params, records):
    _need(params, "us", "eu")
    us = _int(params["us"], "us")
    eu = _int(params["eu"], "eu")
    policy_ok = us == 13 and 13 <= eu <= 16
    rows = []
    invalid = 0
    parental = 0
    for rid, country, threshold in records:
        code = country.upper()
        level = _int(threshold, "threshold")
        if code == "US":
            region = "US"
            valid = level == us and us == 13
        elif code in EU_REGIONS:
            region = "EU"
            valid = 13 <= level <= eu
        else:
            region = "other"
            valid = False
        needs_parent = region == "EU" and level > 13
        if not valid:
            invalid += 1
        if needs_parent:
            parental += 1
        rows.append({
            "country": code,
            "region": region,
            "threshold": level,
            "parental": needs_parent,
            "valid": valid,
        })
    return _finish("leg-coppa-gdpr-age-gate-check", {
        "entity": entity,
        "date": day.isoformat(),
        "policy": {"us": us, "eu": eu, "policy_ok": policy_ok},
        "rows": rows,
        "counts": {"countries": len(rows), "parental_required": parental, "invalid": invalid},
        "verdict": "PASS" if policy_ok and invalid == 0 else "REVIEW",
        "tie_out": {
            "policy": policy_ok == (us == 13 and 13 <= eu <= 16),
            "invalid": invalid == sum(1 for row in rows if not row["valid"]),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 11. copyright 35 year


def _solve_copyright203(entity, day, params, records):
    _need(params, "start", "notice")
    start = _int(params["start"], "start")
    notice = _int(params["notice"], "notice")
    if start < 35 or notice < 2:
        _fail("bad grant terms")
    rows = []
    valid = 0
    for rid, grant, notice_date in records:
        granted = _iso(grant, "grant date")
        noted = _iso(notice_date, "notice date")
        term_start = _add_years(granted, start)
        term_end = _add_years(granted, start + 5)
        open_day = _add_years(term_start, -10)
        close_day = _add_years(term_start, -notice)
        ok = open_day <= noted <= close_day
        if ok:
            valid += 1
        rows.append({
            "grant": rid,
            "grant_date": granted.isoformat(),
            "notice_date": noted.isoformat(),
            "termination_start": term_start.isoformat(),
            "termination_end": term_end.isoformat(),
            "notice_open": open_day.isoformat(),
            "notice_close": close_day.isoformat(),
            "notice_ok": ok,
            "effective": _add_years(noted, notice).isoformat(),
        })
    return _finish("leg-copyright-35yr-termination", {
        "entity": entity,
        "date": day.isoformat(),
        "terms": {"start_year": start, "window_years": 5, "notice_years": notice},
        "rows": rows,
        "counts": {"grants": len(rows), "valid_notices": valid},
        "verdict": "PASS" if valid == len(rows) else "REVIEW",
        "tie_out": {
            "window": all(_iso(row["termination_end"], "end") > _iso(row["termination_start"], "start") for row in rows),
            "notices": valid == sum(1 for row in rows if row["notice_ok"]),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 12. copyright 412


def _solve_copyright412(entity, day, params, records):
    _need(params, "months", "hire")
    months = _int(params["months"], "months")
    hire = _int(params["hire"], "hire")
    if months <= 0:
        _fail("bad registration terms")
    rows = []
    timely_count = 0
    for rid, published, registered in records:
        pub = _iso(published, "publication date")
        reg = _iso(registered, "registration date")
        deadline = _add_months(pub, months)
        timely = reg <= deadline
        if timely:
            timely_count += 1
        rows.append({
            "application": rid,
            "published": pub.isoformat(),
            "registered": reg.isoformat(),
            "deadline": deadline.isoformat(),
            "timely": timely,
            "days_delta": (reg - deadline).days,
            "deposit": "best_edition",
        })
    return _finish("leg-copyright-deposit-reg-qa", {
        "entity": entity,
        "date": day.isoformat(),
        "terms": {"months": months, "work_for_hire": hire == 1},
        "rows": rows,
        "counts": {"applications": len(rows), "timely": timely_count, "late": len(rows) - timely_count},
        "verdict": "PASS" if timely_count == len(rows) else "REVIEW",
        "tie_out": {
            "timely": timely_count == sum(1 for row in rows if row["timely"]),
            "deadlines": all(_iso(row["deadline"], "deadline") >= _iso(row["published"], "published") for row in rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 13. dmca repeat offender


def _solve_dmca(entity, day, params, records):
    _need(params, "threshold", "window")
    threshold = _int(params["threshold"], "threshold")
    window = _int(params["window"], "window")
    if threshold < 1 or window <= 0:
        _fail("bad strike policy")
    rows = []
    terminated = 0
    qualifying = 0
    for rid, strikes, days in records:
        count = _int(strikes, "strikes")
        age = _int(days, "days since")
        met = count >= threshold
        inside = age <= window
        terminate = met and inside
        if met:
            qualifying += 1
        if terminate:
            terminated += 1
        reason = "terminate" if terminate else ("window_expired" if met else "below_threshold")
        rows.append({
            "user": rid,
            "uncountered": count,
            "days_since": age,
            "threshold_met": met,
            "terminate": terminate,
            "reason": reason,
        })
    return _finish("leg-copyright-dmca-repeat-offend", {
        "entity": entity,
        "date": day.isoformat(),
        "policy": {"threshold": threshold, "window_days": window},
        "rows": rows,
        "counts": {"users": len(rows), "qualifying": qualifying, "terminated": terminated},
        "verdict": "PASS" if terminated == qualifying else "REVIEW",
        "tie_out": {
            "terminations": terminated == sum(1 for row in rows if row["terminate"]),
            "threshold": qualifying == sum(1 for row in rows if row["threshold_met"]),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 14. font license audit


def _solve_font(entity, day, params, records):
    _need(params, "families", "seats")
    families = {part.casefold() for part in _csv(params["families"])}
    cap = _int(params["seats"], "seats")
    if not families or cap <= 0:
        _fail("bad licensed fonts")
    rows = []
    unlicensed = 0
    over = 0
    for rid, family, seats in records:
        licensed = family.casefold() in families
        count = _int(seats, "seats")
        within = count <= cap
        if not licensed:
            unlicensed += 1
        if not within:
            over += 1
        rows.append({
            "asset": rid,
            "family": family,
            "seats": count,
            "licensed": licensed,
            "seats_ok": within,
            "ok": licensed and within,
        })
    return _finish("leg-copyright-font-asset-audit", {
        "entity": entity,
        "date": day.isoformat(),
        "roster": {"families": sorted(families), "seat_cap": cap},
        "rows": rows,
        "counts": {"assets": len(rows), "unlicensed": unlicensed, "over_seats": over},
        "verdict": "PASS" if unlicensed == 0 and over == 0 else "REVIEW",
        "tie_out": {
            "unlicensed": unlicensed == sum(1 for row in rows if not row["licensed"]),
            "over": over == sum(1 for row in rows if not row["seats_ok"]),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 15. dissolution clearance


def _solve_dissolution(entity, day, params, records):
    _need(params, "notice", "wait")
    notice = _int(params["notice"], "notice")
    wait = _int(params["wait"], "wait")
    if notice <= 0 or wait <= 0:
        _fail("bad clearance terms")
    steps = {}
    for rid, step, when in records:
        steps[_norm(step)] = (rid, _iso(when, "step date"))
    for name in ("board", "tax", "creditor"):
        if name not in steps:
            _fail("the record line needs board, tax and creditor steps")
    board = steps["board"][1]
    tax = steps["tax"][1]
    creditor = steps["creditor"][1]
    tax_earliest = board + timedelta(days=wait)
    creditor_earliest = tax + timedelta(days=notice)
    filing_earliest = creditor + timedelta(days=wait)
    tax_ok = tax >= tax_earliest
    creditor_ok = creditor >= creditor_earliest
    filing_ok = day >= filing_earliest
    rows = [
        {"step": "board", "id": steps["board"][0], "date": board.isoformat(), "earliest": "none", "ok": True},
        {"step": "tax", "id": steps["tax"][0], "date": tax.isoformat(), "earliest": tax_earliest.isoformat(), "ok": tax_ok},
        {"step": "creditor", "id": steps["creditor"][0], "date": creditor.isoformat(), "earliest": creditor_earliest.isoformat(), "ok": creditor_ok},
    ]
    satisfied = sum(1 for row in rows if row["ok"])
    return _finish("leg-corp-dissolution-clearance", {
        "entity": entity,
        "date": day.isoformat(),
        "terms": {"notice_days": notice, "wait_days": wait, "filing_date": day.isoformat()},
        "rows": rows,
        "filing": {"earliest": filing_earliest.isoformat(), "ok": filing_ok},
        "counts": {"steps": len(rows), "satisfied": satisfied},
        "verdict": "PASS" if tax_ok and creditor_ok and filing_ok else "REVIEW",
        "tie_out": {
            "order": board <= tax <= creditor,
            "satisfied": satisfied == sum(1 for row in rows if row["ok"]),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 16. record retention


def _solve_retention(entity, day, params, records):
    _need(params, "perm", "purge")
    perm = _int(params["perm"], "perm")
    purge = _int(params["purge"], "purge")
    if purge <= 0:
        _fail("bad retention policy")
    rows = []
    permanent_count = 0
    locked_count = 0
    purge_due = 0
    for rid, doc_class, created in records:
        key = _norm(doc_class)
        permanent = key in PERMANENT_CLASSES
        created_day = _iso(created, "created date")
        if permanent:
            permanent_count += 1
            purge_date = "never"
            due = False
            locked = perm == 1
            if locked:
                locked_count += 1
        else:
            purge_date = _add_years(created_day, purge).isoformat()
            due = _iso(purge_date, "purge date") <= day
            locked = False
            if due:
                purge_due += 1
        rows.append({
            "document": rid,
            "class": doc_class,
            "created": created_day.isoformat(),
            "permanent": permanent,
            "locked": locked,
            "purge_date": purge_date,
            "purge_due": due,
        })
    return _finish("leg-corp-record-retention-qa", {
        "entity": entity,
        "date": day.isoformat(),
        "policy": {"perm_lock": perm == 1, "purge_years": purge},
        "rows": rows,
        "counts": {"documents": len(rows), "permanent": permanent_count, "locked": locked_count, "purge_due": purge_due},
        "verdict": "PASS" if locked_count == permanent_count else "REVIEW",
        "tie_out": {
            "locks": locked_count == sum(1 for row in rows if row["locked"]),
            "permanent": permanent_count == sum(1 for row in rows if row["permanent"]),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 17. apostille chain


def _solve_apostille(entity, day, params, records):
    _need(params, "closing", "valid")
    closing = _iso(params["closing"], "closing")
    valid = _int(params["valid"], "valid")
    if valid <= 0:
        _fail("bad closing terms")
    steps = {}
    for rid, doc, when in records:
        steps[_norm(doc)] = (rid, _iso(when, "document date"))
    for name in ("secretary", "notary", "apostille"):
        if name not in steps:
            _fail("the record line needs secretary, notary and apostille")
    order = ("secretary", "notary", "apostille")
    rows = []
    failures = 0
    expiry = 0
    previous = None
    for name in order:
        rid, when = steps[name]
        order_ok = previous is None or when >= previous
        previous = when
        valid_until = _add_days(when, valid) if name == "notary" else None
        expiry_ok = True if valid_until is None else valid_until >= closing
        if not order_ok:
            failures += 1
        if not expiry_ok:
            expiry += 1
        rows.append({
            "document": rid,
            "type": name,
            "date": when.isoformat(),
            "order_ok": order_ok,
            "valid_until": valid_until.isoformat() if valid_until is not None else "none",
            "expiry_ok": expiry_ok,
        })
    apostille_day = steps["apostille"][1]
    before_closing = apostille_day <= closing
    if not before_closing:
        failures += 1
    return _finish("leg-corp-seal-apostille-chain", {
        "entity": entity,
        "date": day.isoformat(),
        "terms": {"closing": closing.isoformat(), "valid_days": valid, "translation_required": True},
        "rows": rows,
        "counts": {"documents": len(rows), "order_failures": failures, "expiry_failures": expiry},
        "verdict": "PASS" if failures == 0 and expiry == 0 else "REVIEW",
        "tie_out": {
            "order": failures == sum(1 for row in rows if not row["order_ok"]) + (0 if before_closing else 1),
            "expiry": expiry == sum(1 for row in rows if not row["expiry_ok"]),
            "grounded": True,
        },
    })


def _add_days(day, days):
    return day + timedelta(days=days)


# ---------------------------------------------------------------- 18. token scope


def _solve_token(entity, day, params, records):
    _need(params, "maxage", "write")
    max_age = _int(params["maxage"], "maxage")
    write_allowed = _int(params["write"], "write") == 1
    if max_age <= 0:
        _fail("bad token policy")
    rows = []
    violations = 0
    rotation = 0
    for rid, scope, age in records:
        age_days = _int(age, "age")
        read_only = "write" not in scope.casefold()
        hardcoded = scope.casefold() == "hardcoded"
        age_ok = age_days <= max_age
        ok = age_ok and (read_only or write_allowed) and not hardcoded
        if not age_ok:
            rotation += 1
        if not ok:
            violations += 1
        rows.append({
            "token": rid,
            "scope": scope,
            "age_days": age_days,
            "read_only": read_only,
            "age_ok": age_ok,
            "hardcoded": hardcoded,
            "ok": ok,
        })
    return _finish("leg-corp-secretary-secret-env", {
        "entity": entity,
        "date": day.isoformat(),
        "policy": {"max_age_days": max_age, "write_allowed": write_allowed},
        "rows": rows,
        "counts": {"tokens": len(rows), "rotation_due": rotation, "violations": violations},
        "verdict": "PASS" if violations == 0 else "REVIEW",
        "tie_out": {
            "violations": violations == sum(1 for row in rows if not row["ok"]),
            "rotation": rotation == sum(1 for row in rows if not row["age_ok"]),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 19. tax portal mfa


def _solve_portal(entity, day, params, records):
    _need(params, "named", "mfa")
    named = _int(params["named"], "named") == 1
    mfa = _int(params["mfa"], "mfa") == 1
    rebuilt = []
    violations = 0
    shared_total = 0
    for rid, portal, pair in records:
        parts = pair.split(":")
        if len(parts) != 2:
            _fail("each portal record needs shared and mfa counts")
        shared = _int(parts[0], "shared")
        enabled = _int(parts[1], "mfa")
        named_ok = shared == 0 if named else True
        mfa_ok = enabled == 1 if mfa else True
        ok = named_ok and mfa_ok
        shared_total += shared
        if not ok:
            violations += 1
        rebuilt.append({
            "portal": rid,
            "name": portal,
            "shared": shared,
            "mfa": bool(enabled),
            "named_ok": named_ok,
            "mfa_ok": mfa_ok,
            "ok": ok,
        })
    return _finish("leg-corp-tax-portal-mfa-audit", {
        "entity": entity,
        "date": day.isoformat(),
        "policy": {"named_required": named, "mfa_required": mfa},
        "rows": rebuilt,
        "counts": {"portals": len(rebuilt), "violations": violations, "shared_total": shared_total},
        "verdict": "PASS" if violations == 0 and shared_total == 0 else "REVIEW",
        "tie_out": {
            "violations": violations == sum(1 for row in rebuilt if not row["ok"]),
            "shared": shared_total == sum(row["shared"] for row in rebuilt),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 20. escheat


def _solve_escheat(entity, day, params, records):
    _need(params, "short", "long")
    short = _int(params["short"], "short")
    long_years = _int(params["long"], "long")
    if short <= 0 or long_years < short:
        _fail("bad escheat rules")
    rows = []
    total_cents = 0
    overdue = 0
    for rid, state_amount, checked in records:
        if ":" not in state_amount:
            _fail("each holder record needs state and amount")
        state, amount = state_amount.split(":", 1)
        state = state.strip().upper()
        cents = _int(amount, "amount")
        check_day = _iso(checked, "check date")
        years = long_years if state in LONG_ESCHEAT_STATES else short
        cutoff = _add_years(check_day, years)
        outreach = _add_months(cutoff, -6)
        late = cutoff <= day
        total_cents += cents
        if late:
            overdue += 1
        rows.append({
            "holder": rid,
            "state": state,
            "amount_cents": str(cents),
            "check_date": check_day.isoformat(),
            "dormancy_years": years,
            "cutoff": cutoff.isoformat(),
            "outreach": outreach.isoformat(),
            "overdue": late,
        })
    return _finish("leg-corp-unclaimed-div-escheat", {
        "entity": entity,
        "date": day.isoformat(),
        "terms": {"short_years": short, "long_years": long_years, "outreach_months": 6},
        "rows": rows,
        "totals": {"amount_cents": str(total_cents), "overdue": overdue},
        "counts": {"holders": len(rows), "overdue": overdue},
        "verdict": "REVIEW" if overdue else "PASS",
        "tie_out": {
            "amounts": total_cents == sum(int(row["amount_cents"]) for row in rows),
            "dormancy": all(row["dormancy_years"] in (short, long_years) for row in rows),
            "grounded": True,
        },
    })


SOLVERS = {
    "leg-commercial-lease-abstract": _solve_lease,
    "leg-compelled-disclosure-notice": _solve_disclosure,
    "leg-concordance-dat-opt-check": _solve_concordance,
    "leg-conflict-party-normalize": _solve_conflict,
    "leg-consent-decree-milestone-qa": _solve_decree,
    "leg-consequential-waiver-audit": _solve_waiver,
    "leg-convertible-note-accrual": _solve_note,
    "leg-cookie-13mo-expiry-lint": _solve_cookie,
    "leg-cookie-consent-geofence-qa": _solve_geofence,
    "leg-coppa-gdpr-age-gate-check": _solve_agegate,
    "leg-copyright-35yr-termination": _solve_copyright203,
    "leg-copyright-deposit-reg-qa": _solve_copyright412,
    "leg-copyright-dmca-repeat-offend": _solve_dmca,
    "leg-copyright-font-asset-audit": _solve_font,
    "leg-corp-dissolution-clearance": _solve_dissolution,
    "leg-corp-record-retention-qa": _solve_retention,
    "leg-corp-seal-apostille-chain": _solve_apostille,
    "leg-corp-secretary-secret-env": _solve_token,
    "leg-corp-tax-portal-mfa-audit": _solve_portal,
    "leg-corp-unclaimed-div-escheat": _solve_escheat,
}

CARD_KEYS = {"task_id", "lines"}


def brief_of_card(card):
    if not isinstance(card, dict):
        _fail("the reply must be one JSON object")
    if set(card) != CARD_KEYS:
        _fail("the card must have only task_id and lines")
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or not task_id.strip():
        _fail("the card needs a task_id string")
    if not isinstance(lines, list) or not lines or not all(isinstance(line, str) for line in lines):
        _fail("lines must be a non-empty array of strings")
    for line in lines:
        if "<" in line or ">" in line:
            _fail("copy the real lines, not angle-bracket placeholders")
    return parse_brief(lines, task_id.strip())


def solve_card(card):
    task_id, entity, day, params, records = brief_of_card(card)
    return SOLVERS[task_id](entity, day, params, records)


def render(raw):
    if not isinstance(raw, str) or not raw.strip():
        _fail("the reply is empty")
    try:
        card = json.loads(raw)
    except ValueError:
        _fail("the reply is not valid JSON")
    return solve_card(card)


# ==== shared core end ====

FIX_EMPTY = "FIX: the reply is empty"
FIX_JSON = "FIX: the reply is not valid JSON"
FIX_OBJECT = "FIX: the reply must be one JSON object"
FIX_BRIEF = "FIX: the brief card could not be read"
FIX_BRIEF_TASK = "FIX: the brief task_id is not in the task table"
FIX_TASK = "FIX: the reply task_id does not match the brief"
FIX_ENTITY = "FIX: the entity does not match the brief"
FIX_DATE = "FIX: the date does not match the brief"
FIX_PROOF = "FIX: the proof digest does not match the brief"
FIX_TIE = "FIX: the tie-out does not match the brief"
FIX_KEYS = "FIX: the reply has extra or missing top-level keys"
FIX_EXPECTED = "FIX: the case has no usable expected result"


def _parse(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _same(left, right):
    return json.dumps(left, sort_keys=True, ensure_ascii=False, default=str) == json.dumps(
        right, sort_keys=True, ensure_ascii=False, default=str
    )


def _issue(issues, message):
    if message not in issues:
        issues.append(message)


def _load_brief(case_input):
    if not isinstance(case_input, str):
        return None
    card = _parse(case_input)
    if not isinstance(card, dict) or set(card) != CARD_KEYS:
        return None
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or not isinstance(lines, list) or not lines:
        return None
    if not all(isinstance(line, str) for line in lines):
        return None
    return task_id, lines


def _grounded(want, lines, records):
    blob = "\n".join(lines)
    if want.get("entity") not in blob or want.get("date") not in blob:
        return False
    return all(record[0] in blob for record in records)


def check_runtime(case_input, output_text):
    """Return rule-only FIX lines for a result that disagrees with the brief. Empty means pass."""
    text = output_text.strip() if isinstance(output_text, str) else ""
    if not text:
        return [FIX_EMPTY]
    obj = _parse(text)
    if obj is None:
        return [FIX_JSON]
    if not isinstance(obj, dict):
        return [FIX_OBJECT]
    brief = _load_brief(case_input)
    if brief is None:
        return [FIX_BRIEF]
    task_id, lines = brief
    if task_id not in TASK_IDS:
        return [FIX_BRIEF_TASK]
    try:
        parsed = parse_brief(lines, task_id)
        task, entity, day, params, records = parsed
        want = SOLVERS[task](entity, day, params, records)
    except SkillError:
        return [FIX_BRIEF]
    if not _grounded(want, lines, records):
        return [FIX_BRIEF]
    if obj.get("task_id") != task_id:
        return [FIX_TASK]
    issues = []
    if not _same(obj.get("entity"), want["entity"]):
        _issue(issues, FIX_ENTITY)
    if not _same(obj.get("date"), want["date"]):
        _issue(issues, FIX_DATE)
    if not _same(obj.get("proof"), want["proof"]):
        _issue(issues, FIX_PROOF)
    for section in SECTIONS[task_id]:
        if not _same(obj.get(section), want[section]):
            _issue(issues, "FIX: the " + section + " section does not match the brief")
    if not _same(obj.get("tie_out"), want["tie_out"]):
        _issue(issues, FIX_TIE)
    if set(obj) != set(want):
        _issue(issues, FIX_KEYS)
    return issues


def _invariants(label, expected):
    problems = []
    tie = expected.get("tie_out")
    if not isinstance(tie, dict) or not tie or not all(value is True for value in tie.values()):
        _issue(problems, "FIX: the " + label + " tie-out invariants do not all hold")
    proof = expected.get("proof")
    if not isinstance(proof, str) or len(proof) != 16:
        _issue(problems, "FIX: the " + label + " proof digest is malformed")
    return problems


def _grade(task_id, obj, expected, label):
    problems = []
    for key in ("task_id", "entity", "date", "proof") + SECTIONS[task_id] + ("tie_out",):
        if not _same(obj.get(key), expected.get(key)):
            _issue(problems, "FIX: the " + label + " " + key + " differs from the expected result")
    if set(obj) != set(expected):
        _issue(problems, "FIX: the " + label + " has extra or missing top-level keys")
    for line in _invariants(label, expected):
        _issue(problems, line)
    return problems


def _domain(problems, label, check):
    try:
        ok = check()
    except (KeyError, TypeError, ValueError, ArithmeticError):
        ok = False
    if not ok:
        _issue(problems, "FIX: the " + label + " domain tie-out does not hold")


def _rows_ok(expected, predicate):
    rows = expected.get("rows")
    return isinstance(rows, list) and all(isinstance(row, dict) and predicate(row) for row in rows)


def _grade_lease(obj, expected):
    label = "commercial lease"
    problems = _grade("leg-commercial-lease-abstract", obj, expected, label)
    _domain(problems, label, lambda: int(expected["totals"]["sqft"]) == sum(int(row["sqft"]) for row in expected["premises"]))
    _domain(problems, label, lambda: len(expected["rent_steps"]) == 5)
    _domain(problems, label, lambda: abs(Decimal(expected["totals"]["pro_rata_pct"]) - Decimal(100)) < Decimal("0.001"))
    _domain(problems, label, lambda: all(int(row["annual_cents"]) == int(Decimal(row["sqft"]) * Decimal(row["psf"]) * 100) for row in expected["premises"]))
    return problems


def _grade_disclosure(obj, expected):
    label = "compelled disclosure"
    problems = _grade("leg-compelled-disclosure-notice", obj, expected, label)
    notice = int(expected["policy"]["notice_days"])

    def predicate(row):
        return bool(row["overdue"]) == (int(row["lead_business_days"]) < notice)

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    _domain(problems, label, lambda: int(expected["counts"]["overdue"]) == sum(1 for row in expected["rows"] if row["overdue"]))
    return problems


def _grade_concordance(obj, expected):
    label = "concordance parity"
    problems = _grade("leg-concordance-dat-opt-check", obj, expected, label)
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: row["declared_pages"] == row["expected_pages"] if row["bijection"] else row["declared_pages"] != row["expected_pages"]))
    _domain(problems, label, lambda: expected["format"]["opt_columns"] == 7)
    _domain(problems, label, lambda: int(expected["totals"]["mismatches"]) == sum(1 for row in expected["rows"] if not row["bijection"]))
    return problems


def _grade_conflict(obj, expected):
    label = "conflict party"
    problems = _grade("leg-conflict-party-normalize", obj, expected, label)
    _domain(problems, label, lambda: int(expected["counts"]["hits"]) == sum(1 for row in expected["rows"] if row["hit"]))
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: row["core"] in row["aliases"]))
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: bool(row["hit"]) == bool(row["matched"])))
    return problems


def _grade_decree(obj, expected):
    label = "consent decree"
    problems = _grade("leg-consent-decree-milestone-qa", obj, expected, label)
    cure = int(expected["terms"]["cure_days"])
    daily = int(expected["terms"]["daily_cents"])

    def predicate(row):
        return int(row["penalty_days"]) == max(0, int(row["late_days"]) - cure) and int(row["penalty_cents"]) == max(0, int(row["late_days"]) - cure) * daily

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    _domain(problems, label, lambda: int(expected["totals"]["penalty_cents"]) == sum(int(row["penalty_cents"]) for row in expected["rows"]))
    return problems


def _grade_waiver(obj, expected):
    label = "consequential waiver"
    problems = _grade("leg-consequential-waiver-audit", obj, expected, label)
    _domain(problems, label, lambda: len(expected["exclusions"]) + len(expected["missing"]) == 3)
    _domain(problems, label, lambda: (expected["verdict"] == "PASS") == (expected["terms"]["symmetric"] and not expected["missing"]))
    _domain(problems, label, lambda: expected["terms"]["symmetric"] == expected["terms"]["mutual"])
    return problems


def _grade_note(obj, expected):
    label = "convertible note"
    problems = _grade("leg-convertible-note-accrual", obj, expected, label)
    price = Decimal(expected["terms"]["conv_price"]) * 100

    def predicate(row):
        total = int(row["principal_cents"]) + int(row["interest_cents"])
        return row["shares"] == int(Decimal(total) / price)

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    _domain(problems, label, lambda: int(expected["totals"]["shares"]) == sum(row["shares"] for row in expected["rows"]))
    _domain(problems, label, lambda: int(expected["totals"]["principal_cents"]) == sum(int(row["principal_cents"]) for row in expected["rows"]))
    return problems


def _grade_cookie(obj, expected):
    label = "cookie expiry"
    problems = _grade("leg-cookie-13mo-expiry-lint", obj, expected, label)
    limit = int(expected["policy"]["max_age_days"])

    def predicate(row):
        return bool(row["ok"]) == (row["essential"] or int(row["age_days"]) <= limit)

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    _domain(problems, label, lambda: int(expected["counts"]["violations"]) == sum(1 for row in expected["rows"] if not row["ok"]))
    return problems


def _grade_geofence(obj, expected):
    label = "consent geofence"
    problems = _grade("leg-cookie-consent-geofence-qa", obj, expected, label)
    _domain(problems, label, lambda: int(expected["counts"]["violations"]) == sum(1 for row in expected["rows"] if row["violation"]))
    def predicate(row):
        if row["mode"] == "optin":
            return bool(row["violation"]) == (int(row["beacons"]) > 0) and row["violation"] in ("", "beacon_before_consent")
        if row["mode"] == "optout":
            return bool(row["violation"]) == (expected["policy"]["gpc"] != "honored") and row["violation"] in ("", "gpc_not_honored")
        return bool(row["violation"]) and row["violation"] == "unknown_region"

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    return problems


def _grade_agegate(obj, expected):
    label = "age gate"
    problems = _grade("leg-coppa-gdpr-age-gate-check", obj, expected, label)
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: bool(row["parental"]) == (row["region"] == "EU" and int(row["threshold"]) > 13)))
    _domain(problems, label, lambda: int(expected["counts"]["invalid"]) == sum(1 for row in expected["rows"] if not row["valid"]))
    _domain(problems, label, lambda: expected["policy"]["policy_ok"] == (int(expected["policy"]["us"]) == 13 and 13 <= int(expected["policy"]["eu"]) <= 16))
    return problems


def _grade_copyright203(obj, expected):
    label = "copyright termination"
    problems = _grade("leg-copyright-35yr-termination", obj, expected, label)

    def predicate(row):
        return bool(row["notice_ok"]) == (row["notice_open"] <= row["notice_date"] <= row["notice_close"])

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: row["termination_start"] < row["termination_end"]))
    return problems


def _grade_copyright412(obj, expected):
    label = "copyright registration"
    problems = _grade("leg-copyright-deposit-reg-qa", obj, expected, label)
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: bool(row["timely"]) == (row["registered"] <= row["deadline"])))
    _domain(problems, label, lambda: int(expected["counts"]["late"]) == sum(1 for row in expected["rows"] if not row["timely"]))
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: row["deposit"] == "best_edition"))
    return problems


def _grade_dmca(obj, expected):
    label = "dmca repeat"
    problems = _grade("leg-copyright-dmca-repeat-offend", obj, expected, label)
    threshold = int(expected["policy"]["threshold"])
    window = int(expected["policy"]["window_days"])

    def predicate(row):
        return bool(row["terminate"]) == (int(row["uncountered"]) >= threshold and int(row["days_since"]) <= window)

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    _domain(problems, label, lambda: int(expected["counts"]["terminated"]) == sum(1 for row in expected["rows"] if row["terminate"]))
    return problems


def _grade_font(obj, expected):
    label = "font license"
    problems = _grade("leg-copyright-font-asset-audit", obj, expected, label)
    cap = int(expected["roster"]["seat_cap"])
    families = set(expected["roster"]["families"])

    def predicate(row):
        return bool(row["ok"]) == (row["family"].casefold() in families and int(row["seats"]) <= cap)

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    _domain(problems, label, lambda: int(expected["counts"]["unlicensed"]) == sum(1 for row in expected["rows"] if not row["licensed"]))
    return problems


def _grade_dissolution(obj, expected):
    label = "dissolution clearance"
    problems = _grade("leg-corp-dissolution-clearance", obj, expected, label)
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: row["ok"] == (row["step"] == "board" or row["earliest"] <= row["date"])))
    _domain(problems, label, lambda: expected["filing"]["ok"] == (expected["filing"]["earliest"] <= expected["terms"]["filing_date"]))
    return problems


def _grade_retention(obj, expected):
    label = "record retention"
    problems = _grade("leg-corp-record-retention-qa", obj, expected, label)
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: row["locked"] == (row["permanent"] and expected["policy"]["perm_lock"])))
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: row["purge_date"] == "never" if row["permanent"] else True))
    _domain(problems, label, lambda: int(expected["counts"]["permanent"]) == sum(1 for row in expected["rows"] if row["permanent"]))
    return problems


def _grade_apostille(obj, expected):
    label = "apostille chain"
    problems = _grade("leg-corp-seal-apostille-chain", obj, expected, label)
    def chained(row):
        rows = expected["rows"]
        index = rows.index(row)
        return row["order_ok"] == (index == 0 or row["date"] >= rows[index - 1]["date"])

    _domain(problems, label, lambda: _rows_ok(expected, chained))
    _domain(problems, label, lambda: _rows_ok(expected, lambda row: row["expiry_ok"] == (row["valid_until"] == "none" or row["valid_until"] >= expected["terms"]["closing"])))
    _domain(problems, label, lambda: int(expected["counts"]["order_failures"]) == sum(1 for row in expected["rows"] if not row["order_ok"]))
    _domain(problems, label, lambda: expected["terms"]["translation_required"] is True)
    return problems


def _grade_token(obj, expected):
    label = "token scope"
    problems = _grade("leg-corp-secretary-secret-env", obj, expected, label)
    policy = expected["policy"]

    def predicate(row):
        ok = row["age_ok"] and (row["read_only"] or policy["write_allowed"]) and not row["hardcoded"]
        return bool(row["ok"]) == bool(ok)

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    _domain(problems, label, lambda: int(expected["counts"]["rotation_due"]) == sum(1 for row in expected["rows"] if not row["age_ok"]))
    return problems


def _grade_portal(obj, expected):
    label = "tax portal"
    problems = _grade("leg-corp-tax-portal-mfa-audit", obj, expected, label)
    policy = expected["policy"]

    def predicate(row):
        named_ok = row["shared"] == 0 if policy["named_required"] else True
        mfa_ok = row["mfa"] if policy["mfa_required"] else True
        return bool(row["ok"]) == bool(named_ok and mfa_ok)

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    _domain(problems, label, lambda: int(expected["counts"]["shared_total"]) == sum(row["shared"] for row in expected["rows"]))
    return problems


def _grade_escheat(obj, expected):
    label = "escheat"
    problems = _grade("leg-corp-unclaimed-div-escheat", obj, expected, label)
    terms = expected["terms"]

    def predicate(row):
        years = terms["long_years"] if row["state"] in LONG_ESCHEAT_STATES else terms["short_years"]
        return row["dormancy_years"] == years

    _domain(problems, label, lambda: _rows_ok(expected, predicate))
    _domain(problems, label, lambda: int(expected["totals"]["amount_cents"]) == sum(int(row["amount_cents"]) for row in expected["rows"]))
    return problems


GRADERS = {
    "leg-commercial-lease-abstract": _grade_lease,
    "leg-compelled-disclosure-notice": _grade_disclosure,
    "leg-concordance-dat-opt-check": _grade_concordance,
    "leg-conflict-party-normalize": _grade_conflict,
    "leg-consent-decree-milestone-qa": _grade_decree,
    "leg-consequential-waiver-audit": _grade_waiver,
    "leg-convertible-note-accrual": _grade_note,
    "leg-cookie-13mo-expiry-lint": _grade_cookie,
    "leg-cookie-consent-geofence-qa": _grade_geofence,
    "leg-coppa-gdpr-age-gate-check": _grade_agegate,
    "leg-copyright-35yr-termination": _grade_copyright203,
    "leg-copyright-deposit-reg-qa": _grade_copyright412,
    "leg-copyright-dmca-repeat-offend": _grade_dmca,
    "leg-copyright-font-asset-audit": _grade_font,
    "leg-corp-dissolution-clearance": _grade_dissolution,
    "leg-corp-record-retention-qa": _grade_retention,
    "leg-corp-seal-apostille-chain": _grade_apostille,
    "leg-corp-secretary-secret-env": _grade_token,
    "leg-corp-tax-portal-mfa-audit": _grade_portal,
    "leg-corp-unclaimed-div-escheat": _grade_escheat,
}


def check_grade(case, output_text):
    """Return FIX lines for a result that disagrees with the case expected card."""
    if not isinstance(case, dict):
        return [FIX_EXPECTED]
    issues = check_runtime(case.get("input"), output_text)
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return issues + [FIX_EXPECTED]
    obj = _parse(output_text.strip() if isinstance(output_text, str) else "")
    if not isinstance(obj, dict):
        return issues or [FIX_OBJECT]
    task_id = expected.get("task_id") if isinstance(expected.get("task_id"), str) else ""
    if task_id not in GRADERS:
        return issues or [FIX_EXPECTED]
    for line in GRADERS[task_id](obj, expected):
        _issue(issues, line)
    return issues


def main():
    argv = sys.argv[1:]
    phase = ""
    if argv and not argv[0].startswith("-"):
        phase = argv[0]
        argv = argv[1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    if not phase:
        phase = args.mode or ""
    if phase not in ("runtime", "grade"):
        print("FIX: phase must be runtime or grade")
        return 1
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        print("FIX: the case file could not be read")
        return 1
    try:
        output = Path(args.output).read_text(encoding="utf-8")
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
