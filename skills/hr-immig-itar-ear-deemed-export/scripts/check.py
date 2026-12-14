#!/usr/bin/env python3
"""Two-layer checker for the twenty HR immigration and job description briefs.

Runtime reads only the case input brief and the candidate card. It parses the
brief independently, proves the copied entity, date, params and rows match, then
recomputes the answer from the brief and rejects drift with a rule-only FIX line.
Grade runs runtime, requires the candidate to equal the case expected card exactly,
then runs one dedicated grader per task that proves the domain tie-outs from the
parsed brief. Diagnostics never name an expected value.
"""
from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 60

TASK_IDS = (
    "hr-immig-itar-ear-deemed-export",
    "hr-immig-l1-1yr-abroad-gate",
    "hr-immig-perm-recruit-windows",
    "hr-immig-stem-opt-i983-clocks",
    "hr-immig-visa-expiry-180-90-30",
    "hr-immig-visa-maxout-recapture",
    "hr-it-onboarding-sla-handoff",
    "hr-jd-ma-md-mn-ct-transparency",
    "hr-jd-markdown-ats-html-clean",
    "hr-jd-multilingual-req-parity",
    "hr-jd-nyc-ll144-aedt-notice",
    "hr-jd-nyc-salary-law-lint",
    "hr-jd-ofccp-eeo-tagline-audit",
    "hr-jd-ote-commission-clarity",
    "hr-jd-relocation-travel-bounds",
    "hr-jd-remote-state-nexus-check",
    "hr-jd-salary-history-ban-form",
    "hr-jd-shift-schedule-predict",
    "hr-jd-union-bargaining-post",
    "hr-jd-visa-citizenship-lint",
)

PARAM_KEYS = {
    "deemed_params": "hr-immig-itar-ear-deemed-export",
    "l1_params": "hr-immig-l1-1yr-abroad-gate",
    "perm_params": "hr-immig-perm-recruit-windows",
    "stem_params": "hr-immig-stem-opt-i983-clocks",
    "expiry_params": "hr-immig-visa-expiry-180-90-30",
    "maxout_params": "hr-immig-visa-maxout-recapture",
    "onboard_params": "hr-it-onboarding-sla-handoff",
    "matrix_params": "hr-jd-ma-md-mn-ct-transparency",
    "ats_params": "hr-jd-markdown-ats-html-clean",
    "parity_params": "hr-jd-multilingual-req-parity",
    "ll144_params": "hr-jd-nyc-ll144-aedt-notice",
    "ll32_params": "hr-jd-nyc-salary-law-lint",
    "ofccp_params": "hr-jd-ofccp-eeo-tagline-audit",
    "ote_params": "hr-jd-ote-commission-clarity",
    "relo_params": "hr-jd-relocation-travel-bounds",
    "nexus_params": "hr-jd-remote-state-nexus-check",
    "form_params": "hr-jd-salary-history-ban-form",
    "shift_params": "hr-jd-shift-schedule-predict",
    "cba_params": "hr-jd-union-bargaining-post",
    "visa_lint_params": "hr-jd-visa-citizenship-lint",
}

ROW_KEYS = {
    "deemed_rows": "hr-immig-itar-ear-deemed-export",
    "l1_rows": "hr-immig-l1-1yr-abroad-gate",
    "perm_rows": "hr-immig-perm-recruit-windows",
    "stem_rows": "hr-immig-stem-opt-i983-clocks",
    "expiry_rows": "hr-immig-visa-expiry-180-90-30",
    "maxout_rows": "hr-immig-visa-maxout-recapture",
    "onboard_rows": "hr-it-onboarding-sla-handoff",
    "matrix_rows": "hr-jd-ma-md-mn-ct-transparency",
    "ats_rows": "hr-jd-markdown-ats-html-clean",
    "parity_rows": "hr-jd-multilingual-req-parity",
    "ll144_rows": "hr-jd-nyc-ll144-aedt-notice",
    "ll32_rows": "hr-jd-nyc-salary-law-lint",
    "ofccp_rows": "hr-jd-ofccp-eeo-tagline-audit",
    "ote_rows": "hr-jd-ote-commission-clarity",
    "relo_rows": "hr-jd-relocation-travel-bounds",
    "nexus_rows": "hr-jd-remote-state-nexus-check",
    "form_rows": "hr-jd-salary-history-ban-form",
    "shift_rows": "hr-jd-shift-schedule-predict",
    "cba_rows": "hr-jd-union-bargaining-post",
    "visa_lint_rows": "hr-jd-visa-citizenship-lint",
}

ROW_KEYS_INV = {task: key for key, task in ROW_KEYS.items()}

TASK_RE = re.compile(r"^[Tt]ask[:=]\s*(.+)$")
DATE_LINE_RE = re.compile(
    r"^(?:[Ee]ntity[:=]\s*)?(.+?)\s*\|\s*(?:[Dd]ate[:=]\s*)?(\d{4}-\d{2}-\d{2})$"
)
KEY_RE = re.compile(r"^([a-z][a-z0-9_]{1,30})\s*[:=]\s*(.+)$")
PAIR_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_]{0,20})\s*=\s*(.+)$")
ANGLE_RE = re.compile(r"<[^<>]*>")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DIGITS_RE = re.compile(r"^-?\d+$")
DECIMAL_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
STATE_RE = re.compile(r"^[A-Z]{2}$")
TOP_KEYS = {"task_id", "lines"}

US_STATUS = frozenset({"citizen", "lpr", "asylee", "refugee"})
CLAIMED_CLAUSES = frozenset({"citizen", "greencard", "usperson"})
BUSINESS_CAP = {"h1b": 6, "l1a": 7, "l1b": 5}


class BriefError(Exception):
    """A brief line or card that cannot be solved as printed."""


def _int(text: str, label: str) -> int:
    if not DIGITS_RE.match(text):
        raise BriefError(f"FIX: {label} must be a whole number")
    return int(text)


def _dec(text: str, label: str) -> Decimal:
    if not DECIMAL_RE.match(text):
        raise BriefError(f"FIX: {label} must be a plain number")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise BriefError(f"FIX: {label} must be a plain number") from exc
    if not value.is_finite():
        raise BriefError(f"FIX: {label} must be a finite number")
    return value


def _num(value: Decimal) -> str:
    text = format(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP), "f")
    return "0" if text in ("-0", "") else text


def _iso(text: str, label: str) -> date:
    if not DATE_RE.match(text):
        raise BriefError(f"FIX: {label} must be YYYY-MM-DD")
    try:
        return date(int(text[0:4]), int(text[5:7]), int(text[8:10]))
    except ValueError as exc:
        raise BriefError(f"FIX: {label} must be a real calendar date") from exc


def _ymd(text: str, year: int, label: str) -> date:
    if len(text) == 5 and text[2] == "-":
        try:
            return date(year, int(text[0:2]), int(text[3:5]))
        except ValueError as exc:
            raise BriefError(f"FIX: {label} must be a real calendar date") from exc
    return _iso(text, label)


def _yes(flag: bool) -> str:
    return "yes" if flag else "no"


def _csv(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def _add_months(day: date, months: int) -> date:
    year = day.year + (day.month - 1 + months) // 12
    month = (day.month - 1 + months) % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def _add_years(day: date, years: int) -> date:
    return _add_months(day, years * 12)


def _biz_days(start: date, end: date) -> int:
    if end <= start:
        return 0
    total = 0
    cur = start
    while cur < end:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            total += 1
    return total


def _strip_bullets(text: str) -> str:
    line = text.strip()
    for bullet in ("- ", "* ", "\u2022 "):
        if line.startswith(bullet):
            return line[len(bullet):].strip()
    return line


def _clean_lines(lines: list[str]) -> list[str]:
    out: list[str] = []
    for raw in lines:
        line = _strip_bullets(raw)
        if not line:
            continue
        if ANGLE_RE.search(line):
            raise BriefError("FIX: remove the angle bracket placeholder from every line")
        out.append(line)
    return out


def _params(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for chunk in text.split(";"):
        piece = chunk.strip()
        if not piece:
            raise BriefError("FIX: a params line holds k=v pairs split by semicolons")
        match = PAIR_RE.match(piece)
        if match is None:
            raise BriefError("FIX: every param needs the form key=value")
        out[match.group(1)] = match.group(2).strip()
    return out


def _rows(text: str) -> list[list[str]]:
    out: list[list[str]] = []
    for chunk in text.split(";"):
        piece = chunk.strip()
        if not piece:
            raise BriefError("FIX: a records line holds rows split by semicolons")
        fields = [field.strip() for field in piece.split("|")]
        if len(fields) < 2 or not fields[0]:
            raise BriefError("FIX: every record row needs an id and the fields printed for it")
        out.append(fields)
    return out


def parse_brief(text: str) -> dict[str, object]:
    data = _clean_lines(text.splitlines())
    pkey = ptext = rkey = rtext = None
    entity = date_text = None
    indices: list[int] = []
    for i, line in enumerate(data):
        match = KEY_RE.match(line)
        if match is not None:
            key = match.group(1)
            if key in PARAM_KEYS and not pkey:
                pkey = key
                ptext = match.group(2).strip()
                indices.append(i)
            elif key in ROW_KEYS and not rkey:
                rkey = key
                rtext = match.group(2).strip()
                indices.append(i)
            continue
        if entity is None:
            dmatch = DATE_LINE_RE.match(line)
            if dmatch is not None:
                entity = dmatch.group(1).strip()
                date_text = dmatch.group(2)
                indices.append(i)
                continue
            tmatch = TASK_RE.match(line)
            if tmatch is not None:
                indices.append(i)
    if not pkey or not rkey:
        raise BriefError("FIX: keep the params line and the records line from the brief")
    if entity is None or date_text is None:
        raise BriefError("FIX: keep the entity and date line from the brief")
    owner = PARAM_KEYS[pkey]
    if ROW_KEYS.get(rkey) != owner:
        raise BriefError(f"FIX: line four must be {ROW_KEYS_INV[owner]} for this task")
    brief_lines = [data[i] for i in sorted(indices)]
    return {
        "entity": entity,
        "date": _iso(date_text, "Date"),
        "date_text": date_text,
        "pkey": pkey,
        "params": _params(ptext),
        "rkey": rkey,
        "rows": _rows(rtext),
        "owner": owner,
        "brief_lines": brief_lines,
        "indices": sorted(indices),
    }


def _need(params: dict[str, str], key: str) -> str:
    if key not in params:
        raise BriefError(f"FIX: params line is missing {key}")
    return params[key]


def _solve_itar(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    regime = _need(params, "regime")
    licence = _need(params, "lic")
    if regime not in ("itar", "ear"):
        raise BriefError("FIX: regime must be itar or ear")
    if (regime, licence) not in (("itar", "ddtc"), ("ear", "bis")):
        raise BriefError("FIX: regime and lic must agree, itar with ddtc or ear with bis")
    today = brief["date"]
    out: list[str] = []
    granted = 0
    for row in rows:
        if len(row) != 4:
            raise BriefError("FIX: deemed rows need person, status, license and expiry")
        person, status, held, expiry = row
        if status not in US_STATUS and status != "foreign":
            raise BriefError("FIX: status must be citizen, lpr, asylee, refugee or foreign")
        us = status in US_STATUS
        if us:
            state = "na"
            ok = True
        elif held == "none":
            state = "none"
            ok = False
        elif held != licence:
            state = "wrong"
            ok = False
        else:
            active = _iso(expiry, "license expiry") >= today
            state = "active" if active else "expired"
            ok = active
        granted += 1 if ok else 0
        out.append(f"{person}: us={_yes(us)} lic={state} grant={_yes(ok)}")
    out.append(f"granted={granted}")
    out.append(f"denied={len(rows) - granted}")
    out.append(f"verdict={'PASS' if granted == len(rows) else 'FAIL'}")
    return out


def _solve_l1(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    need = _int(_need(params, "need"), "need")
    span = _int(_need(params, "span"), "span")
    today = brief["date"]
    out: list[str] = []
    eligible = 0
    for row in rows:
        if len(row) != 4:
            raise BriefError("FIX: l1 rows need candidate, start, end and us days")
        cand, start_text, end_text, us_text = row
        start = _iso(start_text, "abroad start")
        end = _iso(end_text, "abroad end")
        if end < start:
            raise BriefError("FIX: an abroad end date cannot precede its start")
        abroad = (end - start).days - _int(us_text, "us days")
        met = abroad >= need
        recent = start >= today - timedelta(days=span)
        ok = met and recent
        eligible += 1 if ok else 0
        out.append(f"{cand}: abroad={abroad} met={_yes(met)} recent={_yes(recent)} ok={_yes(ok)}")
    out.append(f"eligible={eligible}")
    out.append(f"verdict={'PASS' if eligible == len(rows) else 'FAIL'}")
    return out


def _solve_perm(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    quiet = _int(_need(params, "quiet"), "quiet")
    maximum = _int(_need(params, "max"), "max")
    out: list[str] = []
    passed = 0
    for row in rows:
        if len(row) != 4:
            raise BriefError("FIX: perm rows need req, job order, last ad and filing")
        req, order_text, ad_text, file_text = row
        year = brief["date"].year
        order = _ymd(order_text, year, "job order")
        ad = _ymd(ad_text, year, "last ad")
        filing = _ymd(file_text, year, "filing")
        quiet_days = (filing - ad).days
        window = (filing - order).days
        quiet_ok = quiet_days >= quiet
        window_ok = 0 <= window <= maximum
        ok = quiet_ok and window_ok
        passed += 1 if ok else 0
        out.append(
            f"{req}: quiet={quiet_days} quiet_ok={_yes(quiet_ok)} "
            f"window={window} window_ok={_yes(window_ok)} ok={_yes(ok)}"
        )
    out.append(f"passed={passed}")
    out.append(f"verdict={'PASS' if passed == len(rows) else 'FAIL'}")
    return out


def _solve_stem(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    dso = _int(_need(params, "dso"), "dso")
    months = [_int(part, "month") for part in _csv(_need(params, "months"))]
    if not months or any(m <= 0 for m in months):
        raise BriefError("FIX: months must list positive month counts")
    today = brief["date"]
    out: list[str] = []
    overdue = 0
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: stem rows need employee, opt start and change date")
        emp, start_text, change = row
        start = _iso(start_text, "opt start")
        parts: list[str] = []
        past = False
        for m in months:
            due = _add_months(start, m)
            if due < today:
                past = True
            parts.append(f"m{m}={due.isoformat()}")
        if change == "-":
            report = "na"
        else:
            report = (_iso(change, "change date") + timedelta(days=dso)).isoformat()
        if past:
            overdue += 1
        out.append(f"{emp}: {' '.join(parts)} dso={report} past={_yes(past)}")
    out.append(f"overdue={overdue}")
    out.append(f"verdict={'PASS' if overdue == 0 else 'FAIL'}")
    return out


def _solve_expiry(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    b180 = _int(_need(params, "b180"), "b180")
    b90 = _int(_need(params, "b90"), "b90")
    b30 = _int(_need(params, "b30"), "b30")
    if not (0 < b30 <= b90 <= b180):
        raise BriefError("FIX: buckets must rise, b30 then b90 then b180")
    today = brief["date"]
    counts = {"30d": 0, "90d": 0, "180d": 0, "expired": 0}
    out: list[str] = []
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: expiry rows need person, document and expiry")
        person, doc, exp_text = row
        days = (_iso(exp_text, "expiry") - today).days
        if days < 0:
            bucket = "expired"
        elif days <= b30:
            bucket = "30d"
        elif days <= b90:
            bucket = "90d"
        elif days <= b180:
            bucket = "180d"
        else:
            bucket = "later"
        if bucket in counts:
            counts[bucket] += 1
        out.append(f"{person}: doc={doc} days={days} bucket={bucket}")
    out.append(f"q30={counts['30d']}")
    out.append(f"q90={counts['90d']}")
    out.append(f"q180={counts['180d']}")
    out.append(f"expired={counts['expired']}")
    out.append(
        f"verdict={'ESCALATE' if counts['expired'] or counts['30d'] else 'MONITOR'}"
    )
    return out


def _solve_maxout(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    klass = _need(params, "class")
    if klass not in BUSINESS_CAP:
        raise BriefError("FIX: class must be h1b, l1a or l1b")
    cap = BUSINESS_CAP[klass]
    today = brief["date"]
    out: list[str] = []
    gate = 0
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: maxout rows need person, start and outside days")
        person, start_text, outside_text = row
        start = _iso(start_text, "start")
        outside = _int(outside_text, "outside days")
        maxout = _add_years(start, cap) + timedelta(days=outside)
        left = (maxout - today).days
        ac21 = left <= 365
        gate += 1 if ac21 else 0
        out.append(f"{person}: maxout={maxout.isoformat()} left={left} ac21={_yes(ac21)}")
    out.append(f"gate={gate}")
    out.append(f"verdict={'PASS' if gate == 0 else 'REVIEW'}")
    return out


def _solve_onboard(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    lead = _int(_need(params, "lead"), "lead")
    groups = set(_csv(_need(params, "groups")))
    out: list[str] = []
    fails = 0
    for row in rows:
        if len(row) != 5:
            raise BriefError("FIX: onboard rows need hire, start, ticket, tracking and group")
        hire, start_text, ticket_text, tracking, group = row
        year = brief["date"].year
        start = _ymd(start_text, year, "start")
        ticket = _ymd(ticket_text, year, "ticket")
        if tracking not in ("yes", "no"):
            raise BriefError("FIX: tracking must be yes or no")
        lead_days = _biz_days(ticket, start)
        lead_ok = lead_days >= lead
        track_ok = tracking == "yes"
        rbac_ok = group in groups
        ok = lead_ok and track_ok and rbac_ok
        fails += 0 if ok else 1
        out.append(
            f"{hire}: lead={lead_days} lead_ok={_yes(lead_ok)} "
            f"track={tracking} rbac={_yes(rbac_ok)}"
        )
    out.append(f"fails={fails}")
    out.append(f"verdict={'PASS' if fails == 0 else 'FAIL'}")
    return out


def _solve_matrix(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    ma = _int(_need(params, "ma"), "ma")
    mn = _int(_need(params, "mn"), "mn")
    out: list[str] = []
    fails = 0
    for row in rows:
        if len(row) != 5:
            raise BriefError("FIX: matrix rows need req, state, employees, range and benefit")
        req, state, emp_text, rng, benefit = row
        if rng not in ("yes", "no") or benefit not in ("yes", "no", "na"):
            raise BriefError("FIX: range and benefit must be yes, no or na")
        if state == "MA":
            need_range = _int(emp_text, "employees") >= ma
        elif state == "MN":
            need_range = _int(emp_text, "employees") >= mn
        elif state in ("CT", "VT", "DC", "MD"):
            need_range = True
        else:
            raise BriefError("FIX: state must be MA, MD, MN, CT, VT or DC")
        need_benefit = state == "MD"
        range_ok = (not need_range) or rng == "yes"
        benefit_ok = (not need_benefit) or benefit == "yes"
        ok = range_ok and benefit_ok
        fails += 0 if ok else 1
        out.append(
            f"{req}: rule={state} range_ok={_yes(range_ok)} "
            f"benefit_ok={_yes(benefit_ok) if need_benefit else 'na'}"
        )
    out.append(f"fails={fails}")
    out.append(f"verdict={'PASS' if fails == 0 else 'FAIL'}")
    return out


def _solve_ats(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    max_style = _int(_need(params, "max_style"), "max_style")
    need_h1 = _need(params, "need_h1")
    if need_h1 not in ("yes", "no"):
        raise BriefError("FIX: need_h1 must be yes or no")
    out: list[str] = []
    fails = 0
    bullets = 0
    has_h1 = False
    for row in rows:
        if len(row) != 6:
            raise BriefError("FIX: ats rows need block, tag, source, kept, style and smart")
        block, tag, source_text, kept_text, style_text, smart_text = row
        source = _int(source_text, "source bullets")
        kept = _int(kept_text, "kept bullets")
        style = _int(style_text, "style attrs")
        smart = _int(smart_text, "smart quotes")
        if kept < 0 or source < 0 or kept > source:
            raise BriefError("FIX: kept bullets must sit between zero and source bullets")
        if tag == "h1":
            has_h1 = True
        clean = kept == source and style <= max_style and smart == 0
        bullets += kept
        fails += 0 if clean else 1
        out.append(f"{block}: tag={tag} kept={kept}/{source} clean={_yes(clean)}")
    if need_h1 == "yes" and not has_h1:
        fails += 1
    out.append(f"bullets={bullets}")
    out.append(f"fails={fails}")
    out.append(f"verdict={'PASS' if fails == 0 else 'FAIL'}")
    return out


def _solve_parity(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    fields = _int(_need(params, "fields"), "fields")
    tol = _int(_need(params, "tol"), "tol")
    if len(rows) != fields:
        raise BriefError("FIX: records line must hold the number of fields in params")
    out: list[str] = []
    mismatches = 0
    for row in rows:
        if len(row) != 5:
            raise BriefError("FIX: parity rows need field then four language values")
        field = row[0]
        values = [_dec(text, field) for text in row[1:]]
        spread = max(values) - min(values)
        ok = spread <= Decimal(tol)
        mismatches += 0 if ok else 1
        out.append(f"{field}: parity={_yes(ok)} spread={_num(spread)}")
    out.append(f"mismatches={mismatches}")
    out.append(f"verdict={'PASS' if mismatches == 0 else 'FAIL'}")
    return out


def _solve_ll144(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    notice = _int(_need(params, "notice"), "notice")
    months = _int(params.get("months", "12"), "months")
    floor = _add_months(brief["date"], -months)
    out: list[str] = []
    fails = 0
    for row in rows:
        if len(row) != 5:
            raise BriefError("FIX: ll144 rows need candidate, screen, notice, alt and audit")
        cand, screen_text, notice_text, alt, audit_text = row
        if alt not in ("yes", "no"):
            raise BriefError("FIX: alt link must be yes or no")
        year = brief["date"].year
        biz = _biz_days(_ymd(notice_text, year, "notice"), _ymd(screen_text, year, "screen"))
        notice_ok = biz >= notice
        audit_ok = _ymd(audit_text, year, "audit") >= floor
        ok = notice_ok and alt == "yes" and audit_ok
        fails += 0 if ok else 1
        out.append(
            f"{cand}: biz={biz} notice_ok={_yes(notice_ok)} alt={alt} audit={_yes(audit_ok)}"
        )
    out.append(f"fails={fails}")
    out.append(f"verdict={'PASS' if fails == 0 else 'FAIL'}")
    return out


def _solve_ll32(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    unit = _need(params, "unit")
    gap = _int(_need(params, "gap"), "gap")
    allowed = {"year", "hour"} if unit == "any" else {unit}
    out: list[str] = []
    fails = 0
    for row in rows:
        if len(row) != 5:
            raise BriefError("FIX: ll32 rows need req, min, max, unit and open ended")
        req, min_text, max_text, row_unit, opened = row
        low = _int(min_text, "min")
        high = _int(max_text, "max")
        if opened not in ("yes", "no"):
            raise BriefError("FIX: open ended must be yes or no")
        ok = low > 0 and high >= low + gap and row_unit in allowed and opened == "no"
        fails += 0 if ok else 1
        out.append(f"{req}: min={low} max={high} unit={row_unit} open={opened} ok={_yes(ok)}")
    out.append(f"fails={fails}")
    out.append(f"verdict={'PASS' if fails == 0 else 'FAIL'}")
    return out


def _solve_ofccp(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    need = _int(_need(params, "need"), "need")
    codes = _csv(_need(params, "codes"))
    if len(codes) != need:
        raise BriefError("FIX: need must equal the number of codes")
    out: list[str] = []
    fails = 0
    for row in rows:
        if len(row) < 3:
            raise BriefError("FIX: ofccp rows need posting and the printed phrases")
        posting = row[0]
        present = {part for part in row[1:] if part != "none"}
        missing = [code for code in codes if code not in present]
        ok = not missing
        fails += 0 if ok else 1
        out.append(f"{posting}: present={len(present)} missing={len(missing)} ok={_yes(ok)}")
    out.append(f"fails={fails}")
    out.append(f"verdict={'PASS' if fails == 0 else 'FAIL'}")
    return out


def _solve_ote(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    tol = _int(_need(params, "tol"), "tol")
    cap = _need(params, "cap")
    if cap not in ("required", "optional"):
        raise BriefError("FIX: cap must be required or optional")
    out: list[str] = []
    fails = 0
    for row in rows:
        if len(row) != 5:
            raise BriefError("FIX: ote rows need req, base, variable, ote and capped")
        req, base_text, var_text, ote_text, capped = row
        base = _dec(base_text, "base")
        var = _dec(var_text, "variable")
        stated = _dec(ote_text, "ote")
        total = base + var
        sum_ok = abs(total - stated) <= Decimal(tol)
        cap_ok = capped in ("yes", "no") or (cap == "optional" and capped == "none")
        ok = sum_ok and cap_ok
        fails += 0 if ok else 1
        out.append(
            f"{req}: sum={_num(total)} ote={_num(stated)} sum_ok={_yes(sum_ok)} cap={capped} ok={_yes(ok)}"
        )
    out.append(f"fails={fails}")
    out.append(f"verdict={'PASS' if fails == 0 else 'FAIL'}")
    return out


def _solve_relo(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    cap = _int(_need(params, "cap"), "cap")
    travel_cap = _int(_need(params, "travel"), "travel")
    out: list[str] = []
    bounds_fails = 0
    conflicts = 0
    for row in rows:
        if len(row) != 5:
            raise BriefError("FIX: relo rows need req, travel, onsite, mode and relocation")
        req, travel_text, onsite_text, mode, relocation = row
        travel = _int(travel_text, "travel")
        onsite = _int(onsite_text, "onsite")
        if relocation not in ("yes", "no"):
            raise BriefError("FIX: relocation must be yes or no")
        bounds = 0 <= travel <= travel_cap and 0 <= onsite <= cap
        conflict = mode == "100%remote" and onsite > 0
        bounds_fails += 0 if bounds else 1
        conflicts += 1 if conflict else 0
        out.append(
            f"{req}: travel={travel} onsite={onsite} "
            f"bounds={_yes(bounds)} conflict={_yes(conflict)}"
        )
    out.append(f"bounds_fails={bounds_fails}")
    out.append(f"conflicts={conflicts}")
    out.append(f"verdict={'PASS' if not (bounds_fails or conflicts) else 'FAIL'}")
    return out


def _solve_nexus(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    registered = set(_csv(_need(params, "reg")))
    for state in registered:
        if not STATE_RE.match(state):
            raise BriefError("FIX: reg must list two letter state codes")
    out: list[str] = []
    bad_total = 0
    for row in rows:
        if len(row) < 3:
            raise BriefError("FIX: nexus rows need req, kind and the printed states")
        req, kind = row[0], row[1]
        if kind not in ("in", "ex"):
            raise BriefError("FIX: kind must be in or ex")
        states: list[str] = []
        for field in row[2:]:
            states.extend(_csv(field))
        for state in states:
            if not STATE_RE.match(state):
                raise BriefError("FIX: every state must be a two letter code")
        bad = 0
        for state in states:
            if kind == "in":
                bad += 0 if state in registered else 1
            else:
                bad += 1 if state in registered else 0
        bad_total += bad
        out.append(f"{req}: kind={kind} states={len(states)} bad={bad}")
    out.append(f"bad={bad_total}")
    out.append(f"verdict={'PASS' if bad_total == 0 else 'FAIL'}")
    return out


def _solve_form(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    banned = set(_csv(_need(params, "banned")))
    allow_optional = _need(params, "opt")
    if allow_optional not in ("yes", "no"):
        raise BriefError("FIX: allow_optional must be yes or no")
    out: list[str] = []
    violations = 0
    for row in rows:
        if len(row) != 4:
            raise BriefError("FIX: form rows need field, name, status and type")
        field, name, status, _ftype = row
        if status not in ("required", "optional"):
            raise BriefError("FIX: status must be required or optional")
        is_banned = name in banned
        violation = is_banned and (status == "required" or allow_optional == "no")
        violations += 1 if violation else 0
        out.append(
            f"{field}: banned={_yes(is_banned)} status={status} violation={_yes(violation)}"
        )
    out.append(f"violations={violations}")
    out.append(f"verdict={'PASS' if violations == 0 else 'FAIL'}")
    return out


def _solve_shift(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    cap = _int(_need(params, "cap"), "cap")
    min_span = _int(_need(params, "min_span"), "min_span")
    out: list[str] = []
    fails = 0
    for row in rows:
        if len(row) != 5:
            raise BriefError("FIX: shift rows need posting, min, max, days and oncall")
        post, min_text, max_text, days, oncall = row
        low = _int(min_text, "min hours")
        high = _int(max_text, "max hours")
        if oncall not in ("yes", "no"):
            raise BriefError("FIX: oncall must be yes or no")
        ok = low >= min_span and high >= low and high <= cap and days not in ("", "-") and oncall in ("yes", "no")
        fails += 0 if ok else 1
        out.append(f"{post}: hours={low}-{high} days={days} ok={_yes(ok)}")
    out.append(f"fails={fails}")
    out.append(f"verdict={'PASS' if fails == 0 else 'FAIL'}")
    return out


def _solve_cba(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    bid = _int(_need(params, "bid"), "bid")
    steps = _int(_need(params, "steps"), "steps")
    out: list[str] = []
    fails = 0
    for row in rows:
        if len(row) != 6:
            raise BriefError("FIX: cba rows need req, unit, step min, step max, bid days and dues")
        req, unit, low_text, high_text, bid_text, dues = row
        low = _int(low_text, "step min")
        high = _int(high_text, "step max")
        window = _int(bid_text, "bid days")
        if dues not in ("yes", "no"):
            raise BriefError("FIX: dues must be yes or no")
        ok = bool(unit) and 1 <= low <= high <= steps and window >= bid and dues == "yes"
        fails += 0 if ok else 1
        out.append(f"{req}: steps={low}-{high} bid={window} ok={_yes(ok)}")
    out.append(f"fails={fails}")
    out.append(f"verdict={'PASS' if fails == 0 else 'FAIL'}")
    return out


def _solve_visa_lint(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    allowed = set(_csv(_need(params, "allow")))
    out: list[str] = []
    violations = 0
    for row in rows:
        if len(row) != 4:
            raise BriefError("FIX: visa rows need posting, clause, cited and code")
        post, clause, cited, code = row
        if cited not in ("yes", "no"):
            raise BriefError("FIX: cited must be yes or no")
        claimed = clause in CLAIMED_CLAUSES
        exempt = cited == "yes" and code in allowed
        violation = claimed and not exempt
        violations += 1 if violation else 0
        out.append(f"{post}: clause={clause} cite={cited} violation={_yes(violation)}")
    out.append(f"violations={violations}")
    out.append(f"verdict={'PASS' if violations == 0 else 'FAIL'}")
    return out


SOLVERS = {
    "hr-immig-itar-ear-deemed-export": _solve_itar,
    "hr-immig-l1-1yr-abroad-gate": _solve_l1,
    "hr-immig-perm-recruit-windows": _solve_perm,
    "hr-immig-stem-opt-i983-clocks": _solve_stem,
    "hr-immig-visa-expiry-180-90-30": _solve_expiry,
    "hr-immig-visa-maxout-recapture": _solve_maxout,
    "hr-it-onboarding-sla-handoff": _solve_onboard,
    "hr-jd-ma-md-mn-ct-transparency": _solve_matrix,
    "hr-jd-markdown-ats-html-clean": _solve_ats,
    "hr-jd-multilingual-req-parity": _solve_parity,
    "hr-jd-nyc-ll144-aedt-notice": _solve_ll144,
    "hr-jd-nyc-salary-law-lint": _solve_ll32,
    "hr-jd-ofccp-eeo-tagline-audit": _solve_ofccp,
    "hr-jd-ote-commission-clarity": _solve_ote,
    "hr-jd-relocation-travel-bounds": _solve_relo,
    "hr-jd-remote-state-nexus-check": _solve_nexus,
    "hr-jd-salary-history-ban-form": _solve_form,
    "hr-jd-shift-schedule-predict": _solve_shift,
    "hr-jd-union-bargaining-post": _solve_cba,
    "hr-jd-visa-citizenship-lint": _solve_visa_lint,
}


def _extract_card(raw: str) -> dict[str, object]:
    text = raw.strip()
    if not text:
        raise BriefError("FIX: reply is empty; print one JSON object with task_id and lines")
    if text.startswith("```"):
        text = text.strip("`").strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise BriefError("FIX: reply must be one JSON object with task_id and lines")
    try:
        card = json.loads(text[start : end + 1])
    except ValueError as exc:
        raise BriefError("FIX: reply must be one valid JSON object") from exc
    if not isinstance(card, dict):
        raise BriefError("FIX: reply must be one JSON object with task_id and lines")
    if set(card) != TOP_KEYS:
        raise BriefError("FIX: the object needs exactly task_id and lines")
    task_id = card["task_id"]
    lines = card["lines"]
    if not isinstance(task_id, str):
        raise BriefError("FIX: task_id must be a string")
    if not isinstance(lines, list) or not all(isinstance(item, str) for item in lines):
        raise BriefError("FIX: lines must be an array of strings")
    if len(lines) < 2 or len(lines) > 16:
        raise BriefError("FIX: lines must hold between two and sixteen strings")
    return card


CHECK_FIX = {
    "hr-immig-itar-ear-deemed-export": "FIX: recompute US person status, license state and grant flags",
    "hr-immig-l1-1yr-abroad-gate": "FIX: subtract US trip days from the abroad span and check the recent window",
    "hr-immig-perm-recruit-windows": "FIX: recompute quiet days after the last ad and the filing window",
    "hr-immig-stem-opt-i983-clocks": "FIX: add the month milestones to the OPT start and the DSO days to the change date",
    "hr-immig-visa-expiry-180-90-30": "FIX: measure days to expiry and assign the 180, 90, 30 or expired bucket",
    "hr-immig-visa-maxout-recapture": "FIX: add the statutory years plus outside days and test the AC21 gate",
    "hr-it-onboarding-sla-handoff": "FIX: count business days from ticket to start, then check tracking and RBAC",
    "hr-jd-ma-md-mn-ct-transparency": "FIX: apply the state headcount and benefit rules to each req",
    "hr-jd-markdown-ats-html-clean": "FIX: compare kept and source bullets, style count and smart quotes",
    "hr-jd-multilingual-req-parity": "FIX: compute each field spread across the four language values",
    "hr-jd-nyc-ll144-aedt-notice": "FIX: count business days of notice and compare the audit date to the window",
    "hr-jd-nyc-salary-law-lint": "FIX: check positive min, max at least min, unit and no open ended range",
    "hr-jd-ofccp-eeo-tagline-audit": "FIX: compare each posting phrase set to the required codes",
    "hr-jd-ote-commission-clarity": "FIX: add base and variable, compare to stated OTE and check the cap flag",
    "hr-jd-relocation-travel-bounds": "FIX: bound travel and onsite days, then flag a 100 percent remote contradiction",
    "hr-jd-remote-state-nexus-check": "FIX: compare each included and excluded state to the registered set",
    "hr-jd-salary-history-ban-form": "FIX: flag banned fields by status and the optional policy",
    "hr-jd-shift-schedule-predict": "FIX: check the hours range, the days field and the oncall flag",
    "hr-jd-union-bargaining-post": "FIX: check step bounds, bidding window and dues disclosure",
    "hr-jd-visa-citizenship-lint": "FIX: flag claimed clauses unless a cited code is allowed",
}


def _out_kv(lines: list[str], key: str) -> str:
    for line in lines:
        head, sep, value = line.partition("=")
        if sep and head == key:
            return value
    raise BriefError("FIX: the answer is missing " + key)


def _row_kv(lines: list[str], rid: str, key: str) -> str:
    prefix = rid + ": "
    for line in lines:
        if line.startswith(prefix):
            for part in line[len(prefix):].split():
                head, sep, value = part.partition("=")
                if sep and head == key:
                    return value
    raise BriefError("FIX: a record row is missing " + key)


def check_runtime(input_text: str, output: str) -> list[str]:
    try:
        card = _extract_card(output)
        for line in card["lines"]:
            if ANGLE_RE.search(line):
                raise BriefError("FIX: remove the angle bracket placeholder from every line")
        source = parse_brief(input_text)
        got = parse_brief("\n".join(card["lines"]))
    except BriefError as exc:
        return [str(exc)]
    owner = got["owner"]
    if card["task_id"] != owner:
        return [f"FIX: set task_id to {owner}"]
    if source["owner"] != owner:
        return ["FIX: copy the four brief lines from the input in order"]
    if got["entity"] != source["entity"]:
        return ["FIX: copy the entity exactly as printed"]
    if got["date_text"] != source["date_text"]:
        return ["FIX: copy the date exactly as printed"]
    if got["params"] != source["params"]:
        return ["FIX: copy every param key and value exactly as printed"]
    if got["rows"] != source["rows"]:
        return ["FIX: copy every record row exactly as printed"]
    data = _clean_lines(list(card["lines"]))
    computed = data[max(got["indices"]) + 1 :]
    try:
        wanted = SOLVERS[owner](source)
    except BriefError as exc:
        return [str(exc)]
    if computed != wanted:
        return [CHECK_FIX[owner]]
    return []


def _grade_itar(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    licence = params["lic"]
    today = brief["date"]
    granted = 0
    for row in brief["rows"]:
        person, status, held, expiry = row
        us = status in US_STATUS
        ok = True if us else (held == licence and _iso(expiry, "expiry") >= today)
        if _row_kv(lines, person, "us") != _yes(us):
            return ["FIX: a US person flag does not follow the status"]
        if _row_kv(lines, person, "grant") != _yes(ok):
            return ["FIX: a grant flag does not follow status and license"]
        granted += 1 if ok else 0
    if int(_out_kv(lines, "granted")) != granted:
        return ["FIX: granted count does not tie to the rows"]
    return []


def _grade_l1(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    today = brief["date"]
    span = int(params["span"])
    for row in brief["rows"]:
        cand, start_text, end_text, us_text = row
        abroad = (_iso(end_text, "end") - _iso(start_text, "start")).days - int(us_text)
        if int(_row_kv(lines, cand, "abroad")) != abroad:
            return ["FIX: an abroad day count does not subtract the US trip days"]
        recent = _iso(start_text, "start") >= today - timedelta(days=span)
        if _row_kv(lines, cand, "recent") != _yes(recent):
            return ["FIX: a recent flag does not follow the three year window"]
    return []


def _grade_perm(brief: dict[str, object], lines: list[str]) -> list[str]:
    for row in brief["rows"]:
        req, order_text, ad_text, file_text = row
        year = brief["date"].year
        quiet = (_ymd(file_text, year, "filing") - _ymd(ad_text, year, "ad")).days
        window = (_ymd(file_text, year, "filing") - _ymd(order_text, year, "order")).days
        if int(_row_kv(lines, req, "quiet")) != quiet:
            return ["FIX: a quiet day count does not tie to last ad and filing"]
        if int(_row_kv(lines, req, "window")) != window:
            return ["FIX: a window day count does not tie to job order and filing"]
    return []


def _grade_stem(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    dso = int(params["dso"])
    for row in brief["rows"]:
        emp, start_text, change = row
        start = _iso(start_text, "start")
        for month in _csv(params["months"]):
            want = _add_months(start, int(month)).isoformat()
            if _row_kv(lines, emp, "m" + month) != want:
                return ["FIX: a month milestone does not tie to the OPT start"]
        if change != "-":
            want = (_iso(change, "change") + timedelta(days=dso)).isoformat()
            if _row_kv(lines, emp, "dso") != want:
                return ["FIX: a DSO report date does not tie to the change date"]
    return []


def _grade_expiry(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    b30, b90, b180 = int(params["b30"]), int(params["b90"]), int(params["b180"])
    today = brief["date"]
    counts = {"30d": 0, "90d": 0, "180d": 0, "expired": 0}
    for row in brief["rows"]:
        person, _doc, exp_text = row
        days = (_iso(exp_text, "expiry") - today).days
        if days < 0:
            bucket = "expired"
        elif days <= b30:
            bucket = "30d"
        elif days <= b90:
            bucket = "90d"
        elif days <= b180:
            bucket = "180d"
        else:
            bucket = "later"
        if _row_kv(lines, person, "bucket") != bucket:
            return ["FIX: an expiry bucket does not follow the day count"]
        if bucket in counts:
            counts[bucket] += 1
    for key in ("30d", "90d", "180d", "expired"):
        name = {"30d": "q30", "90d": "q90", "180d": "q180", "expired": "expired"}[key]
        if int(_out_kv(lines, name)) != counts[key]:
            return ["FIX: a bucket count does not tie to the rows"]
    return []


def _grade_maxout(brief: dict[str, object], lines: list[str]) -> list[str]:
    klass = brief["params"]["class"]
    cap = BUSINESS_CAP[klass]
    today = brief["date"]
    gate = 0
    for row in brief["rows"]:
        person, start_text, outside_text = row
        maxout = _add_years(_iso(start_text, "start"), cap) + timedelta(days=int(outside_text))
        if _row_kv(lines, person, "maxout") != maxout.isoformat():
            return ["FIX: a maxout date does not add the statutory years and outside days"]
        ac21 = (maxout - today).days <= 365
        if _row_kv(lines, person, "ac21") != _yes(ac21):
            return ["FIX: an AC21 flag does not follow the remaining days"]
        gate += 1 if ac21 else 0
    if int(_out_kv(lines, "gate")) != gate:
        return ["FIX: gate count does not tie to the rows"]
    return []


def _grade_onboard(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    groups = set(_csv(params["groups"]))
    for row in brief["rows"]:
        hire, start_text, ticket_text, tracking, group = row
        year = brief["date"].year
        lead = _biz_days(_ymd(ticket_text, year, "ticket"), _ymd(start_text, year, "start"))
        if int(_row_kv(lines, hire, "lead")) != lead:
            return ["FIX: a lead day count does not count business days to start"]
        if (_row_kv(lines, hire, "rbac") == "yes") != (group in groups):
            return ["FIX: an RBAC flag does not follow the group list"]
        if _row_kv(lines, hire, "track") != tracking:
            return ["FIX: a tracking flag does not copy the tracking value"]
    return []


def _grade_matrix(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    for row in brief["rows"]:
        req, state, emp_text, rng, benefit = row
        if state == "MA":
            need_range = int(emp_text) >= int(params["ma"])
        elif state == "MN":
            need_range = int(emp_text) >= int(params["mn"])
        else:
            need_range = True
        range_ok = (not need_range) or rng == "yes"
        need_benefit = state == "MD"
        benefit_ok = (not need_benefit) or benefit == "yes"
        if (_row_kv(lines, req, "range_ok") == "yes") != range_ok:
            return ["FIX: a range check does not follow the state headcount rule"]
        if need_benefit and (_row_kv(lines, req, "benefit_ok") == "yes") != benefit_ok:
            return ["FIX: a benefit check does not follow the MD rule"]
    return []


def _grade_ats(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    max_style = int(params["max_style"])
    for row in brief["rows"]:
        block, _tag, source_text, kept_text, style_text, smart_text = row
        clean = (
            int(kept_text) == int(source_text)
            and int(style_text) <= max_style
            and int(smart_text) == 0
        )
        if (_row_kv(lines, block, "clean") == "yes") != clean:
            return ["FIX: a clean flag does not follow bullets, style and quotes"]
    return []


def _grade_parity(brief: dict[str, object], lines: list[str]) -> list[str]:
    tol = int(brief["params"]["tol"])
    for row in brief["rows"]:
        field = row[0]
        values = [_dec(text, field) for text in row[1:]]
        spread = max(values) - min(values)
        if _row_kv(lines, field, "spread") != _num(spread):
            return ["FIX: a spread does not tie to the four language values"]
        if (_row_kv(lines, field, "parity") == "yes") != (spread <= Decimal(tol)):
            return ["FIX: a parity flag does not follow the spread"]
    return []


def _grade_ll144(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    floor = _add_months(brief["date"], -int(params.get("months", "12")))
    for row in brief["rows"]:
        cand, screen_text, notice_text, alt, audit_text = row
        year = brief["date"].year
        biz = _biz_days(_ymd(notice_text, year, "notice"), _ymd(screen_text, year, "screen"))
        if int(_row_kv(lines, cand, "biz")) != biz:
            return ["FIX: a notice day count does not count business days"]
        if (_row_kv(lines, cand, "notice_ok") == "yes") != (biz >= int(params["notice"])):
            return ["FIX: a notice flag does not follow the business day count"]
        if (_row_kv(lines, cand, "audit") == "yes") != (_ymd(audit_text, year, "audit") >= floor):
            return ["FIX: an audit flag does not follow the month window"]
    return []


def _grade_ll32(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    gap = int(params["gap"])
    allowed = {"year", "hour"} if params["unit"] == "any" else {params["unit"]}
    for row in brief["rows"]:
        req, min_text, max_text, unit, opened = row
        ok = int(min_text) > 0 and int(max_text) >= int(min_text) + gap and unit in allowed and opened == "no"
        if (_row_kv(lines, req, "ok") == "yes") != ok:
            return ["FIX: a valid flag does not follow the salary range rules"]
    return []


def _grade_ofccp(brief: dict[str, object], lines: list[str]) -> list[str]:
    codes = _csv(brief["params"]["codes"])
    for row in brief["rows"]:
        posting = row[0]
        present = {part for part in row[1:] if part != "none"}
        missing = [code for code in codes if code not in present]
        if int(_row_kv(lines, posting, "missing")) != len(missing):
            return ["FIX: a missing phrase count does not tie to the codes"]
        if (_row_kv(lines, posting, "ok") == "yes") != (not missing):
            return ["FIX: a tagline flag does not follow the missing codes"]
    return []


def _grade_ote(brief: dict[str, object], lines: list[str]) -> list[str]:
    tol = int(brief["params"]["tol"])
    for row in brief["rows"]:
        req, base_text, var_text, ote_text, _capped = row
        total = _dec(base_text, "base") + _dec(var_text, "variable")
        if _row_kv(lines, req, "sum") != _num(total):
            return ["FIX: a base plus variable sum does not tie"]
        if (_row_kv(lines, req, "sum_ok") == "yes") != (abs(total - _dec(ote_text, "ote")) <= Decimal(tol)):
            return ["FIX: a sum flag does not compare to the stated OTE"]
    return []


def _grade_relo(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    cap = int(params["cap"])
    travel_cap = int(params["travel"])
    for row in brief["rows"]:
        req, travel_text, onsite_text, mode, _relo = row
        bounds = 0 <= int(travel_text) <= travel_cap and 0 <= int(onsite_text) <= cap
        if (_row_kv(lines, req, "bounds") == "yes") != bounds:
            return ["FIX: a bounds flag does not follow the caps"]
        conflict = mode == "100%remote" and int(onsite_text) > 0
        if (_row_kv(lines, req, "conflict") == "yes") != conflict:
            return ["FIX: a conflict flag does not follow remote and onsite days"]
    return []


def _grade_nexus(brief: dict[str, object], lines: list[str]) -> list[str]:
    registered = set(_csv(brief["params"]["reg"]))
    total = 0
    for row in brief["rows"]:
        req, kind = row[0], row[1]
        states: list[str] = []
        for field in row[2:]:
            states.extend(_csv(field))
        bad = sum((1 if state in registered else 0) if kind == "ex" else (0 if state in registered else 1) for state in states)
        if int(_row_kv(lines, req, "bad")) != bad:
            return ["FIX: a bad state count does not tie to the registered set"]
        total += bad
    if int(_out_kv(lines, "bad")) != total:
        return ["FIX: total bad states do not tie to the rows"]
    return []


def _grade_form(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    banned = set(_csv(params["banned"]))
    allow_optional = params["opt"]
    violations = 0
    for row in brief["rows"]:
        field, name, status, _ftype = row
        violation = name in banned and (status == "required" or allow_optional == "no")
        if (_row_kv(lines, field, "violation") == "yes") != violation:
            return ["FIX: a violation flag does not follow the ban and status"]
        violations += 1 if violation else 0
    if int(_out_kv(lines, "violations")) != violations:
        return ["FIX: violation count does not tie to the rows"]
    return []


def _grade_shift(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    cap = int(params["cap"])
    min_span = int(params["min_span"])
    for row in brief["rows"]:
        post, min_text, max_text, days, oncall = row
        ok = (
            int(min_text) >= min_span
            and int(max_text) >= int(min_text)
            and int(max_text) <= cap
            and days not in ("", "-")
            and oncall in ("yes", "no")
        )
        if (_row_kv(lines, post, "ok") == "yes") != ok:
            return ["FIX: a schedule flag does not follow hours, days and oncall"]
    return []


def _grade_cba(brief: dict[str, object], lines: list[str]) -> list[str]:
    params = brief["params"]
    bid = int(params["bid"])
    steps = int(params["steps"])
    for row in brief["rows"]:
        req, unit, low_text, high_text, bid_text, dues = row
        ok = bool(unit) and 1 <= int(low_text) <= int(high_text) <= steps and int(bid_text) >= bid and dues == "yes"
        if (_row_kv(lines, req, "ok") == "yes") != ok:
            return ["FIX: a CBA flag does not follow steps, window and dues"]
    return []


def _grade_visa_lint(brief: dict[str, object], lines: list[str]) -> list[str]:
    allowed = set(_csv(brief["params"]["allow"]))
    violations = 0
    for row in brief["rows"]:
        post, clause, cited, code = row
        violation = clause in CLAIMED_CLAUSES and not (cited == "yes" and code in allowed)
        if (_row_kv(lines, post, "violation") == "yes") != violation:
            return ["FIX: a violation flag does not follow the cited code"]
        violations += 1 if violation else 0
    if int(_out_kv(lines, "violations")) != violations:
        return ["FIX: violation count does not tie to the rows"]
    return []


GRADERS = {
    "hr-immig-itar-ear-deemed-export": _grade_itar,
    "hr-immig-l1-1yr-abroad-gate": _grade_l1,
    "hr-immig-perm-recruit-windows": _grade_perm,
    "hr-immig-stem-opt-i983-clocks": _grade_stem,
    "hr-immig-visa-expiry-180-90-30": _grade_expiry,
    "hr-immig-visa-maxout-recapture": _grade_maxout,
    "hr-it-onboarding-sla-handoff": _grade_onboard,
    "hr-jd-ma-md-mn-ct-transparency": _grade_matrix,
    "hr-jd-markdown-ats-html-clean": _grade_ats,
    "hr-jd-multilingual-req-parity": _grade_parity,
    "hr-jd-nyc-ll144-aedt-notice": _grade_ll144,
    "hr-jd-nyc-salary-law-lint": _grade_ll32,
    "hr-jd-ofccp-eeo-tagline-audit": _grade_ofccp,
    "hr-jd-ote-commission-clarity": _grade_ote,
    "hr-jd-relocation-travel-bounds": _grade_relo,
    "hr-jd-remote-state-nexus-check": _grade_nexus,
    "hr-jd-salary-history-ban-form": _grade_form,
    "hr-jd-shift-schedule-predict": _grade_shift,
    "hr-jd-union-bargaining-post": _grade_cba,
    "hr-jd-visa-citizenship-lint": _grade_visa_lint,
}


def check_grade(case: dict[str, object], output: str) -> list[str]:
    input_text = case.get("input")
    if not isinstance(input_text, str):
        return ["FIX: the case carries no brief text"]
    problems = check_runtime(input_text, output)
    if problems:
        return problems
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: the case carries no expected card"]
    try:
        card = _extract_card(output)
        brief = parse_brief(input_text)
    except BriefError as exc:
        return [str(exc)]
    if card["task_id"] != expected.get("task_id"):
        return ["FIX: task_id does not match the expected card"]
    if card["lines"] != expected.get("lines"):
        return ["FIX: lines do not match the expected card"]
    return GRADERS[brief["owner"]](brief, card["lines"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check one rendered answer card")
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True, help="file holding the case JSON")
    parser.add_argument("--output", required=True, help="file holding the candidate output")
    args = parser.parse_args(argv)
    phase = args.phase or args.mode
    if phase is None:
        parser.error("pass a phase or --mode runtime|grade")
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    problems = check_runtime(case["input"], output) if phase == "runtime" else check_grade(case, output)
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
