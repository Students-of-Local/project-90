#!/usr/bin/env python3
"""Two-layer checker for the twenty HR screening and leave briefs.

Runtime reads only the case input brief and the candidate card. It parses the
brief independently, routes it by the unique line-three and line-four keys,
recomputes every answer row and the proof digest, and rejects drift with a
rule-only FIX line that never names an expected value or task id. Grade runs
runtime, requires the exact expected card, then runs one dedicated grader per
task that proves the domain tie-outs from the parsed brief.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

TASK_IDS = (
    "hr-screen-osha-hazwoper-gate",
    "hr-screen-reapply-cooldown-gate",
    "hr-screen-recruiter-req-load",
    "hr-screen-rehire-cooldown-check",
    "hr-screen-shift-coverage-match",
    "hr-screen-typed-skills-test-qa",
    "hr-screen-union-apprentice-tier",
    "hr-screen-weighted-rubric-score",
    "hr-sec125-pretax-taxability-qa",
    "hr-sick-ca-sb616-accrual-cap",
    "hr-sick-co-hfwa-phe-ledger",
    "hr-sick-frontload-vs-accrual",
    "hr-sick-il-plawa-chicago-dual",
    "hr-sick-mn-esst-accrual-cap",
    "hr-sick-nj-ma-az-or-wait-gate",
    "hr-sick-ny-employer-size-tier",
    "hr-sick-regular-rate-payout",
    "hr-sick-wa-unlimited-accrual",
    "hr-std-elimination-salary-coord",
    "hr-tb-immunization-clinical",
)

CUES = {
    "hr-screen-osha-hazwoper-gate": "HAZWOPER gate",
    "hr-screen-reapply-cooldown-gate": "Reapply cooldown",
    "hr-screen-recruiter-req-load": "Req load",
    "hr-screen-rehire-cooldown-check": "Rehire check",
    "hr-screen-shift-coverage-match": "Shift fit",
    "hr-screen-typed-skills-test-qa": "Typing test",
    "hr-screen-union-apprentice-tier": "Union ratio",
    "hr-screen-weighted-rubric-score": "Rubric score",
    "hr-sec125-pretax-taxability-qa": "Sec125 QA",
    "hr-sick-ca-sb616-accrual-cap": "SB616 accrual",
    "hr-sick-co-hfwa-phe-ledger": "HFWA ledger",
    "hr-sick-frontload-vs-accrual": "Grant audit",
    "hr-sick-il-plawa-chicago-dual": "PLAWA dual",
    "hr-sick-mn-esst-accrual-cap": "ESST accrual",
    "hr-sick-nj-ma-az-or-wait-gate": "Wait gate",
    "hr-sick-ny-employer-size-tier": "NY PSL tier",
    "hr-sick-regular-rate-payout": "Sick rate",
    "hr-sick-wa-unlimited-accrual": "WA accrual",
    "hr-std-elimination-salary-coord": "STD bridge",
    "hr-tb-immunization-clinical": "TB clearance",
}

PARAM_KEY = {
    "hr-screen-osha-hazwoper-gate": "hazwoper",
    "hr-screen-reapply-cooldown-gate": "cooldown",
    "hr-screen-recruiter-req-load": "capacity",
    "hr-screen-rehire-cooldown-check": "rehire",
    "hr-screen-shift-coverage-match": "shifts",
    "hr-screen-typed-skills-test-qa": "typing",
    "hr-screen-union-apprentice-tier": "ratio",
    "hr-screen-weighted-rubric-score": "rubric",
    "hr-sec125-pretax-taxability-qa": "sec125",
    "hr-sick-ca-sb616-accrual-cap": "sb616",
    "hr-sick-co-hfwa-phe-ledger": "hfwa",
    "hr-sick-frontload-vs-accrual": "frontload",
    "hr-sick-il-plawa-chicago-dual": "plawa",
    "hr-sick-mn-esst-accrual-cap": "esst",
    "hr-sick-nj-ma-az-or-wait-gate": "waitgate",
    "hr-sick-ny-employer-size-tier": "nypsl",
    "hr-sick-regular-rate-payout": "regrate",
    "hr-sick-wa-unlimited-accrual": "waaccrual",
    "hr-std-elimination-salary-coord": "std",
    "hr-tb-immunization-clinical": "clearance",
}

RECORD_KEY = {
    "hr-screen-osha-hazwoper-gate": "applicants",
    "hr-screen-reapply-cooldown-gate": "histories",
    "hr-screen-recruiter-req-load": "requisitions",
    "hr-screen-rehire-cooldown-check": "separations",
    "hr-screen-shift-coverage-match": "availabilities",
    "hr-screen-typed-skills-test-qa": "testrows",
    "hr-screen-union-apprentice-tier": "sites",
    "hr-screen-weighted-rubric-score": "ratings",
    "hr-sec125-pretax-taxability-qa": "deductions",
    "hr-sick-ca-sb616-accrual-cap": "employees",
    "hr-sick-co-hfwa-phe-ledger": "ledger",
    "hr-sick-frontload-vs-accrual": "tenures",
    "hr-sick-il-plawa-chicago-dual": "timecards",
    "hr-sick-mn-esst-accrual-cap": "workers",
    "hr-sick-nj-ma-az-or-wait-gate": "rosters",
    "hr-sick-ny-employer-size-tier": "hours",
    "hr-sick-regular-rate-payout": "paylines",
    "hr-sick-wa-unlimited-accrual": "worked",
    "hr-std-elimination-salary-coord": "claims",
    "hr-tb-immunization-clinical": "clinicians",
}

LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*?)\s*[:=]\s*(.+)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE_IN_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
WINDOW_RE = re.compile(r"^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)$")
TOP_KEYS = {"task_id", "lines"}
YES_NO = {"yes", "no"}
CAL = date


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


TOP_OWNER: dict[str, tuple[str, str]] = {}
for _tid in TASK_IDS:
    TOP_OWNER[_norm(PARAM_KEY[_tid])] = ("param", _tid)
    TOP_OWNER[_norm(RECORD_KEY[_tid])] = ("record", _tid)
CUE_NORM = {_norm(cue): tid for tid, cue in CUES.items()}

CHECK_FIX = {
    "hr-screen-osha-hazwoper-gate": "FIX: rebuild each HAZWOPER status, day count, hour count and due date, then the totals and verdict",
    "hr-screen-reapply-cooldown-gate": "FIX: rebuild each cooling-off day count and status, then the blocked and clear counts",
    "hr-screen-recruiter-req-load": "FIX: rebuild the weighted requisition loads, the reassignment plan and the overload counts",
    "hr-screen-rehire-cooldown-check": "FIX: rebuild each rehire availability date and status, then the three counts",
    "hr-screen-shift-coverage-match": "FIX: rebuild each covered minute count and fit percentage against the weekly template",
    "hr-screen-typed-skills-test-qa": "FIX: rebuild each net words per minute figure, accuracy and pass flag",
    "hr-screen-union-apprentice-tier": "FIX: rebuild each apprentice ratio, allowed apprentice count and pass flag",
    "hr-screen-weighted-rubric-score": "FIX: rebuild each weighted score and knockout flag, then the rank and shortlist",
    "hr-sec125-pretax-taxability-qa": "FIX: rebuild each expected taxability matrix row and the mismatch count",
    "hr-sick-ca-sb616-accrual-cap": "FIX: rebuild each SB616 accrual, carryover and compliance flag",
    "hr-sick-co-hfwa-phe-ledger": "FIX: rebuild each HFWA regular bank, separate PHE balance and total",
    "hr-sick-frontload-vs-accrual": "FIX: rebuild each statutory accrual equivalent, grant shortfall and verdict",
    "hr-sick-il-plawa-chicago-dual": "FIX: rebuild each statewide and Chicago bank, its total and status",
    "hr-sick-mn-esst-accrual-cap": "FIX: rebuild each ESST eligibility, accrual, bank ceiling and status",
    "hr-sick-nj-ma-az-or-wait-gate": "FIX: rebuild each waiting-period gate, unlock date and match flag",
    "hr-sick-ny-employer-size-tier": "FIX: rebuild the employer tier, cap, paid flag and each accrual",
    "hr-sick-regular-rate-payout": "FIX: rebuild each regular rate, required sick pay and shortfall",
    "hr-sick-wa-unlimited-accrual": "FIX: rebuild each uncapped accrual, carryover, eligibility and status",
    "hr-std-elimination-salary-coord": "FIX: rebuild each weekly wage, STD payout, bridge and PTO need",
    "hr-tb-immunization-clinical": "FIX: rebuild each TB step count, immunity count, flu age and clearance",
}


class BriefError(ValueError):
    """A copied line or card that cannot be solved as printed."""


def _fail(message: str) -> None:
    raise BriefError(message)


def _dec(text: str, label: str) -> Decimal:
    try:
        value = Decimal(str(text).strip())
    except (InvalidOperation, ValueError):
        _fail(f"FIX: {label} must be a plain number")
    if not value.is_finite():
        _fail(f"FIX: {label} must be a finite number")
    return value


def _int(text: str, label: str) -> int:
    raw = str(text).strip()
    if not re.match(r"^-?\d+$", raw):
        _fail(f"FIX: {label} must be a whole number")
    return int(raw)


def _cents(text: str, label: str) -> int:
    return int((_dec(text, label) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    size = abs(cents)
    return f"{sign}{size // 100}.{size % 100:02d}"


def _dp(raw: Decimal, places: str = "0.01") -> str:
    return format(raw.quantize(Decimal(places), rounding=ROUND_HALF_UP), "f")


def _pct(part: Decimal, whole: Decimal) -> str:
    if whole == 0:
        _fail("FIX: a percentage base in the brief cannot be zero")
    return _dp(part * 100 / whole)


def _iso(text: str, label: str) -> CAL:
    raw = str(text).strip()
    if not DATE_RE.match(raw):
        _fail(f"FIX: {label} must be written YYYY-MM-DD")
    try:
        return CAL(int(raw[0:4]), int(raw[5:7]), int(raw[8:10]))
    except ValueError:
        _fail(f"FIX: {label} must be a real calendar date")


def _plus(day: CAL, days: int) -> CAL:
    return day.fromordinal(day.toordinal() + days)


def _flag(text: str, label: str) -> bool:
    raw = str(text).strip().lower()
    if raw not in YES_NO:
        _fail(f"FIX: {label} must be yes or no")
    return raw == "yes"


def _pairs(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for chunk in str(raw).split(";"):
        piece = chunk.strip()
        if not piece:
            continue
        if "=" not in piece:
            _fail("FIX: every parameter must use the form key=value")
        key, _, value = piece.partition("=")
        key = _norm(key)
        value = value.strip()
        if not key or not value:
            _fail("FIX: every parameter must use the form key=value")
        out[key] = value
    return out


def _need(params: dict[str, str], *keys: str) -> None:
    for key in keys:
        if key not in params:
            _fail(f"FIX: the parameter line is missing {key}")


def _rows(raw: str) -> list[list[str]]:
    out: list[list[str]] = []
    seen: set[str] = set()
    for chunk in str(raw).split(";"):
        piece = chunk.strip()
        if not piece:
            continue
        fields = [field.strip() for field in piece.split("|")]
        if len(fields) < 2 or not fields[0]:
            _fail("FIX: every record row needs an id and its fields")
        if fields[0].lower() in seen:
            _fail("FIX: every record id must be unique")
        seen.add(fields[0].lower())
        out.append(fields)
    if len(out) != 3:
        _fail("FIX: the record line must carry exactly three rows")
    return out


def _windows(raw: str, label: str) -> dict[str, list[tuple[int, int]]]:
    out: dict[str, list[tuple[int, int]]] = {}
    for chunk in str(raw).split("/"):
        piece = chunk.strip()
        if not piece:
            continue
        match = WINDOW_RE.match(piece)
        if match is None:
            _fail(f"FIX: every {label} window must read like Mon09:00-17:00")
        day = match.group(1).lower()
        start = int(match.group(2)) * 60 + int(match.group(3))
        end = int(match.group(4)) * 60 + int(match.group(5))
        if end <= start:
            _fail(f"FIX: every {label} window must end after it starts")
        out.setdefault(day, []).append((start, end))
    if not out:
        _fail(f"FIX: the {label} line carries no windows")
    return out


def _strip_bullet(line: str) -> str:
    text = line.strip()
    if text.startswith("- ") or text.startswith("* ") or text.startswith("+ ") or text.startswith("\u2022 "):
        return text[2:].strip()
    return text


def _entity_rest(rest: str) -> tuple[str, str]:
    parts = [part.strip() for part in rest.split("|")]
    name = parts[0] if parts else ""
    date_text = ""
    for part in parts[1:]:
        found = re.search(r"(?:date|release\s*date|as\s*of|effective)\s*[:=]\s*(\d{4}-\d{2}-\d{2})", part, re.IGNORECASE)
        head, sep, tail = part.partition(":")
        if found is not None:
            date_text = found.group(1)
        elif sep and _norm(head) in {"date", "as_of", "effective", "release_date"}:
            date_text = tail.strip()
        elif DATE_RE.match(part):
            date_text = part
    return name, date_text


def parse_brief(text: str) -> dict[str, object]:
    token = ""
    entity = ""
    date_text = ""
    data: list[list[str]] = []
    for raw in str(text).replace("\r", "\n").split("\n"):
        if "<" in raw or ">" in raw:
            _fail("FIX: copy real brief values, never angle-bracket placeholders")
        line = _strip_bullet(raw)
        if not line:
            continue
        match = LABEL_RE.match(line)
        label = _norm(match.group(1)) if match is not None else ""
        rest = match.group(2).strip() if match is not None else line
        if label in {"task", "task_id"}:
            token = rest
            continue
        if label == "entity":
            name, found = _entity_rest(rest)
            if name:
                entity = name
            if found:
                date_text = found
            continue
        if label == "date":
            date_text = rest
            continue
        if label in TOP_OWNER:
            data.append([label, rest])
            continue
        if line in TASK_IDS or _norm(line) in CUE_NORM:
            token = line
            continue
        if match is None and not data and "|" in line and DATE_IN_RE.search(line):
            name, found = _entity_rest(line)
            if name:
                entity = name
            if found:
                date_text = found
            continue
        if data and ("=" in line or "|" in line or line[:1] in {";", ","}):
            piece = line.lstrip(";, ").strip()
            last = data[-1]
            joiner = "" if last[1].rstrip().endswith((";", ",")) else ";"
            last[1] = last[1].rstrip() + joiner + piece
            continue
    if not entity:
        _fail("FIX: the brief must carry the Entity line with a name")
    if not date_text:
        _fail("FIX: the brief must carry a Date value written YYYY-MM-DD")
    if not data:
        _fail("FIX: the brief must carry the parameter line and the record line")
    params = [(label, value) for label, value in data if TOP_OWNER[label][0] == "param"]
    records = [(label, value) for label, value in data if TOP_OWNER[label][0] == "record"]
    if len(params) != 1 or len(records) != 1:
        _fail("FIX: the brief needs one parameter line and one record line")
    param_label, param_raw = params[0]
    record_label, record_raw = records[0]
    param_owner = TOP_OWNER[param_label][1]
    record_owner = TOP_OWNER[record_label][1]
    if param_owner != record_owner:
        _fail("FIX: the parameter line and the record line name two different tasks")
    owner = param_owner
    if token:
        if token in TASK_IDS:
            resolved_owner = token
        elif _norm(token) in CUE_NORM:
            resolved_owner = CUE_NORM[_norm(token)]
        else:
            _fail("FIX: the Task value matches none of the twenty cues")
        if resolved_owner != owner:
            _fail(f"FIX: set task_id to {owner}")
    return {
        "owner": owner,
        "entity": entity,
        "date_text": date_text,
        "date": _iso(date_text, "Date"),
        "param_raw": param_raw,
        "record_raw": record_raw,
        "params": _pairs(param_raw),
        "rows": _rows(record_raw),
    }


def _proof_digest(task_id: str, entity: str, date_text: str, param_raw: str, record_raw: str, body: list[str]) -> str:
    payload = {
        "task_id": task_id,
        "entity": entity,
        "date": date_text,
        "param": param_raw,
        "record": record_raw,
        "answer": body,
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(blob.encode("ascii")).hexdigest()[:16]


def _body_hazwoper(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "window", "minhours")
    window = _int(params["window"], "window")
    minhours = _int(params["minhours"], "minhours")
    body: list[str] = []
    ok = 0
    for row in rows:
        if len(row) != 4:
            _fail("FIX: a HAZWOPER row needs id, initial, refresher and hours")
        rid, initial, refresher, hours = row
        initial_day = _iso(initial, "initial certificate date")
        refresher_day = _iso(refresher, "refresher date")
        hours_n = _int(hours, "initial course hours")
        days = (today - refresher_day).days
        good = initial_day <= today and refresher_day >= initial_day and 0 <= days <= window and hours_n >= minhours
        ok += 1 if good else 0
        due = _plus(refresher_day, window)
        body.append(f"{rid}: status={'OK' if good else 'LAPSED'}; days={days}; hours={hours_n}; due={due.isoformat()}")
    body.extend([
        f"applicants: {len(rows)}",
        f"ok: {ok}",
        f"lapsed: {len(rows) - ok}",
        f"verdict: {'PASS' if ok == len(rows) else 'FAIL'}",
    ])
    return body


def _body_cooldown(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "window", "family")
    window = _int(params["window"], "window")
    family = params["family"].strip()
    body: list[str] = []
    blocked = 0
    for row in rows:
        if len(row) != 3:
            _fail("FIX: a cooldown row needs id, family and prior date")
        rid, job_family, prior_text = row
        prior = _iso(prior_text, "prior loop date")
        days = (today - prior).days
        held = job_family == family and 0 <= days < window
        blocked += 1 if held else 0
        body.append(f"{rid}: days={days}; status={'BLOCKED' if held else 'CLEAR'}")
    body.extend([
        f"histories: {len(rows)}",
        f"blocked: {blocked}",
        f"clear: {len(rows) - blocked}",
        f"verdict: {'HOLD' if blocked else 'PASS'}",
    ])
    return body


def _body_reqload(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "cap", "low", "med", "high")
    cap = _int(params["cap"], "cap")
    weight = {"low": _int(params["low"], "low"), "med": _int(params["med"], "med"),
              "high": _int(params["high"], "high")}
    loads: dict[str, int] = {}
    reqs: list[list[object]] = []
    for row in rows:
        if len(row) != 3:
            _fail("FIX: a requisition row needs id, owner and complexity")
        rid, owner, level = row
        if level not in weight:
            _fail("FIX: a requisition complexity must be low, med or high")
        loads.setdefault(owner, 0)
        loads[owner] += weight[level]
        reqs.append([rid, owner, weight[level]])
    moves: list[str] = []
    guard = 0
    while any(value > cap for value in loads.values()) and guard < 12:
        guard += 1
        over_owner = max(loads, key=lambda name: (loads[name] - cap, name))
        candidates = [req for req in reqs if req[1] == over_owner]
        if not candidates:
            break
        req = candidates[-1]
        targets = [name for name in loads if name != over_owner and loads[name] + int(req[2]) <= cap]
        if not targets:
            break
        target = min(targets, key=lambda name: (loads[name], name))
        req[1] = target
        loads[over_owner] -= int(req[2])
        loads[target] += int(req[2])
        moves.append(f"{req[0]}_to_{target}")
    body = [f"{req[0]}: owner={req[1]}; weight={req[2]}" for req in reqs]
    for owner, load in loads.items():
        body.append(f"{owner}: load={load}; over={max(0, load - cap)}")
    body.extend([
        f"requisitions: {len(rows)}",
        f"moves: {len(moves)}",
        f"plan: {','.join(moves) if moves else 'none'}",
        f"verdict: {'BALANCED' if all(value <= cap for value in loads.values()) else 'OVER'}",
    ])
    return body


def _body_rehire(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "vol", "rif")
    vol = _int(params["vol"], "vol")
    rif = _int(params["rif"], "rif")
    body: list[str] = []
    clear = wait = block = 0
    for row in rows:
        if len(row) != 3:
            _fail("FIX: a separation row needs id, separation date and code")
        rid, sep_text, code = row
        sep = _iso(sep_text, "separation date")
        if code == "FORCAUSE":
            status = "BLOCK"
            available = "never"
            block += 1
        elif code in {"VOL", "RIF"}:
            days = vol if code == "VOL" else rif
            available_day = _plus(sep, days)
            available = available_day.isoformat()
            status = "CLEAR" if today >= available_day else "WAIT"
            clear += 1 if status == "CLEAR" else 0
            wait += 1 if status == "WAIT" else 0
        else:
            _fail("FIX: a separation code must be VOL, RIF or FORCAUSE")
        body.append(f"{rid}: code={code}; available={available}; status={status}")
    body.extend([
        f"separations: {len(rows)}",
        f"clear: {clear}",
        f"wait: {wait}",
        f"block: {block}",
        f"verdict: {'PASS' if block == 0 and wait == 0 else 'HOLD'}",
    ])
    return body


def _body_shift(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "template", "minpct")
    template = _windows(params["template"], "template")
    minpct = _dec(params["minpct"], "minpct")
    template_min = sum(end - start for spans in template.values() for start, end in spans)
    body: list[str] = []
    passed = 0
    for row in rows:
        if len(row) != 2:
            _fail("FIX: an availability row needs id and its windows")
        rid, availability_text = row
        available = _windows(availability_text, "availability")
        covered = 0
        for day, spans in template.items():
            for start, end in spans:
                for low, high in available.get(day, []):
                    covered += max(0, min(end, high) - max(start, low))
        pct = _pct(Decimal(covered), Decimal(template_min))
        good = Decimal(pct) >= minpct
        passed += 1 if good else 0
        body.append(f"{rid}: covered={covered}; pct={pct}; status={'PASS' if good else 'FAIL'}")
    body.extend([
        f"availabilities: {len(rows)}",
        f"pass: {passed}",
        f"template_min: {template_min}",
        f"verdict: {'PASS' if passed == len(rows) else 'HOLD'}",
    ])
    return body


def _body_typing(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "minwpm", "minacc")
    minwpm = _dec(params["minwpm"], "minwpm")
    minacc = _dec(params["minacc"], "minacc")
    body: list[str] = []
    passed = 0
    for row in rows:
        if len(row) != 4:
            _fail("FIX: a typing row needs id, chars, errors and minutes")
        rid, chars_text, errors_text, minutes_text = row
        chars = _int(chars_text, "gross characters")
        errors = _int(errors_text, "errors")
        minutes = _int(minutes_text, "minutes")
        if chars <= 0 or minutes <= 0 or errors < 0:
            _fail("FIX: typing characters and minutes must be positive")
        net = (Decimal(chars) / 5 - errors) / minutes
        accuracy = Decimal(chars - errors) * 100 / chars
        good = net >= minwpm and accuracy >= minacc
        passed += 1 if good else 0
        body.append(f"{rid}: netwpm={_dp(net)}; accuracy={_dp(accuracy)}; status={'PASS' if good else 'FAIL'}")
    body.extend([
        f"testrows: {len(rows)}",
        f"passed: {passed}",
        f"verdict: {'PASS' if passed == len(rows) else 'HOLD'}",
    ])
    return body


def _body_union(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "maxratio", "minjourney")
    maxratio = _int(params["maxratio"], "maxratio")
    minjourney = _int(params["minjourney"], "minjourney")
    body: list[str] = []
    passed = 0
    for row in rows:
        if len(row) != 3:
            _fail("FIX: a site row needs id, journeymen and apprentices")
        rid, journey_text, apprentice_text = row
        journey = _int(journey_text, "journeymen")
        apprentice = _int(apprentice_text, "apprentices")
        allowed = journey * maxratio
        ratio = _dp(Decimal(apprentice) / journey) if journey else "0.00"
        good = journey >= minjourney and apprentice <= allowed
        passed += 1 if good else 0
        body.append(f"{rid}: ratio={ratio}; allowed={allowed}; status={'PASS' if good else 'FAIL'}")
    body.extend([
        f"sites: {len(rows)}",
        f"pass: {passed}",
        f"verdict: {'PASS' if passed == len(rows) else 'HOLD'}",
    ])
    return body


def _body_rubric(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "weights", "knock")
    parts = params["weights"].split("/")
    if len(parts) != 3:
        _fail("FIX: weights must be three slash-separated numbers")
    weights = [_int(part, "weight") for part in parts]
    if sum(weights) != 100:
        _fail("FIX: the rubric weights must sum to 100")
    knock = _int(params["knock"], "knock")
    scored: list[tuple[Decimal, str, bool]] = []
    body: list[str] = []
    for row in rows:
        if len(row) != 4:
            _fail("FIX: a rating row needs id and three scores")
        rid = row[0]
        scores = [_int(value, "score") for value in row[1:]]
        total = sum(Decimal(score) * weight for score, weight in zip(scores, weights)) / 100
        qualified = all(score >= knock for score in scores)
        scored.append((total, rid, qualified))
        body.append(f"{rid}: score={_dp(total)}; status={'QUALIFIED' if qualified else 'KNOCKED'}")
    qualified_rows = [(total, rid) for total, rid, ok in scored if ok]
    top = sorted(qualified_rows, key=lambda item: (-item[0], item[1]))[0][1] if qualified_rows else "none"
    body.extend([
        f"ratings: {len(rows)}",
        f"qualified: {len(qualified_rows)}",
        f"top: {top}",
        f"weights_sum: {sum(weights)}",
        f"verdict: {'SHORTLIST' if qualified_rows else 'HOLD'}",
    ])
    return body


def _body_sec125(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "states", "mode")
    allowed_states = {part.strip().upper() for part in params["states"].split(",")}
    if params["mode"] != "qa":
        _fail("FIX: the federal treatment must read exempt")
    body: list[str] = []
    mismatches = 0
    for row in rows:
        if len(row) != 7:
            _fail("FIX: a deduction row needs id, type, state and four flags")
        rid, plan, state, fit, fica, futa, sui = row
        state = state.upper()
        if plan not in {"hsa", "fsa", "med"}:
            _fail("FIX: a deduction type must be hsa, fsa or med")
        if state not in allowed_states:
            _fail("FIX: a deduction state is not listed on the parameter line")
        expect = {"fit": "N", "fica": "N", "futa": "N", "sui": "N"}
        if state == "CA" and plan == "hsa":
            expect["fit"] = "Y"
            expect["sui"] = "Y"
        if state == "NJ" and plan == "fsa":
            expect["fit"] = "Y"
            expect["sui"] = "Y"
        actual = {"fit": fit, "fica": fica, "futa": futa, "sui": sui}
        for value in actual.values():
            if value not in {"Y", "N"}:
                _fail("FIX: a taxability flag must be Y or N")
        good = actual == expect
        mismatches += 0 if good else 1
        body.append(f"{rid}: expect={expect['fit']}/{expect['fica']}/{expect['futa']}/{expect['sui']}; status={'OK' if good else 'MISMATCH'}")
    body.extend([
        f"deductions: {len(rows)}",
        f"mismatches: {mismatches}",
        f"verdict: {'PASS' if mismatches == 0 else 'FAIL'}",
    ])
    return body


def _body_sb616(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "rate", "cap", "carry")
    rate = _int(params["rate"], "rate")
    cap = _int(params["cap"], "cap")
    carry = _int(params["carry"], "carry")
    body: list[str] = []
    bad = 0
    for row in rows:
        if len(row) != 4:
            _fail("FIX: an employee row needs id, hours, used and balance")
        rid, hours_text, used_text, balance_text = row
        hours = _dec(hours_text, "hours")
        used = _dec(used_text, "used")
        balance = _dec(balance_text, "balance")
        accrued = min(hours / rate, Decimal(cap))
        good = used <= accrued and balance <= carry
        bad += 0 if good else 1
        body.append(f"{rid}: accrued={_dp(accrued)}; used={_dp(used)}; carry={_dp(balance)}; status={'OK' if good else 'FIX'}")
    body.extend([
        f"employees: {len(rows)}",
        f"bad: {bad}",
        f"verdict: {'PASS' if bad == 0 else 'FAIL'}",
    ])
    return body


def _body_hfwa(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "rate", "cap", "phe")
    rate = _int(params["rate"], "rate")
    cap = _int(params["cap"], "cap")
    phe = _int(params["phe"], "phe")
    body: list[str] = []
    bad = 0
    phe_total = 0
    for row in rows:
        if len(row) != 3:
            _fail("FIX: a ledger row needs id, hours and PHE hours used")
        rid, hours_text, used_text = row
        hours = _dec(hours_text, "hours")
        used = _dec(used_text, "PHE hours used")
        accrued = min(hours / rate, Decimal(cap))
        left = Decimal(phe) - used
        total = accrued + left
        good = used <= phe
        bad += 0 if good else 1
        phe_total += int(used)
        body.append(f"{rid}: regular={_dp(accrued)}; phe_left={_dp(left)}; total={_dp(total)}; status={'OK' if good else 'FIX'}")
    body.extend([
        f"ledger: {len(rows)}",
        f"phe_used: {phe_total}",
        f"verdict: {'PASS' if bad == 0 else 'FAIL'}",
    ])
    return body


def _body_frontload(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "annual", "basis")
    annual = _dec(params["annual"], "annual")
    basis = _int(params["basis"], "basis")
    body: list[str] = []
    short = 0
    shortfall = Decimal(0)
    for row in rows:
        if len(row) != 4:
            _fail("FIX: a tenure row needs id, hire, term and grant")
        rid, hire_text, term_text, grant_text = row
        hire = _iso(hire_text, "hire date")
        term = _iso(term_text, "term date")
        grant = _dec(grant_text, "grant hours")
        days = (term - hire).days + 1
        if days <= 0:
            _fail("FIX: a term date must fall after its hire date")
        statutory = Decimal(_dp(annual * days / basis))
        gap = max(statutory - grant, Decimal(0))
        good = gap == 0
        short += 0 if good else 1
        shortfall += gap
        body.append(f"{rid}: days={days}; statutory={_dp(statutory)}; grant={_dp(grant)}; status={'OK' if good else 'SHORT'}")
    body.extend([
        f"tenures: {len(rows)}",
        f"short: {short}",
        f"shortfall: {_dp(shortfall)}",
        f"verdict: {'PASS' if short == 0 else 'FAIL'}",
    ])
    return body


def _body_plawa(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "rate", "pla", "chi", "general")
    rate = _int(params["rate"], "rate")
    pla = Decimal(_int(params["pla"], "pla"))
    chi = Decimal(_int(params["chi"], "chi"))
    general = Decimal(_int(params["general"], "general"))
    body: list[str] = []
    chi_count = 0
    bad = 0
    for row in rows:
        if len(row) != 3:
            _fail("FIX: a timecard row needs id, city and hours")
        rid, city, hours_text = row
        hours = _dec(hours_text, "hours")
        if city == "IL":
            sick = min(hours / rate, pla)
            extra = Decimal(0)
        elif city == "CHI":
            sick = min(hours / rate, chi)
            extra = general
            chi_count += 1
        else:
            _fail("FIX: a timecard city must be IL or CHI")
        good = sick <= chi and extra <= general
        bad += 0 if good else 1
        body.append(f"{rid}: sick={_dp(sick)}; general={_dp(extra)}; total={_dp(sick + extra)}; status={'OK' if good else 'FIX'}")
    body.extend([
        f"timecards: {len(rows)}",
        f"chi: {chi_count}",
        f"il: {len(rows) - chi_count}",
        f"verdict: {'PASS' if bad == 0 else 'FAIL'}",
    ])
    return body


def _body_esst(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "rate", "cap", "ceiling", "minhours")
    rate = _int(params["rate"], "rate")
    cap = Decimal(_int(params["cap"], "cap"))
    ceiling = Decimal(_int(params["ceiling"], "ceiling"))
    minhours = _int(params["minhours"], "minhours")
    body: list[str] = []
    ineligible = 0
    over = 0
    for row in rows:
        if len(row) != 3:
            _fail("FIX: a worker row needs id, hours and bank")
        rid, hours_text, bank_text = row
        hours = _dec(hours_text, "hours")
        bank = _dec(bank_text, "bank")
        eligible = hours >= minhours
        accrued = min(hours / rate, cap) if eligible else Decimal(0)
        ineligible += 0 if eligible else 1
        over += 1 if bank > ceiling else 0
        body.append(f"{rid}: eligible={'yes' if eligible else 'no'}; accrued={_dp(accrued)}; bank={_dp(bank)}; status={'OK' if eligible and bank <= ceiling else ('WAIT' if not eligible else 'FIX')}")
    body.extend([
        f"workers: {len(rows)}",
        f"ineligible: {ineligible}",
        f"over: {over}",
        f"verdict: {'PASS' if over == 0 else 'HOLD'}",
    ])
    return body


def _body_waitgate(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "nj", "other")
    nj = _int(params["nj"], "nj")
    other = _int(params["other"], "other")
    body: list[str] = []
    mismatches = 0
    unlocked = 0
    for row in rows:
        if len(row) != 4:
            _fail("FIX: a roster row needs id, state, hire date and stated eligibility")
        rid, state, hire_text, stated_text = row
        if state not in {"NJ", "MA", "AZ", "OR"}:
            _fail("FIX: a roster state must be NJ, MA, AZ or OR")
        hire = _iso(hire_text, "hire date")
        gate = nj if state == "NJ" else other
        unlock = _plus(hire, gate)
        good = _flag(stated_text, "stated eligibility") == (today >= unlock)
        unlocked += 1 if today >= unlock else 0
        mismatches += 0 if good else 1
        body.append(f"{rid}: gate={gate}; unlock={unlock.isoformat()}; status={'MATCH' if good else 'MISMATCH'}")
    body.extend([
        f"rosters: {len(rows)}",
        f"unlocked: {unlocked}",
        f"mismatches: {mismatches}",
        f"verdict: {'PASS' if mismatches == 0 else 'FAIL'}",
    ])
    return body


def _body_nypsl(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "headcount", "millions")
    headcount = _int(params["headcount"], "headcount")
    millions = _int(params["millions"], "millions")
    if headcount < 5 and millions <= 1:
        tier, cap, paid = "under5", 40, False
    elif headcount < 100:
        tier, cap, paid = ("5-99" if headcount >= 5 else "under5"), 40, True
    else:
        tier, cap, paid = "100+", 56, True
    body: list[str] = []
    bad = 0
    for row in rows:
        if len(row) != 3:
            _fail("FIX: an hours row needs id, hours and used")
        rid, hours_text, used_text = row
        hours = _dec(hours_text, "hours")
        used = _dec(used_text, "used")
        accrued = min(hours / 30, Decimal(cap))
        good = used <= accrued
        bad += 0 if good else 1
        body.append(f"{rid}: accrued={_dp(accrued)}; used={_dp(used)}; paid={'yes' if paid else 'no'}; status={'OK' if good else 'FIX'}")
    body.extend([
        f"tier: {tier}",
        f"cap: {cap}",
        f"verdict: {'PASS' if bad == 0 else 'FAIL'}",
    ])
    return body


def _body_regrate(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "lookback", "basis")
    _int(params["lookback"], "lookback")
    if params["basis"] != "week":
        _fail("FIX: the regular rate basis must read workweek")
    body: list[str] = []
    short = 0
    shortfall = 0
    for row in rows:
        if len(row) != 7:
            _fail("FIX: a pay line needs id, base, shift, bonus, hours, sick and paid")
        rid, base_text, shift_text, bonus_text, hours_text, sick_text, paid_text = row
        base = _cents(base_text, "base pay")
        shift = _cents(shift_text, "shift pay")
        bonus = _cents(bonus_text, "bonus pay")
        hours = _int(hours_text, "hours")
        sick = _int(sick_text, "sick hours")
        paid = _cents(paid_text, "paid sick pay")
        if hours <= 0 or sick < 0:
            _fail("FIX: pay line hours must be positive")
        rate = int((Decimal(base + shift + bonus) / hours).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        required = int((Decimal(rate) * sick).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        gap = max(required - paid, 0)
        short += 1 if gap else 0
        shortfall += gap
        body.append(f"{rid}: regrate={_money(rate)}; required={_money(required)}; paid={_money(paid)}; status={'OK' if gap == 0 else 'SHORT'}")
    body.extend([
        f"paylines: {len(rows)}",
        f"short: {short}",
        f"shortfall: {_money(shortfall)}",
        f"verdict: {'PASS' if short == 0 else 'FAIL'}",
    ])
    return body


def _body_wa(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "rate", "gate", "carry")
    rate = _int(params["rate"], "rate")
    gate = _int(params["gate"], "gate")
    carry = Decimal(_int(params["carry"], "carry"))
    body: list[str] = []
    over = 0
    for row in rows:
        if len(row) != 4:
            _fail("FIX: a worked row needs id, hire, hours and balance")
        rid, hire_text, hours_text, balance_text = row
        hire = _iso(hire_text, "hire date")
        hours = _dec(hours_text, "hours")
        balance = _dec(balance_text, "balance")
        eligible = (today - hire).days >= gate
        accrued = hours / rate
        rolled = min(balance, carry)
        excess = max(balance - carry, Decimal(0))
        over += 1 if excess > 0 else 0
        body.append(f"{rid}: accrued={_dp(accrued)}; carry={_dp(rolled)}; eligible={'yes' if eligible else 'no'}; status={'OK' if excess == 0 else 'FIX'}")
    body.extend([
        f"worked: {len(rows)}",
        f"over: {over}",
        f"verdict: {'PASS' if over == 0 else 'HOLD'}",
    ])
    return body


def _body_std(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "illness", "accident", "pct", "cap")
    illness = _int(params["illness"], "illness")
    accident = _int(params["accident"], "accident")
    pct = _dec(params["pct"], "pct")
    cap = _dec(params["cap"], "cap")
    body: list[str] = []
    short = 0
    total_need = Decimal(0)
    for row in rows:
        if len(row) != 4:
            _fail("FIX: a claim row needs id, salary, type and PTO hours")
        rid, salary_text, kind, pto_text = row
        salary = _dec(salary_text, "salary")
        pto = _dec(pto_text, "PTO hours")
        if kind == "illness":
            wait = illness
        elif kind == "accident":
            wait = accident
        else:
            _fail("FIX: a claim type must be illness or accident")
        weekly = salary / 52
        std = min(weekly * pct / 100, cap)
        bridge = weekly * (100 - pct) / 100
        hourly = salary / (52 * 40)
        need = (Decimal(wait * 8) + bridge / hourly).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        good = pto >= need
        short += 0 if good else 1
        total_need += need
        body.append(f"{rid}: weekly={_dp(weekly)}; std={_dp(std)}; bridge={_dp(bridge)}; pto_need={_dp(need)}; status={'OK' if good else 'SHORT'}")
    body.extend([
        f"claims: {len(rows)}",
        f"short: {short}",
        f"pto_need: {_dp(total_need)}",
        f"verdict: {'PASS' if short == 0 else 'HOLD'}",
    ])
    return body


def _body_tb(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "flu", "tb")
    flu_window = _int(params["flu"], "flu")
    tb_steps = _int(params["tb"], "tb")
    body: list[str] = []
    clear = 0
    for row in rows:
        if len(row) != 6:
            _fail("FIX: a clinician row needs id, TB step count, three immunity flags and a flu date")
        rid, steps_text, mmr_text, varicella_text, hepb_text, flu_text = row
        steps = _int(steps_text, "TB step count")
        immune = sum(1 for value in (mmr_text, varicella_text, hepb_text) if _flag(value, "immunity flag"))
        flu = _iso(flu_text, "flu date")
        flu_days = (today - flu).days
        good = steps >= tb_steps and immune == 3 and 0 <= flu_days <= flu_window
        clear += 1 if good else 0
        body.append(f"{rid}: tb={steps}; immune={immune}; flu_days={flu_days}; status={'CLEAR' if good else 'BLOCKED'}")
    body.extend([
        f"clinicians: {len(rows)}",
        f"clear: {clear}",
        f"blocked: {len(rows) - clear}",
        f"verdict: {'PASS' if clear == len(rows) else 'HOLD'}",
    ])
    return body


BODIES = {
    "hr-screen-osha-hazwoper-gate": _body_hazwoper,
    "hr-screen-reapply-cooldown-gate": _body_cooldown,
    "hr-screen-recruiter-req-load": _body_reqload,
    "hr-screen-rehire-cooldown-check": _body_rehire,
    "hr-screen-shift-coverage-match": _body_shift,
    "hr-screen-typed-skills-test-qa": _body_typing,
    "hr-screen-union-apprentice-tier": _body_union,
    "hr-screen-weighted-rubric-score": _body_rubric,
    "hr-sec125-pretax-taxability-qa": _body_sec125,
    "hr-sick-ca-sb616-accrual-cap": _body_sb616,
    "hr-sick-co-hfwa-phe-ledger": _body_hfwa,
    "hr-sick-frontload-vs-accrual": _body_frontload,
    "hr-sick-il-plawa-chicago-dual": _body_plawa,
    "hr-sick-mn-esst-accrual-cap": _body_esst,
    "hr-sick-nj-ma-az-or-wait-gate": _body_waitgate,
    "hr-sick-ny-employer-size-tier": _body_nypsl,
    "hr-sick-regular-rate-payout": _body_regrate,
    "hr-sick-wa-unlimited-accrual": _body_wa,
    "hr-std-elimination-salary-coord": _body_std,
    "hr-tb-immunization-clinical": _body_tb,
}


def answer_lines(brief: dict[str, object]) -> list[str]:
    owner = str(brief["owner"])
    body = BODIES[owner](brief["params"], brief["rows"], brief["date"])
    lines = [f"entity: {brief['entity']}", f"date: {brief['date_text']}"] + body
    digest = _proof_digest(owner, str(brief["entity"]), str(brief["date_text"]),
                           str(brief["param_raw"]), str(brief["record_raw"]), body)
    lines.append(f"proof: {digest}")
    return lines


def _extract_card(raw: str) -> dict[str, object]:
    text = (raw or "").strip()
    if not text:
        _fail("FIX: reply is empty; print one JSON object with task_id and lines")
    if text.startswith("```"):
        text = text.strip("`").strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        _fail("FIX: reply must be one JSON object with task_id and lines")
    try:
        card = json.loads(text[start:end + 1])
    except ValueError:
        _fail("FIX: reply must be one valid JSON object")
    if not isinstance(card, dict):
        _fail("FIX: reply must be one JSON object with task_id and lines")
    if set(card) != TOP_KEYS:
        _fail("FIX: the object needs exactly task_id and lines")
    task_id = card["task_id"]
    lines = card["lines"]
    if not isinstance(task_id, str):
        _fail("FIX: task_id must be a string")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        _fail("FIX: lines must be an array of strings")
    if len(lines) < 2 or len(lines) > 16:
        _fail("FIX: lines must hold between two and sixteen strings")
    for line in lines:
        if "<" in line or ">" in line:
            _fail("FIX: remove the angle bracket placeholder from every line")
    return card


def _grounded(brief: dict[str, object], raw_input: str, lines: list[str]) -> list[str]:
    entity = str(brief["entity"])
    date_text = str(brief["date_text"])
    if entity not in raw_input:
        return ["FIX: the entity name does not copy the brief"]
    if date_text not in raw_input:
        return ["FIX: the Date value does not copy the brief"]
    if f"entity: {entity}" not in lines:
        return ["FIX: the answer entity row does not copy the brief"]
    if f"date: {date_text}" not in lines:
        return ["FIX: the answer date row does not copy the brief"]
    for row in brief["rows"]:
        rid = row[0]
        if rid not in raw_input:
            return ["FIX: a record id does not copy the brief"]
        if not any(line.startswith(rid + ": ") for line in lines):
            return ["FIX: a record row is missing from the answer"]
    return []


def check_runtime(input_text: str, output: str) -> list[str]:
    try:
        card = _extract_card(output)
    except BriefError as exc:
        return [str(exc)]
    try:
        brief = parse_brief(input_text)
    except BriefError as exc:
        return [str(exc)]
    owner = str(brief["owner"])
    if card["task_id"] != owner:
        return ["FIX: task_id must equal the task named by the brief key signature"]
    try:
        wanted = answer_lines(brief)
    except BriefError as exc:
        return [str(exc)]
    lines = list(card["lines"])
    if lines != wanted:
        if lines and lines[-1].startswith("proof: ") and lines[-1] != wanted[-1]:
            return ["FIX: the proof digest does not cover the answer lines"]
        return [CHECK_FIX[owner]]
    problems = _grounded(brief, input_text, lines)
    if problems:
        return problems
    return []


def _out(lines: list[str], key: str) -> str:
    prefix = key + ": "
    for line in lines:
        if line.startswith(prefix):
            return line[len(prefix):]
    raise BriefError("FIX: the answer is missing " + key)


def _row_fields(lines: list[str], rid: str) -> dict[str, str]:
    prefix = rid + ": "
    for line in lines:
        if line.startswith(prefix):
            out: dict[str, str] = {}
            for part in line[len(prefix):].split("; "):
                key, sep, value = part.partition("=")
                if sep:
                    out[key] = value
            return out
    raise BriefError("FIX: the answer is missing record " + rid)


def _eq(problems: list[str], actual: str, wanted: str, message: str) -> None:
    if actual != wanted:
        problems.append("FIX: " + message)


def _grade_hazwoper(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows, today = brief["params"], brief["rows"], brief["date"]
    window = _int(params["window"], "window")
    minhours = _int(params["minhours"], "minhours")
    ok = 0
    for row in rows:
        rid, initial, refresher, hours = row
        initial_day = _iso(initial, "initial certificate date")
        refresher_day = _iso(refresher, "refresher date")
        days = (today - refresher_day).days
        good = initial_day <= today and refresher_day >= initial_day and 0 <= days <= window and _int(hours, "hours") >= minhours
        ok += 1 if good else 0
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("status", ""), "OK" if good else "LAPSED", "a HAZWOPER status is wrong")
        _eq(problems, fields.get("days", ""), str(days), "a HAZWOPER day count is wrong")
        _eq(problems, fields.get("due", ""), _plus(refresher_day, window).isoformat(), "a HAZWOPER due date is wrong")
    _eq(problems, _out(lines, "ok"), str(ok), "the HAZWOPER ok count is wrong")
    _eq(problems, _out(lines, "lapsed"), str(len(rows) - ok), "the HAZWOPER lapsed count is wrong")
    _eq(problems, _out(lines, "verdict"), "PASS" if ok == len(rows) else "FAIL", "the HAZWOPER verdict is wrong")
    return problems


def _grade_cooldown(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows, today = brief["params"], brief["rows"], brief["date"]
    window = _int(params["window"], "window")
    blocked = 0
    for row in rows:
        rid, family, prior_text = row
        days = (today - _iso(prior_text, "prior date")).days
        held = family == params["family"] and 0 <= days < window
        blocked += 1 if held else 0
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("status", ""), "BLOCKED" if held else "CLEAR", "a cooldown status is wrong")
        _eq(problems, fields.get("days", ""), str(days), "a cooldown day count is wrong")
    _eq(problems, _out(lines, "blocked"), str(blocked), "the cooldown blocked count is wrong")
    _eq(problems, _out(lines, "clear"), str(len(rows) - blocked), "the cooldown clear count is wrong")
    return problems


def _grade_reqload(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params = brief["params"]
    cap = _int(params["cap"], "cap")
    weight = {"low": _int(params["low"], "low"), "med": _int(params["med"], "med"),
              "high": _int(params["high"], "high")}
    loads: dict[str, int] = {}
    moved = 0
    for row in brief["rows"]:
        rid, original, level = row
        fields = _row_fields(lines, rid)
        owner = fields.get("owner", "")
        _eq(problems, fields.get("weight", ""), str(weight[level]), "a requisition weight is wrong")
        if owner != original:
            moved += 1
        loads[owner] = loads.get(owner, 0) + weight[level]
    for owner, load in loads.items():
        fields = _row_fields(lines, owner)
        _eq(problems, fields.get("load", ""), str(load), "a recruiter load does not sum its requisitions")
        _eq(problems, fields.get("over", ""), str(max(0, load - cap)), "a recruiter overload is wrong")
    _eq(problems, _out(lines, "moves"), str(moved), "the reassignment move count is wrong")
    _eq(problems, _out(lines, "verdict"),
        "BALANCED" if all(load <= cap for load in loads.values()) else "OVER", "the load verdict is wrong")
    return problems


def _grade_rehire(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows, today = brief["params"], brief["rows"], brief["date"]
    vol = _int(params["vol"], "vol")
    rif = _int(params["rif"], "rif")
    clear = wait = block = 0
    for row in rows:
        rid, sep_text, code = row
        sep = _iso(sep_text, "separation date")
        if code == "FORCAUSE":
            wanted_status, wanted_available = "BLOCK", "never"
            block += 1
        else:
            available = _plus(sep, vol if code == "VOL" else rif)
            wanted_available = available.isoformat()
            wanted_status = "CLEAR" if today >= available else "WAIT"
            clear += 1 if wanted_status == "CLEAR" else 0
            wait += 1 if wanted_status == "WAIT" else 0
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("status", ""), wanted_status, "a rehire status is wrong")
        _eq(problems, fields.get("available", ""), wanted_available, "a rehire available date is wrong")
    _eq(problems, _out(lines, "clear"), str(clear), "the rehire clear count is wrong")
    _eq(problems, _out(lines, "wait"), str(wait), "the rehire wait count is wrong")
    _eq(problems, _out(lines, "block"), str(block), "the rehire block count is wrong")
    return problems


def _grade_shift(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    template = _windows(params["template"], "template")
    total = sum(end - start for spans in template.values() for start, end in spans)
    passed = 0
    for row in rows:
        rid, availability_text = row
        available = _windows(availability_text, "availability")
        covered = 0
        for day, spans in template.items():
            for start, end in spans:
                for low, high in available.get(day, []):
                    covered += max(0, min(end, high) - max(start, low))
        pct = _pct(Decimal(covered), Decimal(total))
        good = Decimal(pct) >= _dec(params["minpct"], "minpct")
        passed += 1 if good else 0
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("covered", ""), str(covered), "a covered minute count is wrong")
        _eq(problems, fields.get("pct", ""), pct, "a fit percentage is wrong")
        _eq(problems, fields.get("status", ""), "PASS" if good else "FAIL", "a fit status is wrong")
    _eq(problems, _out(lines, "template_min"), str(total), "the template minute total is wrong")
    _eq(problems, _out(lines, "pass"), str(passed), "the fit pass count is wrong")
    return problems


def _grade_typing(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    passed = 0
    for row in rows:
        rid, chars_text, errors_text, minutes_text = row
        chars = _int(chars_text, "chars")
        errors = _int(errors_text, "errors")
        minutes = _int(minutes_text, "minutes")
        net = (Decimal(chars) / 5 - errors) / minutes
        accuracy = Decimal(chars - errors) * 100 / chars
        good = net >= _dec(params["minwpm"], "minwpm") and accuracy >= _dec(params["minacc"], "minacc")
        passed += 1 if good else 0
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("netwpm", ""), _dp(net), "a net WPM figure is wrong")
        _eq(problems, fields.get("accuracy", ""), _dp(accuracy), "an accuracy percentage is wrong")
        _eq(problems, fields.get("status", ""), "PASS" if good else "FAIL", "a typing status is wrong")
    _eq(problems, _out(lines, "passed"), str(passed), "the typing pass count is wrong")
    return problems


def _grade_union(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    maxratio = _int(params["maxratio"], "maxratio")
    minjourney = _int(params["minjourney"], "minjourney")
    passed = 0
    for row in rows:
        rid, journey_text, apprentice_text = row
        journey = _int(journey_text, "journey")
        apprentice = _int(apprentice_text, "apprentice")
        allowed = journey * maxratio
        good = journey >= minjourney and apprentice <= allowed
        passed += 1 if good else 0
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("allowed", ""), str(allowed), "an allowed apprentice count is wrong")
        _eq(problems, fields.get("status", ""), "PASS" if good else "FAIL", "a union ratio status is wrong")
        if journey:
            _eq(problems, fields.get("ratio", ""), _dp(Decimal(apprentice) / journey), "an apprentice ratio is wrong")
    _eq(problems, _out(lines, "pass"), str(passed), "the union pass count is wrong")
    return problems


def _grade_rubric(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    weights = [_int(part, "weight") for part in params["weights"].split("/")]
    knock = _int(params["knock"], "knock")
    qualified: list[tuple[Decimal, str]] = []
    for row in rows:
        rid = row[0]
        scores = [_int(value, "score") for value in row[1:]]
        total = sum(Decimal(score) * weight for score, weight in zip(scores, weights)) / 100
        ok = all(score >= knock for score in scores)
        if ok:
            qualified.append((total, rid))
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("score", ""), _dp(total), "a weighted rubric score is wrong")
        _eq(problems, fields.get("status", ""), "QUALIFIED" if ok else "KNOCKED", "a knockout flag is wrong")
    top = sorted(qualified, key=lambda item: (-item[0], item[1]))[0][1] if qualified else "none"
    _eq(problems, _out(lines, "qualified"), str(len(qualified)), "the qualified count is wrong")
    _eq(problems, _out(lines, "top"), top, "the rubric rank is wrong")
    return problems


def _grade_sec125(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    mismatches = 0
    for row in brief["rows"]:
        rid, plan, state, fit, fica, futa, sui = row
        expect = {"fit": "N", "fica": "N", "futa": "N", "sui": "N"}
        if state == "CA" and plan == "hsa":
            expect["fit"] = "Y"
            expect["sui"] = "Y"
        if state == "NJ" and plan == "fsa":
            expect["fit"] = "Y"
            expect["sui"] = "Y"
        actual = {"fit": fit, "fica": fica, "futa": futa, "sui": sui}
        good = actual == expect
        mismatches += 0 if good else 1
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("expect", ""), "/".join(expect[key] for key in ("fit", "fica", "futa", "sui")),
            "a taxability expectation is wrong")
        _eq(problems, fields.get("status", ""), "OK" if good else "MISMATCH", "a taxability status is wrong")
    _eq(problems, _out(lines, "mismatches"), str(mismatches), "the taxability mismatch count is wrong")
    return problems


def _grade_sb616(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    rate = _int(params["rate"], "rate")
    cap = Decimal(_int(params["cap"], "cap"))
    carry = Decimal(_int(params["carry"], "carry"))
    bad = 0
    for row in rows:
        rid, hours_text, used_text, balance_text = row
        accrued = min(_dec(hours_text, "hours") / rate, cap)
        used = _dec(used_text, "used")
        balance = _dec(balance_text, "balance")
        good = used <= accrued and balance <= carry
        bad += 0 if good else 1
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("accrued", ""), _dp(accrued), "an SB616 accrual is wrong")
        _eq(problems, fields.get("status", ""), "OK" if good else "FIX", "an SB616 status is wrong")
    _eq(problems, _out(lines, "bad"), str(bad), "the SB616 bad count is wrong")
    return problems


def _grade_hfwa(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    rate = _int(params["rate"], "rate")
    cap = Decimal(_int(params["cap"], "cap"))
    phe = _int(params["phe"], "phe")
    bad = 0
    total_used = 0
    for row in rows:
        rid, hours_text, used_text = row
        accrued = min(_dec(hours_text, "hours") / rate, cap)
        used = _dec(used_text, "PHE used")
        left = Decimal(phe) - used
        good = used <= phe
        bad += 0 if good else 1
        total_used += int(used)
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("regular", ""), _dp(accrued), "an HFWA regular bank is wrong")
        _eq(problems, fields.get("phe_left", ""), _dp(left), "an HFWA PHE balance is wrong")
        _eq(problems, fields.get("total", ""), _dp(accrued + left), "an HFWA total is wrong")
    _eq(problems, _out(lines, "phe_used"), str(total_used), "the PHE used total is wrong")
    _eq(problems, _out(lines, "verdict"), "PASS" if bad == 0 else "FAIL", "the HFWA verdict is wrong")
    return problems


def _grade_frontload(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    annual = _dec(params["annual"], "annual")
    basis = _int(params["basis"], "basis")
    short = 0
    shortfall = Decimal(0)
    for row in rows:
        rid, hire_text, term_text, grant_text = row
        hire = _iso(hire_text, "hire")
        term = _iso(term_text, "term")
        grant = _dec(grant_text, "grant")
        days = (term - hire).days + 1
        statutory = Decimal(_dp(annual * days / basis))
        gap = max(statutory - grant, Decimal(0))
        short += 0 if gap == 0 else 1
        shortfall += gap
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("days", ""), str(days), "a service day count is wrong")
        _eq(problems, fields.get("statutory", ""), _dp(statutory), "a statutory accrual is wrong")
        _eq(problems, fields.get("status", ""), "OK" if gap == 0 else "SHORT", "a frontload status is wrong")
    _eq(problems, _out(lines, "short"), str(short), "the short grant count is wrong")
    _eq(problems, _out(lines, "shortfall"), _dp(shortfall), "the grant shortfall total is wrong")
    return problems


def _grade_plawa(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    rate = _int(params["rate"], "rate")
    pla = Decimal(_int(params["pla"], "pla"))
    chi = Decimal(_int(params["chi"], "chi"))
    general = Decimal(_int(params["general"], "general"))
    chi_count = 0
    for row in rows:
        rid, city, hours_text = row
        hours = _dec(hours_text, "hours")
        if city == "CHI":
            sick = min(hours / rate, chi)
            extra = general
            chi_count += 1
        else:
            sick = min(hours / rate, pla)
            extra = Decimal(0)
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("sick", ""), _dp(sick), "a sick bank is wrong")
        _eq(problems, fields.get("general", ""), _dp(extra), "a general leave bank is wrong")
        _eq(problems, fields.get("total", ""), _dp(sick + extra), "a dual bank total is wrong")
    _eq(problems, _out(lines, "chi"), str(chi_count), "the Chicago timecard count is wrong")
    _eq(problems, _out(lines, "il"), str(len(rows) - chi_count), "the Illinois timecard count is wrong")
    return problems


def _grade_esst(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    rate = _int(params["rate"], "rate")
    cap = Decimal(_int(params["cap"], "cap"))
    ceiling = Decimal(_int(params["ceiling"], "ceiling"))
    minhours = _int(params["minhours"], "minhours")
    ineligible = over = 0
    for row in rows:
        rid, hours_text, bank_text = row
        hours = _dec(hours_text, "hours")
        bank = _dec(bank_text, "bank")
        eligible = hours >= minhours
        accrued = min(hours / rate, cap) if eligible else Decimal(0)
        ineligible += 0 if eligible else 1
        over += 1 if bank > ceiling else 0
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("eligible", ""), "yes" if eligible else "no", "an ESST eligibility flag is wrong")
        _eq(problems, fields.get("accrued", ""), _dp(accrued), "an ESST accrual is wrong")
    _eq(problems, _out(lines, "ineligible"), str(ineligible), "the ESST ineligible count is wrong")
    _eq(problems, _out(lines, "over"), str(over), "the ESST bank ceiling count is wrong")
    return problems


def _grade_waitgate(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows, today = brief["params"], brief["rows"], brief["date"]
    nj = _int(params["nj"], "nj")
    other = _int(params["other"], "other")
    unlocked = mismatches = 0
    for row in rows:
        rid, state, hire_text, stated_text = row
        hire = _iso(hire_text, "hire")
        gate = nj if state == "NJ" else other
        unlock = _plus(hire, gate)
        ready = today >= unlock
        good = _flag(stated_text, "stated") == ready
        unlocked += 1 if ready else 0
        mismatches += 0 if good else 1
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("gate", ""), str(gate), "a waiting-period gate is wrong")
        _eq(problems, fields.get("unlock", ""), unlock.isoformat(), "a waiting-period unlock date is wrong")
        _eq(problems, fields.get("status", ""), "MATCH" if good else "MISMATCH", "a wait-gate status is wrong")
    _eq(problems, _out(lines, "unlocked"), str(unlocked), "the unlocked count is wrong")
    _eq(problems, _out(lines, "mismatches"), str(mismatches), "the wait-gate mismatch count is wrong")
    return problems


def _grade_nypsl(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    headcount = _int(params["headcount"], "headcount")
    millions = _int(params["millions"], "millions")
    if headcount < 5 and millions <= 1:
        tier, cap, paid = "under5", 40, False
    elif headcount < 100:
        tier, cap, paid = ("5-99" if headcount >= 5 else "under5"), 40, True
    else:
        tier, cap, paid = "100+", 56, True
    bad = 0
    for row in rows:
        rid, hours_text, used_text = row
        accrued = min(_dec(hours_text, "hours") / 30, Decimal(cap))
        used = _dec(used_text, "used")
        good = used <= accrued
        bad += 0 if good else 1
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("accrued", ""), _dp(accrued), "an NY PSL accrual is wrong")
        _eq(problems, fields.get("paid", ""), "yes" if paid else "no", "an NY paid flag is wrong")
        _eq(problems, fields.get("status", ""), "OK" if good else "FIX", "an NY PSL status is wrong")
    _eq(problems, _out(lines, "tier"), tier, "the NY employer tier is wrong")
    _eq(problems, _out(lines, "cap"), str(cap), "the NY PSL cap is wrong")
    return problems


def _grade_regrate(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    short = shortfall = 0
    for row in brief["rows"]:
        rid, base_text, shift_text, bonus_text, hours_text, sick_text, paid_text = row
        total = _cents(base_text, "base") + _cents(shift_text, "shift") + _cents(bonus_text, "bonus")
        hours = _int(hours_text, "hours")
        sick = _int(sick_text, "sick")
        paid = _cents(paid_text, "paid")
        rate = int((Decimal(total) / hours).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        required = int((Decimal(rate) * sick).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        gap = max(required - paid, 0)
        short += 1 if gap else 0
        shortfall += gap
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("regrate", ""), _money(rate), "a regular rate is wrong")
        _eq(problems, fields.get("required", ""), _money(required), "a required sick pay is wrong")
        _eq(problems, fields.get("status", ""), "OK" if gap == 0 else "SHORT", "a regular-rate status is wrong")
    _eq(problems, _out(lines, "short"), str(short), "the short sick pay line count is wrong")
    _eq(problems, _out(lines, "shortfall"), _money(shortfall), "the sick pay shortfall is wrong")
    return problems


def _grade_wa(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows, today = brief["params"], brief["rows"], brief["date"]
    rate = _int(params["rate"], "rate")
    gate = _int(params["gate"], "gate")
    carry = Decimal(_int(params["carry"], "carry"))
    over = 0
    for row in rows:
        rid, hire_text, hours_text, balance_text = row
        hire = _iso(hire_text, "hire")
        hours = _dec(hours_text, "hours")
        balance = _dec(balance_text, "balance")
        eligible = (today - hire).days >= gate
        excess = max(balance - carry, Decimal(0))
        over += 1 if excess > 0 else 0
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("accrued", ""), _dp(hours / rate), "a WA accrual is wrong")
        _eq(problems, fields.get("carry", ""), _dp(min(balance, carry)), "a WA carryover is wrong")
        _eq(problems, fields.get("eligible", ""), "yes" if eligible else "no", "a WA eligibility flag is wrong")
        _eq(problems, fields.get("status", ""), "OK" if excess == 0 else "FIX", "a WA carryover status is wrong")
    _eq(problems, _out(lines, "over"), str(over), "the WA over-carry count is wrong")
    return problems


def _grade_std(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows = brief["params"], brief["rows"]
    illness = _int(params["illness"], "illness")
    accident = _int(params["accident"], "accident")
    pct = _dec(params["pct"], "pct")
    cap = _dec(params["cap"], "cap")
    short = 0
    total_need = Decimal(0)
    for row in rows:
        rid, salary_text, kind, pto_text = row
        salary = _dec(salary_text, "salary")
        pto = _dec(pto_text, "pto")
        wait = illness if kind == "illness" else accident
        weekly = salary / 52
        std = min(weekly * pct / 100, cap)
        bridge = weekly * (100 - pct) / 100
        need = (Decimal(wait * 8) + bridge / (salary / (52 * 40))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        short += 0 if pto >= need else 1
        total_need += need
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("weekly", ""), _dp(weekly), "a weekly wage is wrong")
        _eq(problems, fields.get("std", ""), _dp(std), "an STD payout is wrong")
        _eq(problems, fields.get("bridge", ""), _dp(bridge), "an STD bridge is wrong")
        _eq(problems, fields.get("pto_need", ""), _dp(need), "an STD PTO need is wrong")
        _eq(problems, fields.get("status", ""), "OK" if pto >= need else "SHORT", "an STD status is wrong")
    _eq(problems, _out(lines, "short"), str(short), "the STD short PTO count is wrong")
    _eq(problems, _out(lines, "pto_need"), _dp(total_need), "the STD PTO total is wrong")
    return problems


def _grade_tb(brief: dict[str, object], lines: list[str]) -> list[str]:
    problems: list[str] = []
    params, rows, today = brief["params"], brief["rows"], brief["date"]
    flu_window = _int(params["flu"], "flu")
    tb_steps = _int(params["tb"], "tb")
    clear = 0
    for row in rows:
        rid, steps_text, mmr, varicella, hepb, flu_text = row
        steps = _int(steps_text, "TB step count")
        immune = sum(1 for value in (mmr, varicella, hepb) if value == "yes")
        flu_days = (today - _iso(flu_text, "flu")).days
        good = steps >= tb_steps and immune == 3 and 0 <= flu_days <= flu_window
        clear += 1 if good else 0
        fields = _row_fields(lines, rid)
        _eq(problems, fields.get("tb", ""), str(steps), "a TB step count is wrong")
        _eq(problems, fields.get("immune", ""), str(immune), "an immunity count is wrong")
        _eq(problems, fields.get("flu_days", ""), str(flu_days), "a flu age is wrong")
        _eq(problems, fields.get("status", ""), "CLEAR" if good else "BLOCKED", "a clearance status is wrong")
    _eq(problems, _out(lines, "clear"), str(clear), "the clearance count is wrong")
    _eq(problems, _out(lines, "blocked"), str(len(rows) - clear), "the blocked count is wrong")
    return problems


GRADERS = {
    "hr-screen-osha-hazwoper-gate": _grade_hazwoper,
    "hr-screen-reapply-cooldown-gate": _grade_cooldown,
    "hr-screen-recruiter-req-load": _grade_reqload,
    "hr-screen-rehire-cooldown-check": _grade_rehire,
    "hr-screen-shift-coverage-match": _grade_shift,
    "hr-screen-typed-skills-test-qa": _grade_typing,
    "hr-screen-union-apprentice-tier": _grade_union,
    "hr-screen-weighted-rubric-score": _grade_rubric,
    "hr-sec125-pretax-taxability-qa": _grade_sec125,
    "hr-sick-ca-sb616-accrual-cap": _grade_sb616,
    "hr-sick-co-hfwa-phe-ledger": _grade_hfwa,
    "hr-sick-frontload-vs-accrual": _grade_frontload,
    "hr-sick-il-plawa-chicago-dual": _grade_plawa,
    "hr-sick-mn-esst-accrual-cap": _grade_esst,
    "hr-sick-nj-ma-az-or-wait-gate": _grade_waitgate,
    "hr-sick-ny-employer-size-tier": _grade_nypsl,
    "hr-sick-regular-rate-payout": _grade_regrate,
    "hr-sick-wa-unlimited-accrual": _grade_wa,
    "hr-std-elimination-salary-coord": _grade_std,
    "hr-tb-immunization-clinical": _grade_tb,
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
    want_lines = expected.get("lines")
    if not isinstance(want_lines, list) or card["lines"] != want_lines:
        return ["FIX: the answer lines do not match the expected card"]
    if expected.get("task_id") != brief["owner"]:
        return ["FIX: the expected card task id does not match the brief"]
    if not isinstance(want_lines[-1] if want_lines else None, str):
        return ["FIX: the expected card has no proof row"]
    return GRADERS[str(brief["owner"])](brief, list(card["lines"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check one rendered HR answer card")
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
    problems = check_runtime(case.get("input", ""), output) if phase == "runtime" else check_grade(case, output)
    for problem in problems:
        print(problem)
    if problems:
        return 1
    if phase == "runtime":
        print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
