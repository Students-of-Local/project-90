#!/usr/bin/env python3
"""Deterministic renderer for the hr-deduct-arrears-recovery-cap family skill.

The student copies one four line HR payroll brief into a two key card. This renderer
reads that card, routes it by the unique line three and line four key signature,
dispatches to that task's solver, and prints one canonical compact JSON answer card:
{"lines": [...], "proof": "<sha256 prefix>", "task_id": "<id>"}.

Parsing is deliberately prefix tolerant. Bullets are stripped, blank lines and bare
title lines are ignored, KEY: value and KEY=value both parse, and the entity line may
drop its Entity label or its Date label. A Task line is optional whenever the two
signature keys name the task. Every solver uses Decimal with ROUND_HALF_UP, so the
same card always renders to the same bytes. Stdlib only, no network.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_HALF_UP
from pathlib import Path

TASK_IDS = (
    "hr-deduct-arrears-recovery-cap",
    "hr-deduct-commuter-132f-cap",
    "hr-deduct-emp-loan-minwage",
    "hr-deduct-union-dues-checkoff",
    "hr-direct-deposit-aba-split",
    "hr-dot-clearinghouse-query-log",
    "hr-drug-screen-chain-sla",
    "hr-eeo-four-fifths-adverse-impact",
    "hr-eeo-selfid-decline-reconcile",
    "hr-eeo1-component1-rollup",
    "hr-eeo1-multi-estab-tieout",
    "hr-eeo1-soc-jobcat-map-audit",
    "hr-espp-15pct-lookback-deduct",
    "hr-eu-pay-gap-5pct-directive",
    "hr-everify-tnc-clock-tracker",
    "hr-fair-chance-individual-assess",
    "hr-fcra-disclosure-form-lint",
    "hr-fcra-pre-adverse-waiting",
    "hr-flsa-public-207k-police-fire",
    "hr-flsa-public-207o-comp-time",
)

CUES = {
    "hr-deduct-arrears-recovery-cap": "Benefit arrears recovery",
    "hr-deduct-commuter-132f-cap": "Commuter benefit caps",
    "hr-deduct-emp-loan-minwage": "Loan deduction floor",
    "hr-deduct-union-dues-checkoff": "Union dues checkoff",
    "hr-direct-deposit-aba-split": "Deposit routing split",
    "hr-dot-clearinghouse-query-log": "Clearinghouse query gate",
    "hr-drug-screen-chain-sla": "Drug screen SLA",
    "hr-eeo-four-fifths-adverse-impact": "Four fifths impact",
    "hr-eeo-selfid-decline-reconcile": "Self ID precedence",
    "hr-eeo1-component1-rollup": "EEO1 component rollup",
    "hr-eeo1-multi-estab-tieout": "Site consolidation tie",
    "hr-eeo1-soc-jobcat-map-audit": "SOC job map",
    "hr-espp-15pct-lookback-deduct": "ESPP 25k cap",
    "hr-eu-pay-gap-5pct-directive": "EU pay gap",
    "hr-everify-tnc-clock-tracker": "E-Verify TNC clock",
    "hr-fair-chance-individual-assess": "Fair chance review",
    "hr-fcra-disclosure-form-lint": "FCRA text lint",
    "hr-fcra-pre-adverse-waiting": "Pre adverse wait",
    "hr-flsa-public-207k-police-fire": "207k cycle overtime",
    "hr-flsa-public-207o-comp-time": "207o comp bank",
}

KEYS = {
    "hr-deduct-arrears-recovery-cap": ("arrears", "checks"),
    "hr-deduct-commuter-132f-cap": ("caps", "staff"),
    "hr-deduct-emp-loan-minwage": ("loan", "installments"),
    "hr-deduct-union-dues-checkoff": ("dues", "members"),
    "hr-direct-deposit-aba-split": ("split", "accounts"),
    "hr-dot-clearinghouse-query-log": ("rule", "drivers"),
    "hr-drug-screen-chain-sla": ("screen", "donors"),
    "hr-eeo-four-fifths-adverse-impact": ("stage", "groups"),
    "hr-eeo-selfid-decline-reconcile": ("policy", "employees"),
    "hr-eeo1-component1-rollup": ("snapshot", "workers"),
    "hr-eeo1-multi-estab-tieout": ("filer", "sites"),
    "hr-eeo1-soc-jobcat-map-audit": ("crosswalk", "jobs"),
    "hr-espp-15pct-lookback-deduct": ("espp", "periods"),
    "hr-eu-pay-gap-5pct-directive": ("paygap", "roster"),
    "hr-everify-tnc-clock-tracker": ("clock", "cases"),
    "hr-fair-chance-individual-assess": ("review", "packets"),
    "hr-fcra-disclosure-form-lint": ("lint", "clauses"),
    "hr-fcra-pre-adverse-waiting": ("wait", "candidates"),
    "hr-flsa-public-207k-police-fire": ("cycle", "shifts"),
    "hr-flsa-public-207o-comp-time": ("comp", "banked"),
}

CUE_TO_TASK = {cue.casefold(): task for task, cue in CUES.items()}
SIG_TO_TASK = {KEYS[task]: task for task in TASK_IDS}
MAX_LINES = 16
TOP_KEYS = {"task_id", "lines"}
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/-]*?)\s*[:=]\s*(.+)$")
ENTITY_RE = re.compile(r"^(.+?)\s*\|\s*(?:date\s*[:=]\s*)?(\d{4}-\d{2}-\d{2})$", re.IGNORECASE)
ENTITY_LABEL_RE = re.compile(r"^entity\s*[:=]\s*", re.IGNORECASE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SOC_RE = re.compile(r"^(\d{2})-(\d{4})$")
SKIP_KEYS = {"heading", "title", "summary", "note"}
BULLETS = ("- ", "* ", "\u2022 ")
PLACEHOLDER_RE = re.compile(r"<[^<>]{1,60}>")

# EEO-1 job categories from the official SOC crosswalk, reduced to the major groups
# this audit sees: 11-1 is senior officials, other 11 is mid officials, and so on.
SOC_CATEGORY = {
    "13": 3, "15": 3, "17": 3, "19": 3, "21": 3, "23": 3, "25": 3, "27": 3,
    "29": 3, "31": 3, "41": 5, "43": 6, "47": 7, "45": 8, "49": 8, "51": 8,
    "53": 8, "33": 10, "35": 10, "37": 10, "39": 10,
}


class CardError(ValueError):
    """The card cannot be rendered."""


class RouteError(ValueError):
    """The copied lines belong to a different task."""


def _dec(raw: str, field: str) -> Decimal:
    try:
        return Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError):
        raise CardError("the %s value is not a number" % field)


def _dp2(raw: Decimal) -> str:
    return format(raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _dp4(raw: Decimal) -> str:
    return format(raw.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP), "f")


def _plain(raw: Decimal) -> str:
    if raw == raw.to_integral_value():
        return str(raw.to_integral_value())
    return format(raw.normalize(), "f")


def _cents(raw: Decimal) -> str:
    return str(int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def proof_of(task_id: str, lines: list) -> str:
    payload = json.dumps({"lines": lines, "task_id": task_id}, sort_keys=True,
                         separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _strip_bullet(entry: str) -> str:
    text = entry.strip()
    for mark in BULLETS:
        if text.startswith(mark):
            text = text[len(mark):].strip()
    return text


def _clean_lines(raw) -> list:
    if isinstance(raw, str):
        raw = raw.split("\n")
    if not isinstance(raw, list):
        raise CardError("lines must be an array of strings")
    rows: list = []
    for entry in raw:
        if not isinstance(entry, str):
            raise CardError("lines must hold only strings")
        text = _strip_bullet(entry)
        if not text:
            continue
        match = ENTITY_RE.match(text)
        if match is not None:
            name = ENTITY_LABEL_RE.sub("", match.group(1).strip()).strip()
            if not name:
                raise CardError("line two must carry the entity name")
            rows.append(("entity", name + " | " + match.group(2), text))
            continue
        match = KEY_RE.match(text)
        if match is None:
            continue
        key = match.group(1).strip().lower()
        if key in SKIP_KEYS:
            continue
        rows.append((key, match.group(2).strip(), text))
    return rows


def _pairs(raw: str, field: str) -> list:
    out: list = []
    seen: set = set()
    for chunk in raw.split(";"):
        part = chunk.strip()
        if not part:
            continue
        if "=" not in part:
            raise CardError("the %s value needs key=value pairs" % field)
        key, _, val = part.partition("=")
        key, val = key.strip().lower(), val.strip()
        if not key or not val:
            raise CardError("the %s value needs key=value pairs" % field)
        if key in seen:
            raise CardError("the %s keys must be unique" % field)
        seen.add(key)
        out.append((key, val))
    if not out:
        raise CardError("the %s value is empty" % field)
    return out


def _records(raw: str, field: str) -> list:
    out: list = []
    seen: set = set()
    for chunk in raw.split(";"):
        part = chunk.strip()
        if not part:
            continue
        if "=" not in part:
            raise CardError("each %s row needs id=fields" % field)
        rid, _, rest = part.partition("=")
        rid = rid.strip()
        fields = [item.strip() for item in rest.split("/")]
        if not rid or not rest.strip() or any(not item for item in fields):
            raise CardError("each %s row needs id=fields" % field)
        if rid.lower() in seen:
            raise CardError("the %s ids must be unique" % field)
        seen.add(rid.lower())
        out.append((rid, fields))
    if not out:
        raise CardError("the %s rows are empty" % field)
    return out


def _values(pairs: list) -> dict:
    return {key: val for key, val in pairs}


def _need(values: dict, names: tuple, field: str) -> None:
    for name in names:
        if name not in values:
            raise CardError("the %s value needs %s" % (field, name))


def _parse_date(raw: str, field: str) -> datetime.date:
    text = raw.strip()
    if not DATE_RE.match(text):
        raise CardError("the %s date must be YYYY-MM-DD" % field)
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise CardError("the %s date is not a real date" % field)


def _holidays(raw: str) -> set:
    text = raw.strip().lower()
    if text in ("none", "no", "0", "-"):
        return set()
    days = set()
    for part in text.split(","):
        days.add(_parse_date(part, "holiday"))
    return days


def _biz_after(start: datetime.date, end: datetime.date, holidays: set) -> int:
    """Business days strictly after start through end."""
    if end < start:
        raise CardError("a later date must not fall before its earlier date")
    days = 0
    cur = start
    while cur < end:
        cur += datetime.timedelta(days=1)
        if cur.weekday() < 5 and cur not in holidays:
            days += 1
    return days


def _biz_add(start: datetime.date, count: int, holidays: set) -> datetime.date:
    cur = start
    left = count
    while left > 0:
        cur += datetime.timedelta(days=1)
        if cur.weekday() < 5 and cur not in holidays:
            left -= 1
    return cur


def _brief(rows: list) -> dict:
    if PLACEHOLDER_RE.search("\n".join(text for _, _, text in rows)):
        raise CardError("never copy an angle-bracket placeholder")
    task_rows = [row for row in rows if row[0] == "task"]
    entity_rows = [row for row in rows if row[0] == "entity"]
    rest = [row for row in rows if row[0] not in ("task", "entity")]
    if len(entity_rows) != 1:
        raise CardError("the card must carry one entity and date line")
    if len(rest) != 2:
        raise CardError("the card must carry one parameter line and one record line")
    param_key, param_raw = rest[0][0], rest[0][1]
    record_key, record_raw = rest[1][0], rest[1][1]
    sig_task = SIG_TO_TASK.get((param_key, record_key))
    claimed = None
    if len(task_rows) > 1:
        raise CardError("the card must carry at most one task line")
    if task_rows:
        token = " ".join(task_rows[0][1].split())
        if token.casefold() in CUE_TO_TASK:
            claimed = CUE_TO_TASK[token.casefold()]
        elif token in CUES:
            claimed = token
        else:
            raise CardError("line one must copy the task cue")
    if sig_task is None:
        raise CardError("line three and line four must keep the task key words")
    if claimed is not None and claimed != sig_task:
        raise RouteError("FIX: set task_id to %s" % sig_task)
    entity, date = entity_rows[0][1].split(" | ", 1)
    _parse_date(date, "brief")
    return {"task": sig_task, "entity": entity.strip(), "date": date.strip(),
            "values": _values(_pairs(param_raw, param_key)),
            "records": _records(record_raw, record_key),
            "texts": [text for _, _, text in rows]}


def _parse_card(raw: str) -> tuple:
    text = (raw or "").strip()
    if not text:
        raise CardError("the reply is empty")
    try:
        data = json.loads(text)
    except ValueError:
        raise CardError("the reply is not valid JSON")
    if not isinstance(data, dict):
        raise CardError("the reply must be one JSON object")
    if set(data) != TOP_KEYS:
        raise CardError("the reply needs exactly the keys task_id and lines")
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in CUES:
        raise CardError("task_id is not one of the twenty skill ids")
    return task_id, _clean_lines(data["lines"])


# ----------------------------------------------------------------- solver 01
def _solve_arrears(values: dict, rows: list) -> list:
    _need(values, ("total", "pct"), "arrears")
    total = (_dec(values["total"], "arrears total") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    pct = _dec(values["pct"], "arrears pct")
    if total <= 0 or not Decimal("0") < pct <= Decimal("100"):
        raise CardError("arrears total must be positive and pct between 1 and 100")
    remaining = total
    out = ["checks: " + str(len(rows))]
    used = 0
    for rid, fields in rows:
        if len(fields) != 1:
            raise CardError("each checks row needs id=net_pay")
        net = (_dec(fields[0], "check net") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        if net <= 0:
            raise CardError("a check net pay must be positive")
        cap = (net * pct / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        pay = min(remaining, cap)
        remaining -= pay
        used += 1 if pay > 0 else 0
        out.append("pay_%s: %s" % (rid.lower(), _cents(pay)))
    out.append("total_cents: " + _cents(total - remaining))
    out.append("remaining_cents: " + _cents(remaining))
    out.append("checks_used: " + str(used))
    out.append("verdict: " + ("CLEARED" if remaining == 0 else "SHORTFALL"))
    return out


# ----------------------------------------------------------------- solver 02
def _solve_commuter(values: dict, rows: list) -> list:
    _need(values, ("transit", "parking"), "caps")
    cap_t = (_dec(values["transit"], "caps transit") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    cap_p = (_dec(values["parking"], "caps parking") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    if cap_t <= 0 or cap_p <= 0:
        raise CardError("a commuter cap must be positive")
    pretax = Decimal("0")
    excess = Decimal("0")
    over: list = []
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each staff row needs id=transit/parking")
        elected_t = (_dec(fields[0], "staff transit") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        elected_p = (_dec(fields[1], "staff parking") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        if elected_t < 0 or elected_p < 0:
            raise CardError("a commuter election must not be negative")
        keep_t = min(elected_t, cap_t)
        keep_p = min(elected_p, cap_p)
        overage = (elected_t - keep_t) + (elected_p - keep_p)
        pretax += keep_t + keep_p
        excess += overage
        if overage > 0:
            over.append(rid)
    return ["staff: " + str(len(rows)), "pretax_cents: " + _cents(pretax),
            "excess_cents: " + _cents(excess),
            "over_ids: " + (" ".join(over) if over else "none"),
            "verdict: " + ("EXCESS" if over else "OK")]


# ----------------------------------------------------------------- solver 03
def _solve_loan_floor(values: dict, rows: list) -> list:
    _need(values, ("balance", "minwage", "signed"), "loan")
    if values["signed"].strip().lower() != "yes":
        raise CardError("the loan value needs signed=yes")
    balance = (_dec(values["balance"], "loan balance") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    minwage = _dec(values["minwage"], "loan minwage")
    if balance <= 0 or minwage <= 0:
        raise CardError("loan balance and minwage must be positive")
    remaining = balance
    out = ["installments: " + str(len(rows))]
    total = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each installments row needs id=hours/rate/proposed")
        hours = _dec(fields[0], "installment hours")
        rate = _dec(fields[1], "installment rate")
        proposed = (_dec(fields[2], "installment proposed") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        if hours <= 0 or rate <= minwage or proposed < 0:
            raise CardError("installment hours and rate must clear the wage floor")
        cap = (hours * (rate - minwage) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        take = min(proposed, cap, remaining)
        remaining -= take
        total += take
        out.append("cap_%s: %s" % (rid.lower(), _cents(cap)))
        out.append("take_%s: %s" % (rid.lower(), _cents(take)))
    out.append("total_cents: " + _cents(total))
    out.append("remaining_cents: " + _cents(remaining))
    out.append("verdict: " + ("CLEARED" if remaining == 0 else "BALANCE"))
    return out


# ----------------------------------------------------------------- solver 04
def _solve_union_dues(values: dict, rows: list) -> list:
    _need(values, ("mode", "flat", "pct"), "dues")
    mode = values["mode"].strip().lower()
    if mode not in ("flat", "pct"):
        raise CardError("the dues mode must be flat or pct")
    flat = (_dec(values["flat"], "dues flat") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    pct = _dec(values["pct"], "dues pct")
    if flat <= 0 or not Decimal("0") < pct <= Decimal("10"):
        raise CardError("dues flat must be positive and pct under ten")
    out = ["members: " + str(len(rows))]
    total = Decimal("0")
    active = 0
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each members row needs id=signed/status/gross")
        _parse_date(fields[0], "member signed")
        status = fields[1].strip().lower()
        gross = _dec(fields[2], "member gross")
        if gross <= 0:
            raise CardError("a member gross must be positive")
        if status == "active":
            active += 1
            due = flat if mode == "flat" else (gross * 100 * pct / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        elif status in ("revoked", "transfer"):
            due = Decimal("0")
        else:
            raise CardError("a member status must be active, revoked or transfer")
        total += due
        out.append("dues_%s: %s" % (rid.lower(), _cents(due)))
    out.append("total_cents: " + _cents(total))
    out.append("active: " + str(active))
    out.append("verdict: OK")
    return out


# ----------------------------------------------------------------- solver 05
def _solve_direct_deposit(values: dict, rows: list) -> list:
    _need(values, ("total",), "split")
    total = (_dec(values["total"], "split total") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    if total <= 0:
        raise CardError("the split total must be positive")
    out = ["accounts: " + str(len(rows))]
    pct_sum = 0
    amounts: list = []
    good = True
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each accounts row needs id=routing/account/pct")
        routing, account, pct_raw = fields
        if not re.match(r"^\d{9}$", routing):
            raise CardError("a routing number must hold nine digits")
        if not re.match(r"^\d{4,17}$", account):
            raise CardError("an account number must hold four to seventeen digits")
        pct = int(_dec(pct_raw, "account pct"))
        if not 0 <= pct <= 100:
            raise CardError("an account pct must fit 0 to 100")
        digits = [int(ch) for ch in routing]
        checksum = (3 * (digits[0] + digits[3] + digits[6])
                    + 7 * (digits[1] + digits[4] + digits[7])
                    + 1 * (digits[2] + digits[5] + digits[8]))
        if checksum % 10 != 0:
            good = False
        pct_sum += pct
        amounts.append((rid, (total * pct / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)))
        out.append("aba_%s: %s" % (rid.lower(), "OK" if checksum % 10 == 0 else "BAD"))
    out.append("pct_sum: " + str(pct_sum))
    if pct_sum != 100:
        good = False
    for rid, amount in amounts:
        out.append("amt_%s: %s" % (rid.lower(), _cents(amount)))
    out.append("verdict: " + ("PASS" if good else "FAIL"))
    return out


# ----------------------------------------------------------------- solver 06
def _solve_clearinghouse(values: dict, rows: list) -> list:
    _need(values, ("days",), "rule")
    window = int(_dec(values["days"], "rule days"))
    if window <= 0:
        raise CardError("the rule days must be positive")
    today = _parse_date(values["today"], "brief")
    pre_ok = 0
    annual_ok = 0
    due: list = []
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each drivers row needs id=first_drive/full/annual")
        first = _parse_date(fields[0], "first drive")
        full = _parse_date(fields[1], "full query")
        annual = _parse_date(fields[2], "annual query")
        if full <= first:
            pre_ok += 1
        age = (today - annual).days
        annual_due = 0 <= age <= window
        if annual_due:
            annual_ok += 1
        if not (full <= first and annual_due):
            due.append(rid)
    return ["drivers: " + str(len(rows)), "pre_ok: " + str(pre_ok),
            "annual_ok: " + str(annual_ok),
            "due_ids: " + (" ".join(due) if due else "none"),
            "verdict: " + ("FAIL" if due else "PASS")]


# ----------------------------------------------------------------- solver 07
def _solve_drug_screen(values: dict, rows: list) -> list:
    _need(values, ("hours", "states"), "screen")
    hours = int(_dec(values["hours"], "screen hours"))
    if hours <= 0:
        raise CardError("the screen hours must be positive")
    protected_states = {item.strip().upper() for item in values["states"].split(",") if item.strip()}
    if not protected_states:
        raise CardError("the screen states must list at least one state")
    within = 0
    pending: list = []
    protected: list = []
    for rid, fields in rows:
        if len(fields) != 4:
            raise CardError("each donors row needs id=invited/collected/status/state")
        invited = _parse_date(fields[0], "invited")
        collected = _parse_date(fields[1], "collected")
        status = fields[2].strip().lower()
        state = fields[3].strip().upper()
        if status not in ("v", "verified", "p", "pending"):
            raise CardError("a donor status must be verified or pending")
        lag = (collected - invited).days * 24
        if 0 <= lag <= hours:
            within += 1
        if status in ("p", "pending"):
            pending.append(rid)
        if state in protected_states:
            protected.append(rid)
    review = pending or protected or within < len(rows)
    return ["donors: " + str(len(rows)), "within_sla: " + str(within),
            "pending: " + (" ".join(pending) if pending else "none"),
            "protected: " + (" ".join(protected) if protected else "none"),
            "verdict: " + ("REVIEW" if review else "PASS")]


# ----------------------------------------------------------------- solver 08
def _solve_four_fifths(values: dict, rows: list) -> list:
    _need(values, ("ratio",), "stage")
    threshold = _dec(values["ratio"], "stage ratio")
    if not Decimal("0") < threshold <= Decimal("1"):
        raise CardError("the stage ratio must sit between 0 and 1")
    if len(rows) < 2:
        raise CardError("four fifths math needs at least two groups")
    rates: list = []
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each groups row needs id=selected/applicants")
        selected = int(_dec(fields[0], "group selected"))
        applicants = int(_dec(fields[1], "group applicants"))
        if selected < 0 or applicants <= 0 or selected > applicants:
            raise CardError("group counts must be valid")
        rates.append((rid, Decimal(selected), Decimal(applicants)))
    best_id, best_n, best_den = max(rates, key=lambda item: item[1] / item[2])
    best = best_n / best_den
    out = ["groups: " + str(len(rows))]
    for rid, num, den in rates:
        out.append("rate_%s: %s" % (rid.lower(), _dp2(num / den * 100)))
    min_ratio = Decimal("1")
    flagged: list = []
    z_max = Decimal("0")
    for rid, num, den in rates:
        rate = num / den
        ratio = rate / best
        min_ratio = min(min_ratio, ratio)
        if ratio < threshold and rid != best_id:
            flagged.append(rid)
        if rid != best_id:
            pooled = (best_n + num) / (best_den + den)
            spread = pooled * (1 - pooled) * (1 / best_den + 1 / den)
            if spread > 0:
                z = (best - rate) / Decimal(str(math.sqrt(float(spread))))
                z_max = max(z_max, z)
    out.append("min_ratio: " + _dp4(min_ratio))
    out.append("flagged: " + (" ".join(flagged) if flagged else "none"))
    out.append("z_max: " + _dp2(z_max))
    out.append("verdict: " + ("ADVERSE" if flagged else "OK"))
    return out


# ----------------------------------------------------------------- solver 09
def _solve_self_id(values: dict, rows: list) -> list:
    _need(values, ("fallback",), "policy")
    if values["fallback"].strip().lower() != "observer":
        raise CardError("the policy value needs fallback=observer")
    out = ["employees: " + str(len(rows))]
    observer = 0
    missing: list = []
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each employees row needs id=self_eth/self_race/observer_eth")
        self_eth = int(_dec(fields[0], "self ethnicity"))
        self_race = int(_dec(fields[1], "self race"))
        observer_eth = int(_dec(fields[2], "observer ethnicity"))
        for code, name in ((self_eth, "self ethnicity"), (self_race, "self race"), (observer_eth, "observer ethnicity")):
            if not 0 <= code <= 7:
                raise CardError("an %s code must fit 0 to 7" % name)
        resolved = self_eth if self_eth else observer_eth
        if not self_eth:
            observer += 1
        if not resolved:
            missing.append(rid)
        out.append("resolved_%s: %d" % (rid.lower(), resolved))
    out.append("observer_used: " + str(observer))
    out.append("missing: " + (" ".join(missing) if missing else "none"))
    out.append("verdict: " + ("FAIL" if missing else "PASS"))
    return out


# ----------------------------------------------------------------- solver 10
def _solve_eeo1_rollup(values: dict, rows: list) -> list:
    _need(values, ("year", "month"), "snapshot")
    year = int(_dec(values["year"], "snapshot year"))
    month = int(_dec(values["month"], "snapshot month"))
    if not 2000 <= year <= 2100 or not 1 <= month <= 12:
        raise CardError("the snapshot year or month is out of range")
    jobs: dict = {}
    eths: set = set()
    columns: dict = {}
    cells: set = set()
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each workers row needs id=job/eth/sex")
        job = int(_dec(fields[0], "worker job"))
        eth = int(_dec(fields[1], "worker eth"))
        sex = int(_dec(fields[2], "worker sex"))
        if not 1 <= job <= 10 or not 1 <= eth <= 7 or sex not in (1, 2):
            raise CardError("a worker code is outside the EEO-1 grid")
        jobs[job] = jobs.get(job, 0) + 1
        eths.add(eth)
        columns[(eth, sex)] = columns.get((eth, sex), 0) + 1
        cells.add((job, eth, sex))
    total = len(rows)
    row_tie = sum(jobs.values())
    col_tie = sum(columns.values())
    return ["workers: " + str(total), "job_cats: " + str(len(jobs)),
            "eth_cats: " + str(len(eths)), "cells: " + str(len(cells)),
            "total: " + str(total), "row_tie: " + str(row_tie),
            "col_tie: " + str(col_tie),
            "verdict: " + ("TIE" if row_tie == col_tie == total else "BREAK")]


# ----------------------------------------------------------------- solver 11
def _solve_multi_estab(values: dict, rows: list) -> list:
    _need(values, ("hq", "size"), "filer")
    size = int(_dec(values["size"], "filer size"))
    if size <= 0:
        raise CardError("the filer size must be positive")
    type4: list = []
    type6: list = []
    type8: list = []
    total = 0
    for rid, fields in rows:
        if len(fields) != 1:
            raise CardError("each sites row needs id=employee_count")
        count = int(_dec(fields[0], "site count"))
        if count < 0:
            raise CardError("a site count must not be negative")
        total += count
        if count >= size:
            type4.append(rid)
        elif count > 0:
            type6.append(rid)
        else:
            type8.append(rid)
    return ["sites: " + str(len(rows)),
            "type4: " + (" ".join(type4) if type4 else "none"),
            "type6: " + (" ".join(type6) if type6 else "none"),
            "type8: " + (" ".join(type8) if type8 else "none"),
            "total: " + str(total), "consolidated: " + str(total),
            "verdict: TIE"]


# ----------------------------------------------------------------- solver 12
def _solve_soc_map(values: dict, rows: list) -> list:
    _need(values, ("cats",), "crosswalk")
    cats = int(_dec(values["cats"], "crosswalk cats"))
    if cats != 10:
        raise CardError("the crosswalk cats must equal 10")
    mismatch: list = []
    unmapped: list = []
    seen: set = set()
    dup: list = []
    mapped = 0
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each jobs row needs id=soc/expected_cat")
        match = SOC_RE.match(fields[0].strip())
        if match is None:
            raise CardError("a SOC code must look like 11-1021")
        soc = fields[0].strip()
        expected = int(_dec(fields[1], "job expected cat"))
        if not 1 <= expected <= 10:
            raise CardError("an expected job category must fit 1 to 10")
        major, detail = match.group(1), match.group(2)
        if major == "11":
            category = 1 if detail.startswith("1") else 2
        else:
            category = SOC_CATEGORY.get(major, 0)
        if category:
            mapped += 1
        else:
            unmapped.append(rid)
        if category != expected:
            mismatch.append(rid)
        key = soc.lower()
        if key in seen:
            dup.append(rid)
        seen.add(key)
    ok = not (mismatch or unmapped or dup)
    return ["jobs: " + str(len(rows)), "mapped: " + str(mapped),
            "mismatch: " + (" ".join(mismatch) if mismatch else "none"),
            "dup: " + (" ".join(dup) if dup else "none"),
            "unmapped: " + (" ".join(unmapped) if unmapped else "none"),
            "verdict: " + ("PASS" if ok else "FAIL")]


# ----------------------------------------------------------------- solver 13
def _solve_espp(values: dict, rows: list) -> list:
    _need(values, ("cap", "grant"), "espp")
    cap = _dec(values["cap"], "espp cap")
    grant = _dec(values["grant"], "espp grant")
    if cap <= 0 or grant <= 0:
        raise CardError("the espp cap and grant price must be positive")
    cap_shares = (cap / grant).to_integral_value(rounding=ROUND_FLOOR)
    left = int(cap_shares)
    out = ["periods: " + str(len(rows)), "cap_shares: " + str(int(cap_shares))]
    refund = 0
    for rid, fields in rows:
        if len(fields) != 1:
            raise CardError("each periods row needs id=shares")
        shares = int(_dec(fields[0], "period shares"))
        if shares <= 0:
            raise CardError("a period share count must be positive")
        buy = min(shares, left)
        left -= buy
        refund += shares - buy
        out.append("buy_%s: %d" % (rid.lower(), buy))
    refund_cents = (Decimal(refund) * grant * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    out.append("refund_shares: " + str(refund))
    out.append("refund_cents: " + _cents(refund_cents))
    out.append("verdict: " + ("REFUND" if refund else "OK"))
    return out


# ----------------------------------------------------------------- solver 14
def _solve_pay_gap(values: dict, rows: list) -> list:
    _need(values, ("threshold",), "paygap")
    threshold = _dec(values["threshold"], "paygap threshold")
    if threshold <= 0:
        raise CardError("the paygap threshold must be positive")
    sexes = {"M": [], "F": []}
    depts: dict = {}
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each roster row needs id=pay/sex/dept")
        pay = _dec(fields[0], "roster pay")
        sex = fields[1].strip().upper()
        dept = fields[2].strip().upper()
        if pay <= 0 or sex not in sexes or not dept:
            raise CardError("a roster row needs positive pay, sex M or F, and a dept")
        sexes[sex].append(pay)
        depts.setdefault(dept, {"M": [], "F": []})[sex].append(pay)
    if not sexes["M"] or not sexes["F"]:
        raise CardError("the roster needs both sexes")
    mean_m = sum(sexes["M"], Decimal("0")) / len(sexes["M"])
    mean_f = sum(sexes["F"], Decimal("0")) / len(sexes["F"])

    def median(items: list) -> Decimal:
        ordered = sorted(items)
        mid = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[mid]
        return (ordered[mid - 1] + ordered[mid]) / 2

    median_m, median_f = median(sexes["M"]), median(sexes["F"])
    mean_gap = (mean_m - mean_f) / mean_m * 100
    median_gap = (median_m - median_f) / median_m * 100
    flagged: list = []
    for dept in sorted(depts):
        male, female = depts[dept]["M"], depts[dept]["F"]
        if not male or not female:
            continue
        gap = (sum(male, Decimal("0")) / len(male) - sum(female, Decimal("0")) / len(female))
        gap = gap / (sum(male, Decimal("0")) / len(male)) * 100
        if abs(gap) >= threshold:
            flagged.append(dept)
    bad = bool(flagged) or abs(mean_gap) >= threshold or abs(median_gap) >= threshold
    return ["roster: " + str(len(rows)), "mean_gap: " + _dp2(mean_gap),
            "median_gap: " + _dp2(median_gap),
            "flagged: " + (" ".join(flagged) if flagged else "none"),
            "verdict: " + ("GAP" if bad else "OK")]


# ----------------------------------------------------------------- solver 15
def _solve_everify(values: dict, rows: list) -> list:
    _need(values, ("create", "tnc"), "clock")
    create_limit = int(_dec(values["create"], "clock create"))
    tnc_limit = int(_dec(values["tnc"], "clock tnc"))
    if create_limit <= 0 or tnc_limit <= 0:
        raise CardError("the clock limits must be positive")
    holidays = _holidays(values.get("holidays", "none"))
    out = ["cases: " + str(len(rows))]
    late: list = []
    open_ids: list = []
    for rid, fields in rows:
        if len(fields) != 4:
            raise CardError("each cases row needs id=hire/created/notice/response")
        hire = _parse_date(fields[0], "hire")
        created = _parse_date(fields[1], "created")
        notice_raw = fields[2].strip().lower()
        response_raw = fields[3].strip().lower()
        days = _biz_after(hire, created, holidays)
        out.append("create_%s: %d" % (rid.lower(), days))
        if days > create_limit:
            late.append(rid)
        if notice_raw in ("none", "no", "-"):
            out.append("tnc_%s: n/a" % rid.lower())
            continue
        notice = _parse_date(notice_raw, "tnc notice")
        due = _biz_add(notice, tnc_limit, holidays)
        out.append("tnc_%s: %s" % (rid.lower(), due.isoformat()))
        if response_raw in ("none", "no", "-"):
            open_ids.append(rid)
            continue
        response = _parse_date(response_raw, "tnc response")
        if response > due:
            late.append(rid)
    out.append("late: " + (" ".join(late) if late else "none"))
    out.append("open: " + (" ".join(open_ids) if open_ids else "none"))
    verdict = "FAIL" if late else ("REVIEW" if open_ids else "PASS")
    out.append("verdict: " + verdict)
    return out


# ----------------------------------------------------------------- solver 16
def _solve_fair_chance(values: dict, rows: list) -> list:
    _need(values, ("wait", "factors"), "review")
    wait = int(_dec(values["wait"], "review wait"))
    factors = int(_dec(values["factors"], "review factors"))
    if wait <= 0 or factors <= 0:
        raise CardError("the review wait and factors must be positive")
    out = ["packets: " + str(len(rows))]
    window_ok = 0
    factor_ok = 0
    flagged: list = []
    for rid, fields in rows:
        if len(fields) != 5:
            raise CardError("each packets row needs id=notice/response/f1/f2/f3")
        notice = _parse_date(fields[0], "packet notice")
        response = _parse_date(fields[1], "packet response")
        marks = [int(_dec(item, "packet factor")) for item in fields[2:]]
        if any(mark not in (0, 1) for mark in marks):
            raise CardError("a packet factor must be 0 or 1")
        in_window = _biz_after(notice, response, set()) <= wait
        has_factors = sum(marks) >= factors
        window_ok += 1 if in_window else 0
        factor_ok += 1 if has_factors else 0
        if not (in_window and has_factors):
            flagged.append(rid)
    return ["packets: " + str(len(rows)), "window_ok: " + str(window_ok),
            "factor_ok: " + str(factor_ok),
            "flagged: " + (" ".join(flagged) if flagged else "none"),
            "verdict: " + ("REVIEW" if flagged else "PASS")]


# ----------------------------------------------------------------- solver 17
def _solve_fcra_lint(values: dict, rows: list) -> list:
    _need(values, ("banned",), "lint")
    banned = {item.strip().lower() for item in values["banned"].split(",") if item.strip()}
    if not banned:
        raise CardError("the lint banned words must list at least one word")
    out = ["clauses: " + str(len(rows))]
    hits: list = []
    for rid, fields in rows:
        if len(fields) != 1:
            raise CardError("each clauses row needs id=clause_text")
        words = {word.strip(".,;:").lower() for word in fields[0].split()}
        if words & banned:
            hits.append(rid)
    out.append("banned: " + (" ".join(hits) if hits else "none"))
    out.append("clean: " + str(len(rows) - len(hits)))
    out.append("verdict: " + ("FAIL" if hits else "PASS"))
    return out


# ----------------------------------------------------------------- solver 18
def _solve_pre_adverse(values: dict, rows: list) -> list:
    _need(values, ("days",), "wait")
    days = int(_dec(values["days"], "wait days"))
    if days <= 0:
        raise CardError("the wait days must be positive")
    out = ["candidates: " + str(len(rows))]
    short: list = []
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each candidates row needs id=pre/final")
        pre = _parse_date(fields[0], "pre adverse")
        final = _parse_date(fields[1], "final adverse")
        waited = _biz_after(pre, final, set())
        out.append("wait_%s: %d" % (rid.lower(), waited))
        if waited < days:
            short.append(rid)
    out.append("short: " + (" ".join(short) if short else "none"))
    out.append("verdict: " + ("FAIL" if short else "PASS"))
    return out


# ----------------------------------------------------------------- solver 19
def _solve_207k(values: dict, rows: list) -> list:
    _need(values, ("days", "hours", "rate"), "cycle")
    days = int(_dec(values["days"], "cycle days"))
    threshold = _dec(values["hours"], "cycle hours")
    rate = _dec(values["rate"], "cycle rate")
    if days <= 0 or days % 7 or threshold <= 0 or rate <= 0:
        raise CardError("the cycle needs whole weeks, positive hours and rate")
    weeks = days // 7
    out = ["officers: " + str(len(rows))]
    total_ot = Decimal("0")
    for rid, fields in rows:
        if len(fields) != weeks:
            raise CardError("each shifts row needs one hours value per week")
        total = sum((_dec(item, "shift hours") for item in fields), Decimal("0"))
        if any(_dec(item, "shift hours") < 0 for item in fields):
            raise CardError("shift hours must not be negative")
        ot = max(Decimal("0"), total - threshold)
        total_ot += ot
        out.append("hours_%s: %s" % (rid.lower(), _plain(total)))
        out.append("ot_%s: %s" % (rid.lower(), _plain(ot)))
    out.append("ot_cents: " + _cents(total_ot * rate * Decimal("1.5") * 100))
    out.append("verdict: " + ("OT" if total_ot > 0 else "NONE"))
    return out


# ----------------------------------------------------------------- solver 20
def _solve_207o(values: dict, rows: list) -> list:
    _need(values, ("cap", "rate", "safety"), "comp")
    cap = int(_dec(values["cap"], "comp cap"))
    rate = _dec(values["rate"], "comp rate")
    safety = values["safety"].strip().lower()
    if safety not in ("yes", "no") or rate <= 0:
        raise CardError("the comp value needs safety=yes or no and a positive rate")
    limit = 480 if safety == "yes" else 240
    if cap != limit:
        raise CardError("the comp cap must be %d for this safety setting" % limit)
    out = ["employees: " + str(len(rows))]
    cash_hours = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each banked row needs id=ot_hours/bank_hours")
        ot = _dec(fields[0], "banked ot")
        bank = _dec(fields[1], "banked hours")
        if ot < 0 or bank < 0:
            raise CardError("comp hours must not be negative")
        add = ot * Decimal("1.5")
        after = bank + add
        kept = min(Decimal(limit), after)
        cash_hours += after - kept
        out.append("add_%s: %s" % (rid.lower(), _plain(add)))
        out.append("bank_%s: %s" % (rid.lower(), _plain(kept)))
    out.append("cash_hours: " + _plain(cash_hours))
    out.append("cash_cents: " + _cents(cash_hours * rate * Decimal("1.5") * 100))
    out.append("verdict: " + ("CASH" if cash_hours > 0 else "NONE"))
    return out


SOLVERS = {
    "hr-deduct-arrears-recovery-cap": _solve_arrears,
    "hr-deduct-commuter-132f-cap": _solve_commuter,
    "hr-deduct-emp-loan-minwage": _solve_loan_floor,
    "hr-deduct-union-dues-checkoff": _solve_union_dues,
    "hr-direct-deposit-aba-split": _solve_direct_deposit,
    "hr-dot-clearinghouse-query-log": _solve_clearinghouse,
    "hr-drug-screen-chain-sla": _solve_drug_screen,
    "hr-eeo-four-fifths-adverse-impact": _solve_four_fifths,
    "hr-eeo-selfid-decline-reconcile": _solve_self_id,
    "hr-eeo1-component1-rollup": _solve_eeo1_rollup,
    "hr-eeo1-multi-estab-tieout": _solve_multi_estab,
    "hr-eeo1-soc-jobcat-map-audit": _solve_soc_map,
    "hr-espp-15pct-lookback-deduct": _solve_espp,
    "hr-eu-pay-gap-5pct-directive": _solve_pay_gap,
    "hr-everify-tnc-clock-tracker": _solve_everify,
    "hr-fair-chance-individual-assess": _solve_fair_chance,
    "hr-fcra-disclosure-form-lint": _solve_fcra_lint,
    "hr-fcra-pre-adverse-waiting": _solve_pre_adverse,
    "hr-flsa-public-207k-police-fire": _solve_207k,
    "hr-flsa-public-207o-comp-time": _solve_207o,
}


def solve(brief: dict) -> list:
    lines = ["entity: " + brief["entity"], "date: " + brief["date"]]
    values = dict(brief["values"])
    values["today"] = brief["date"]
    lines += SOLVERS[brief["task"]](values, brief["records"])
    if not 2 <= len(lines) <= MAX_LINES:
        raise CardError("the solver produced an unsupported row count")
    return lines


def render(raw: str) -> str:
    task_id, rows = _parse_card(raw)
    brief = _brief(rows)
    if brief["task"] != task_id:
        raise RouteError("FIX: set task_id to %s" % brief["task"])
    lines = solve(brief)
    card = {"lines": lines, "proof": proof_of(task_id, lines), "task_id": task_id}
    return json.dumps(card, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the renderer could not read the input file")
        return 1
    try:
        print(render(raw))
    except RouteError as exc:
        print(str(exc))
        return 1
    except CardError as exc:
        print("FIX: %s" % exc)
        return 1
    except Exception:
        print("FIX: the renderer could not read this card")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
