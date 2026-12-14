#!/usr/bin/env python3
"""Two-layer checker for the twenty FLSA payroll cards.

Runtime reads only the brief and recomputes the result; grade adds a dedicated per-task
comparison. Standard library only, read-only.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

# === SHARED-CORE-START ===
TASK_IDS = (
    "hr-flsa-ak-co-daily-overtime",
    "hr-flsa-belo-contract-audit",
    "hr-flsa-bilingual-diff-ot-math",
    "hr-flsa-bonus-discretion-audit",
    "hr-flsa-ca-daily-7thday-dt",
    "hr-flsa-callback-min-vs-actual",
    "hr-flsa-comm-outside-sales-log",
    "hr-flsa-comm-weekly-ot-trueup",
    "hr-flsa-dual-rate-weighted-ot",
    "hr-flsa-exempt-docking-audit",
    "hr-flsa-fww-halftime-floor",
    "hr-flsa-hazard-stipend-ot-roll",
    "hr-flsa-livein-domestic-rules",
    "hr-flsa-min-wage-submin-deduct",
    "hr-flsa-minor-hours-cap-audit",
    "hr-flsa-no-pyramiding-check",
    "hr-flsa-nonworked-pto-ot-exclude",
    "hr-flsa-nv-daily-overtime-tier",
    "hr-flsa-piece-rate-ab1513",
    "hr-flsa-prepay-overtime-plan",
)

CUE = {
    "hr-flsa-ak-co-daily-overtime": "Alaska Colorado daily overtime",
    "hr-flsa-belo-contract-audit": "Belo irregular hours guarantee",
    "hr-flsa-bilingual-diff-ot-math": "Bilingual differential overtime math",
    "hr-flsa-bonus-discretion-audit": "Bonus code FLSA audit",
    "hr-flsa-ca-daily-7thday-dt": "California seventh day double time",
    "hr-flsa-callback-min-vs-actual": "Call back minimum versus actual",
    "hr-flsa-comm-outside-sales-log": "Outside sales field log",
    "hr-flsa-comm-weekly-ot-trueup": "Commission weekly overtime true up",
    "hr-flsa-dual-rate-weighted-ot": "Dual rate weighted overtime",
    "hr-flsa-exempt-docking-audit": "Exempt salary docking audit",
    "hr-flsa-fww-halftime-floor": "Fluctuating workweek half time",
    "hr-flsa-hazard-stipend-ot-roll": "Hazard stipend overtime roll",
    "hr-flsa-livein-domestic-rules": "Live in caregiver overtime",
    "hr-flsa-min-wage-submin-deduct": "Deduction minimum wage floor",
    "hr-flsa-minor-hours-cap-audit": "Minor hours cap audit",
    "hr-flsa-no-pyramiding-check": "No pyramid overtime audit",
    "hr-flsa-nonworked-pto-ot-exclude": "PTO overtime exclusion check",
    "hr-flsa-nv-daily-overtime-tier": "Nevada daily overtime tier",
    "hr-flsa-piece-rate-ab1513": "Piece rate AB 1513 paystub",
    "hr-flsa-prepay-overtime-plan": "Prepaid overtime credit ledger",
}

PARAM_KEY = {
    "hr-flsa-ak-co-daily-overtime": "DailyOT",
    "hr-flsa-belo-contract-audit": "BeloPlan",
    "hr-flsa-bilingual-diff-ot-math": "Bilingual",
    "hr-flsa-bonus-discretion-audit": "BonusAudit",
    "hr-flsa-ca-daily-7thday-dt": "CAWeek",
    "hr-flsa-callback-min-vs-actual": "Callback",
    "hr-flsa-comm-outside-sales-log": "OutsideSales",
    "hr-flsa-comm-weekly-ot-trueup": "Commission",
    "hr-flsa-dual-rate-weighted-ot": "DualRate",
    "hr-flsa-exempt-docking-audit": "Docking",
    "hr-flsa-fww-halftime-floor": "FWW",
    "hr-flsa-hazard-stipend-ot-roll": "Stipend",
    "hr-flsa-livein-domestic-rules": "LiveIn",
    "hr-flsa-min-wage-submin-deduct": "Deductions",
    "hr-flsa-minor-hours-cap-audit": "MinorCaps",
    "hr-flsa-no-pyramiding-check": "AntiPyramid",
    "hr-flsa-nonworked-pto-ot-exclude": "PTO",
    "hr-flsa-nv-daily-overtime-tier": "Nevada",
    "hr-flsa-piece-rate-ab1513": "PieceRate",
    "hr-flsa-prepay-overtime-plan": "Prepay",
}

RECORDS_KEY = {
    "hr-flsa-ak-co-daily-overtime": "ShiftRows",
    "hr-flsa-belo-contract-audit": "WeekRows",
    "hr-flsa-bilingual-diff-ot-math": "RoleRows",
    "hr-flsa-bonus-discretion-audit": "BonusRows",
    "hr-flsa-ca-daily-7thday-dt": "EmployeeRows",
    "hr-flsa-callback-min-vs-actual": "CallRows",
    "hr-flsa-comm-outside-sales-log": "RepRows",
    "hr-flsa-comm-weekly-ot-trueup": "PayweekRows",
    "hr-flsa-dual-rate-weighted-ot": "JobRows",
    "hr-flsa-exempt-docking-audit": "DockRows",
    "hr-flsa-fww-halftime-floor": "FwwRows",
    "hr-flsa-hazard-stipend-ot-roll": "AddonRows",
    "hr-flsa-livein-domestic-rules": "CareRows",
    "hr-flsa-min-wage-submin-deduct": "DeductRows",
    "hr-flsa-minor-hours-cap-audit": "YouthRows",
    "hr-flsa-no-pyramiding-check": "DayRows",
    "hr-flsa-nonworked-pto-ot-exclude": "HourRows",
    "hr-flsa-nv-daily-overtime-tier": "NvRows",
    "hr-flsa-piece-rate-ab1513": "PieceRows",
    "hr-flsa-prepay-overtime-plan": "LedgerRows",
}

ZERO = Decimal(0)
ONE = Decimal(1)
HALF = Decimal("0.5")
CENT = Decimal("0.01")
TEN = Decimal(10)
FIFTEEN = Decimal("1.5")


class SkillError(Exception):
    """A card that cannot be rendered exactly."""


def _fail(message):
    raise SkillError(message)


def _norm_key(text):
    return re.sub(r"[^a-z0-9]+", "", str(text).casefold())


CUE_NORM = {_norm_key(cue): task_id for task_id, cue in CUE.items()}
PARAM_BY_KEY = {_norm_key(key): task_id for task_id, key in PARAM_KEY.items()}
RECORDS_BY_KEY = {_norm_key(key): task_id for task_id, key in RECORDS_KEY.items()}
TASK_SET = set(TASK_IDS)


def _clean(raw):
    line = str(raw).strip()
    for mark in ("- ", "* ", "+ ", "\u2022 "):
        while line.startswith(mark):
            line = line[len(mark):].strip()
    return line


def _dec(raw, label):
    if raw is None:
        _fail("missing " + label)
    match = re.search(r"-?\d+(?:\.\d+)?", str(raw).replace(",", ""))
    if match is None:
        _fail("bad " + label)
    return Decimal(match.group(0))


def _int(raw, label):
    return int(_dec(raw, label))


def _q(value, places=2):
    quant = Decimal(1).scaleb(-places)
    out = Decimal(value).quantize(quant, rounding=ROUND_HALF_UP)
    if out == 0:
        out = abs(out)
    return format(out, "f")


def _money(value):
    return _q(value, 2)


def _hrs(value):
    return _q(value, 2)


def _rate(value):
    return _q(value, 4)


def _pct(value):
    return _q(value, 2)


def _iso(raw):
    text = str(raw).strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        _fail("bad date")
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        _fail("bad date")


def _split_pairs(text):
    out = {}
    for part in str(text).split(";"):
        part = part.strip()
        if not part:
            continue
        marks = [i for i in (part.find(":"), part.find("=")) if i > 0]
        if not marks:
            _fail("each parameter must be key=value")
        cut = min(marks)
        out[_norm_key(part[:cut])] = part[cut + 1:].strip()
    if not out:
        _fail("the parameter line is empty")
    return out


def _parse_rows(text):
    rows = []
    for part in str(text).split(";"):
        part = part.strip()
        if not part:
            continue
        rows.append([field.strip() for field in part.split("|")])
    if len(rows) != 3:
        _fail("the records line must hold three rows")
    return rows


def _p(params, name):
    if name not in params:
        _fail("missing parameter " + name)
    return params[name]


def _f(row, index, label):
    if len(row) <= index:
        _fail("row is missing " + label)
    return row[index]


def _task_from_token(token):
    text = str(token).strip()
    if text in TASK_SET:
        return text
    return CUE_NORM.get(_norm_key(text))


def _after(line):
    marks = [i for i in (line.find(":"), line.find("=")) if i > 0]
    if not marks:
        return ""
    return line[min(marks) + 1:].strip()


def _brief(lines):
    task_token = None
    entity = ""
    as_of = ""
    param_text = None
    records_text = None
    param_name = None
    records_name = None
    for raw in lines:
        line = _clean(raw)
        if not line:
            continue
        if "<" in line or ">" in line:
            _fail("angle-bracket placeholders are not allowed")
        low = line.casefold()
        if low.startswith("task:") or low.startswith("task="):
            task_token = _after(line)
            continue
        if low.startswith("entity:") or low.startswith("entity="):
            rest = _after(line)
            if "|" in rest:
                left, right = rest.split("|", 1)
                entity = left.strip()
                right = right.strip()
                match = re.match(r"(?i)date\s*[:=]\s*(.+)$", right)
                as_of = match.group(1).strip() if match else right
            else:
                entity = rest
            continue
        if low.startswith("date:") or low.startswith("date="):
            as_of = _after(line)
            continue
        match = re.match(r"^([^:=|]{1,40})\s*[:=]\s*(.+)$", line)
        if match:
            key = _norm_key(match.group(1))
            value = match.group(2).strip()
            if key in PARAM_BY_KEY:
                if param_text is not None:
                    _fail("the brief has more than one parameter line")
                param_text = value
                param_name = PARAM_BY_KEY[key]
            elif key in RECORDS_BY_KEY:
                if records_text is not None:
                    _fail("the brief has more than one records line")
                records_text = value
                records_name = RECORDS_BY_KEY[key]
            continue
        if "|" in line and re.search(r"\d{4}-\d{2}-\d{2}\s*$", line):
            left, right = line.rsplit("|", 1)
            entity = left.strip()
            right = right.strip()
            match = re.match(r"(?i)date\s*[:=]\s*(.+)$", right)
            as_of = match.group(1).strip() if match else right
            continue
        if task_token is None:
            candidate = _task_from_token(line)
            if candidate is not None:
                task_token = candidate
    explicit = _task_from_token(task_token) if task_token else None
    owner = None
    if param_name is not None and records_name is not None and param_name == records_name:
        owner = param_name
    if explicit is not None and owner is not None and explicit != owner:
        _fail("set task_id to " + owner)
    task_id = explicit if explicit is not None else owner
    if task_id is None:
        if param_name is not None:
            task_id = param_name
        elif records_name is not None:
            task_id = records_name
    if task_id is None:
        _fail("the brief does not name a known task")
    if param_name is not None and param_name != task_id:
        _fail("set task_id to " + param_name)
    if records_name is not None and records_name != task_id:
        _fail("set task_id to " + records_name)
    if param_text is None:
        _fail("the brief is missing its parameter line")
    if records_text is None:
        _fail("the brief is missing its records line")
    if not entity.strip():
        _fail("the brief is missing its entity")
    return {
        "task_id": task_id,
        "entity": entity.strip(),
        "date": _iso(as_of),
        "params": _split_pairs(param_text),
        "rows": _parse_rows(records_text),
    }


def _sum(values):
    total = ZERO
    for value in values:
        total += value
    return total


def _solve_ak_co(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    staff = _int(_p(b["params"], "akstaff"), "ak_staff")
    weekly = _dec(b["params"].get("weekly", "40"), "weekly")
    co_daily = _dec(b["params"].get("codaily", "12"), "co_daily")
    rows = []
    total_hours = ZERO
    total_ot = ZERO
    total_premium = ZERO
    total_gross = ZERO
    for row in b["rows"]:
        state = _f(row, 0, "state").upper()
        name = _f(row, 1, "name")
        parts = _f(row, 2, "hours").split()
        if len(parts) != 3:
            _fail("each shift row needs three daily hours")
        hours = [_dec(part, "hours") for part in parts]
        worked = _sum(hours)
        if state == "AK":
            daily = _sum(max(ZERO, value - 8) for value in hours) if staff >= 4 else ZERO
        elif state == "CO":
            daily = _sum(max(ZERO, value - co_daily) for value in hours)
        else:
            _fail("state must be AK or CO")
        week_ot = max(ZERO, worked - weekly - daily)
        ot_hours = daily + week_ot
        premium = ot_hours * rate * HALF
        gross = worked * rate + premium
        rows.append({
            "state": state,
            "name": name,
            "hours": _hrs(worked),
            "daily_ot": _hrs(daily),
            "weekly_ot": _hrs(week_ot),
            "ot_hours": _hrs(ot_hours),
            "ot_pay": _money(premium),
            "gross": _money(gross),
        })
        total_hours += worked
        total_ot += ot_hours
        total_premium += premium
        total_gross += gross
    return {
        "rows": rows,
        "totals": {
            "hours": _hrs(total_hours),
            "ot_hours": _hrs(total_ot),
            "ot_pay": _money(total_premium),
            "gross": _money(total_gross),
            "ak_exempt": staff < 4,
        },
    }


def _solve_belo(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    guarantee = _dec(_p(b["params"], "guarantee"), "guarantee")
    cap = _dec(b["params"].get("cap", "60"), "cap")
    rows = []
    total_pay = ZERO
    for row in b["rows"]:
        week = _f(row, 0, "week")
        hours = _dec(_f(row, 1, "hours"), "hours")
        if hours <= 0:
            _fail("hours must be positive")
        if hours <= 40:
            reg = guarantee / hours
            ot_hours = ZERO
            pay = guarantee
        elif hours <= cap:
            reg = guarantee / hours
            ot_hours = hours - 40
            pay = guarantee + reg * ot_hours * HALF
        else:
            reg = guarantee / cap
            ot_hours = hours - 40
            pay = guarantee + reg * (cap - 40) * HALF + reg * (hours - cap) * FIFTEEN
        rows.append({
            "week": week,
            "hours": _hrs(hours),
            "regular_rate": _rate(reg),
            "ot_hours": _hrs(ot_hours),
            "pay": _money(pay),
        })
        total_pay += pay
    floor = rate * FIFTEEN * cap
    return {
        "rows": rows,
        "totals": {
            "min_guarantee": _money(floor),
            "guarantee_ok": guarantee >= floor,
            "cap": _hrs(cap),
            "total_pay": _money(total_pay),
        },
    }


def _solve_bilingual(b):
    base = _dec(_p(b["params"], "base"), "base")
    diff = _dec(_p(b["params"], "diff"), "diff")
    clinic = _dec(b["params"].get("clinic", "0"), "clinic")
    weekly = _dec(b["params"].get("weekly", "40"), "weekly")
    rates = {"REG": base, "BIL": base + diff, "CLIN": base + clinic}
    rows = []
    earnings = ZERO
    hours_total = ZERO
    for row in b["rows"]:
        role = _f(row, 0, "role").upper()
        hours = _dec(_f(row, 1, "hours"), "hours")
        if role not in rates:
            _fail("role must be REG, BIL or CLIN")
        pay = rates[role] * hours
        rows.append({"role": role, "hours": _hrs(hours), "rate": _rate(rates[role]), "earnings": _money(pay)})
        earnings += pay
        hours_total += hours
    if hours_total <= 0:
        _fail("hours must be positive")
    regular = earnings / hours_total
    ot_hours = max(ZERO, hours_total - weekly)
    premium = regular * ot_hours * HALF
    return {
        "rows": rows,
        "totals": {
            "hours": _hrs(hours_total),
            "earnings": _money(earnings),
            "regular_rate": _rate(regular),
            "ot_hours": _hrs(ot_hours),
            "ot_premium": _money(premium),
            "gross": _money(earnings + premium),
        },
    }


def _solve_bonus(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    hours = _dec(_p(b["params"], "hours"), "hours")
    weekly = _dec(b["params"].get("weekly", "40"), "weekly")
    nondiscretionary = {"ATT", "SAF", "KPI"}
    ot_hours = max(ZERO, hours - weekly)
    rows = []
    bonus_total = ZERO
    due_total = ZERO
    violations = 0
    for row in b["rows"]:
        code = _f(row, 0, "code").upper()
        amount = _dec(_f(row, 1, "amount"), "amount")
        recalc = _f(row, 2, "recalc").upper() == "Y"
        kind = "nondiscretionary" if code in nondiscretionary else "discretionary"
        adjustment = amount / hours * ot_hours * HALF if kind == "nondiscretionary" else ZERO
        violation = kind == "nondiscretionary" and not recalc
        rows.append({
            "code": code,
            "amount": _money(amount),
            "kind": kind,
            "recalc": recalc,
            "violation": violation,
            "ot_adjustment": _money(adjustment),
        })
        if kind == "nondiscretionary":
            bonus_total += amount
            if violation:
                due_total += adjustment
                violations += 1
    return {
        "rows": rows,
        "totals": {
            "nondiscretionary_bonus": _money(bonus_total),
            "ot_hours": _hrs(ot_hours),
            "recalc_due": _money(due_total),
            "violations": violations,
            "compliant": violations == 0,
        },
    }


def _solve_ca(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    daily = _dec(b["params"].get("daily", "8"), "daily")
    double = _dec(b["params"].get("double", "12"), "double")
    rows = []
    sums = {"regular": ZERO, "ot15": ZERO, "ot2": ZERO, "day7_15": ZERO, "day7_2": ZERO, "weekly_ot": ZERO, "gross": ZERO}
    for row in b["rows"]:
        name = _f(row, 1, "name")
        parts = _f(row, 2, "hours").split()
        if len(parts) != 7:
            _fail("each employee row needs seven daily hours")
        hours = [_dec(part, "hours") for part in parts]
        regular = _sum(min(value, daily) for value in hours[:6])
        ot15 = _sum(min(max(value - daily, ZERO), double - daily) for value in hours[:6])
        ot2 = _sum(max(value - double, ZERO) for value in hours[:6])
        day7 = hours[6]
        day7_15 = min(day7, daily)
        day7_2 = max(day7 - daily, ZERO)
        weekly = max(ZERO, regular - 40)
        gross = regular * rate + (ot15 + day7_15 + weekly) * FIFTEEN * rate + (ot2 + day7_2) * 2 * rate
        rows.append({
            "name": name,
            "regular": _hrs(regular),
            "ot15": _hrs(ot15),
            "ot2": _hrs(ot2),
            "day7_15": _hrs(day7_15),
            "day7_2": _hrs(day7_2),
            "weekly_ot": _hrs(weekly),
            "gross": _money(gross),
        })
        for key, value in (("regular", regular), ("ot15", ot15), ("ot2", ot2), ("day7_15", day7_15), ("day7_2", day7_2), ("weekly_ot", weekly), ("gross", gross)):
            sums[key] += value
    totals = {key: _hrs(value) if key != "gross" else _money(value) for key, value in sums.items()}
    return {"rows": rows, "totals": totals}


def _solve_callback(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    minimum = _dec(b["params"].get("min", "3"), "min")
    weekly = _dec(b["params"].get("weekly", "40"), "weekly")
    rows = []
    worked_total = ZERO
    unworked_total = ZERO
    unworked_pay = ZERO
    for row in b["rows"]:
        name = _f(row, 0, "name")
        worked = _dec(_f(row, 1, "worked"), "worked")
        guarantee = _dec(_f(row, 2, "guarantee"), "guarantee") if len(row) > 2 else minimum
        unworked = max(ZERO, guarantee - worked)
        pay = unworked * rate
        rows.append({
            "name": name,
            "worked": _hrs(worked),
            "unworked": _hrs(unworked),
            "unworked_pay": _money(pay),
        })
        worked_total += worked
        unworked_total += unworked
        unworked_pay += pay
    ot_hours = max(ZERO, worked_total - weekly)
    premium = rate * ot_hours * HALF
    return {
        "rows": rows,
        "totals": {
            "worked_hours": _hrs(worked_total),
            "unworked_hours": _hrs(unworked_total),
            "unworked_pay": _money(unworked_pay),
            "ot_hours": _hrs(ot_hours),
            "ot_premium": _money(premium),
            "gross": _money(worked_total * rate + unworked_pay + premium),
        },
    }


def _solve_outside(b):
    threshold = _dec(_p(b["params"], "threshold"), "threshold")
    rows = []
    at_risk = 0
    for row in b["rows"]:
        name = _f(row, 0, "name")
        field = _dec(_f(row, 1, "field"), "field")
        inside = _dec(_f(row, 2, "inside"), "inside")
        total = field + inside
        pct = field / total * 100 if total > 0 else ZERO
        risk = pct < threshold
        if risk:
            at_risk += 1
        rows.append({
            "name": name,
            "field": _hrs(field),
            "inside": _hrs(inside),
            "field_pct": _pct(pct),
            "risk": risk,
        })
    return {
        "rows": rows,
        "totals": {
            "reps": len(rows),
            "at_risk": at_risk,
            "threshold": _pct(threshold),
        },
    }


def _solve_commission(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    commission = _dec(_p(b["params"], "commission"), "commission")
    weeks = _int(_p(b["params"], "weeks"), "weeks")
    if weeks <= 0:
        _fail("weeks must be positive")
    allocation = commission / weeks
    rows = []
    true_up_total = ZERO
    ot_total = ZERO
    for row in b["rows"]:
        week = _f(row, 0, "week")
        hours = _dec(_f(row, 1, "hours"), "hours")
        if hours <= 0:
            _fail("hours must be positive")
        ot_hours = max(ZERO, hours - 40)
        true_up = allocation / hours * ot_hours * HALF
        rows.append({
            "week": week,
            "hours": _hrs(hours),
            "allocation": _money(allocation),
            "ot_hours": _hrs(ot_hours),
            "true_up": _money(true_up),
        })
        true_up_total += true_up
        ot_total += ot_hours
    return {
        "rows": rows,
        "totals": {
            "commission": _money(commission),
            "allocation": _money(allocation),
            "ot_hours": _hrs(ot_total),
            "true_up": _money(true_up_total),
            "base_rate": _rate(rate),
        },
    }


def _solve_dual(b):
    weekly = _dec(b["params"].get("weekly", "40"), "weekly")
    rows = []
    earnings = ZERO
    hours_total = ZERO
    for row in b["rows"]:
        code = _f(row, 0, "code").upper()
        rate = _dec(_f(row, 1, "rate"), "rate")
        hours = _dec(_f(row, 2, "hours"), "hours")
        pay = rate * hours
        rows.append({"code": code, "rate": _rate(rate), "hours": _hrs(hours), "earnings": _money(pay)})
        earnings += pay
        hours_total += hours
    if hours_total <= 0:
        _fail("hours must be positive")
    regular = earnings / hours_total
    ot_hours = max(ZERO, hours_total - weekly)
    premium = regular * ot_hours * HALF
    return {
        "rows": rows,
        "totals": {
            "earnings": _money(earnings),
            "hours": _hrs(hours_total),
            "regular_rate": _rate(regular),
            "ot_hours": _hrs(ot_hours),
            "ot_premium": _money(premium),
            "gross": _money(earnings + premium),
        },
    }


def _solve_docking(b):
    salary = _dec(_p(b["params"], "salary"), "salary")
    workdays = _dec(b["params"].get("workdays", "5"), "workdays")
    daily_salary = salary / workdays
    rows = []
    violations = 0
    impermissible = ZERO
    for row in b["rows"]:
        name = _f(row, 0, "name")
        kind = _f(row, 1, "kind").upper()
        days = _dec(_f(row, 2, "days"), "days")
        fmla = _f(row, 3, "fmla").upper() == "Y"
        violation = kind.startswith("PART") and not fmla
        amount = days * daily_salary
        if violation:
            violations += 1
            impermissible += amount
        rows.append({
            "name": name,
            "kind": kind,
            "days": _hrs(days),
            "fmla": fmla,
            "violation": violation,
            "deduction": _money(amount),
        })
    return {
        "rows": rows,
        "totals": {
            "violations": violations,
            "impermissible": _money(impermissible),
            "salary_basis_ok": violations == 0,
        },
    }


def _solve_fww(b):
    salary = _dec(_p(b["params"], "salary"), "salary")
    minwage = _dec(_p(b["params"], "minwage"), "minwage")
    weekly = _dec(b["params"].get("weekly", "40"), "weekly")
    rows = []
    floor_ok = True
    total_pay = ZERO
    for row in b["rows"]:
        week = _f(row, 0, "week")
        hours = _dec(_f(row, 1, "hours"), "hours")
        if hours <= 0:
            _fail("hours must be positive")
        regular = salary / hours
        ok = regular >= minwage
        floor_ok = floor_ok and ok
        ot_hours = max(ZERO, hours - weekly)
        premium = regular * ot_hours * HALF
        pay = salary + premium
        rows.append({
            "week": week,
            "hours": _hrs(hours),
            "regular_rate": _rate(regular),
            "floor_ok": ok,
            "ot_hours": _hrs(ot_hours),
            "ot_premium": _money(premium),
            "pay": _money(pay),
        })
        total_pay += pay
    return {
        "rows": rows,
        "totals": {
            "salary": _money(salary),
            "minwage": _money(minwage),
            "floor_ok": floor_ok,
            "total_pay": _money(total_pay),
        },
    }


def _solve_stipend(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    hours = _dec(_p(b["params"], "hours"), "hours")
    weekly = _dec(b["params"].get("weekly", "40"), "weekly")
    rows = []
    stipends = ZERO
    for row in b["rows"]:
        kind = _f(row, 0, "kind").upper()
        amount = _dec(_f(row, 1, "amount"), "amount")
        rows.append({"kind": kind, "amount": _money(amount)})
        stipends += amount
    base_pay = rate * hours
    straight = base_pay + stipends
    regular = straight / hours
    ot_hours = max(ZERO, hours - weekly)
    premium = regular * ot_hours * HALF
    return {
        "rows": rows,
        "totals": {
            "base_pay": _money(base_pay),
            "stipends": _money(stipends),
            "regular_rate": _rate(regular),
            "ot_hours": _hrs(ot_hours),
            "ot_premium": _money(premium),
            "gross": _money(straight + premium),
        },
    }


def _solve_livein(b):
    state = _p(b["params"], "state").upper()
    agency = _p(b["params"], "agency").upper() == "Y"
    rate = _dec(_p(b["params"], "rate"), "rate")
    if agency:
        label = "none"
        daily_limit = Decimal(8)
        weekly_limit = Decimal(40)
    elif state == "NY":
        label = "live_in_ny"
        daily_limit = None
        weekly_limit = Decimal(44)
    elif state == "CA":
        label = "live_in_ca"
        daily_limit = Decimal(9)
        weekly_limit = Decimal(45)
    else:
        _fail("state must be NY or CA")
    rows = []
    total = ZERO
    daily_ot = ZERO
    for row in b["rows"]:
        day = _f(row, 0, "day")
        hours = _dec(_f(row, 1, "hours"), "hours")
        over = max(ZERO, hours - daily_limit) if daily_limit is not None else ZERO
        rows.append({"day": day, "hours": _hrs(hours), "daily_ot": _hrs(over)})
        total += hours
        daily_ot += over
    weekly_ot = max(ZERO, total - daily_ot - weekly_limit)
    ot_hours = daily_ot + weekly_ot
    premium = rate * ot_hours * HALF
    return {
        "rows": rows,
        "totals": {
            "exemption": label,
            "agency_excluded": agency,
            "daily_limit": "none" if daily_limit is None else _hrs(daily_limit),
            "weekly_limit": _hrs(weekly_limit),
            "ot_hours": _hrs(ot_hours),
            "ot_premium": _money(premium),
        },
    }


def _solve_deductions(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    hours = _dec(_p(b["params"], "hours"), "hours")
    minwage = _dec(_p(b["params"], "minwage"), "minwage")
    weekly = _dec(b["params"].get("weekly", "40"), "weekly")
    rows = []
    deductions = ZERO
    for row in b["rows"]:
        kind = _f(row, 0, "kind")
        amount = _dec(_f(row, 1, "amount"), "amount")
        rows.append({"kind": kind, "amount": _money(amount)})
        deductions += amount
    gross = rate * hours
    net = gross - deductions
    effective = net / hours
    deficit = max(ZERO, minwage * hours - net)
    ot_hours = max(ZERO, hours - weekly)
    premium = rate * ot_hours * HALF
    return {
        "rows": rows,
        "totals": {
            "gross": _money(gross),
            "deductions": _money(deductions),
            "net": _money(net),
            "effective_rate": _rate(effective),
            "minimum_wage": _money(minwage),
            "floor_ok": effective >= minwage,
            "deficit": _money(deficit),
            "ot_premium": _money(premium),
        },
    }


def _clock_minutes(text):
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", text.strip())
    if match is None:
        _fail("bad shift time")
    hour = int(match.group(1))
    minute = int(match.group(2))
    if hour > 24 or minute > 59:
        _fail("bad shift time")
    return hour * 60 + minute


def _solve_minor(b):
    school = _p(b["params"], "school").upper() == "Y"
    state = _p(b["params"], "state").upper()
    rows = []
    weekly = {}
    violations = 0
    for row in b["rows"]:
        name = _f(row, 0, "name")
        age = _int(_f(row, 1, "age"), "age")
        shift = _f(row, 2, "shift")
        match = re.fullmatch(r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+(\d{1,2}:\d{2})-(\d{1,2}:\d{2})", shift)
        if match is None:
            _fail("bad shift")
        day = match.group(1)
        start = _clock_minutes(match.group(2))
        end = _clock_minutes(match.group(3))
        if end <= start:
            _fail("bad shift")
        hours = Decimal(end - start) / 60
        school_day = school and day in ("Mon", "Tue", "Wed", "Thu", "Fri")
        if age <= 15:
            daily_cap = Decimal(3) if school_day else Decimal(8)
            window_start = 7 * 60
            window_end = 19 * 60 if school_day else 21 * 60
            daily_ok = hours <= daily_cap
            curfew_ok = start >= window_start and end <= window_end
            cap_text = _hrs(daily_cap)
        else:
            daily_cap = None
            daily_ok = True
            curfew_ok = True
            if state == "CA" and school_day:
                curfew_ok = start >= 5 * 60 and end <= 22 * 60
            cap_text = "none"
        if not daily_ok or not curfew_ok:
            violations += 1
        weekly[name] = weekly.get(name, ZERO) + hours
        rows.append({
            "name": name,
            "age": age,
            "hours": _hrs(hours),
            "daily_cap": cap_text,
            "daily_ok": daily_ok,
            "curfew_ok": curfew_ok,
        })
    weekly_cap = Decimal(18) if school else Decimal(40)
    weekly_ok = all(value <= weekly_cap for value in weekly.values())
    if not weekly_ok:
        violations += 1
    return {
        "rows": rows,
        "totals": {
            "total_hours": _hrs(_sum(weekly.values())),
            "weekly_cap": _hrs(weekly_cap),
            "weekly_ok": weekly_ok,
            "violations": violations,
        },
    }


def _solve_pyramid(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    daily_limit = _dec(b["params"].get("daily", "8"), "daily")
    weekly_limit = _dec(b["params"].get("weekly", "40"), "weekly")
    rows = []
    regular_total = ZERO
    daily_total = ZERO
    holiday_total = ZERO
    total_hours = ZERO
    for row in b["rows"]:
        day = _f(row, 0, "day")
        hours = _dec(_f(row, 1, "hours"), "hours")
        holiday = _f(row, 2, "holiday").upper() == "Y"
        if holiday:
            regular = ZERO
            daily_ot = ZERO
            hol = hours
        else:
            regular = min(hours, daily_limit)
            daily_ot = max(ZERO, hours - daily_limit)
            hol = ZERO
        rows.append({
            "day": day,
            "hours": _hrs(hours),
            "holiday": holiday,
            "regular": _hrs(regular),
            "daily_ot": _hrs(daily_ot),
            "holiday_hours": _hrs(hol),
        })
        regular_total += regular
        daily_total += daily_ot
        holiday_total += hol
        total_hours += hours
    weekly_ot = max(ZERO, regular_total - weekly_limit)
    gross = regular_total * rate + (daily_total + holiday_total + weekly_ot) * FIFTEEN * rate
    partition = regular_total + daily_total + holiday_total + weekly_ot
    return {
        "rows": rows,
        "totals": {
            "regular_hours": _hrs(regular_total),
            "daily_ot_hours": _hrs(daily_total),
            "holiday_hours": _hrs(holiday_total),
            "weekly_ot_hours": _hrs(weekly_ot),
            "partition_ok": partition == total_hours,
            "gross": _money(gross),
        },
    }


def _solve_pto(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    cba = _p(b["params"], "cba").upper() == "Y"
    weekly = _dec(b["params"].get("weekly", "40"), "weekly")
    rows = []
    worked = ZERO
    nonworked = ZERO
    for row in b["rows"]:
        kind = _f(row, 0, "kind").upper()
        hours = _dec(_f(row, 1, "hours"), "hours")
        is_work = kind == "WORK"
        counted = is_work or cba
        rows.append({"kind": kind, "hours": _hrs(hours), "counted": counted})
        if is_work:
            worked += hours
        else:
            nonworked += hours
    counted_hours = worked + (nonworked if cba else ZERO)
    ot_hours = max(ZERO, counted_hours - weekly)
    premium = rate * ot_hours * HALF
    gross = (worked + nonworked) * rate + premium
    return {
        "rows": rows,
        "totals": {
            "worked_hours": _hrs(worked),
            "nonworked_hours": _hrs(nonworked),
            "ot_hours": _hrs(ot_hours),
            "ot_premium": _money(premium),
            "gross": _money(gross),
            "cba": cba,
        },
    }


def _solve_nevada(b):
    rate = _dec(_p(b["params"], "rate"), "rate")
    minwage = _dec(_p(b["params"], "minwage"), "minwage")
    compressed = _p(b["params"], "compressed").upper() == "Y"
    threshold = minwage * FIFTEEN
    required = rate < threshold
    daily_limit = TEN if compressed else Decimal(8)
    rows = []
    total = ZERO
    daily_ot = ZERO
    for row in b["rows"]:
        day = _f(row, 0, "day")
        hours = _dec(_f(row, 1, "hours"), "hours")
        over = max(ZERO, hours - daily_limit)
        rows.append({"day": day, "hours": _hrs(hours), "daily_ot": _hrs(over)})
        total += hours
        daily_ot += over
    weekly_ot = max(ZERO, total - daily_ot - 40)
    ot_hours = (daily_ot + weekly_ot) if required else ZERO
    premium = rate * ot_hours * HALF
    return {
        "rows": rows,
        "totals": {
            "minimum_rate": _rate(threshold),
            "ot_required": required,
            "daily_threshold": _hrs(daily_limit),
            "ot_hours": _hrs(ot_hours),
            "ot_premium": _money(premium),
            "gross": _money(total * rate + premium),
        },
    }


def _solve_piece(b):
    productive_hours = _dec(_p(b["params"], "hours"), "hours")
    ot_mult = _dec(b["params"].get("otmult", "1.5"), "ot_mult")
    rows = []
    piece_earnings = ZERO
    rest_minutes = ZERO
    nonprod_minutes = ZERO
    for row in b["rows"]:
        kind = _f(row, 0, "kind").upper()
        qty = _dec(_f(row, 1, "qty"), "qty")
        rate = _dec(_f(row, 2, "rate"), "rate")
        if kind == "PIECE":
            pay = qty * rate
            piece_earnings += pay
        elif kind == "REST":
            pay = ZERO
            rest_minutes += qty
        elif kind == "NONPROD":
            pay = ZERO
            nonprod_minutes += qty
        else:
            _fail("kind must be PIECE, REST or NONPROD")
        rows.append({"kind": kind, "qty": _hrs(qty), "rate": _rate(rate), "pay": _money(pay)})
    if productive_hours <= 0:
        _fail("hours must be positive")
    average = piece_earnings / productive_hours
    rest_pay = rest_minutes / 60 * average
    nonprod_pay = nonprod_minutes / 60 * average
    total_hours = productive_hours + rest_minutes / 60 + nonprod_minutes / 60
    ot_hours = max(ZERO, total_hours - 8)
    premium = average * ot_hours * (ot_mult - ONE)
    return {
        "rows": rows,
        "totals": {
            "piece_earnings": _money(piece_earnings),
            "average_rate": _rate(average),
            "rest_minutes": _hrs(rest_minutes),
            "rest_pay": _money(rest_pay),
            "nonprod_minutes": _hrs(nonprod_minutes),
            "nonprod_pay": _money(nonprod_pay),
            "total_hours": _hrs(total_hours),
            "ot_hours": _hrs(ot_hours),
            "ot_premium": _money(premium),
            "gross": _money(piece_earnings + rest_pay + nonprod_pay + premium),
        },
    }


def _solve_prepay(b):
    limit = _int(_p(b["params"], "carrylimit"), "carry_limit")
    rows = []
    pending = ZERO
    streak = 0
    violations = 0
    unpaid = ZERO
    for row in b["rows"]:
        week = _f(row, 0, "week")
        owed = _dec(_f(row, 1, "owed"), "owed")
        prepaid = _dec(_f(row, 2, "prepaid"), "prepaid")
        balance = prepaid + pending - owed
        if balance < 0:
            streak += 1
            carry = -balance
            violation = streak > limit
        else:
            streak = 0
            carry = ZERO
            violation = False
        if violation:
            violations += 1
            unpaid += carry
        rows.append({
            "week": week,
            "owed": _money(owed),
            "prepaid": _money(prepaid),
            "balance": _money(balance),
            "carry": _money(carry),
            "violation": violation,
        })
        pending = carry
    return {
        "rows": rows,
        "totals": {
            "carry_limit": limit,
            "violations": violations,
            "final_carry": _money(pending),
            "unpaid": _money(unpaid),
            "compliant": violations == 0,
        },
    }


SOLVERS = {
    "hr-flsa-ak-co-daily-overtime": _solve_ak_co,
    "hr-flsa-belo-contract-audit": _solve_belo,
    "hr-flsa-bilingual-diff-ot-math": _solve_bilingual,
    "hr-flsa-bonus-discretion-audit": _solve_bonus,
    "hr-flsa-ca-daily-7thday-dt": _solve_ca,
    "hr-flsa-callback-min-vs-actual": _solve_callback,
    "hr-flsa-comm-outside-sales-log": _solve_outside,
    "hr-flsa-comm-weekly-ot-trueup": _solve_commission,
    "hr-flsa-dual-rate-weighted-ot": _solve_dual,
    "hr-flsa-exempt-docking-audit": _solve_docking,
    "hr-flsa-fww-halftime-floor": _solve_fww,
    "hr-flsa-hazard-stipend-ot-roll": _solve_stipend,
    "hr-flsa-livein-domestic-rules": _solve_livein,
    "hr-flsa-min-wage-submin-deduct": _solve_deductions,
    "hr-flsa-minor-hours-cap-audit": _solve_minor,
    "hr-flsa-no-pyramiding-check": _solve_pyramid,
    "hr-flsa-nonworked-pto-ot-exclude": _solve_pto,
    "hr-flsa-nv-daily-overtime-tier": _solve_nevada,
    "hr-flsa-piece-rate-ab1513": _solve_piece,
    "hr-flsa-prepay-overtime-plan": _solve_prepay,
}


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def _build(task_id, brief):
    sections = SOLVERS[task_id](brief)
    payload = {
        "task_id": task_id,
        "entity": brief["entity"],
        "date": brief["date"],
        "rows": sections["rows"],
        "totals": sections["totals"],
    }
    payload["proof"] = hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()[:16]
    return payload
# === SHARED-CORE-END ===

def _parse_brief(text):
    if not isinstance(text, str) or not text.strip():
        _fail("the brief is empty")
    return _brief(text.splitlines())


def _same(left, right):
    return _canonical(left) == _canonical(right)


FIX_EMPTY = "FIX: the output is empty"
FIX_JSON = "FIX: the output is not valid JSON"
FIX_OBJECT = "FIX: the output is not one JSON object"
FIX_TASK = "FIX: output task_id is not one of the twenty task ids"
FIX_TASK_MATCH = "FIX: output task_id does not match the brief"
FIX_BRIEF = "FIX: the brief does not match its task signature"
FIX_KEYS = "FIX: output has extra or missing top-level keys"
FIX_ENTITY = "FIX: entity does not match the brief"
FIX_DATE = "FIX: date does not match the brief"
FIX_ROWS = "FIX: rows do not match the brief"
FIX_TOTALS = "FIX: totals do not match the brief"
FIX_PROOF = "FIX: proof does not match the result"
FIX_EXPECTED = "FIX: the expected result is missing"


def check_runtime(case_input, output_text):
    """Rule-only diagnostics for a result that disagrees with the brief. Empty means pass."""
    text = output_text.strip() if isinstance(output_text, str) else ""
    if not text:
        return [FIX_EMPTY]
    try:
        obj = json.loads(text)
    except ValueError:
        return [FIX_JSON]
    if not isinstance(obj, dict):
        return [FIX_OBJECT]
    task_id = obj.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_SET:
        return [FIX_TASK]
    try:
        brief = _parse_brief(case_input)
    except SkillError:
        return [FIX_BRIEF]
    if task_id != brief["task_id"]:
        return [FIX_TASK_MATCH]
    want = _build(brief["task_id"], brief)
    issues = []
    if set(obj) != set(want):
        issues.append(FIX_KEYS)
    if not _same(obj.get("entity"), want["entity"]):
        issues.append(FIX_ENTITY)
    if not _same(obj.get("date"), want["date"]):
        issues.append(FIX_DATE)
    if not _same(obj.get("rows"), want["rows"]):
        issues.append(FIX_ROWS)
    if not _same(obj.get("totals"), want["totals"]):
        issues.append(FIX_TOTALS)
    if not _same(obj.get("proof"), want["proof"]):
        issues.append(FIX_PROOF)
    return issues


def _grade_task(candidate, expected, label):
    issues = []
    if not isinstance(candidate, dict):
        return [FIX_OBJECT]
    if set(candidate) != set(expected):
        issues.append("FIX: " + label + " has extra or missing top-level keys")
    for key in ("task_id", "entity", "date", "rows", "totals", "proof"):
        if not _same(candidate.get(key), expected.get(key)):
            issues.append("FIX: " + label + " " + key + " differs from the expected result")
    return issues


def _grade_ak_co(c, e):
    return _grade_task(c, e, "daily overtime")


def _grade_belo(c, e):
    return _grade_task(c, e, "Belo plan")


def _grade_bilingual(c, e):
    return _grade_task(c, e, "bilingual differential")


def _grade_bonus(c, e):
    return _grade_task(c, e, "bonus audit")


def _grade_ca(c, e):
    return _grade_task(c, e, "California week")


def _grade_callback(c, e):
    return _grade_task(c, e, "callback split")


def _grade_outside(c, e):
    return _grade_task(c, e, "outside sales")


def _grade_commission(c, e):
    return _grade_task(c, e, "commission true up")


def _grade_dual(c, e):
    return _grade_task(c, e, "dual rate")


def _grade_docking(c, e):
    return _grade_task(c, e, "docking audit")


def _grade_fww(c, e):
    return _grade_task(c, e, "fluctuating workweek")


def _grade_stipend(c, e):
    return _grade_task(c, e, "stipend roll")


def _grade_livein(c, e):
    return _grade_task(c, e, "live in care")


def _grade_deductions(c, e):
    return _grade_task(c, e, "deduction floor")


def _grade_minor(c, e):
    return _grade_task(c, e, "minor caps")


def _grade_pyramid(c, e):
    return _grade_task(c, e, "anti pyramid")


def _grade_pto(c, e):
    return _grade_task(c, e, "PTO exclusion")


def _grade_nevada(c, e):
    return _grade_task(c, e, "Nevada tier")


def _grade_piece(c, e):
    return _grade_task(c, e, "piece rate")


def _grade_prepay(c, e):
    return _grade_task(c, e, "prepay ledger")


GRADERS = {
    "hr-flsa-ak-co-daily-overtime": _grade_ak_co,
    "hr-flsa-belo-contract-audit": _grade_belo,
    "hr-flsa-bilingual-diff-ot-math": _grade_bilingual,
    "hr-flsa-bonus-discretion-audit": _grade_bonus,
    "hr-flsa-ca-daily-7thday-dt": _grade_ca,
    "hr-flsa-callback-min-vs-actual": _grade_callback,
    "hr-flsa-comm-outside-sales-log": _grade_outside,
    "hr-flsa-comm-weekly-ot-trueup": _grade_commission,
    "hr-flsa-dual-rate-weighted-ot": _grade_dual,
    "hr-flsa-exempt-docking-audit": _grade_docking,
    "hr-flsa-fww-halftime-floor": _grade_fww,
    "hr-flsa-hazard-stipend-ot-roll": _grade_stipend,
    "hr-flsa-livein-domestic-rules": _grade_livein,
    "hr-flsa-min-wage-submin-deduct": _grade_deductions,
    "hr-flsa-minor-hours-cap-audit": _grade_minor,
    "hr-flsa-no-pyramiding-check": _grade_pyramid,
    "hr-flsa-nonworked-pto-ot-exclude": _grade_pto,
    "hr-flsa-nv-daily-overtime-tier": _grade_nevada,
    "hr-flsa-piece-rate-ab1513": _grade_piece,
    "hr-flsa-prepay-overtime-plan": _grade_prepay,
}


def check_grade(case, output_text):
    """Runtime checks plus the dedicated per-task comparison."""
    issues = check_runtime(case.get("input") if isinstance(case, dict) else "", output_text)
    if not isinstance(case, dict):
        return issues + [FIX_EXPECTED]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return issues + [FIX_EXPECTED]
    try:
        obj = json.loads(output_text)
    except (TypeError, ValueError):
        return issues
    if not isinstance(obj, dict):
        return issues
    task_id = expected.get("task_id")
    if task_id not in GRADERS:
        return issues + [FIX_EXPECTED]
    for line in GRADERS[task_id](obj, expected):
        if line not in issues:
            issues.append(line)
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
