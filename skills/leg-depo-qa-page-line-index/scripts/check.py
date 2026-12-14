#!/usr/bin/env python3
"""Input-grounded checker for twenty legal, compliance and security copier cards.

Runtime mode re-parses the case brief, identifies the task from the brief's unique line keys,
recomputes every answer row and proof digest, and returns rule-only FIX lines. Grade mode adds
twenty domain graders that compare the full expected payload. Pure standard library, read-only.
"""
import argparse
import calendar
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40


TASK_IDS = (
    "leg-depo-qa-page-line-index",
    "leg-depo-video-cutlist-sync",
    "leg-devsecops-saastool-dpa",
    "leg-dicom-hipaa-deid-audit",
    "leg-disparate-impact-45ths",
    "leg-divestiture-transition-check",
    "leg-dlp-departing-user-egress",
    "leg-dmca-512-counternotice-ics",
    "leg-dmca-agent-3yr-renewal",
    "leg-dnc-31day-suppression-audit",
    "leg-dnssec-caa-takeover-sweep",
    "leg-do-insurance-tail-matrix",
    "leg-docusign-tamper-hash-seal",
    "leg-docx-track-changes-parse",
    "leg-doj-second-request-timing",
    "leg-domain-registrar-2fa-audit",
    "leg-dora-ict-roi-schema-lint",
    "leg-dora-incident-clock-calc",
    "leg-dot-fmcsa-dqf-eld-audit",
    "leg-dp-epsilon-budget-ledger",
)

CUES = {
    "leg-depo-qa-page-line-index": "Deposition QA index",
    "leg-depo-video-cutlist-sync": "Depo video cutlist",
    "leg-devsecops-saastool-dpa": "SaaS DPA review",
    "leg-dicom-hipaa-deid-audit": "DICOM deid audit",
    "leg-disparate-impact-45ths": "4/5ths impact test",
    "leg-divestiture-transition-check": "Divestiture extension",
    "leg-dlp-departing-user-egress": "Departing user egress",
    "leg-dmca-512-counternotice-ics": "DMCA restore clock",
    "leg-dmca-agent-3yr-renewal": "DMCA agent renewal",
    "leg-dnc-31day-suppression-audit": "DNC 31 day scrub",
    "leg-dnssec-caa-takeover-sweep": "DNS takeover sweep",
    "leg-do-insurance-tail-matrix": "D&O tower runoff",
    "leg-docusign-tamper-hash-seal": "DocuSign hash seal",
    "leg-docx-track-changes-parse": "DOCX redline parse",
    "leg-doj-second-request-timing": "HSR second request",
    "leg-domain-registrar-2fa-audit": "Registrar 2FA audit",
    "leg-dora-ict-roi-schema-lint": "DORA ROI lint",
    "leg-dora-incident-clock-calc": "DORA incident clock",
    "leg-dot-fmcsa-dqf-eld-audit": "FMCSA HOS audit",
    "leg-dp-epsilon-budget-ledger": "DP epsilon ledger",
}

PARAM_KEY = {
    "leg-depo-qa-page-line-index": "Spans",
    "leg-depo-video-cutlist-sync": "Sync",
    "leg-devsecops-saastool-dpa": "Dpa",
    "leg-dicom-hipaa-deid-audit": "Audit",
    "leg-disparate-impact-45ths": "Rates",
    "leg-divestiture-transition-check": "Clauses",
    "leg-dlp-departing-user-egress": "Window",
    "leg-dmca-512-counternotice-ics": "Restore",
    "leg-dmca-agent-3yr-renewal": "Agent",
    "leg-dnc-31day-suppression-audit": "List",
    "leg-dnssec-caa-takeover-sweep": "Zone",
    "leg-do-insurance-tail-matrix": "Tower",
    "leg-docusign-tamper-hash-seal": "Seal",
    "leg-docx-track-changes-parse": "Track",
    "leg-doj-second-request-timing": "Hsr",
    "leg-domain-registrar-2fa-audit": "Iam",
    "leg-dora-ict-roi-schema-lint": "Roi",
    "leg-dora-incident-clock-calc": "Ics",
    "leg-dot-fmcsa-dqf-eld-audit": "Hos",
    "leg-dp-epsilon-budget-ledger": "Budget",
}

DATA_KEY = {
    "leg-depo-qa-page-line-index": "Segments",
    "leg-depo-video-cutlist-sync": "Cuts",
    "leg-devsecops-saastool-dpa": "Vendors",
    "leg-dicom-hipaa-deid-audit": "Tags",
    "leg-disparate-impact-45ths": "Groups",
    "leg-divestiture-transition-check": "Deals",
    "leg-dlp-departing-user-egress": "Users",
    "leg-dmca-512-counternotice-ics": "Notices",
    "leg-dmca-agent-3yr-renewal": "Entities",
    "leg-dnc-31day-suppression-audit": "Dials",
    "leg-dnssec-caa-takeover-sweep": "Records",
    "leg-do-insurance-tail-matrix": "Layers",
    "leg-docusign-tamper-hash-seal": "Docs",
    "leg-docx-track-changes-parse": "Revisions",
    "leg-doj-second-request-timing": "Custodians",
    "leg-domain-registrar-2fa-audit": "Accounts",
    "leg-dora-ict-roi-schema-lint": "Rows",
    "leg-dora-incident-clock-calc": "Incidents",
    "leg-dot-fmcsa-dqf-eld-audit": "Drivers",
    "leg-dp-epsilon-budget-ledger": "Queries",
}

SECTIONS = {
    "leg-depo-qa-page-line-index": ("spans", "rows", "counts", "verdict"),
    "leg-depo-video-cutlist-sync": ("rows", "totals", "counts", "verdict"),
    "leg-devsecops-saastool-dpa": ("rules", "rows", "counts", "verdict"),
    "leg-dicom-hipaa-deid-audit": ("rules", "rows", "counts", "verdict"),
    "leg-disparate-impact-45ths": ("rates", "rows", "counts", "verdict"),
    "leg-divestiture-transition-check": ("clauses", "rows", "counts", "verdict"),
    "leg-dlp-departing-user-egress": ("window", "rows", "counts", "verdict"),
    "leg-dmca-512-counternotice-ics": ("rules", "rows", "counts", "verdict"),
    "leg-dmca-agent-3yr-renewal": ("agent", "rows", "counts", "verdict"),
    "leg-dnc-31day-suppression-audit": ("list", "rows", "counts", "verdict"),
    "leg-dnssec-caa-takeover-sweep": ("zone", "rows", "counts", "verdict"),
    "leg-do-insurance-tail-matrix": ("tower", "rows", "totals", "counts", "verdict"),
    "leg-docusign-tamper-hash-seal": ("seal", "rows", "counts", "verdict"),
    "leg-docx-track-changes-parse": ("track", "rows", "totals", "counts", "verdict"),
    "leg-doj-second-request-timing": ("hsr", "rows", "totals", "counts", "verdict"),
    "leg-domain-registrar-2fa-audit": ("iam", "rows", "counts", "verdict"),
    "leg-dora-ict-roi-schema-lint": ("roi", "rows", "counts", "verdict"),
    "leg-dora-incident-clock-calc": ("ics", "rows", "counts", "verdict"),
    "leg-dot-fmcsa-dqf-eld-audit": ("hos", "rows", "counts", "verdict"),
    "leg-dp-epsilon-budget-ledger": ("budget", "rows", "totals", "counts", "verdict"),
}

SIGNATURE = {
    task: ("entity", "date", PARAM_KEY[task].lower(), DATA_KEY[task].lower()) for task in TASK_IDS
}

IPV4 = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")
ZERO = Decimal(0)
PAGE_LINE = re.compile(r"(\d{1,3}):(\d{1,2})-(\d{1,3}):(\d{1,2})")
DATE_TOKEN = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
PAGE_LINES = 25


class SkillError(Exception):
    """A card that cannot be rendered exactly."""


def _fail(message):
    raise SkillError(message)


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).strip().lower()).strip()


KEY_TASK = {}
for _task in TASK_IDS:
    KEY_TASK[_norm(PARAM_KEY[_task])] = _task
    KEY_TASK[_norm(DATA_KEY[_task])] = _task

CUE_TASK = {_norm(cue): task for task, cue in CUES.items()}


def _clean(raw):
    line = str(raw).replace("\r\n", "\n").replace("\r", "\n").strip()
    while line[:2] in ("- ", "* ", "+ "):
        line = line[2:].strip()
    return line


def _split_pair(part):
    marks = [i for i in (part.find(":"), part.find("=")) if i > 0]
    if not marks:
        return None
    cut = min(marks)
    return part[:cut].strip(), part[cut + 1 :].strip()


def _dec(raw, label, default=None):
    if raw is None:
        if default is not None:
            return Decimal(default)
        _fail("missing " + label)
    match = re.search(r"-?\d+(?:\.\d+)?", str(raw).replace(",", ""))
    if match is None:
        _fail("bad " + label)
    return Decimal(match.group(0))


def _int(raw, label, default=None):
    if raw is None:
        if default is not None:
            return int(default)
        _fail("missing " + label)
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


def _usd(cents):
    return _q(Decimal(cents) / Decimal(100), 2)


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


def _csv(text):
    return [part.strip() for part in str(text).split(",") if part.strip()]


def _biz_add(day, count):
    out = day
    step = 0
    while step < count:
        out += timedelta(days=1)
        if out.weekday() < 5:
            step += 1
    return out


def _parse_hms(text):
    match = re.fullmatch(r"(\d{1,2}):(\d{2}):(\d{2})", str(text).strip())
    if match is None:
        _fail("bad time")
    hours, minutes, seconds = (int(part) for part in match.groups())
    if minutes > 59 or seconds > 59:
        _fail("bad time")
    return hours * 3600 + minutes * 60 + seconds


def _fmt_hms(seconds):
    if seconds < 0:
        _fail("bad duration")
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return "%02d:%02d:%02d" % (hours, minutes, secs)


def _parse_ts(text):
    try:
        return datetime.strptime(str(text).strip(), "%Y-%m-%dT%H:%M")
    except ValueError:
        _fail("bad timestamp")


def _fmt_ts(moment):
    return moment.strftime("%Y-%m-%dT%H:%M")


def _add_month_ts(moment, months):
    total = moment.month - 1 + months
    year = moment.year + total // 12
    month = total % 12 + 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def _finish(task_id, body):
    body = dict(body)
    body["task_id"] = task_id
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    body["proof"] = hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]
    return body


class Brief:
    """Four-line brief parsed tolerantly into entity, date, parameters and records."""

    def __init__(self, entity, date_text, params_text, data_text):
        self.entity = entity
        self.date = date_text
        self.params = _kv(params_text)
        self.data = _records(data_text)


def _kv(text):
    out = {}
    for part in str(text).split(";"):
        part = part.strip()
        if not part:
            continue
        pair = _split_pair(part)
        if pair is None:
            _fail("bad parameter")
        out[_norm(pair[0])] = pair[1].strip()
    return out


def _records(text):
    out = []
    for part in str(text).split(";"):
        part = part.strip()
        if not part:
            continue
        fields = [field.strip() for field in part.split("|")]
        if not fields[0]:
            _fail("bad record")
        out.append(fields)
    if not out:
        _fail("missing records")
    return out


def _p(brief, name):
    value = brief.params.get(_norm(name))
    if value is None:
        _fail("missing " + name)
    return value


def _flag(text):
    return str(text).strip().upper() == "Y"


def _rows(brief, width, label):
    out = []
    for fields in brief.data:
        if len(fields) != width:
            _fail("bad " + label)
        out.append(fields)
    return out


def _task_ref(text):
    raw = str(text).strip().rstrip(".")
    if raw in TASK_IDS:
        return raw
    return CUE_TASK.get(_norm(raw))


def _date_value(text):
    raw = str(text).strip()
    match = DATE_TOKEN.search(raw)
    if match is None:
        return None
    return match.group(0)


def _entity_date(text):
    parts = [part.strip() for part in str(text).split("|")]
    if len(parts) != 2:
        return None, None
    first, second = parts
    name = first
    pair = _split_pair(first)
    if pair is not None and _norm(pair[0]) == "entity":
        name = pair[1].strip()
    found = _date_value(second)
    if found is None or not name:
        return None, None
    return name, found


def _parse_brief(body, declared):
    lines = []
    for raw in body:
        for part in str(raw).split("\n"):
            line = _clean(part)
            if line:
                lines.append(line)
    entity = None
    date_text = None
    param_text = None
    data_text = None
    owners = []
    for line in lines:
        if "<" in line or ">" in line:
            _fail("copy the real lines, not angle-bracket placeholders")
        pair = _split_pair(line)
        kind = None
        key_name = ""
        value = line
        if pair is not None:
            key_name = _norm(pair[0])
            value = pair[1]
            if key_name in ("task", "task id"):
                kind = "task"
            elif key_name == "entity":
                kind = "entity"
            elif key_name in ("date", "release date"):
                kind = "date"
            elif key_name in KEY_TASK and pair[0].strip()[:1].isupper():
                kind = "keyed"
        if kind == "task":
            ref = _task_ref(value)
            if ref is not None:
                owners.append(ref)
            continue
        if kind == "entity":
            name, found = _entity_date(value)
            if name is None:
                name = value.strip()
            entity = name
            if found is not None:
                date_text = found
            continue
        if kind == "date":
            found = _date_value(value)
            if found is not None:
                date_text = found
            continue
        if kind == "keyed":
            owner = KEY_TASK[key_name]
            owners.append(owner)
            if owner == declared:
                if key_name == _norm(PARAM_KEY[declared]):
                    param_text = value if param_text is None else param_text + "; " + value
                else:
                    data_text = value if data_text is None else data_text + "; " + value
            continue
        ref = _task_ref(line)
        if ref is not None:
            owners.append(ref)
            continue
        if entity is None and line.count("|") == 1:
            name, found = _entity_date(line)
            if name is not None and "=" not in line:
                entity = name
                date_text = found
                continue
        if "=" in line and "|" not in line:
            chunk = line.lstrip(";, ").strip()
            if param_text is None:
                param_text = chunk
            else:
                param_text = param_text + "; " + chunk
            continue
        if "|" in line:
            chunk = line.lstrip(";, ").strip()
            if data_text is None:
                data_text = chunk
            else:
                data_text = data_text + "; " + chunk
            continue
    others = sorted({owner for owner in owners if owner != declared})
    if others:
        if len(others) == 1:
            _fail("set task_id to " + others[0])
        _fail("the lines name more than one task")
    if entity is None:
        _fail("the lines are missing the entity")
    if date_text is None:
        _fail("the lines are missing the date")
    iso = _iso(date_text, "date")
    if param_text is None or data_text is None:
        _fail("the lines are missing a task key")
    return Brief(entity, iso.isoformat(), param_text, data_text)


# ---------------------------------------------------------------- 1. deposition QA index


def _solve_depo_index(brief):
    per_page = _int(_p(brief, "lines"), "lines")
    minimum = _int(_p(brief, "min"), "min")
    rows = []
    cross = 0
    witness = 0
    objections = 0
    qualifying = 0
    for fields in _rows(brief, 4, "segment"):
        match = PAGE_LINE.fullmatch(fields[1])
        if match is None:
            _fail("bad page line range")
        sp, sl, ep, el = (int(part) for part in match.groups())
        span = (ep - sp) * per_page + el - sl + 1
        if span <= 0:
            _fail("bad page line range")
        has_witness = _flag(fields[2])
        has_objection = _flag(fields[3])
        is_cross = ep != sp
        qualifies = has_witness and span >= minimum
        rows.append(
            {
                "segment": fields[0],
                "start": fields[1],
                "start_page": sp,
                "start_line": sl,
                "end_page": ep,
                "end_line": el,
                "line_span": span,
                "cross_page": is_cross,
                "witness": has_witness,
                "objection": has_objection,
                "qualifies": qualifies,
            }
        )
        cross += 1 if is_cross else 0
        witness += 1 if has_witness else 0
        objections += 1 if has_objection else 0
        qualifying += 1 if qualifies else 0
    counts = {
        "segments": len(rows),
        "witness": witness,
        "objections": objections,
        "qualifying": qualifying,
        "cross_page": cross,
    }
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "spans": {"lines_per_page": per_page, "min_lines": minimum},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if qualifying == len(rows) else "REVIEW",
        "tie_out": {
            "segments_match": counts["segments"] == len(brief.data),
            "span_positive": all(row["line_span"] > 0 for row in rows),
            "qualifying_tie": counts["qualifying"] == sum(1 for row in rows if row["qualifies"]),
        },
    }
    return _finish("leg-depo-qa-page-line-index", body)


# ---------------------------------------------------------------- 2. deposition video cut list


def _solve_depo_cutlist(brief):
    clock = _parse_hms(_p(brief, "start"))
    rate = _int(_p(brief, "rate"), "rate")
    cap_minutes = _int(_p(brief, "cap"), "cap")
    rows = []
    previous_end = None
    total = 0
    ordered = 0
    out_of_order = 0
    for fields in _rows(brief, 2, "cut"):
        match = PAGE_LINE.fullmatch(fields[1])
        if match is None:
            _fail("bad page line range")
        sp, sl, ep, el = (int(part) for part in match.groups())
        start_sec = clock + ((sp - 1) * PAGE_LINES + (sl - 1)) * rate
        end_sec = clock + ((ep - 1) * PAGE_LINES + (el - 1)) * rate
        seconds = end_sec - start_sec
        if seconds <= 0:
            _fail("bad page line range")
        monotonic = previous_end is None or start_sec >= previous_end
        rows.append(
            {
                "cut": fields[0],
                "start": _fmt_hms(start_sec),
                "end": _fmt_hms(end_sec),
                "seconds": seconds,
                "monotonic": monotonic,
            }
        )
        ordered += 1 if monotonic else 0
        out_of_order += 0 if monotonic else 1
        previous_end = end_sec
        total += seconds
    cap_seconds = cap_minutes * 60
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "rows": rows,
        "totals": {
            "total_seconds": total,
            "total_hms": _fmt_hms(total),
            "cap_seconds": cap_seconds,
            "within_cap": total <= cap_seconds,
        },
        "counts": {"cuts": len(rows), "ordered": ordered, "out_of_order": out_of_order},
        "verdict": "READY" if out_of_order == 0 and total <= cap_seconds else "REVIEW",
        "tie_out": {
            "cuts_match": len(rows) == len(brief.data),
            "total_tie": total == sum(row["seconds"] for row in rows),
            "order_tie": ordered + out_of_order == len(rows),
        },
    }
    return _finish("leg-depo-video-cutlist-sync", body)


# ---------------------------------------------------------------- 3. saas tool DPA


def _solve_saas_dpa(brief):
    retention_hours = _int(_p(brief, "ret"), "ret")
    delete_sla = _int(_p(brief, "del"), "del")
    rows = []
    fails = {"retention": 0, "isolation": 0, "masking": 0, "delete": 0}
    compliant = 0
    for fields in _rows(brief, 5, "vendor"):
        mode = fields[1]
        runner = fields[2]
        masking = fields[3]
        hours = _int(fields[4], "delete hours")
        retention_ok = mode == "ephemeral" and retention_hours == 0
        isolation_ok = runner == "isolated"
        masking_ok = masking == "mask"
        delete_ok = hours <= delete_sla
        passed = retention_ok and isolation_ok and masking_ok and delete_ok
        rows.append(
            {
                "vendor": fields[0],
                "scan_mode": mode,
                "runner": runner,
                "masking": masking,
                "delete_hours": hours,
                "retention_ok": retention_ok,
                "isolation_ok": isolation_ok,
                "masking_ok": masking_ok,
                "delete_ok": delete_ok,
                "compliant": passed,
            }
        )
        fails["retention"] += 0 if retention_ok else 1
        fails["isolation"] += 0 if isolation_ok else 1
        fails["masking"] += 0 if masking_ok else 1
        fails["delete"] += 0 if delete_ok else 1
        compliant += 1 if passed else 0
    counts = {
        "vendors": len(rows),
        "compliant": compliant,
        "retention_fails": fails["retention"],
        "isolation_fails": fails["isolation"],
        "masking_fails": fails["masking"],
        "delete_fails": fails["delete"],
    }
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "rules": {
            "retention_hours": retention_hours,
            "delete_sla_hours": delete_sla,
            "retention_zero": retention_hours == 0,
        },
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if compliant == len(rows) and retention_hours == 0 else "REVIEW",
        "tie_out": {
            "vendors_match": len(rows) == len(brief.data),
            "compliant_tie": compliant == sum(1 for row in rows if row["compliant"]),
            "fail_tie": sum(fails.values())
            == sum(
                4
                - sum(1 for key in ("retention_ok", "isolation_ok", "masking_ok", "delete_ok") if row[key])
                for row in rows
            ),
        },
    }
    return _finish("leg-devsecops-saastool-dpa", body)


# ---------------------------------------------------------------- 4. DICOM HIPAA de-id


def _solve_dicom(brief):
    shift = _int(_p(brief, "shift"), "shift")
    cap = _int(_p(brief, "cap"), "cap")
    rows = []
    leaks = 0
    removed = 0
    shifted = 0
    allowed = 0
    for fields in _rows(brief, 4, "tag"):
        tag = fields[1]
        mode = fields[2]
        category = fields[3]
        if mode == "remove":
            leak = False
            reason = "REMOVED"
            removed += 1
        elif mode == "raw":
            leak = True
            reason = "RAW_DATE" if category == "date" else "RAW_ID"
        elif mode == "shift":
            shifted += 1
            if category != "date":
                leak = True
                reason = "RAW_ID"
            elif shift <= 0:
                leak = True
                reason = "UNSHIFTED"
            elif shift > cap:
                leak = True
                reason = "SHIFT_CAP"
            else:
                leak = False
                reason = "SHIFT_OK"
        else:
            _fail("bad tag mode")
        if leak:
            leaks += 1
        else:
            allowed += 1
        rows.append(
            {"record": fields[0], "tag": tag, "category": category, "mode": mode, "leak": leak, "reason": reason}
        )
    counts = {"tags": len(rows), "leaks": leaks, "removed": removed, "shifted": shifted, "allowed": allowed}
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "rules": {"shift_days": shift, "shift_cap": cap},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if leaks == 0 else "REVIEW",
        "tie_out": {
            "tags_match": len(rows) == len(brief.data),
            "leak_tie": leaks == sum(1 for row in rows if row["leak"]),
            "allowed_tie": allowed + leaks == len(rows),
        },
    }
    return _finish("leg-dicom-hipaa-deid-audit", body)


# ---------------------------------------------------------------- 5. four fifths impact


def _solve_impact(brief):
    ref_label = _p(brief, "ref")
    minimum = _dec(_p(brief, "min"), "min")
    groups = _rows(brief, 4, "group")
    reference = None
    for fields in groups:
        if fields[1] == ref_label:
            reference = fields
    if reference is None:
        _fail("missing reference group")
    ref_applicants = _int(reference[2], "applicants")
    ref_selected = _int(reference[3], "selected")
    if ref_applicants <= 0:
        _fail("bad reference group")
    ref_rate = Decimal(ref_selected) / Decimal(ref_applicants)
    rows = []
    adverse = 0
    selected_total = 0
    applicants_total = 0
    for fields in groups:
        applicants = _int(fields[2], "applicants")
        selected = _int(fields[3], "selected")
        if applicants <= 0:
            _fail("bad group")
        rate = Decimal(selected) / Decimal(applicants)
        ratio = rate / ref_rate
        flag = ratio < minimum
        rows.append(
            {
                "group": fields[0],
                "label": fields[1],
                "applicants": applicants,
                "selected": selected,
                "rate": _q(rate, 4),
                "ratio": _q(ratio, 4),
                "adverse": flag,
            }
        )
        adverse += 1 if flag else 0
        selected_total += selected
        applicants_total += applicants
    counts = {
        "groups": len(rows),
        "adverse": adverse,
        "selected_total": selected_total,
        "applicants_total": applicants_total,
    }
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "rates": {"ref_label": ref_label, "ref_rate": _q(ref_rate, 4), "min_ratio": _q(minimum, 4)},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if adverse == 0 else "REVIEW",
        "tie_out": {
            "reference_found": reference is not None,
            "rates_positive": ref_rate > 0,
            "adverse_tie": adverse == sum(1 for row in rows if row["adverse"]),
        },
    }
    return _finish("leg-disparate-impact-45ths", body)


# ---------------------------------------------------------------- 6. divestiture extension


def _solve_divestiture(brief):
    threshold = _int(_p(brief, "pct"), "pct")
    cap = _int(_p(brief, "months"), "months")
    rows = []
    affiliates = 0
    divested = 0
    allowed = 0
    over = 0
    for fields in _rows(brief, 4, "deal"):
        ownership = _int(fields[1], "ownership")
        kind = fields[2]
        months = _int(fields[3], "months")
        if kind not in ("acq", "div"):
            _fail("bad deal kind")
        affiliate = ownership > threshold
        if kind == "div":
            divested += 1
            applied = months if affiliate else 0
            over_cap = applied > cap
            covered = affiliate and not over_cap
            over += 1 if over_cap else 0
        else:
            applied = 0
            over_cap = False
            covered = affiliate
        rows.append(
            {
                "deal": fields[0],
                "ownership": ownership,
                "kind": kind,
                "affiliate": affiliate,
                "extension_months": applied,
                "over_cap": over_cap,
                "allowed": covered,
            }
        )
        affiliates += 1 if affiliate else 0
        allowed += 1 if covered else 0
    counts = {
        "deals": len(rows),
        "affiliates": affiliates,
        "divested": divested,
        "allowed": allowed,
        "over_cap": over,
    }
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "clauses": {"ownership_pct": threshold, "cap_months": cap},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if allowed == len(rows) else "REVIEW",
        "tie_out": {
            "deals_match": len(rows) == len(brief.data),
            "affiliate_tie": affiliates == sum(1 for row in rows if row["affiliate"]),
            "allowed_tie": allowed == sum(1 for row in rows if row["allowed"]),
        },
    }
    return _finish("leg-divestiture-transition-check", body)


# ---------------------------------------------------------------- 7. departing user egress


def _solve_egress(brief):
    notice_days = _int(_p(brief, "days"), "days")
    threshold = _int(_p(brief, "mb"), "mb")
    rows = []
    on_notice = 0
    spikes = 0
    triaged = 0
    for fields in _rows(brief, 4, "user"):
        days = _int(fields[1], "notice days")
        volume = _int(fields[2], "upload mb")
        channel = fields[3]
        notice = 0 < days <= notice_days
        spike = volume >= threshold
        risky = channel in ("usb", "cloud", "email")
        triage = notice and spike and risky
        rows.append(
            {
                "user": fields[0],
                "notice_days": days,
                "upload_mb": volume,
                "channel": channel,
                "on_notice": notice,
                "spike": spike,
                "triage": triage,
            }
        )
        on_notice += 1 if notice else 0
        spikes += 1 if spike else 0
        triaged += 1 if triage else 0
    counts = {"users": len(rows), "notice": on_notice, "spikes": spikes, "triaged": triaged}
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "window": {"notice_days": notice_days, "upload_mb": threshold},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if triaged > 0 else "REVIEW",
        "tie_out": {
            "users_match": len(rows) == len(brief.data),
            "notice_tie": on_notice == sum(1 for row in rows if row["on_notice"]),
            "triage_tie": triaged == sum(1 for row in rows if row["triage"]),
        },
    }
    return _finish("leg-dlp-departing-user-egress", body)


# ---------------------------------------------------------------- 8. DMCA counter notice clock


def _solve_dmca_restore(brief):
    minimum = _int(_p(brief, "min"), "min")
    maximum = _int(_p(brief, "max"), "max")
    if maximum < minimum:
        _fail("bad restore window")
    rows = []
    valid = 0
    elements = 0
    active = 0
    for fields in _rows(brief, 4, "notice"):
        counter = _iso(fields[1], "counter date")
        status_ok = fields[2] == "valid"
        elements_ok = _flag(fields[3])
        live = status_ok and elements_ok
        rows.append(
            {
                "notice": fields[0],
                "counter_date": counter.isoformat(),
                "status": fields[2],
                "elements": elements_ok,
                "active": live,
                "restore_start": _biz_add(counter, minimum).isoformat(),
                "restore_end": _biz_add(counter, maximum).isoformat(),
            }
        )
        valid += 1 if status_ok else 0
        elements += 1 if elements_ok else 0
        active += 1 if live else 0
    counts = {"notices": len(rows), "valid": valid, "elements": elements, "active": active}
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "rules": {"min_business_days": minimum, "max_business_days": maximum},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if active > 0 else "REVIEW",
        "tie_out": {
            "notices_match": len(rows) == len(brief.data),
            "window_positive": maximum >= minimum,
            "active_tie": active == sum(1 for row in rows if row["active"]),
        },
    }
    return _finish("leg-dmca-512-counternotice-ics", body)


# ---------------------------------------------------------------- 9. DMCA agent renewal


def _solve_dmca_agent(brief):
    years = _int(_p(brief, "years"), "years")
    fee = _int(_p(brief, "fee"), "fee")
    today = _iso(brief.date, "date")
    rows = []
    expired_count = 0
    due_count = 0
    ok_count = 0
    for fields in _rows(brief, 3, "entity"):
        registered = _iso(fields[1], "registered")
        status = fields[2]
        renewal = _add_months(registered, years * 12)
        expired = status == "lapsed" or today > renewal
        days_left = (renewal - today).days
        due = (not expired) and 0 <= days_left <= 90
        action = "RENEW" if expired or due else "OK"
        rows.append(
            {
                "entity": fields[0],
                "registered": registered.isoformat(),
                "renewal": renewal.isoformat(),
                "status": status,
                "expired": expired,
                "days_left": days_left,
                "due_soon": due,
                "action": action,
            }
        )
        expired_count += 1 if expired else 0
        due_count += 1 if due else 0
        ok_count += 1 if action == "OK" else 0
    counts = {
        "entities": len(rows),
        "expired": expired_count,
        "due": due_count,
        "ok": ok_count,
        "fee_cents": fee * 100,
    }
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "agent": {"renewal_years": years, "fee_cents": fee * 100},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if expired_count == 0 else "REVIEW",
        "tie_out": {
            "entities_match": len(rows) == len(brief.data),
            "renewal_math": all(row["renewal"] >= row["registered"] for row in rows),
            "expired_tie": expired_count == sum(1 for row in rows if row["expired"]),
        },
    }
    return _finish("leg-dmca-agent-3yr-renewal", body)


# ---------------------------------------------------------------- 10. DNC suppression audit


def _solve_dnc(brief):
    max_age = _int(_p(brief, "max"), "max")
    refresh = _iso(_p(brief, "refresh"), "refresh")
    banned = {state.upper() for state in _csv(_p(brief, "ban"))}
    today = _iso(brief.date, "date")
    age = (today - refresh).days
    list_ok = 0 <= age <= max_age
    rows = []
    blocked = 0
    safe = 0
    optouts = 0
    banned_states = 0
    for fields in _rows(brief, 4, "dial"):
        state = fields[2].upper()
        optout = _flag(fields[3])
        state_banned = state in banned
        is_blocked = optout or state_banned
        is_safe = list_ok and not is_blocked
        rows.append(
            {
                "dial": fields[0],
                "phone": fields[1],
                "state": state,
                "optout": optout,
                "blocked": is_blocked,
                "safe": is_safe,
            }
        )
        blocked += 1 if is_blocked else 0
        safe += 1 if is_safe else 0
        optouts += 1 if optout else 0
        banned_states += 1 if state_banned else 0
    counts = {
        "dials": len(rows),
        "blocked": blocked,
        "safe": safe,
        "optouts": optouts,
        "banned_states": banned_states,
    }
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "list": {"max_age_days": max_age, "refresh": refresh.isoformat(), "age_days": age, "list_ok": list_ok},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if list_ok and blocked == 0 else "REVIEW",
        "tie_out": {
            "dials_match": len(rows) == len(brief.data),
            "age_nonnegative": age >= 0,
            "blocked_tie": blocked == sum(1 for row in rows if row["blocked"]),
        },
    }
    return _finish("leg-dnc-31day-suppression-audit", body)


# ---------------------------------------------------------------- 11. DNS takeover sweep


def _solve_dns(brief):
    caa_records = _int(_p(brief, "caa"), "caa")
    expiry = _iso(_p(brief, "rsig"), "rsig")
    today = _iso(brief.date, "date")
    caa_ok = caa_records > 0
    dnssec_ok = today <= expiry
    rows = []
    cnames = 0
    dangling = 0
    unclaimed = 0
    for fields in _rows(brief, 4, "record"):
        target = fields[2]
        claimed = _flag(fields[3])
        kind = "A" if IPV4.fullmatch(target) else "CNAME"
        is_dangling = kind == "CNAME" and not claimed
        rows.append(
            {
                "record": fields[0],
                "host": fields[1],
                "target": target,
                "kind": kind,
                "claimed": claimed,
                "dangling": is_dangling,
            }
        )
        cnames += 1 if kind == "CNAME" else 0
        dangling += 1 if is_dangling else 0
        unclaimed += 0 if claimed else 1
    counts = {"records": len(rows), "cnames": cnames, "dangling": dangling, "unclaimed": unclaimed}
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "zone": {
            "caa_records": caa_records,
            "caa_ok": caa_ok,
            "rrsig_expiry": expiry.isoformat(),
            "dnssec_ok": dnssec_ok,
        },
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if dangling == 0 and caa_ok and dnssec_ok else "REVIEW",
        "tie_out": {
            "records_match": len(rows) == len(brief.data),
            "dangling_tie": dangling == sum(1 for row in rows if row["dangling"]),
            "kind_tie": cnames + sum(1 for row in rows if row["kind"] == "A") == len(rows),
        },
    }
    return _finish("leg-dnssec-caa-takeover-sweep", body)


# ---------------------------------------------------------------- 12. D and O tower


def _solve_do_tower(brief):
    tail = _int(_p(brief, "tail"), "tail")
    min_dic = _int(_p(brief, "min_a"), "min_a")
    rows = []
    limit_sum = 0
    retention_sum = 0
    dic_layers = 0
    for fields in _rows(brief, 4, "layer"):
        limit = _int(fields[1], "limit cents")
        dic = _flag(fields[2])
        retention = _int(fields[3], "retention cents")
        if limit <= 0 or retention < 0:
            _fail("bad layer")
        rows.append(
            {
                "layer": fields[0],
                "limit_cents": limit,
                "limit_usd": _usd(limit),
                "dic": dic,
                "retention_cents": retention,
                "retention_usd": _usd(retention),
            }
        )
        limit_sum += limit
        retention_sum += retention
        dic_layers += 1 if dic else 0
    tail_ok = tail >= 6
    dic_ok = dic_layers >= min_dic
    totals = {
        "limit_cents": limit_sum,
        "limit_usd": _usd(limit_sum),
        "retention_cents": retention_sum,
        "retention_usd": _usd(retention_sum),
    }
    counts = {"layers": len(rows), "dic_layers": dic_layers, "tail_years": tail}
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "tower": {"tail_years": tail, "min_dic_layers": min_dic, "tail_ok": tail_ok, "dic_ok": dic_ok},
        "rows": rows,
        "totals": totals,
        "counts": counts,
        "verdict": "READY" if dic_ok and tail_ok else "REVIEW",
        "tie_out": {
            "layers_match": len(rows) == len(brief.data),
            "limit_sum": limit_sum == sum(row["limit_cents"] for row in rows),
            "retention_sum": retention_sum == sum(row["retention_cents"] for row in rows),
        },
    }
    return _finish("leg-do-insurance-tail-matrix", body)


# ---------------------------------------------------------------- 13. DocuSign hash seal


def _solve_docusign(brief):
    algo = _p(brief, "algo")
    sig = _flag(_p(brief, "sig"))
    rows = []
    matches = 0
    mismatches = 0
    sealed = 0
    for fields in _rows(brief, 4, "doc"):
        version = _int(fields[2], "version")
        canonical = "|".join([brief.entity, fields[0], fields[1], str(version)])
        computed = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:8]
        match = computed == fields[3].lower()
        is_sealed = match and sig
        rows.append(
            {
                "doc": fields[0],
                "label": fields[1],
                "version": version,
                "computed": computed,
                "cert": fields[3],
                "match": match,
                "sealed": is_sealed,
            }
        )
        matches += 1 if match else 0
        mismatches += 0 if match else 1
        sealed += 1 if is_sealed else 0
    counts = {"docs": len(rows), "matches": matches, "mismatches": mismatches, "sealed": sealed}
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "seal": {"algo": algo, "sig_valid": sig, "digest_chars": 8},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if mismatches == 0 and sig else "REVIEW",
        "tie_out": {
            "docs_match": len(rows) == len(brief.data),
            "match_tie": matches + mismatches == len(rows),
            "sealed_tie": sealed == sum(1 for row in rows if row["sealed"]),
        },
    }
    return _finish("leg-docusign-tamper-hash-seal", body)


# ---------------------------------------------------------------- 14. DOCX track changes


def _solve_docx(brief):
    base = _int(_p(brief, "base"), "base")
    cap = _int(_p(brief, "cap"), "cap")
    rows = []
    ins = 0
    dele = 0
    ordered = True
    last = None
    authors = set()
    sections = set()
    for index, fields in enumerate(_rows(brief, 5, "revision"), start=1):
        kind = fields[1]
        if kind not in ("ins", "del"):
            _fail("bad revision kind")
        stamp = _iso(fields[2], "revision date")
        if last is not None and stamp < last:
            ordered = False
        last = stamp
        delta = 1 if kind == "ins" else -1
        ins += 1 if kind == "ins" else 0
        dele += 1 if kind == "del" else 0
        authors.add(fields[3])
        sections.add(fields[4])
        rows.append(
            {
                "revision": fields[0],
                "kind": kind,
                "date": stamp.isoformat(),
                "author": fields[3],
                "section": fields[4],
                "ordinal": index,
                "delta": delta,
            }
        )
    final = base + ins - dele
    cap_ok = final <= cap
    totals = {"base_version": base, "final_version": final, "cap_version": cap, "cap_ok": cap_ok}
    counts = {
        "revisions": len(rows),
        "ins": ins,
        "del": dele,
        "authors": len(authors),
        "sections": len(sections),
    }
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "track": {"base_version": base, "cap_version": cap, "ordered": ordered},
        "rows": rows,
        "totals": totals,
        "counts": counts,
        "verdict": "READY" if ordered and cap_ok else "REVIEW",
        "tie_out": {
            "revisions_match": len(rows) == len(brief.data),
            "delta_tie": final == base + ins - dele,
            "author_tie": counts["authors"] == len(authors),
        },
    }
    return _finish("leg-docx-track-changes-parse", body)


# ---------------------------------------------------------------- 15. HSR second request


def _solve_hsr(brief):
    dedupe = _int(_p(brief, "dedupe"), "dedupe")
    minimum = _int(_p(brief, "min"), "min")
    target = _int(_p(brief, "batches"), "batches")
    rows = []
    held = 0
    complete = 0
    docs_total = 0
    priv_gaps = 0
    batch_gaps = 0
    for fields in _rows(brief, 5, "custodian"):
        hold_ok = fields[1] == "held"
        priv_ok = _flag(fields[2])
        docs = _int(fields[3], "docs")
        batches = _int(fields[4], "batches")
        batches_ok = batches >= target
        fully = hold_ok and priv_ok and batches_ok
        rows.append(
            {
                "custodian": fields[0],
                "hold": fields[1],
                "priv_log": priv_ok,
                "docs": docs,
                "batches": batches,
                "batches_ok": batches_ok,
                "complete": fully,
            }
        )
        held += 1 if hold_ok else 0
        complete += 1 if fully else 0
        docs_total += docs
        priv_gaps += 0 if priv_ok else 1
        batch_gaps += 0 if batches_ok else 1
    dedupe_ok = dedupe >= minimum
    cert_ready = complete == len(rows) and dedupe_ok
    totals = {"docs_total": docs_total, "dedupe_ok": dedupe_ok, "cert_ready": cert_ready}
    counts = {
        "custodians": len(rows),
        "held": held,
        "complete": complete,
        "privilege_gaps": priv_gaps,
        "batch_gaps": batch_gaps,
    }
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "hsr": {"dedupe_pct": dedupe, "min_dedupe_pct": minimum, "batch_target": target},
        "rows": rows,
        "totals": totals,
        "counts": counts,
        "verdict": "READY" if cert_ready else "REVIEW",
        "tie_out": {
            "custodians_match": len(rows) == len(brief.data),
            "complete_tie": complete == sum(1 for row in rows if row["complete"]),
            "docs_tie": docs_total == sum(row["docs"] for row in rows),
        },
    }
    return _finish("leg-doj-second-request-timing", body)


# ---------------------------------------------------------------- 16. registrar MFA audit


def _solve_registrar(brief):
    fido_required = _flag(_p(brief, "fido"))
    corp_required = _flag(_p(brief, "corp"))
    rows = []
    secure = 0
    fido_gaps = 0
    lock_gaps = 0
    email_gaps = 0
    for fields in _rows(brief, 5, "account"):
        fido = _flag(fields[2])
        lock = _flag(fields[3])
        corp = _flag(fields[4])
        fido_ok = fido == fido_required
        lock_ok = lock
        email_ok = corp == corp_required
        fully = fido_ok and lock_ok and email_ok
        rows.append(
            {
                "account": fields[0],
                "registrar": fields[1],
                "fido2": fido,
                "lock": lock,
                "corp_email": corp,
                "fido_ok": fido_ok,
                "lock_ok": lock_ok,
                "email_ok": email_ok,
                "secure": fully,
            }
        )
        secure += 1 if fully else 0
        fido_gaps += 0 if fido_ok else 1
        lock_gaps += 0 if lock_ok else 1
        email_gaps += 0 if email_ok else 1
    counts = {
        "accounts": len(rows),
        "secure": secure,
        "fido_gaps": fido_gaps,
        "lock_gaps": lock_gaps,
        "email_gaps": email_gaps,
    }
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "iam": {"fido_required": fido_required, "corp_email_required": corp_required},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if secure == len(rows) else "REVIEW",
        "tie_out": {
            "accounts_match": len(rows) == len(brief.data),
            "secure_tie": secure == sum(1 for row in rows if row["secure"]),
            "gap_tie": fido_gaps + lock_gaps + email_gaps >= len(rows) - secure,
        },
    }
    return _finish("leg-domain-registrar-2fa-audit", body)


# ---------------------------------------------------------------- 17. DORA register of information


def _solve_dora_roi(brief):
    contracts = set(_csv(_p(brief, "ct")))
    entities = set(_csv(_p(brief, "ent")))
    rows = []
    valid = 0
    lei_fails = 0
    fk_fails = 0
    for fields in _rows(brief, 4, "roi row"):
        lei_ok = fields[1] == "LEI"
        contract_ok = fields[2] in contracts
        entity_ok = fields[3] in entities
        fully = lei_ok and contract_ok and entity_ok
        rows.append(
            {
                "row": fields[0],
                "lei": fields[1],
                "lei_ok": lei_ok,
                "contract": fields[2],
                "contract_ok": contract_ok,
                "entity": fields[3],
                "entity_ok": entity_ok,
                "valid": fully,
            }
        )
        valid += 1 if fully else 0
        lei_fails += 0 if lei_ok else 1
        fk_fails += 0 if contract_ok and entity_ok else 1
    counts = {"rows": len(rows), "valid": valid, "lei_fails": lei_fails, "fk_fails": fk_fails}
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "roi": {
            "contracts": sorted(contracts),
            "entities": sorted(entities),
            "contract_count": len(contracts),
            "entity_count": len(entities),
        },
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if valid == len(rows) else "REVIEW",
        "tie_out": {
            "rows_match": len(rows) == len(brief.data),
            "valid_tie": valid == sum(1 for row in rows if row["valid"]),
            "reference_sets": len(contracts) > 0 and len(entities) > 0,
        },
    }
    return _finish("leg-dora-ict-roi-schema-lint", body)


# ---------------------------------------------------------------- 18. DORA incident clock


def _solve_dora_clock(brief):
    early_hours = _int(_p(brief, "ew"), "ew")
    initial_hours = _int(_p(brief, "init"), "init")
    rows = []
    major_count = 0
    minor_count = 0
    for fields in _rows(brief, 3, "incident"):
        detected = _parse_ts(fields[1])
        major = _flag(fields[2])
        row = {"incident": fields[0], "detect": _fmt_ts(detected), "major": major}
        if major:
            row.update(
                {
                    "early_warning": _fmt_ts(detected + timedelta(hours=early_hours)),
                    "initial": _fmt_ts(detected + timedelta(hours=initial_hours)),
                    "intermediate": _fmt_ts(detected + timedelta(hours=72)),
                    "final": _fmt_ts(_add_month_ts(detected, 1)),
                }
            )
            major_count += 1
        else:
            row.update({"early_warning": None, "initial": None, "intermediate": None, "final": None})
            minor_count += 1
        rows.append(row)
    counts = {"incidents": len(rows), "major": major_count, "minor": minor_count}
    order_ok = all(
        row["early_warning"] is None
        or (row["detect"] <= row["early_warning"] <= row["initial"] <= row["intermediate"] <= row["final"])
        for row in rows
    )
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "ics": {
            "early_warning_hours": early_hours,
            "initial_hours": initial_hours,
            "intermediate_hours": 72,
            "final_months": 1,
        },
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if major_count > 0 else "REVIEW",
        "tie_out": {
            "incidents_match": len(rows) == len(brief.data),
            "major_tie": major_count == sum(1 for row in rows if row["major"]),
            "deadline_order": order_ok,
        },
    }
    return _finish("leg-dora-incident-clock-calc", body)


# ---------------------------------------------------------------- 19. FMCSA HOS audit


def _solve_hos(brief):
    drive_limit = _dec(_p(brief, "drive"), "drive")
    window_limit = _dec(_p(brief, "window"), "window")
    today = _iso(brief.date, "date")
    rows = []
    med_expired = 0
    drive_over = 0
    window_over = 0
    break_missing = 0
    clean = 0
    for fields in _rows(brief, 5, "driver"):
        expiry = _iso(fields[1], "medical card")
        driving = _dec(fields[2], "driving hours")
        window = _dec(fields[3], "window hours")
        took_break = _flag(fields[4])
        med_ok = expiry >= today
        drive_ok = driving <= drive_limit
        window_ok = window <= window_limit
        break_ok = took_break
        violations = sum(0 if ok else 1 for ok in (med_ok, drive_ok, window_ok, break_ok))
        rows.append(
            {
                "driver": fields[0],
                "med_expiry": expiry.isoformat(),
                "driving_hours": _q(driving, 2),
                "window_hours": _q(window, 2),
                "break": took_break,
                "med_ok": med_ok,
                "drive_ok": drive_ok,
                "window_ok": window_ok,
                "break_ok": break_ok,
                "violations": violations,
            }
        )
        med_expired += 0 if med_ok else 1
        drive_over += 0 if drive_ok else 1
        window_over += 0 if window_ok else 1
        break_missing += 0 if break_ok else 1
        clean += 1 if violations == 0 else 0
    counts = {
        "drivers": len(rows),
        "med_expired": med_expired,
        "drive_over": drive_over,
        "window_over": window_over,
        "break_missing": break_missing,
        "clean": clean,
    }
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "hos": {"drive_limit_hours": _q(drive_limit, 2), "window_limit_hours": _q(window_limit, 2)},
        "rows": rows,
        "counts": counts,
        "verdict": "READY" if clean == len(rows) else "REVIEW",
        "tie_out": {
            "drivers_match": len(rows) == len(brief.data),
            "clean_tie": clean == sum(1 for row in rows if row["violations"] == 0),
            "violation_tie": all(
                row["violations"] == sum(1 for key in ("med_ok", "drive_ok", "window_ok", "break_ok") if not row[key])
                for row in rows
            ),
        },
    }
    return _finish("leg-dot-fmcsa-dqf-eld-audit", body)


# ---------------------------------------------------------------- 20. DP epsilon budget


def _solve_dp_budget(brief):
    cap = _dec(_p(brief, "cap"), "cap")
    delta = _dec(_p(brief, "delta"), "delta")
    rows = []
    seq_sum = ZERO
    par_max = {}
    sequential = 0
    parallel = 0
    for fields in _rows(brief, 4, "query"):
        eps = _dec(fields[1], "epsilon")
        mode = fields[2]
        if mode not in ("seq", "par"):
            _fail("bad composition mode")
        if eps < 0:
            _fail("bad epsilon")
        partition = fields[3]
        if mode == "seq":
            seq_sum += eps
            sequential += 1
        else:
            parallel += 1
            if partition not in par_max or eps > par_max[partition]:
                par_max[partition] = eps
        rows.append({"query": fields[0], "eps": eps, "mode": mode, "partition": partition})
    par_sum = sum(par_max.values(), ZERO)
    total = seq_sum + par_sum
    for row in rows:
        if row["mode"] == "seq":
            row["contribution"] = _q(row["eps"], 4)
        else:
            top = par_max[row["partition"]]
            row["contribution"] = _q(row["eps"], 4) if row["eps"] == top else "0.0000"
        row["eps"] = _q(row["eps"], 4)
    within = total <= cap
    totals = {
        "sequential": _q(seq_sum, 4),
        "parallel": _q(par_sum, 4),
        "total": _q(total, 4),
        "cap": _q(cap, 4),
        "remaining": _q(cap - total, 4),
        "within": within,
        "delta": _q(delta, 6),
    }
    counts = {"queries": len(rows), "sequential": sequential, "parallel": parallel, "over_budget": 0 if within else 1}
    body = {
        "entity": brief.entity,
        "date": brief.date,
        "budget": {"cap": _q(cap, 4), "delta": _q(delta, 6)},
        "rows": rows,
        "totals": totals,
        "counts": counts,
        "verdict": "READY" if within else "REVIEW",
        "tie_out": {
            "queries_match": len(rows) == len(brief.data),
            "composition_tie": total == seq_sum + par_sum,
            "budget_tie": within == (total <= cap),
        },
    }
    return _finish("leg-dp-epsilon-budget-ledger", body)


SOLVERS = {
    "leg-depo-qa-page-line-index": _solve_depo_index,
    "leg-depo-video-cutlist-sync": _solve_depo_cutlist,
    "leg-devsecops-saastool-dpa": _solve_saas_dpa,
    "leg-dicom-hipaa-deid-audit": _solve_dicom,
    "leg-disparate-impact-45ths": _solve_impact,
    "leg-divestiture-transition-check": _solve_divestiture,
    "leg-dlp-departing-user-egress": _solve_egress,
    "leg-dmca-512-counternotice-ics": _solve_dmca_restore,
    "leg-dmca-agent-3yr-renewal": _solve_dmca_agent,
    "leg-dnc-31day-suppression-audit": _solve_dnc,
    "leg-dnssec-caa-takeover-sweep": _solve_dns,
    "leg-do-insurance-tail-matrix": _solve_do_tower,
    "leg-docusign-tamper-hash-seal": _solve_docusign,
    "leg-docx-track-changes-parse": _solve_docx,
    "leg-doj-second-request-timing": _solve_hsr,
    "leg-domain-registrar-2fa-audit": _solve_registrar,
    "leg-dora-ict-roi-schema-lint": _solve_dora_roi,
    "leg-dora-incident-clock-calc": _solve_dora_clock,
    "leg-dot-fmcsa-dqf-eld-audit": _solve_hos,
    "leg-dp-epsilon-budget-ledger": _solve_dp_budget,
}


FIX_EMPTY = "FIX: the reply is empty"
FIX_JSON = "FIX: the reply is not valid JSON"
FIX_OBJECT = "FIX: the reply must be one JSON object"
FIX_BRIEF = "FIX: the case brief could not be read"
FIX_BRIEF_TASK = "FIX: the case brief task_id is not in the task table"
FIX_TASK = "FIX: the reply task_id does not match the brief"
FIX_BRIEF_KEYS = "FIX: the case brief cannot be rendered"
FIX_ENTITY = "FIX: the entity does not match the brief"
FIX_DATE = "FIX: the date does not match the brief"
FIX_GROUND = "FIX: a brief record id is missing from the rows"
FIX_PROOF = "FIX: the proof digest does not match the brief"
FIX_KEYS = "FIX: the reply has extra or missing top-level keys"
FIX_TIE = "FIX: the tie_out values do not match the brief"
FIX_EXPECTED = "FIX: the case expected card is missing"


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
    if not isinstance(card, dict) or set(card) != {"task_id", "lines"}:
        return None
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or not isinstance(lines, list) or not lines:
        return None
    if not all(isinstance(line, str) for line in lines):
        return None
    return task_id, lines


def _collect_strings(value, out):
    if isinstance(value, str):
        out.add(value)
    elif isinstance(value, dict):
        for item in value.values():
            _collect_strings(item, out)
    elif isinstance(value, list):
        for item in value:
            _collect_strings(item, out)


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
    brief_card = _load_brief(case_input)
    if brief_card is None:
        return [FIX_BRIEF]
    task_id, lines = brief_card
    if task_id not in TASK_IDS:
        return [FIX_BRIEF_TASK]
    if obj.get("task_id") != task_id:
        return [FIX_TASK]
    try:
        brief = _parse_brief(lines, task_id)
        want = SOLVERS[task_id](brief)
    except SkillError:
        return [FIX_BRIEF_KEYS]
    issues = []
    if not _same(obj.get("entity"), want["entity"]):
        _issue(issues, FIX_ENTITY)
    if not _same(obj.get("date"), want["date"]):
        _issue(issues, FIX_DATE)
    values = set()
    _collect_strings(obj, values)
    for fields in brief.data:
        if fields[0] not in values:
            _issue(issues, FIX_GROUND)
            break
    for section in SECTIONS[task_id]:
        if not _same(obj.get(section), want[section]):
            _issue(issues, "FIX: " + section + " does not match the brief")
    if not _same(obj.get("proof"), want["proof"]):
        _issue(issues, FIX_PROOF)
    if not _same(obj.get("tie_out"), want["tie_out"]):
        _issue(issues, FIX_TIE)
    if set(obj) != set(want):
        _issue(issues, FIX_KEYS)
    return issues


def _invariants(label, expected):
    problems = []
    tie = expected.get("tie_out")
    if not isinstance(tie, dict) or not tie or not all(value is True for value in tie.values()):
        _issue(problems, "FIX: " + label + " tie-out invariants do not all hold")
    proof = expected.get("proof")
    if not isinstance(proof, str) or re.fullmatch(r"[0-9a-f]{16}", proof) is None:
        _issue(problems, "FIX: " + label + " proof digest is malformed")
    return problems


def _domain_depo(exp):
    out = []
    per_page = exp["spans"]["lines_per_page"]
    for row in exp["rows"]:
        span = (row["end_page"] - row["start_page"]) * per_page + row["end_line"] - row["start_line"] + 1
        if row["line_span"] != span:
            _issue(out, "FIX: deposition span invariant failed")
        if row["cross_page"] != (row["end_page"] != row["start_page"]):
            _issue(out, "FIX: deposition cross-page invariant failed")
    if exp["counts"]["qualifying"] != sum(1 for row in exp["rows"] if row["qualifies"]):
        _issue(out, "FIX: deposition qualifying count invariant failed")
    return out


def _domain_cutlist(exp):
    out = []
    rows = exp["rows"]
    if exp["totals"]["total_seconds"] != sum(row["seconds"] for row in rows):
        _issue(out, "FIX: cut list total invariant failed")
    for index, row in enumerate(rows):
        ordered = index == 0 or row["start"] >= rows[index - 1]["end"]
        if row["monotonic"] != ordered:
            _issue(out, "FIX: cut list monotonic invariant failed")
    return out


def _domain_saas(exp):
    out = []
    rules = exp["rules"]
    if rules["retention_zero"] != (rules["retention_hours"] == 0):
        _issue(out, "FIX: saas retention invariant failed")
    if exp["counts"]["compliant"] != sum(1 for row in exp["rows"] if row["compliant"]):
        _issue(out, "FIX: saas compliant count invariant failed")
    return out


def _domain_dicom(exp):
    out = []
    if exp["counts"]["leaks"] != sum(1 for row in exp["rows"] if row["leak"]):
        _issue(out, "FIX: dicom leak count invariant failed")
    for row in exp["rows"]:
        if row["leak"] and row["reason"] == "SHIFT_OK":
            _issue(out, "FIX: dicom leak reason invariant failed")
        if not row["leak"] and row["reason"] not in ("SHIFT_OK", "REMOVED"):
            _issue(out, "FIX: dicom allowed reason invariant failed")
    return out


def _domain_impact(exp):
    out = []
    rows = exp["rows"]
    reference = next((row for row in rows if row["label"] == exp["rates"]["ref_label"]), None)
    if reference is None:
        return ["FIX: impact reference group invariant failed"]
    ref_rate = Decimal(reference["selected"]) / Decimal(reference["applicants"])
    for row in rows:
        rate = Decimal(row["selected"]) / Decimal(row["applicants"])
        if row["rate"] != _q(rate, 4) or row["ratio"] != _q(rate / ref_rate, 4):
            _issue(out, "FIX: impact ratio invariant failed")
        if row["adverse"] != (rate / ref_rate < Decimal(exp["rates"]["min_ratio"])):
            _issue(out, "FIX: impact adverse flag invariant failed")
    return out


def _domain_divestiture(exp):
    out = []
    clauses = exp["clauses"]
    for row in exp["rows"]:
        if row["affiliate"] != (row["ownership"] > clauses["ownership_pct"]):
            _issue(out, "FIX: divestiture affiliate invariant failed")
        if row["over_cap"] != (row["extension_months"] > clauses["cap_months"]):
            _issue(out, "FIX: divestiture cap invariant failed")
        if row["allowed"] != (row["affiliate"] and not row["over_cap"]):
            _issue(out, "FIX: divestiture coverage invariant failed")
    return out


def _domain_egress(exp):
    out = []
    for row in exp["rows"]:
        if row["triage"] != (row["on_notice"] and row["spike"]):
            _issue(out, "FIX: egress triage invariant failed")
    if exp["counts"]["triaged"] != sum(1 for row in exp["rows"] if row["triage"]):
        _issue(out, "FIX: egress triage count invariant failed")
    return out


def _domain_dmca_restore(exp):
    out = []
    for row in exp["rows"]:
        live = row["status"] == "valid" and row["elements"]
        if row["active"] != live:
            _issue(out, "FIX: dmca restore active invariant failed")
        if row["restore_start"] >= row["restore_end"]:
            _issue(out, "FIX: dmca restore window invariant failed")
    return out


def _domain_dmca_agent(exp):
    out = []
    today = date.fromisoformat(exp["date"])
    years = exp["agent"]["renewal_years"]
    for row in exp["rows"]:
        renewal = _add_months(date.fromisoformat(row["registered"]), years * 12)
        if row["renewal"] != renewal.isoformat():
            _issue(out, "FIX: dmca agent renewal invariant failed")
        if row["expired"] != (row["status"] == "lapsed" or today > renewal):
            _issue(out, "FIX: dmca agent expiry invariant failed")
        if row["days_left"] != (renewal - today).days:
            _issue(out, "FIX: dmca agent days invariant failed")
    return out


def _domain_dnc(exp):
    out = []
    for row in exp["rows"]:
        if row["safe"] != (exp["list"]["list_ok"] and not row["blocked"]):
            _issue(out, "FIX: dnc safe dial invariant failed")
        if not row["blocked"] and row["optout"]:
            _issue(out, "FIX: dnc optout invariant failed")
    if exp["counts"]["blocked"] != sum(1 for row in exp["rows"] if row["blocked"]):
        _issue(out, "FIX: dnc blocked count invariant failed")
    return out


def _domain_dns(exp):
    out = []
    for row in exp["rows"]:
        is_ip = IPV4.fullmatch(row["target"]) is not None
        if row["kind"] != ("A" if is_ip else "CNAME"):
            _issue(out, "FIX: dns record kind invariant failed")
        if row["dangling"] != (row["kind"] == "CNAME" and not row["claimed"]):
            _issue(out, "FIX: dns dangling invariant failed")
    return out


def _domain_tower(exp):
    out = []
    if exp["totals"]["limit_cents"] != sum(row["limit_cents"] for row in exp["rows"]):
        _issue(out, "FIX: tower limit sum invariant failed")
    if exp["totals"]["retention_cents"] != sum(row["retention_cents"] for row in exp["rows"]):
        _issue(out, "FIX: tower retention sum invariant failed")
    if exp["tower"]["tail_ok"] != (exp["tower"]["tail_years"] >= 6):
        _issue(out, "FIX: tower tail invariant failed")
    return out


def _domain_docusign(exp):
    out = []
    for row in exp["rows"]:
        canonical = "|".join([exp["entity"], row["doc"], row["label"], str(row["version"])])
        computed = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:8]
        if row["computed"] != computed or row["match"] != (computed == row["cert"]):
            _issue(out, "FIX: docusign digest invariant failed")
        if row["sealed"] != (row["match"] and exp["seal"]["sig_valid"]):
            _issue(out, "FIX: docusign seal invariant failed")
    return out


def _domain_docx(exp):
    out = []
    totals = exp["totals"]
    if totals["final_version"] != totals["base_version"] + exp["counts"]["ins"] - exp["counts"]["del"]:
        _issue(out, "FIX: docx version invariant failed")
    for index, row in enumerate(exp["rows"], start=1):
        if row["ordinal"] != index:
            _issue(out, "FIX: docx ordinal invariant failed")
        if row["delta"] != (1 if row["kind"] == "ins" else -1):
            _issue(out, "FIX: docx delta invariant failed")
    return out


def _domain_hsr(exp):
    out = []
    target = exp["hsr"]["batch_target"]
    for row in exp["rows"]:
        if row["batches_ok"] != (row["batches"] >= target):
            _issue(out, "FIX: hsr batch invariant failed")
        live = row["hold"] == "held" and row["priv_log"] and row["batches_ok"]
        if row["complete"] != live:
            _issue(out, "FIX: hsr completeness invariant failed")
    if exp["totals"]["docs_total"] != sum(row["docs"] for row in exp["rows"]):
        _issue(out, "FIX: hsr docs invariant failed")
    return out


def _domain_registrar(exp):
    out = []
    for row in exp["rows"]:
        if row["fido_ok"] != (row["fido2"] == exp["iam"]["fido_required"]):
            _issue(out, "FIX: registrar fido invariant failed")
        if row["email_ok"] != (row["corp_email"] == exp["iam"]["corp_email_required"]):
            _issue(out, "FIX: registrar email invariant failed")
        if row["secure"] != (row["fido_ok"] and row["lock_ok"] and row["email_ok"]):
            _issue(out, "FIX: registrar secure invariant failed")
    return out


def _domain_roi(exp):
    out = []
    for row in exp["rows"]:
        if row["lei_ok"] != (row["lei"] == "LEI"):
            _issue(out, "FIX: roi lei invariant failed")
        if row["valid"] != (row["lei_ok"] and row["contract_ok"] and row["entity_ok"]):
            _issue(out, "FIX: roi validity invariant failed")
    return out


def _domain_dora_clock(exp):
    out = []
    for row in exp["rows"]:
        if row["major"]:
            stamps = [row["detect"], row["early_warning"], row["initial"], row["intermediate"], row["final"]]
            if any(stamp is None for stamp in stamps) or stamps != sorted(stamps):
                _issue(out, "FIX: dora clock deadline invariant failed")
        elif any(row[key] is not None for key in ("early_warning", "initial", "intermediate", "final")):
            _issue(out, "FIX: dora clock minor invariant failed")
    return out


def _domain_hos(exp):
    out = []
    today = date.fromisoformat(exp["date"])
    for row in exp["rows"]:
        if row["med_ok"] != (date.fromisoformat(row["med_expiry"]) >= today):
            _issue(out, "FIX: hos medical card invariant failed")
        failed = sum(1 for key in ("med_ok", "drive_ok", "window_ok", "break_ok") if not row[key])
        if row["violations"] != failed:
            _issue(out, "FIX: hos violation count invariant failed")
    return out


def _domain_dp(exp):
    out = []
    totals = exp["totals"]
    if Decimal(totals["total"]) != Decimal(totals["sequential"]) + Decimal(totals["parallel"]):
        _issue(out, "FIX: dp composition invariant failed")
    if totals["within"] != (Decimal(totals["total"]) <= Decimal(totals["cap"])):
        _issue(out, "FIX: dp budget invariant failed")
    groups = {}
    for row in exp["rows"]:
        if row["mode"] == "seq":
            if Decimal(row["contribution"]) != Decimal(row["eps"]):
                _issue(out, "FIX: dp sequential contribution invariant failed")
        else:
            groups.setdefault(row["partition"], []).append(row)
    for rows in groups.values():
        top = max(Decimal(row["eps"]) for row in rows)
        if sum(1 for row in rows if Decimal(row["eps"]) == top and Decimal(row["contribution"]) == top) != 1:
            _issue(out, "FIX: dp parallel contribution invariant failed")
    return out


DOMAIN_CHECKS = {
    "leg-depo-qa-page-line-index": _domain_depo,
    "leg-depo-video-cutlist-sync": _domain_cutlist,
    "leg-devsecops-saastool-dpa": _domain_saas,
    "leg-dicom-hipaa-deid-audit": _domain_dicom,
    "leg-disparate-impact-45ths": _domain_impact,
    "leg-divestiture-transition-check": _domain_divestiture,
    "leg-dlp-departing-user-egress": _domain_egress,
    "leg-dmca-512-counternotice-ics": _domain_dmca_restore,
    "leg-dmca-agent-3yr-renewal": _domain_dmca_agent,
    "leg-dnc-31day-suppression-audit": _domain_dnc,
    "leg-dnssec-caa-takeover-sweep": _domain_dns,
    "leg-do-insurance-tail-matrix": _domain_tower,
    "leg-docusign-tamper-hash-seal": _domain_docusign,
    "leg-docx-track-changes-parse": _domain_docx,
    "leg-doj-second-request-timing": _domain_hsr,
    "leg-domain-registrar-2fa-audit": _domain_registrar,
    "leg-dora-ict-roi-schema-lint": _domain_roi,
    "leg-dora-incident-clock-calc": _domain_dora_clock,
    "leg-dot-fmcsa-dqf-eld-audit": _domain_hos,
    "leg-dp-epsilon-budget-ledger": _domain_dp,
}

LABELS = {
    "leg-depo-qa-page-line-index": "deposition index",
    "leg-depo-video-cutlist-sync": "deposition cut list",
    "leg-devsecops-saastool-dpa": "saas dpa",
    "leg-dicom-hipaa-deid-audit": "dicom deid",
    "leg-disparate-impact-45ths": "four fifths impact",
    "leg-divestiture-transition-check": "divestiture extension",
    "leg-dlp-departing-user-egress": "departing user egress",
    "leg-dmca-512-counternotice-ics": "dmca restore clock",
    "leg-dmca-agent-3yr-renewal": "dmca agent renewal",
    "leg-dnc-31day-suppression-audit": "dnc suppression",
    "leg-dnssec-caa-takeover-sweep": "dns takeover sweep",
    "leg-do-insurance-tail-matrix": "d and o tower",
    "leg-docusign-tamper-hash-seal": "docusign seal",
    "leg-docx-track-changes-parse": "docx redline",
    "leg-doj-second-request-timing": "hsr collection",
    "leg-domain-registrar-2fa-audit": "registrar mfa",
    "leg-dora-ict-roi-schema-lint": "dora roi",
    "leg-dora-incident-clock-calc": "dora incident clock",
    "leg-dot-fmcsa-dqf-eld-audit": "fmcsa hos",
    "leg-dp-epsilon-budget-ledger": "dp epsilon budget",
}


def _grade_task(task_id, obj, expected):
    label = LABELS[task_id]
    problems = []
    for key in ("task_id", "entity", "date", "proof") + SECTIONS[task_id] + ("tie_out",):
        if not _same(obj.get(key), expected.get(key)):
            _issue(problems, "FIX: " + label + " " + key + " differs from the expected result")
    if set(obj) != set(expected):
        _issue(problems, "FIX: " + label + " has extra or missing top-level keys")
    for line in _invariants(label, expected):
        _issue(problems, line)
    try:
        for line in DOMAIN_CHECKS[task_id](expected):
            _issue(problems, line)
    except Exception:
        _issue(problems, "FIX: " + label + " domain invariant cannot be verified")
    return problems


def _grade_depo(obj, expected):
    return _grade_task("leg-depo-qa-page-line-index", obj, expected)


def _grade_cutlist(obj, expected):
    return _grade_task("leg-depo-video-cutlist-sync", obj, expected)


def _grade_saas(obj, expected):
    return _grade_task("leg-devsecops-saastool-dpa", obj, expected)


def _grade_dicom(obj, expected):
    return _grade_task("leg-dicom-hipaa-deid-audit", obj, expected)


def _grade_impact(obj, expected):
    return _grade_task("leg-disparate-impact-45ths", obj, expected)


def _grade_divestiture(obj, expected):
    return _grade_task("leg-divestiture-transition-check", obj, expected)


def _grade_egress(obj, expected):
    return _grade_task("leg-dlp-departing-user-egress", obj, expected)


def _grade_dmca_restore(obj, expected):
    return _grade_task("leg-dmca-512-counternotice-ics", obj, expected)


def _grade_dmca_agent(obj, expected):
    return _grade_task("leg-dmca-agent-3yr-renewal", obj, expected)


def _grade_dnc(obj, expected):
    return _grade_task("leg-dnc-31day-suppression-audit", obj, expected)


def _grade_dns(obj, expected):
    return _grade_task("leg-dnssec-caa-takeover-sweep", obj, expected)


def _grade_tower(obj, expected):
    return _grade_task("leg-do-insurance-tail-matrix", obj, expected)


def _grade_docusign(obj, expected):
    return _grade_task("leg-docusign-tamper-hash-seal", obj, expected)


def _grade_docx(obj, expected):
    return _grade_task("leg-docx-track-changes-parse", obj, expected)


def _grade_hsr(obj, expected):
    return _grade_task("leg-doj-second-request-timing", obj, expected)


def _grade_registrar(obj, expected):
    return _grade_task("leg-domain-registrar-2fa-audit", obj, expected)


def _grade_roi(obj, expected):
    return _grade_task("leg-dora-ict-roi-schema-lint", obj, expected)


def _grade_dora_clock(obj, expected):
    return _grade_task("leg-dora-incident-clock-calc", obj, expected)


def _grade_hos(obj, expected):
    return _grade_task("leg-dot-fmcsa-dqf-eld-audit", obj, expected)


def _grade_dp(obj, expected):
    return _grade_task("leg-dp-epsilon-budget-ledger", obj, expected)


GRADERS = {
    "leg-depo-qa-page-line-index": _grade_depo,
    "leg-depo-video-cutlist-sync": _grade_cutlist,
    "leg-devsecops-saastool-dpa": _grade_saas,
    "leg-dicom-hipaa-deid-audit": _grade_dicom,
    "leg-disparate-impact-45ths": _grade_impact,
    "leg-divestiture-transition-check": _grade_divestiture,
    "leg-dlp-departing-user-egress": _grade_egress,
    "leg-dmca-512-counternotice-ics": _grade_dmca_restore,
    "leg-dmca-agent-3yr-renewal": _grade_dmca_agent,
    "leg-dnc-31day-suppression-audit": _grade_dnc,
    "leg-dnssec-caa-takeover-sweep": _grade_dns,
    "leg-do-insurance-tail-matrix": _grade_tower,
    "leg-docusign-tamper-hash-seal": _grade_docusign,
    "leg-docx-track-changes-parse": _grade_docx,
    "leg-doj-second-request-timing": _grade_hsr,
    "leg-domain-registrar-2fa-audit": _grade_registrar,
    "leg-dora-ict-roi-schema-lint": _grade_roi,
    "leg-dora-incident-clock-calc": _grade_dora_clock,
    "leg-dot-fmcsa-dqf-eld-audit": _grade_hos,
    "leg-dp-epsilon-budget-ledger": _grade_dp,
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
