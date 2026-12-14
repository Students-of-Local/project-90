#!/usr/bin/env python3
"""Two layer deterministic checker for the hr-deduct-arrears-recovery-cap family skill.

Layer 1 (runtime) reads only the case brief, parses its key rows on its own, and
proves the candidate card against that brief: entity and date verbatim, every copied
row in order and case sensitive, and the renderer digest when the card carries one.
It prints rule only FIX lines and never names a task id or an answer value.

Layer 2 (grade) runs layer 1, recomputes the answer from the brief, proves the stored
expectation still ties out, and then runs the dedicated grader for the case task:
arrears caps, 132(f) ceilings, wage floors, ABA checksums, 365 day windows, four
fifths ratios, EEO-1 ties, ESPP refunds, pay gaps, workday clocks and FLSA cents.

Stdlib only, Decimal only, no network, no files beyond --case and --output.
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
CARD_KEYS = frozenset({"task_id", "lines"})
RENDERED_KEYS = frozenset({"task_id", "lines", "proof"})
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/-]*?)\s*[:=]\s*(.+)$")
ENTITY_RE = re.compile(r"^(.+?)\s*\|\s*(?:date\s*[:=]\s*)?(\d{4}-\d{2}-\d{2})$", re.IGNORECASE)
ENTITY_LABEL_RE = re.compile(r"^entity\s*[:=]\s*", re.IGNORECASE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SOC_RE = re.compile(r"^(\d{2})-(\d{4})$")
SKIP_KEYS = {"heading", "title", "summary", "note"}
BULLETS = ("- ", "* ", "\u2022 ")
PLACEHOLDER_RE = re.compile(r"<[^<>]{1,60}>")

SOC_CATEGORY = {
    "13": 3, "15": 3, "17": 3, "19": 3, "21": 3, "23": 3, "25": 3, "27": 3,
    "29": 3, "31": 3, "41": 5, "43": 6, "47": 7, "45": 8, "49": 8, "51": 8,
    "53": 8, "33": 10, "35": 10, "37": 10, "39": 10,
}


class BriefError(ValueError):
    """The brief or the candidate cannot be read."""


CardError = BriefError


def _num(raw: str, field: str) -> Decimal:
    try:
        return Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError):
        raise BriefError("the %s value is not a number" % field)


def _two(raw: Decimal) -> str:
    return format(raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _four(raw: Decimal) -> str:
    return format(raw.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP), "f")


def _text(raw: Decimal) -> str:
    if raw == raw.to_integral_value():
        return str(raw.to_integral_value())
    return format(raw.normalize(), "f")


def _int(raw: Decimal) -> str:
    return str(int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def digest(task_id: str, lines: list) -> str:
    payload = json.dumps({"lines": lines, "task_id": task_id}, sort_keys=True,
                         separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _strip_bullet(entry: str) -> str:
    line = entry.strip()
    for mark in BULLETS:
        if line.startswith(mark):
            line = line[len(mark):].strip()
    return line


def _rows_of(text: str) -> list:
    rows: list = []
    for entry in text.splitlines():
        line = _strip_bullet(entry)
        if not line:
            continue
        match = ENTITY_RE.match(line)
        if match is not None:
            name = ENTITY_LABEL_RE.sub("", match.group(1).strip()).strip()
            if not name:
                raise BriefError("line two must carry the entity name")
            rows.append(("entity", name + " | " + match.group(2), line))
            continue
        match = KEY_RE.match(line)
        if match is None:
            continue
        key = match.group(1).strip().lower()
        if key in SKIP_KEYS:
            continue
        rows.append((key, match.group(2).strip(), line))
    return rows


def _pairs(raw: str, field: str) -> list:
    out: list = []
    seen: set = set()
    for chunk in raw.split(";"):
        part = chunk.strip()
        if not part:
            continue
        if "=" not in part:
            raise BriefError("the %s value needs key=value pairs" % field)
        key, _, val = part.partition("=")
        key, val = key.strip().lower(), val.strip()
        if not key or not val:
            raise BriefError("the %s value needs key=value pairs" % field)
        if key in seen:
            raise BriefError("the %s keys must be unique" % field)
        seen.add(key)
        out.append((key, val))
    if not out:
        raise BriefError("the %s value is empty" % field)
    return out


def _records(raw: str, field: str) -> list:
    out: list = []
    seen: set = set()
    for chunk in raw.split(";"):
        part = chunk.strip()
        if not part:
            continue
        if "=" not in part:
            raise BriefError("each %s row needs id=fields" % field)
        rid, _, rest = part.partition("=")
        rid = rid.strip()
        fields = [item.strip() for item in rest.split("/")]
        if not rid or not rest.strip() or any(not item for item in fields):
            raise BriefError("each %s row needs id=fields" % field)
        if rid.lower() in seen:
            raise BriefError("the %s ids must be unique" % field)
        seen.add(rid.lower())
        out.append((rid, fields))
    if not out:
        raise BriefError("the %s rows are empty" % field)
    return out


def _values(pairs: list) -> dict:
    return {key: val for key, val in pairs}


def _need(values: dict, names: tuple, field: str) -> None:
    for name in names:
        if name not in values:
            raise BriefError("the %s value needs %s" % (field, name))


def _date(raw: str, field: str) -> datetime.date:
    text = raw.strip()
    if not DATE_RE.match(text):
        raise BriefError("the %s date must be YYYY-MM-DD" % field)
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise BriefError("the %s date is not a real date" % field)


def _holidays(raw: str) -> set:
    text = raw.strip().lower()
    if text in ("none", "no", "0", "-"):
        return set()
    return {_date(part, "holiday") for part in text.split(",")}


def _biz_after(start: datetime.date, end: datetime.date, holidays: set) -> int:
    if end < start:
        raise BriefError("a later date must not fall before its earlier date")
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


def parse_brief(text: str) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise BriefError("the brief is missing")
    rows = _rows_of(text)
    if PLACEHOLDER_RE.search("\n".join(row[2] for row in rows)):
        raise BriefError("never copy an angle-bracket placeholder")
    task_rows = [row for row in rows if row[0] == "task"]
    entity_rows = [row for row in rows if row[0] == "entity"]
    rest = [row for row in rows if row[0] not in ("task", "entity")]
    if len(entity_rows) != 1:
        raise BriefError("the brief must carry one entity and date line")
    if len(rest) != 2:
        raise BriefError("the brief must carry one parameter line and one record line")
    param_key, param_raw = rest[0][0], rest[0][1]
    record_key, record_raw = rest[1][0], rest[1][1]
    sig_task = SIG_TO_TASK.get((param_key, record_key))
    claimed = None
    if len(task_rows) > 1:
        raise BriefError("the brief must carry at most one task line")
    if task_rows:
        token = " ".join(task_rows[0][1].split())
        if token.casefold() in CUE_TO_TASK:
            claimed = CUE_TO_TASK[token.casefold()]
        elif token in CUES:
            claimed = token
        else:
            raise BriefError("line one must copy the task cue")
    if sig_task is None:
        raise BriefError("line three and line four must keep the task key words")
    if claimed is not None and claimed != sig_task:
        raise BriefError("the brief task and its key words must agree")
    entity, date = entity_rows[0][1].split(" | ", 1)
    _date(date, "brief")
    return {"task": sig_task, "entity": entity.strip(), "date": date.strip(),
            "values": _values(_pairs(param_raw, param_key)),
            "records": _records(record_raw, record_key),
            "texts": [row[2] for row in rows]}


# ----------------------------------------------------------------- solvers
def solve(brief: dict) -> list:
    values = dict(brief["values"])
    values["today"] = brief["date"]
    rows = brief["records"]
    task = brief["task"]

    if task == "hr-deduct-arrears-recovery-cap":
        _need(values, ("total", "pct"), "arrears")
        total = (_num(values["total"], "arrears total") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        pct = _num(values["pct"], "arrears pct")
        if total <= 0 or not Decimal("0") < pct <= Decimal("100"):
            raise BriefError("arrears total must be positive and pct between 1 and 100")
        remaining = total
        out = ["checks: " + str(len(rows))]
        used = 0
        for rid, fields in rows:
            if len(fields) != 1:
                raise BriefError("each checks row needs id=net_pay")
            net = (_num(fields[0], "check net") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            if net <= 0:
                raise BriefError("a check net pay must be positive")
            cap = (net * pct / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            pay = min(remaining, cap)
            remaining -= pay
            used += 1 if pay > 0 else 0
            out.append("pay_%s: %s" % (rid.lower(), _int(pay)))
        out.append("total_cents: " + _int(total - remaining))
        out.append("remaining_cents: " + _int(remaining))
        out.append("checks_used: " + str(used))
        out.append("verdict: " + ("CLEARED" if remaining == 0 else "SHORTFALL"))
        return out

    if task == "hr-deduct-commuter-132f-cap":
        _need(values, ("transit", "parking"), "caps")
        cap_t = (_num(values["transit"], "caps transit") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        cap_p = (_num(values["parking"], "caps parking") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        if cap_t <= 0 or cap_p <= 0:
            raise BriefError("a commuter cap must be positive")
        pretax = Decimal("0")
        excess = Decimal("0")
        over: list = []
        for rid, fields in rows:
            if len(fields) != 2:
                raise BriefError("each staff row needs id=transit/parking")
            elected_t = (_num(fields[0], "staff transit") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            elected_p = (_num(fields[1], "staff parking") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            if elected_t < 0 or elected_p < 0:
                raise BriefError("a commuter election must not be negative")
            keep_t = min(elected_t, cap_t)
            keep_p = min(elected_p, cap_p)
            overage = (elected_t - keep_t) + (elected_p - keep_p)
            pretax += keep_t + keep_p
            excess += overage
            if overage > 0:
                over.append(rid)
        return ["staff: " + str(len(rows)), "pretax_cents: " + _int(pretax),
                "excess_cents: " + _int(excess),
                "over_ids: " + (" ".join(over) if over else "none"),
                "verdict: " + ("EXCESS" if over else "OK")]

    if task == "hr-deduct-emp-loan-minwage":
        _need(values, ("balance", "minwage", "signed"), "loan")
        if values["signed"].strip().lower() != "yes":
            raise BriefError("the loan value needs signed=yes")
        balance = (_num(values["balance"], "loan balance") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        minwage = _num(values["minwage"], "loan minwage")
        if balance <= 0 or minwage <= 0:
            raise BriefError("loan balance and minwage must be positive")
        remaining = balance
        out = ["installments: " + str(len(rows))]
        total = Decimal("0")
        for rid, fields in rows:
            if len(fields) != 3:
                raise BriefError("each installments row needs id=hours/rate/proposed")
            hours = _num(fields[0], "installment hours")
            rate = _num(fields[1], "installment rate")
            proposed = (_num(fields[2], "installment proposed") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            if hours <= 0 or rate <= minwage or proposed < 0:
                raise BriefError("installment hours and rate must clear the wage floor")
            cap = (hours * (rate - minwage) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            take = min(proposed, cap, remaining)
            remaining -= take
            total += take
            out.append("cap_%s: %s" % (rid.lower(), _int(cap)))
            out.append("take_%s: %s" % (rid.lower(), _int(take)))
        out.append("total_cents: " + _int(total))
        out.append("remaining_cents: " + _int(remaining))
        out.append("verdict: " + ("CLEARED" if remaining == 0 else "BALANCE"))
        return out

    if task == "hr-deduct-union-dues-checkoff":
        _need(values, ("mode", "flat", "pct"), "dues")
        mode = values["mode"].strip().lower()
        if mode not in ("flat", "pct"):
            raise BriefError("the dues mode must be flat or pct")
        flat = (_num(values["flat"], "dues flat") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        pct = _num(values["pct"], "dues pct")
        if flat <= 0 or not Decimal("0") < pct <= Decimal("10"):
            raise BriefError("dues flat must be positive and pct under ten")
        out = ["members: " + str(len(rows))]
        total = Decimal("0")
        active = 0
        for rid, fields in rows:
            if len(fields) != 3:
                raise BriefError("each members row needs id=signed/status/gross")
            _date(fields[0], "member signed")
            status = fields[1].strip().lower()
            gross = _num(fields[2], "member gross")
            if gross <= 0:
                raise BriefError("a member gross must be positive")
            if status == "active":
                active += 1
                due = flat if mode == "flat" else (gross * 100 * pct / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            elif status in ("revoked", "transfer"):
                due = Decimal("0")
            else:
                raise BriefError("a member status must be active, revoked or transfer")
            total += due
            out.append("dues_%s: %s" % (rid.lower(), _int(due)))
        out.append("total_cents: " + _int(total))
        out.append("active: " + str(active))
        out.append("verdict: OK")
        return out

    if task == "hr-direct-deposit-aba-split":
        _need(values, ("total",), "split")
        total = (_num(values["total"], "split total") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        if total <= 0:
            raise BriefError("the split total must be positive")
        out = ["accounts: " + str(len(rows))]
        pct_sum = 0
        amounts: list = []
        good = True
        for rid, fields in rows:
            if len(fields) != 3:
                raise BriefError("each accounts row needs id=routing/account/pct")
            routing, account, pct_raw = fields
            if not re.match(r"^\d{9}$", routing):
                raise BriefError("a routing number must hold nine digits")
            if not re.match(r"^\d{4,17}$", account):
                raise BriefError("an account number must hold four to seventeen digits")
            pct = int(_num(pct_raw, "account pct"))
            if not 0 <= pct <= 100:
                raise BriefError("an account pct must fit 0 to 100")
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
            out.append("amt_%s: %s" % (rid.lower(), _int(amount)))
        out.append("verdict: " + ("PASS" if good else "FAIL"))
        return out

    if task == "hr-dot-clearinghouse-query-log":
        _need(values, ("days",), "rule")
        window = int(_num(values["days"], "rule days"))
        if window <= 0:
            raise BriefError("the rule days must be positive")
        today = _date(values["today"], "brief")
        pre_ok = 0
        annual_ok = 0
        due: list = []
        for rid, fields in rows:
            if len(fields) != 3:
                raise BriefError("each drivers row needs id=first_drive/full/annual")
            first = _date(fields[0], "first drive")
            full = _date(fields[1], "full query")
            annual = _date(fields[2], "annual query")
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

    if task == "hr-drug-screen-chain-sla":
        _need(values, ("hours", "states"), "screen")
        hours = int(_num(values["hours"], "screen hours"))
        if hours <= 0:
            raise BriefError("the screen hours must be positive")
        protected_states = {item.strip().upper() for item in values["states"].split(",") if item.strip()}
        if not protected_states:
            raise BriefError("the screen states must list at least one state")
        within = 0
        pending: list = []
        protected: list = []
        for rid, fields in rows:
            if len(fields) != 4:
                raise BriefError("each donors row needs id=invited/collected/status/state")
            invited = _date(fields[0], "invited")
            collected = _date(fields[1], "collected")
            status = fields[2].strip().lower()
            state = fields[3].strip().upper()
            if status not in ("v", "verified", "p", "pending"):
                raise BriefError("a donor status must be verified or pending")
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

    if task == "hr-eeo-four-fifths-adverse-impact":
        _need(values, ("ratio",), "stage")
        threshold = _num(values["ratio"], "stage ratio")
        if not Decimal("0") < threshold <= Decimal("1"):
            raise BriefError("the stage ratio must sit between 0 and 1")
        if len(rows) < 2:
            raise BriefError("four fifths math needs at least two groups")
        rates: list = []
        for rid, fields in rows:
            if len(fields) != 2:
                raise BriefError("each groups row needs id=selected/applicants")
            selected = int(_num(fields[0], "group selected"))
            applicants = int(_num(fields[1], "group applicants"))
            if selected < 0 or applicants <= 0 or selected > applicants:
                raise BriefError("group counts must be valid")
            rates.append((rid, Decimal(selected), Decimal(applicants)))
        best_id, best_n, best_den = max(rates, key=lambda item: item[1] / item[2])
        best = best_n / best_den
        out = ["groups: " + str(len(rows))]
        for rid, num, den in rates:
            out.append("rate_%s: %s" % (rid.lower(), _two(num / den * 100)))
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
        out.append("min_ratio: " + _four(min_ratio))
        out.append("flagged: " + (" ".join(flagged) if flagged else "none"))
        out.append("z_max: " + _two(z_max))
        out.append("verdict: " + ("ADVERSE" if flagged else "OK"))
        return out

    if task == "hr-eeo-selfid-decline-reconcile":
        _need(values, ("fallback",), "policy")
        if values["fallback"].strip().lower() != "observer":
            raise BriefError("the policy value needs fallback=observer")
        out = ["employees: " + str(len(rows))]
        observer = 0
        missing: list = []
        for rid, fields in rows:
            if len(fields) != 3:
                raise BriefError("each employees row needs id=self_eth/self_race/observer_eth")
            self_eth = int(_num(fields[0], "self ethnicity"))
            self_race = int(_num(fields[1], "self race"))
            observer_eth = int(_num(fields[2], "observer ethnicity"))
            for code in (self_eth, self_race, observer_eth):
                if not 0 <= code <= 7:
                    raise BriefError("a self id code must fit 0 to 7")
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

    if task == "hr-eeo1-component1-rollup":
        _need(values, ("year", "month"), "snapshot")
        year = int(_num(values["year"], "snapshot year"))
        month = int(_num(values["month"], "snapshot month"))
        if not 2000 <= year <= 2100 or not 1 <= month <= 12:
            raise BriefError("the snapshot year or month is out of range")
        jobs: dict = {}
        eths: set = set()
        columns: dict = {}
        cells: set = set()
        for rid, fields in rows:
            if len(fields) != 3:
                raise BriefError("each workers row needs id=job/eth/sex")
            job = int(_num(fields[0], "worker job"))
            eth = int(_num(fields[1], "worker eth"))
            sex = int(_num(fields[2], "worker sex"))
            if not 1 <= job <= 10 or not 1 <= eth <= 7 or sex not in (1, 2):
                raise BriefError("a worker code is outside the EEO-1 grid")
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

    if task == "hr-eeo1-multi-estab-tieout":
        _need(values, ("hq", "size"), "filer")
        size = int(_num(values["size"], "filer size"))
        if size <= 0:
            raise BriefError("the filer size must be positive")
        type4: list = []
        type6: list = []
        type8: list = []
        total = 0
        for rid, fields in rows:
            if len(fields) != 1:
                raise BriefError("each sites row needs id=employee_count")
            count = int(_num(fields[0], "site count"))
            if count < 0:
                raise BriefError("a site count must not be negative")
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

    if task == "hr-eeo1-soc-jobcat-map-audit":
        _need(values, ("cats",), "crosswalk")
        cats = int(_num(values["cats"], "crosswalk cats"))
        if cats != 10:
            raise BriefError("the crosswalk cats must equal 10")
        mismatch: list = []
        unmapped: list = []
        seen: set = set()
        dup: list = []
        mapped = 0
        for rid, fields in rows:
            if len(fields) != 2:
                raise BriefError("each jobs row needs id=soc/expected_cat")
            match = SOC_RE.match(fields[0].strip())
            if match is None:
                raise BriefError("a SOC code must look like 11-1021")
            soc = fields[0].strip()
            expected = int(_num(fields[1], "job expected cat"))
            if not 1 <= expected <= 10:
                raise BriefError("an expected job category must fit 1 to 10")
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

    if task == "hr-espp-15pct-lookback-deduct":
        _need(values, ("cap", "grant"), "espp")
        cap = _num(values["cap"], "espp cap")
        grant = _num(values["grant"], "espp grant")
        if cap <= 0 or grant <= 0:
            raise BriefError("the espp cap and grant price must be positive")
        cap_shares = (cap / grant).to_integral_value(rounding=ROUND_FLOOR)
        left = int(cap_shares)
        out = ["periods: " + str(len(rows)), "cap_shares: " + str(int(cap_shares))]
        refund = 0
        for rid, fields in rows:
            if len(fields) != 1:
                raise BriefError("each periods row needs id=shares")
            shares = int(_num(fields[0], "period shares"))
            if shares <= 0:
                raise BriefError("a period share count must be positive")
            buy = min(shares, left)
            left -= buy
            refund += shares - buy
            out.append("buy_%s: %d" % (rid.lower(), buy))
        refund_cents = (Decimal(refund) * grant * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        out.append("refund_shares: " + str(refund))
        out.append("refund_cents: " + _int(refund_cents))
        out.append("verdict: " + ("REFUND" if refund else "OK"))
        return out

    if task == "hr-eu-pay-gap-5pct-directive":
        _need(values, ("threshold",), "paygap")
        threshold = _num(values["threshold"], "paygap threshold")
        if threshold <= 0:
            raise BriefError("the paygap threshold must be positive")
        sexes = {"M": [], "F": []}
        depts: dict = {}
        for rid, fields in rows:
            if len(fields) != 3:
                raise BriefError("each roster row needs id=pay/sex/dept")
            pay = _num(fields[0], "roster pay")
            sex = fields[1].strip().upper()
            dept = fields[2].strip().upper()
            if pay <= 0 or sex not in sexes or not dept:
                raise BriefError("a roster row needs positive pay, sex M or F, and a dept")
            sexes[sex].append(pay)
            depts.setdefault(dept, {"M": [], "F": []})[sex].append(pay)
        if not sexes["M"] or not sexes["F"]:
            raise BriefError("the roster needs both sexes")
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
            base = sum(male, Decimal("0")) / len(male)
            gap = (base - sum(female, Decimal("0")) / len(female)) / base * 100
            if abs(gap) >= threshold:
                flagged.append(dept)
        bad = bool(flagged) or abs(mean_gap) >= threshold or abs(median_gap) >= threshold
        return ["roster: " + str(len(rows)), "mean_gap: " + _two(mean_gap),
                "median_gap: " + _two(median_gap),
                "flagged: " + (" ".join(flagged) if flagged else "none"),
                "verdict: " + ("GAP" if bad else "OK")]

    if task == "hr-everify-tnc-clock-tracker":
        _need(values, ("create", "tnc"), "clock")
        create_limit = int(_num(values["create"], "clock create"))
        tnc_limit = int(_num(values["tnc"], "clock tnc"))
        if create_limit <= 0 or tnc_limit <= 0:
            raise BriefError("the clock limits must be positive")
        holidays = _holidays(values.get("holidays", "none"))
        out = ["cases: " + str(len(rows))]
        late: list = []
        open_ids: list = []
        for rid, fields in rows:
            if len(fields) != 4:
                raise BriefError("each cases row needs id=hire/created/notice/response")
            hire = _date(fields[0], "hire")
            created = _date(fields[1], "created")
            notice_raw = fields[2].strip().lower()
            response_raw = fields[3].strip().lower()
            days = _biz_after(hire, created, holidays)
            out.append("create_%s: %d" % (rid.lower(), days))
            if days > create_limit:
                late.append(rid)
            if notice_raw in ("none", "no", "-"):
                out.append("tnc_%s: n/a" % rid.lower())
                continue
            notice = _date(notice_raw, "tnc notice")
            due = _biz_add(notice, tnc_limit, holidays)
            out.append("tnc_%s: %s" % (rid.lower(), due.isoformat()))
            if response_raw in ("none", "no", "-"):
                open_ids.append(rid)
                continue
            response = _date(response_raw, "tnc response")
            if response > due:
                late.append(rid)
        out.append("late: " + (" ".join(late) if late else "none"))
        out.append("open: " + (" ".join(open_ids) if open_ids else "none"))
        out.append("verdict: " + ("FAIL" if late else ("REVIEW" if open_ids else "PASS")))
        return out

    if task == "hr-fair-chance-individual-assess":
        _need(values, ("wait", "factors"), "review")
        wait = int(_num(values["wait"], "review wait"))
        factors = int(_num(values["factors"], "review factors"))
        if wait <= 0 or factors <= 0:
            raise BriefError("the review wait and factors must be positive")
        out = ["packets: " + str(len(rows))]
        window_ok = 0
        factor_ok = 0
        flagged: list = []
        for rid, fields in rows:
            if len(fields) != 5:
                raise BriefError("each packets row needs id=notice/response/f1/f2/f3")
            notice = _date(fields[0], "packet notice")
            response = _date(fields[1], "packet response")
            marks = [int(_num(item, "packet factor")) for item in fields[2:]]
            if any(mark not in (0, 1) for mark in marks):
                raise BriefError("a packet factor must be 0 or 1")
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

    if task == "hr-fcra-disclosure-form-lint":
        _need(values, ("banned",), "lint")
        banned = {item.strip().lower() for item in values["banned"].split(",") if item.strip()}
        if not banned:
            raise BriefError("the lint banned words must list at least one word")
        out = ["clauses: " + str(len(rows))]
        hits: list = []
        for rid, fields in rows:
            if len(fields) != 1:
                raise BriefError("each clauses row needs id=clause_text")
            words = {word.strip(".,;:").lower() for word in fields[0].split()}
            if words & banned:
                hits.append(rid)
        out.append("banned: " + (" ".join(hits) if hits else "none"))
        out.append("clean: " + str(len(rows) - len(hits)))
        out.append("verdict: " + ("FAIL" if hits else "PASS"))
        return out

    if task == "hr-fcra-pre-adverse-waiting":
        _need(values, ("days",), "wait")
        days = int(_num(values["days"], "wait days"))
        if days <= 0:
            raise BriefError("the wait days must be positive")
        out = ["candidates: " + str(len(rows))]
        short: list = []
        for rid, fields in rows:
            if len(fields) != 2:
                raise BriefError("each candidates row needs id=pre/final")
            pre = _date(fields[0], "pre adverse")
            final = _date(fields[1], "final adverse")
            waited = _biz_after(pre, final, set())
            out.append("wait_%s: %d" % (rid.lower(), waited))
            if waited < days:
                short.append(rid)
        out.append("short: " + (" ".join(short) if short else "none"))
        out.append("verdict: " + ("FAIL" if short else "PASS"))
        return out

    if task == "hr-flsa-public-207k-police-fire":
        _need(values, ("days", "hours", "rate"), "cycle")
        days = int(_num(values["days"], "cycle days"))
        threshold = _num(values["hours"], "cycle hours")
        rate = _num(values["rate"], "cycle rate")
        if days <= 0 or days % 7 or threshold <= 0 or rate <= 0:
            raise BriefError("the cycle needs whole weeks, positive hours and rate")
        weeks = days // 7
        out = ["officers: " + str(len(rows))]
        total_ot = Decimal("0")
        for rid, fields in rows:
            if len(fields) != weeks:
                raise BriefError("each shifts row needs one hours value per week")
            total = sum((_num(item, "shift hours") for item in fields), Decimal("0"))
            if any(_num(item, "shift hours") < 0 for item in fields):
                raise BriefError("shift hours must not be negative")
            ot = max(Decimal("0"), total - threshold)
            total_ot += ot
            out.append("hours_%s: %s" % (rid.lower(), _text(total)))
            out.append("ot_%s: %s" % (rid.lower(), _text(ot)))
        out.append("ot_cents: " + _int(total_ot * rate * Decimal("1.5") * 100))
        out.append("verdict: " + ("OT" if total_ot > 0 else "NONE"))
        return out

    if task == "hr-flsa-public-207o-comp-time":
        _need(values, ("cap", "rate", "safety"), "comp")
        cap = int(_num(values["cap"], "comp cap"))
        rate = _num(values["rate"], "comp rate")
        safety = values["safety"].strip().lower()
        if safety not in ("yes", "no") or rate <= 0:
            raise BriefError("the comp value needs safety=yes or no and a positive rate")
        limit = 480 if safety == "yes" else 240
        if cap != limit:
            raise BriefError("the comp cap must be %d for this safety setting" % limit)
        out = ["employees: " + str(len(rows))]
        cash_hours = Decimal("0")
        for rid, fields in rows:
            if len(fields) != 2:
                raise BriefError("each banked row needs id=ot_hours/bank_hours")
            ot = _num(fields[0], "banked ot")
            bank = _num(fields[1], "banked hours")
            if ot < 0 or bank < 0:
                raise BriefError("comp hours must not be negative")
            add = ot * Decimal("1.5")
            after = bank + add
            kept = min(Decimal(limit), after)
            cash_hours += after - kept
            out.append("add_%s: %s" % (rid.lower(), _text(add)))
            out.append("bank_%s: %s" % (rid.lower(), _text(kept)))
        out.append("cash_hours: " + _text(cash_hours))
        out.append("cash_cents: " + _int(cash_hours * rate * Decimal("1.5") * 100))
        out.append("verdict: " + ("CASH" if cash_hours > 0 else "NONE"))
        return out

    raise BriefError("the brief task is not supported")


def expected_rows(brief: dict) -> list:
    return ["entity: " + brief["entity"], "date: " + brief["date"]] + solve(brief)


def _parse_candidate(text: str) -> tuple:
    raw = (text or "").strip()
    if not raw:
        raise BriefError("the reply is empty")
    try:
        data = json.loads(raw)
    except ValueError:
        raise BriefError("the reply is not valid JSON")
    if not isinstance(data, dict):
        raise BriefError("the reply must be one JSON object")
    keys = frozenset(data)
    if keys not in (CARD_KEYS, RENDERED_KEYS):
        raise BriefError("the reply needs task_id and lines, plus proof only when rendered")
    task_id = data.get("task_id")
    if not isinstance(task_id, str) or task_id not in CUES:
        raise BriefError("task_id is not one of the twenty skill ids")
    lines = data.get("lines")
    if not isinstance(lines, list) or not all(isinstance(row, str) for row in lines):
        raise BriefError("lines must be an array of strings")
    if not 2 <= len(lines) <= MAX_LINES:
        raise BriefError("lines must hold between two and %d rows" % MAX_LINES)
    if any(not row.strip() for row in lines):
        raise BriefError("lines must not hold an empty row")
    if PLACEHOLDER_RE.search("\n".join(lines)):
        raise BriefError("never keep an angle-bracket placeholder")
    proof = data.get("proof")
    if proof is not None and not isinstance(proof, str):
        raise BriefError("proof must be a string")
    return task_id, lines, proof


def _label_of(text: str) -> str:
    for sep in (":", "="):
        if sep in text:
            return text.partition(sep)[0].strip().lower()
    return ""


def check_runtime(input_text: str, output: str) -> list:
    try:
        brief = parse_brief(input_text)
    except BriefError as exc:
        return ["FIX: the brief cannot be read: %s." % exc]
    try:
        task_id, lines, proof = _parse_candidate(output)
    except BriefError as exc:
        return ["FIX: %s." % exc]
    if task_id != brief["task"]:
        return ["FIX: task_id must be the id the skill table lists for this brief cue."]
    if proof is not None:
        try:
            want = expected_rows(brief)
        except BriefError as exc:
            return ["FIX: the brief cannot be solved: %s." % exc]
        if len(lines) != len(want):
            return ["FIX: lines must hold the rows this brief needs, in order."]
        fixes: list = []
        for index, (want_row, got_row) in enumerate(zip(want, lines)):
            if got_row == want_row:
                continue
            if _label_of(got_row) != _label_of(want_row):
                fixes.append("FIX: lines[%d] must be the %s row." % (index, _label_of(want_row)))
            else:
                fixes.append("FIX: lines[%d] has the wrong value for %s." % (index, _label_of(want_row)))
        if fixes:
            return fixes
        if proof != digest(task_id, lines):
            return ["FIX: proof must be the digest of these lines and this task_id."]
        return []
    want_texts = brief["texts"]
    if len(lines) != len(want_texts):
        return ["FIX: lines must hold the brief lines, in order."]
    for index, (want_row, got_row) in enumerate(zip(want_texts, lines)):
        got = _strip_bullet(got_row)
        if got != want_row:
            if _label_of(got) != _label_of(want_row):
                return ["FIX: lines[%d] must be the %s row." % (index, _label_of(want_row))]
            return ["FIX: lines[%d] must copy the brief line word for word." % index]
    for row in lines:
        got = _strip_bullet(row)
        match = ENTITY_RE.match(got)
        if match is None:
            continue
        name = ENTITY_LABEL_RE.sub("", match.group(1).strip()).strip()
        if name != brief["entity"] or match.group(2) != brief["date"]:
            return ["FIX: lines must carry this brief's entity and date."]
    return []


# ----------------------------------------------------------------- grade
def _fail(message: str) -> list:
    return ["FAIL: " + message]


def _exact(got: dict, want: dict, fields: tuple) -> list:
    issues: list = []
    for name in fields:
        if name not in got:
            issues.append("FAIL: the %s row is missing." % name)
        elif got[name] != want[name]:
            issues.append("FAIL: the %s row has the wrong value." % name)
    return issues


def _by_label(rows: list) -> dict:
    return {_label_of(row): row.partition(":")[2].strip() for row in rows}


def _dec(rows: dict, name: str):
    raw = rows.get(name)
    if raw is None:
        return None
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def _count(rows: dict, name: str) -> int:
    value = _dec(rows, name)
    return -1 if value is None else int(value)


def _grade_arrears(got, want, brief):
    total_name = "total_cents"
    issues = _exact(got, want, ("checks", total_name, "remaining_cents", "checks_used", "verdict"))
    if issues:
        return issues
    params = brief["values"]
    total = (_num(params["total"], "total") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    pct = _num(params["pct"], "pct")
    paid = Decimal("0")
    for rid, fields in brief["records"]:
        cap = (_num(fields[0], "net") * 100 * pct / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        pay = _dec(got, "pay_" + rid.lower())
        if pay is None or pay < 0 or pay > cap:
            return _fail("each pay row must sit within its per-check recovery cap.")
        paid += pay
    if paid != _dec(got, total_name):
        return _fail("total_cents must equal the sum of the pay rows.")
    if paid + _dec(got, "remaining_cents") != total:
        return _fail("pay rows plus remaining_cents must equal the arrears total.")
    if (got["verdict"] == "CLEARED") != (_dec(got, "remaining_cents") == 0):
        return _fail("verdict must follow the remaining arrears.")
    return []


def _grade_commuter(got, want, brief):
    issues = _exact(got, want, ("staff", "pretax_cents", "excess_cents", "over_ids", "verdict"))
    if issues:
        return issues
    elected = Decimal("0")
    for _, fields in brief["records"]:
        elected += (_num(fields[0], "transit") + _num(fields[1], "parking")) * 100
    if _dec(got, "pretax_cents") + _dec(got, "excess_cents") != elected:
        return _fail("pre-tax plus taxable excess must equal the elected amounts.")
    caps = brief["values"]
    cap_t = _num(caps["transit"], "transit") * 100
    cap_p = _num(caps["parking"], "parking") * 100
    over = []
    for rid, fields in brief["records"]:
        if _num(fields[0], "transit") * 100 > cap_t or _num(fields[1], "parking") * 100 > cap_p:
            over.append(rid)
    if got["over_ids"] != (" ".join(over) if over else "none"):
        return _fail("over_ids must list every account over a monthly cap.")
    return []


def _grade_loan(got, want, brief):
    issues = _exact(got, want, ("installments", "total_cents", "remaining_cents", "verdict"))
    if issues:
        return issues
    params = brief["values"]
    balance = (_num(params["balance"], "balance") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    minwage = _num(params["minwage"], "minwage")
    total = Decimal("0")
    for rid, fields in brief["records"]:
        hours, rate = _num(fields[0], "hours"), _num(fields[1], "rate")
        take = _dec(got, "take_" + rid.lower())
        if take is None or take < 0:
            return _fail("each take row must be zero or more.")
        if hours * rate * 100 - take < hours * minwage * 100:
            return _fail("no installment may push net pay below the wage floor.")
        total += take
    if total != _dec(got, "total_cents"):
        return _fail("total_cents must equal the sum of the take rows.")
    if total + _dec(got, "remaining_cents") != balance:
        return _fail("take rows plus remaining_cents must equal the loan balance.")
    return []


def _grade_dues(got, want, brief):
    issues = _exact(got, want, ("members", "total_cents", "active", "verdict"))
    if issues:
        return issues
    active = sum(1 for _, fields in brief["records"] if fields[1].strip().lower() == "active")
    if _count(got, "active") != active:
        return _fail("active must count the active checkoff members.")
    rows = sum((_dec(got, "dues_" + rid.lower()) or Decimal("0")) for rid, _ in brief["records"])
    if rows != _dec(got, "total_cents"):
        return _fail("total_cents must equal the sum of the dues rows.")
    return []


def _grade_deposit(got, want, brief):
    issues = _exact(got, want, ("accounts", "pct_sum", "verdict"))
    if issues:
        return issues
    pct_sum = 0
    checks_ok = True
    for _, fields in brief["records"]:
        routing = fields[0]
        digits = [int(ch) for ch in routing]
        checksum = (3 * (digits[0] + digits[3] + digits[6])
                    + 7 * (digits[1] + digits[4] + digits[7])
                    + 1 * (digits[2] + digits[5] + digits[8]))
        checks_ok = checks_ok and checksum % 10 == 0
        pct_sum += int(_num(fields[2], "pct"))
    if _count(got, "pct_sum") != pct_sum:
        return _fail("pct_sum must sum the account percentages.")
    if (got["verdict"] == "PASS") != (pct_sum == 100 and checks_ok):
        return _fail("verdict must follow the split sum and ABA checksums.")
    net = (_num(brief["values"]["total"], "total") * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    for rid, fields in brief["records"]:
        pct = int(_num(fields[2], "pct"))
        want_amt = (net * pct / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        if _dec(got, "amt_" + rid.lower()) != want_amt:
            return _fail("each account amount must follow its percentage split.")
    return []


def _grade_clearinghouse(got, want, brief):
    issues = _exact(got, want, ("drivers", "pre_ok", "annual_ok", "due_ids", "verdict"))
    if issues:
        return issues
    window = int(_num(brief["values"]["days"], "days"))
    today = _date(brief["date"], "brief")
    pre = annual = 0
    due = []
    for rid, fields in brief["records"]:
        first, full, yearly = (_date(fields[0], "first"), _date(fields[1], "full"), _date(fields[2], "annual"))
        pre += 1 if full <= first else 0
        fresh = 0 <= (today - yearly).days <= window
        annual += 1 if fresh else 0
        if not (full <= first and fresh):
            due.append(rid)
    if (_count(got, "pre_ok"), _count(got, "annual_ok")) != (pre, annual):
        return _fail("pre_ok and annual_ok must follow the query dates.")
    if got["due_ids"] != (" ".join(due) if due else "none"):
        return _fail("due_ids must list every driver missing a gate.")
    return []


def _grade_drug(got, want, brief):
    issues = _exact(got, want, ("donors", "within_sla", "pending", "protected", "verdict"))
    if issues:
        return issues
    hours = int(_num(brief["values"]["hours"], "hours"))
    states = {item.strip().upper() for item in brief["values"]["states"].split(",")}
    within = 0
    pending = []
    protected = []
    for rid, fields in brief["records"]:
        invited, collected = _date(fields[0], "invited"), _date(fields[1], "collected")
        lag = (collected - invited).days * 24
        within += 1 if 0 <= lag <= hours else 0
        if fields[2].strip().lower() in ("p", "pending"):
            pending.append(rid)
        if fields[3].strip().upper() in states:
            protected.append(rid)
    if _count(got, "within_sla") != within:
        return _fail("within_sla must count collections inside the window.")
    if got["pending"] != (" ".join(pending) if pending else "none"):
        return _fail("pending must list every donor still awaiting verification.")
    if got["protected"] != (" ".join(protected) if protected else "none"):
        return _fail("protected must list every donor in a protected state.")
    return []


def _grade_four_fifths(got, want, brief):
    names = ["groups"] + ["rate_" + rid.lower() for rid, _ in brief["records"]] + [
        "min_ratio", "flagged", "z_max", "verdict"]
    issues = _exact(got, want, tuple(names))
    if issues:
        return issues
    threshold = _num(brief["values"]["ratio"], "ratio")
    rated = []
    for rid, fields in brief["records"]:
        rated.append((rid, Decimal(int(_num(fields[0], "sel"))), Decimal(int(_num(fields[1], "app")))))
    best = max(item[1] / item[2] for item in rated)
    for rid, num, den in rated:
        if (num / den) / best < threshold:
            rate = _dec(got, "rate_" + rid.lower())
            if rate is None or rate != (num / den * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):
                return _fail("each rate row must be the group selection rate.")
    expected_flags = [rid for rid, num, den in rated if (num / den) / best < threshold and not (num / den == best)]
    if got["flagged"] != (" ".join(expected_flags) if expected_flags else "none"):
        return _fail("flagged must follow the four fifths ratio.")
    if not Decimal("0") <= _dec(got, "min_ratio") <= Decimal("1"):
        return _fail("min_ratio must sit between zero and one.")
    return []


def _grade_selfid(got, want, brief):
    names = ["employees"] + ["resolved_" + rid.lower() for rid, _ in brief["records"]] + [
        "observer_used", "missing", "verdict"]
    issues = _exact(got, want, tuple(names))
    if issues:
        return issues
    observer = 0
    missing = []
    for rid, fields in brief["records"]:
        self_eth = int(_num(fields[0], "self"))
        obs = int(_num(fields[2], "observer"))
        if not self_eth:
            observer += 1
        if not (self_eth or obs):
            missing.append(rid)
    if _count(got, "observer_used") != observer:
        return _fail("observer_used must count members without a self id.")
    if got["missing"] != (" ".join(missing) if missing else "none"):
        return _fail("missing must list every member with no ethnicity code.")
    if (got["verdict"] == "FAIL") != bool(missing):
        return _fail("verdict must follow the missing EEO-1 codes.")
    return []


def _grade_rollup(got, want, brief):
    issues = _exact(got, want, ("workers", "job_cats", "eth_cats", "cells", "total", "row_tie",
                                "col_tie", "verdict"))
    if issues:
        return issues
    if not (_dec(got, "row_tie") == _dec(got, "col_tie") == _dec(got, "total")):
        return _fail("row and column totals must both equal the worker count.")
    if _count(got, "cells") > _count(got, "workers"):
        return _fail("a nonzero cell count cannot exceed the worker count.")
    return []


def _grade_multi(got, want, brief):
    issues = _exact(got, want, ("sites", "type4", "type6", "type8", "total", "consolidated", "verdict"))
    if issues:
        return issues
    size = int(_num(brief["values"]["size"], "size"))
    total = sum(int(_num(fields[0], "count")) for _, fields in brief["records"])
    if _count(got, "total") != total or _count(got, "consolidated") != total:
        return _fail("consolidated must equal the sum of the site counts.")
    buckets = set()
    for name in ("type4", "type6", "type8"):
        buckets |= set() if got[name] == "none" else set(got[name].split())
    if buckets != {rid for rid, _ in brief["records"]}:
        return _fail("every site must land in exactly one establishment type.")
    return []


def _grade_soc(got, want, brief):
    issues = _exact(got, want, ("jobs", "mapped", "mismatch", "dup", "unmapped", "verdict"))
    if issues:
        return issues
    if (got["verdict"] == "PASS") != (got["mismatch"] == got["dup"] == got["unmapped"] == "none"):
        return _fail("verdict must follow the mismatch, duplicate and unmapped rows.")
    if _count(got, "mapped") > _count(got, "jobs"):
        return _fail("mapped cannot exceed the job count.")
    return []


def _grade_espp(got, want, brief):
    names = ["periods", "cap_shares"] + ["buy_" + rid.lower() for rid, _ in brief["records"]] + [
        "refund_shares", "refund_cents", "verdict"]
    issues = _exact(got, want, tuple(names))
    if issues:
        return issues
    shares = sum(int(_num(fields[0], "shares")) for _, fields in brief["records"])
    bought = sum((_dec(got, "buy_" + rid.lower()) or Decimal("0")) for rid, _ in brief["records"])
    if bought + _count(got, "refund_shares") != shares:
        return _fail("bought shares plus refunded shares must equal the bought total.")
    grant = _num(brief["values"]["grant"], "grant")
    if _dec(got, "refund_cents") != (_count(got, "refund_shares") * grant * 100).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP):
        return _fail("refund_cents must price the refunded shares at the grant price.")
    if bought > _dec(got, "cap_shares"):
        return _fail("bought shares cannot exceed the section 423 cap.")
    return []


def _grade_paygap(got, want, brief):
    issues = _exact(got, want, ("roster", "mean_gap", "median_gap", "flagged", "verdict"))
    if issues:
        return issues
    order = {"M": [], "F": []}
    depts: dict = {}
    for _, fields in brief["records"]:
        pay = _num(fields[0], "pay")
        sex = fields[1].strip().upper()
        order[sex].append(pay)
        depts.setdefault(fields[2].strip().upper(), {"M": [], "F": []})[sex].append(pay)
    mean_m = sum(order["M"], Decimal("0")) / len(order["M"])
    mean_f = sum(order["F"], Decimal("0")) / len(order["F"])
    gap = ((mean_m - mean_f) / mean_m * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if _dec(got, "mean_gap") != gap:
        return _fail("mean_gap must follow the male and female mean pay.")
    threshold = _num(brief["values"]["threshold"], "threshold")
    flagged = []
    for dept in sorted(depts):
        male, female = depts[dept]["M"], depts[dept]["F"]
        if male and female:
            base = sum(male, Decimal("0")) / len(male)
            dept_gap = (base - sum(female, Decimal("0")) / len(female)) / base * 100
            if abs(dept_gap) >= threshold:
                flagged.append(dept)
    if got["flagged"] != (" ".join(flagged) if flagged else "none"):
        return _fail("flagged must follow the category gaps.")
    if (got["verdict"] == "GAP") != bool(flagged):
        return _fail("verdict must follow the flagged categories.")
    return []


def _grade_everify(got, want, brief):
    names = ["cases"]
    for rid, _ in brief["records"]:
        names += ["create_" + rid.lower(), "tnc_" + rid.lower()]
    names += ["late", "open", "verdict"]
    issues = _exact(got, want, tuple(names))
    if issues:
        return issues
    holidays = _holidays(brief["values"].get("holidays", "none"))
    for rid, fields in brief["records"]:
        hire, created = _date(fields[0], "hire"), _date(fields[1], "created")
        if _count(got, "create_" + rid.lower()) != _biz_after(hire, created, holidays):
            return _fail("each create row must count federal workdays after hire.")
        if fields[2].strip().lower() not in ("none", "no", "-"):
            due = _biz_add(_date(fields[2], "notice"), int(_num(brief["values"]["tnc"], "tnc")), holidays)
            if got["tnc_" + rid.lower()] != due.isoformat():
                return _fail("each TNC row must be the eight workday due date.")
    return []


def _grade_fair(got, want, brief):
    issues = _exact(got, want, ("packets", "window_ok", "factor_ok", "flagged", "verdict"))
    if issues:
        return issues
    wait = int(_num(brief["values"]["wait"], "wait"))
    factors_needed = int(_num(brief["values"]["factors"], "factors"))
    window = 0
    factors = 0
    for _, fields in brief["records"]:
        notice, response = _date(fields[0], "notice"), _date(fields[1], "response")
        window += 1 if _biz_after(notice, response, set()) <= wait else 0
        factors += 1 if sum(int(_num(item, "factor")) for item in fields[2:]) >= factors_needed else 0
    if _count(got, "window_ok") != window:
        return _fail("window_ok must count responses inside the business day window.")
    if _count(got, "factor_ok") != factors:
        return _fail("factor_ok must count packets with every job nexus factor.")
    if _count(got, "factor_ok") > _count(got, "packets"):
        return _fail("factor_ok cannot exceed the packet count.")
    if (got["verdict"] == "REVIEW") != (got["flagged"] != "none"):
        return _fail("verdict must follow the flagged packets.")
    return []


def _grade_fcra(got, want, brief):
    issues = _exact(got, want, ("clauses", "banned", "clean", "verdict"))
    if issues:
        return issues
    banned = {item.strip().lower() for item in brief["values"]["banned"].split(",")}
    hits = []
    for rid, fields in brief["records"]:
        words = {word.strip(".,;:").lower() for word in fields[0].split()}
        if words & banned:
            hits.append(rid)
    if got["banned"] != (" ".join(hits) if hits else "none"):
        return _fail("banned must list every clause with a banned word.")
    if _count(got, "clean") != _count(got, "clauses") - len(hits):
        return _fail("clean must be the clause count minus the banned clauses.")
    if (got["verdict"] == "FAIL") != bool(hits):
        return _fail("verdict must follow the banned clauses.")
    return []


def _grade_preadverse(got, want, brief):
    names = ["candidates"] + ["wait_" + rid.lower() for rid, _ in brief["records"]] + ["short", "verdict"]
    issues = _exact(got, want, tuple(names))
    if issues:
        return issues
    days = int(_num(brief["values"]["days"], "days"))
    short = []
    for rid, fields in brief["records"]:
        pre, final = _date(fields[0], "pre"), _date(fields[1], "final")
        waited = _biz_after(pre, final, set())
        if _count(got, "wait_" + rid.lower()) != waited:
            return _fail("each wait row must count business days between the notices.")
        if waited < days:
            short.append(rid)
    if got["short"] != (" ".join(short) if short else "none"):
        return _fail("short must list every candidate inside the wait gate.")
    if (got["verdict"] == "FAIL") != bool(short):
        return _fail("verdict must follow the short waits.")
    return []


def _grade_207k(got, want, brief):
    names = ["officers"]
    for rid, _ in brief["records"]:
        names += ["hours_" + rid.lower(), "ot_" + rid.lower()]
    names += ["ot_cents", "verdict"]
    issues = _exact(got, want, tuple(names))
    if issues:
        return issues
    threshold = _num(brief["values"]["hours"], "hours")
    rate = _num(brief["values"]["rate"], "rate")
    total_ot = Decimal("0")
    for rid, fields in brief["records"]:
        hours = sum((_num(item, "shift") for item in fields), Decimal("0"))
        ot = max(Decimal("0"), hours - threshold)
        total_ot += ot
        if _dec(got, "hours_" + rid.lower()) != hours or _dec(got, "ot_" + rid.lower()) != ot:
            return _fail("each cycle must use the 207(k) hour threshold.")
    if _dec(got, "ot_cents") != (total_ot * rate * Decimal("1.5") * 100).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP):
        return _fail("ot_cents must price cycle overtime at one and a half times.")
    return []


def _grade_207o(got, want, brief):
    names = ["employees"]
    for rid, _ in brief["records"]:
        names += ["add_" + rid.lower(), "bank_" + rid.lower()]
    names += ["cash_hours", "cash_cents", "verdict"]
    issues = _exact(got, want, tuple(names))
    if issues:
        return issues
    cap = Decimal(int(_num(brief["values"]["cap"], "cap")))
    rate = _num(brief["values"]["rate"], "rate")
    cash = Decimal("0")
    for rid, fields in brief["records"]:
        ot, bank = _num(fields[0], "ot"), _num(fields[1], "bank")
        add = ot * Decimal("1.5")
        after = bank + add
        cash += after - min(cap, after)
        if _dec(got, "bank_" + rid.lower()) > cap:
            return _fail("no bank row may exceed the statutory comp time cap.")
        if _dec(got, "add_" + rid.lower()) != add:
            return _fail("each add row must accrue overtime at one and a half times.")
    if _dec(got, "cash_hours") != cash:
        return _fail("cash_hours must be the comp time above the cap.")
    if _dec(got, "cash_cents") != (cash * rate * Decimal("1.5") * 100).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP):
        return _fail("cash_cents must pay the excess hours at one and a half times.")
    return []


GRADERS = {
    "hr-deduct-arrears-recovery-cap": _grade_arrears,
    "hr-deduct-commuter-132f-cap": _grade_commuter,
    "hr-deduct-emp-loan-minwage": _grade_loan,
    "hr-deduct-union-dues-checkoff": _grade_dues,
    "hr-direct-deposit-aba-split": _grade_deposit,
    "hr-dot-clearinghouse-query-log": _grade_clearinghouse,
    "hr-drug-screen-chain-sla": _grade_drug,
    "hr-eeo-four-fifths-adverse-impact": _grade_four_fifths,
    "hr-eeo-selfid-decline-reconcile": _grade_selfid,
    "hr-eeo1-component1-rollup": _grade_rollup,
    "hr-eeo1-multi-estab-tieout": _grade_multi,
    "hr-eeo1-soc-jobcat-map-audit": _grade_soc,
    "hr-espp-15pct-lookback-deduct": _grade_espp,
    "hr-eu-pay-gap-5pct-directive": _grade_paygap,
    "hr-everify-tnc-clock-tracker": _grade_everify,
    "hr-fair-chance-individual-assess": _grade_fair,
    "hr-fcra-disclosure-form-lint": _grade_fcra,
    "hr-fcra-pre-adverse-waiting": _grade_preadverse,
    "hr-flsa-public-207k-police-fire": _grade_207k,
    "hr-flsa-public-207o-comp-time": _grade_207o,
}


def check_grade(case: dict, output: str) -> list:
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    try:
        brief = parse_brief(str(case.get("input", "")))
        want = expected_rows(brief)
        task_id, lines, _ = _parse_candidate(output)
    except BriefError as exc:
        return _fail("the case cannot be read: %s." % exc)
    expected = case.get("expected")
    if not isinstance(expected, dict) or expected.get("task_id") != task_id:
        return _fail("task_id does not match the expected card.")
    if expected.get("lines") != want:
        return _fail("the stored expectation drifts from the recomputed answer.")
    if expected.get("proof") != digest(task_id, want):
        return _fail("the stored expectation carries a stale proof.")
    if lines != want:
        return _fail("the answer rows drift from the recomputed answer.")
    return GRADERS[task_id](_by_label(lines), _by_label(want), brief)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"], help="Alias for the positional phase")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if phase is None:
        parser.error("give runtime or grade, as the positional phase or with --mode")
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print("FIX: the checker could not read the brief or the output file.")
        return 1
    try:
        issues = check_runtime(str(case.get("input", "")), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: the checker could not evaluate this card.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
