#!/usr/bin/env python3
"""Deterministic renderer for the hr-screen-osha-hazwoper-gate family skill.

A candidate copies one four-line HR brief into a two-key card. This renderer
parses the brief tolerantly, routes it by the unique line-three and line-four
keys, and dispatches to one of twenty dedicated HR solvers. It prints one
canonical compact JSON card with task_id and answer lines, ending in a
sixteen-hex proof row. All math is Decimal with ROUND_HALF_UP.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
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
CARD_KEYS = {"task_id", "lines"}
YES_NO = {"yes", "no"}
CAL = datetime.date


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


TOP_OWNER: dict[str, tuple[str, str]] = {}
for _tid in TASK_IDS:
    TOP_OWNER[_norm(PARAM_KEY[_tid])] = ("param", _tid)
    TOP_OWNER[_norm(RECORD_KEY[_tid])] = ("record", _tid)
CUE_NORM = {_norm(cue): tid for tid, cue in CUES.items()}


class CardError(ValueError):
    """A rule-only card fault."""


def _fail(message: str) -> None:
    raise CardError(message)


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


def _date(text: str, label: str) -> CAL:
    raw = str(text).strip()
    if not DATE_RE.match(raw):
        _fail(f"FIX: {label} must be written YYYY-MM-DD")
    try:
        return CAL(int(raw[0:4]), int(raw[5:7]), int(raw[8:10]))
    except ValueError:
        _fail(f"FIX: {label} must be a real calendar date")


def _plus(day: CAL, days: int) -> CAL:
    return day + datetime.timedelta(days=days)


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


def _parse_brief(lines: list[str]) -> dict[str, object]:
    token = ""
    entity = ""
    date_text = ""
    data: list[list[str]] = []
    for entry in lines:
        if not isinstance(entry, str):
            _fail("FIX: every brief line must be a string")
    expanded: list[str] = []
    for entry in lines:
        expanded.extend(str(entry).replace("\r", "\n").split("\n"))
    for raw in expanded:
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
    params = [(label, text) for label, text in data if TOP_OWNER[label][0] == "param"]
    records = [(label, text) for label, text in data if TOP_OWNER[label][0] == "record"]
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
        "date": _date(date_text, "Date"),
        "param_raw": param_raw,
        "record_raw": record_raw,
    }


def proof_of(task_id: str, entity: str, date_text: str, param_raw: str, record_raw: str, body: list[str]) -> str:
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


def _solve_hazwoper(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "window", "minhours")
    window = _int(params["window"], "window")
    minhours = _int(params["minhours"], "minhours")
    body: list[str] = []
    ok = 0
    for row in rows:
        if len(row) != 4:
            _fail("FIX: a HAZWOPER row needs id, initial, refresher and hours")
        rid, initial, refresher, hours = row
        initial_day = _date(initial, "initial certificate date")
        refresher_day = _date(refresher, "refresher date")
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


def _solve_cooldown(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "window", "family")
    window = _int(params["window"], "window")
    family = params["family"].strip()
    body: list[str] = []
    blocked = 0
    for row in rows:
        if len(row) != 3:
            _fail("FIX: a cooldown row needs id, family and prior date")
        rid, job_family, prior_text = row
        prior = _date(prior_text, "prior loop date")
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


def _solve_reqload(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_rehire(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
    _need(params, "vol", "rif")
    vol = _int(params["vol"], "vol")
    rif = _int(params["rif"], "rif")
    body: list[str] = []
    clear = wait = block = 0
    for row in rows:
        if len(row) != 3:
            _fail("FIX: a separation row needs id, separation date and code")
        rid, sep_text, code = row
        sep = _date(sep_text, "separation date")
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


def _solve_shift(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_typing(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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
        accuracy = (Decimal(chars - errors) * 100 / chars)
        good = net >= minwpm and accuracy >= minacc
        passed += 1 if good else 0
        body.append(f"{rid}: netwpm={_dp(net)}; accuracy={_dp(accuracy)}; status={'PASS' if good else 'FAIL'}")
    body.extend([
        f"testrows: {len(rows)}",
        f"passed: {passed}",
        f"verdict: {'PASS' if passed == len(rows) else 'HOLD'}",
    ])
    return body


def _solve_union(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_rubric(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_sec125(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_sb616(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_hfwa(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_frontload(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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
        hire = _date(hire_text, "hire date")
        term = _date(term_text, "term date")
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


def _solve_plawa(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_esst(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_waitgate(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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
        hire = _date(hire_text, "hire date")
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


def _solve_nypsl(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_regrate(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_wa(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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
        hire = _date(hire_text, "hire date")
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


def _solve_std(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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


def _solve_tb(params: dict[str, str], rows: list[list[str]], today: CAL) -> list[str]:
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
        flu = _date(flu_text, "flu date")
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


SOLVERS = {
    "hr-screen-osha-hazwoper-gate": _solve_hazwoper,
    "hr-screen-reapply-cooldown-gate": _solve_cooldown,
    "hr-screen-recruiter-req-load": _solve_reqload,
    "hr-screen-rehire-cooldown-check": _solve_rehire,
    "hr-screen-shift-coverage-match": _solve_shift,
    "hr-screen-typed-skills-test-qa": _solve_typing,
    "hr-screen-union-apprentice-tier": _solve_union,
    "hr-screen-weighted-rubric-score": _solve_rubric,
    "hr-sec125-pretax-taxability-qa": _solve_sec125,
    "hr-sick-ca-sb616-accrual-cap": _solve_sb616,
    "hr-sick-co-hfwa-phe-ledger": _solve_hfwa,
    "hr-sick-frontload-vs-accrual": _solve_frontload,
    "hr-sick-il-plawa-chicago-dual": _solve_plawa,
    "hr-sick-mn-esst-accrual-cap": _solve_esst,
    "hr-sick-nj-ma-az-or-wait-gate": _solve_waitgate,
    "hr-sick-ny-employer-size-tier": _solve_nypsl,
    "hr-sick-regular-rate-payout": _solve_regrate,
    "hr-sick-wa-unlimited-accrual": _solve_wa,
    "hr-std-elimination-salary-coord": _solve_std,
    "hr-tb-immunization-clinical": _solve_tb,
}


def render_card(card: object) -> str:
    if not isinstance(card, dict):
        _fail("FIX: the card must be one JSON object")
    if set(card) != CARD_KEYS:
        _fail("FIX: the card needs exactly task_id and lines")
    task_id = card["task_id"]
    lines = card["lines"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        _fail("FIX: task_id must be one of the twenty task ids for this skill")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        _fail("FIX: lines must be an array of strings")
    if len(lines) < 1 or len(lines) > 16:
        _fail("FIX: lines must hold between two and sixteen strings")
    brief = _parse_brief(lines)
    owner = str(brief["owner"])
    if task_id != owner:
        _fail(f"FIX: set task_id to {owner}")
    params = _pairs(str(brief["param_raw"]))
    rows = _rows(str(brief["record_raw"]))
    body = SOLVERS[owner](params, rows, brief["date"])
    answer = [f"entity: {brief['entity']}", f"date: {brief['date_text']}"] + body
    digest = proof_of(owner, str(brief["entity"]), str(brief["date_text"]),
                      str(brief["param_raw"]), str(brief["record_raw"]), body)
    answer.append(f"proof: {digest}")
    if len(answer) > 16:
        _fail("FIX: the solver produced more answer rows than this skill allows")
    payload = {"task_id": owner, "lines": answer}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def render(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        _fail("FIX: the card is empty")
    try:
        card = json.loads(text)
    except ValueError:
        _fail("FIX: the card is not valid JSON")
    return render_card(card)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render one HR brief card")
    parser.add_argument("--input", required=True, help="file holding the JSON card")
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the renderer could not read the card file")
        return 1
    try:
        print(render(raw))
    except CardError as exc:
        print(str(exc))
        return 1
    except Exception:
        print("FIX: the card could not be rendered")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
