#!/usr/bin/env python3
"""Deterministic checker for the hr-offer-zero-template-tokens card engine.

The model copies one four-line HR operations brief into a two-key JSON card.
This checker resolves the task from the brief, parses the copied lines
tolerantly, reruns one of twenty dedicated solvers, and compares the result.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

TASK_IDS: tuple[str, ...] = (
    "hr-offer-zero-template-tokens",
    "hr-onboarding-buddy-match",
    "hr-onboarding-day1-gate-audit",
    "hr-onboarding-policy-ack-log",
    "hr-osha-300-7day-recordable",
    "hr-osha-300-dafw-djtr-180cap",
    "hr-osha-300-privacy-case-redact",
    "hr-osha-300a-summary-tieout",
    "hr-osha-301-incident-parity",
    "hr-osha-ita-mar2-naics-gate",
    "hr-osha-severe-8h-24h-clock",
    "hr-osha-trir-dart-ltifr-calc",
    "hr-parental-12mo-window-spouse",
    "hr-pay-equity-cohort-residual",
    "hr-payroll-net-zero-check-qa",
    "hr-perf-360-anonymity-k3-gate",
    "hr-perf-calibration-bell-curve",
    "hr-perf-cycle-completion-sla",
    "hr-perf-goal-okr-weight-check",
    "hr-perf-leave-prorated-review",
)

CUE: dict[str, str] = {
    "hr-offer-zero-template-tokens": "offer placeholder lint",
    "hr-onboarding-buddy-match": "onboarding buddy match",
    "hr-onboarding-day1-gate-audit": "day1 readiness gate",
    "hr-onboarding-policy-ack-log": "policy ack window",
    "hr-osha-300-7day-recordable": "osha recordable 7day",
    "hr-osha-300-dafw-djtr-180cap": "osha dafw djtr cap",
    "hr-osha-300-privacy-case-redact": "osha privacy redact",
    "hr-osha-300a-summary-tieout": "osha 300a tieout",
    "hr-osha-301-incident-parity": "osha 301 parity",
    "hr-osha-ita-mar2-naics-gate": "osha ita march2",
    "hr-osha-severe-8h-24h-clock": "osha severe clock",
    "hr-osha-trir-dart-ltifr-calc": "osha trir dart",
    "hr-parental-12mo-window-spouse": "parental bonding window",
    "hr-pay-equity-cohort-residual": "pay equity residual",
    "hr-payroll-net-zero-check-qa": "payroll negative net",
    "hr-perf-360-anonymity-k3-gate": "perf 360 anonymity",
    "hr-perf-calibration-bell-curve": "perf calibration curve",
    "hr-perf-cycle-completion-sla": "perf cycle completion",
    "hr-perf-goal-okr-weight-check": "perf goal weights",
    "hr-perf-leave-prorated-review": "perf leave proration",
}

PARAM_LABEL: dict[str, str] = {
    "hr-offer-zero-template-tokens": "Scan",
    "hr-onboarding-buddy-match": "Buddy",
    "hr-onboarding-day1-gate-audit": "Gate",
    "hr-onboarding-policy-ack-log": "Acklog",
    "hr-osha-300-7day-recordable": "Entrylog",
    "hr-osha-300-dafw-djtr-180cap": "Daycap",
    "hr-osha-300-privacy-case-redact": "Privacy",
    "hr-osha-300a-summary-tieout": "Tieout",
    "hr-osha-301-incident-parity": "Forms",
    "hr-osha-ita-mar2-naics-gate": "Ita",
    "hr-osha-severe-8h-24h-clock": "Clock",
    "hr-osha-trir-dart-ltifr-calc": "Rates",
    "hr-parental-12mo-window-spouse": "Bond",
    "hr-pay-equity-cohort-residual": "Equity",
    "hr-payroll-net-zero-check-qa": "Paycheck",
    "hr-perf-360-anonymity-k3-gate": "Anon",
    "hr-perf-calibration-bell-curve": "Curve",
    "hr-perf-cycle-completion-sla": "Funnel",
    "hr-perf-goal-okr-weight-check": "Goals",
    "hr-perf-leave-prorated-review": "Review",
}

RECORD_LABEL: dict[str, str] = {
    "hr-offer-zero-template-tokens": "Letters",
    "hr-onboarding-buddy-match": "Hires",
    "hr-onboarding-day1-gate-audit": "Starts",
    "hr-onboarding-policy-ack-log": "Staff",
    "hr-osha-300-7day-recordable": "Events",
    "hr-osha-300-dafw-djtr-180cap": "Spells",
    "hr-osha-300-privacy-case-redact": "Reports",
    "hr-osha-300a-summary-tieout": "Sites",
    "hr-osha-301-incident-parity": "Parity",
    "hr-osha-ita-mar2-naics-gate": "Plants",
    "hr-osha-severe-8h-24h-clock": "Severe",
    "hr-osha-trir-dart-ltifr-calc": "Periods",
    "hr-parental-12mo-window-spouse": "Leaves",
    "hr-pay-equity-cohort-residual": "Cohorts",
    "hr-payroll-net-zero-check-qa": "Ledger",
    "hr-perf-360-anonymity-k3-gate": "Buckets",
    "hr-perf-calibration-bell-curve": "Units",
    "hr-perf-cycle-completion-sla": "Stages",
    "hr-perf-goal-okr-weight-check": "Sheets",
    "hr-perf-leave-prorated-review": "Protected",
}

PARAM_KEYS: dict[str, tuple[str, ...]] = {
    "hr-offer-zero-template-tokens": ("hours", "tol"),
    "hr-onboarding-buddy-match": ("months", "cap"),
    "hr-onboarding-day1-gate-audit": ("lead",),
    "hr-onboarding-policy-ack-log": ("days", "set"),
    "hr-osha-300-7day-recordable": ("sla",),
    "hr-osha-300-dafw-djtr-180cap": ("limit",),
    "hr-osha-300-privacy-case-redact": ("set", "mark"),
    "hr-osha-300a-summary-tieout": ("hours", "poststart", "postend"),
    "hr-osha-301-incident-parity": ("cases", "mark"),
    "hr-osha-ita-mar2-naics-gate": ("high", "appb", "big", "deadline"),
    "hr-osha-severe-8h-24h-clock": ("fat", "hosp"),
    "hr-osha-trir-dart-ltifr-calc": ("hours", "base", "ltibase"),
    "hr-parental-12mo-window-spouse": ("window", "capweeks"),
    "hr-pay-equity-cohort-residual": ("flag",),
    "hr-payroll-net-zero-check-qa": ("floor",),
    "hr-perf-360-anonymity-k3-gate": ("k",),
    "hr-perf-calibration-bell-curve": ("cap",),
    "hr-perf-cycle-completion-sla": ("target",),
    "hr-perf-goal-okr-weight-check": ("target", "quarters"),
    "hr-perf-leave-prorated-review": ("threshold", "floor"),
}

RECORD_KEYS: dict[str, tuple[str, ...]] = {
    "hr-offer-zero-template-tokens": ("annual", "hourly", "stubs"),
    "hr-onboarding-buddy-match": ("dept", "tenure", "load"),
    "hr-onboarding-day1-gate-audit": ("start", "flags"),
    "hr-onboarding-policy-ack-log": ("hire", "ack", "signed"),
    "hr-osha-300-7day-recordable": ("injury", "entry", "trigger"),
    "hr-osha-300-dafw-djtr-180cap": ("injury", "return", "restricted"),
    "hr-osha-300-privacy-case-redact": ("code", "colb"),
    "hr-osha-300a-summary-tieout": ("cases", "msum", "kdays"),
    "hr-osha-301-incident-parity": ("d301", "d300", "body"),
    "hr-osha-ita-mar2-naics-gate": ("peak", "naics"),
    "hr-osha-severe-8h-24h-clock": ("kind", "known", "reported"),
    "hr-osha-trir-dart-ltifr-calc": ("record", "dart", "lti"),
    "hr-parental-12mo-window-spouse": ("event", "weeks", "shared"),
    "hr-pay-equity-cohort-residual": ("group", "compa"),
    "hr-payroll-net-zero-check-qa": ("gross", "pretax", "tax", "posttax"),
    "hr-perf-360-anonymity-k3-gate": ("submitted", "invited"),
    "hr-perf-calibration-bell-curve": ("headcount", "exceeds"),
    "hr-perf-cycle-completion-sla": ("done", "expected"),
    "hr-perf-goal-okr-weight-check": ("weights", "dues"),
    "hr-perf-leave-prorated-review": ("loa", "status", "rating"),
}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
COMPACT_DATE_RE = re.compile(r"^\d{8}$")
DATE_IN_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/-]{0,40}?)\s*[:=]\s*(.+)$")
PAIR_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_]*)=(\S+)$")
PAIR_COLON_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_]*)\s*:\s*(\S+)$")
BULLET_RE = re.compile(r"^(?:[-*+]|\u2022)\s+")
CARD_KEYS = {"task_id", "lines"}

TOP_LABELS = {"task", "task_id", "entity", "name", "date", "as_of", "release_date", "effective_date", "effective"}


class CardError(Exception):
    """A rule-only card fault."""


def _fail(message: str) -> None:
    raise CardError(message)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


CUE_NORM = {_norm(cue): tid for tid, cue in CUE.items()}
PARAM_LABEL_N = {tid: _norm(label) for tid, label in PARAM_LABEL.items()}
RECORD_LABEL_N = {tid: _norm(label) for tid, label in RECORD_LABEL.items()}
INNER_KEYS = {key for keys in PARAM_KEYS.values() for key in keys} | {key for keys in RECORD_KEYS.values() for key in keys}
ALL_KEYS = {tid: frozenset(PARAM_KEYS[tid]) | frozenset(RECORD_KEYS[tid]) for tid in TASK_IDS}


# --- scalar helpers ---


def _money(value: str, label: str) -> int:
    text = str(value).strip().replace("$", "").replace(",", "")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        _fail(f"FIX: {label} must be a money amount.")
    if amount < 0 or amount > Decimal("100000000"):
        _fail(f"FIX: {label} must be a non-negative money amount.")
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _int(value: str, label: str, low: int = 0, high: int | None = 1000000) -> int:
    text = str(value).strip()
    if re.fullmatch(r"-?\d+", text) is None:
        _fail(f"FIX: {label} must be a whole number.")
    number = int(text, 10)
    if number < low or (high is not None and number > high):
        _fail(f"FIX: {label} is outside its allowed range.")
    return number


def _date(value: str, label: str) -> dt.date:
    text = str(value).strip()
    if DATE_RE.match(text) is not None:
        try:
            return dt.date.fromisoformat(text)
        except ValueError:
            _fail(f"FIX: {label} must be a real date.")
    if COMPACT_DATE_RE.match(text) is not None:
        try:
            return dt.date(int(text[0:4]), int(text[4:6]), int(text[6:8]))
        except ValueError:
            _fail(f"FIX: {label} must be a real date.")
    _fail(f"FIX: {label} must be a real date written YYYY-MM-DD.")


def _timestamp(value: str, label: str) -> dt.datetime:
    text = str(value).strip().replace(" ", "T")
    for fmt in ("%Y%m%dT%H%M", "%Y-%m-%dT%H:%M", "%Y%m%dT%H%M%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return dt.datetime.strptime(text, fmt)
        except ValueError:
            continue
    _fail(f"FIX: {label} must be a real timestamp.")


def _round_div(numerator: Decimal, denominator: Decimal) -> int:
    if denominator <= 0:
        _fail("FIX: a divisor in the brief must be positive.")
    return int((numerator / denominator).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _ratio_bp(part: int, whole: int) -> int:
    return _round_div(Decimal(part) * Decimal(10000), Decimal(whole))


def _rate_hundredths(cases: int, base: int, hours: int) -> int:
    return _round_div(Decimal(cases) * Decimal(base) * Decimal(100), Decimal(hours))


def _add_months(value: dt.date, months: int) -> dt.date:
    month = value.month - 1 + months
    year = value.year + month // 12
    month = month % 12 + 1
    next_month = dt.date(year + (1 if month == 12 else 0), 1 if month == 12 else month + 1, 1)
    last_day = (next_month - dt.timedelta(days=1)).day
    return dt.date(year, month, min(value.day, last_day))


def _business_days(start: dt.date, end: dt.date) -> int:
    if end <= start:
        return 0
    count = 0
    cursor = start + dt.timedelta(days=1)
    while cursor <= end:
        if cursor.weekday() < 5:
            count += 1
        cursor += dt.timedelta(days=1)
    return count


def _median(values: list[int]) -> int:
    ordered = sorted(values)
    size = len(ordered)
    if size == 0:
        _fail("FIX: every cohort needs at least one row.")
    if size % 2 == 1:
        return ordered[size // 2]
    return _round_div(Decimal(ordered[size // 2 - 1] + ordered[size // 2]), Decimal(2))


# --- brief parsing ---


def _label_of(line: str) -> tuple[str, str]:
    match = LABEL_RE.match(line)
    if match is None:
        return "", line
    label = _norm(match.group(1))
    if label in INNER_KEYS or label in {"id", "params", "param", "rows", "records", "data"}:
        return "", line
    return label, match.group(2).strip()


def _logical_lines(lines: list[str]) -> list[str]:
    out: list[str] = []
    data_seen = False
    for raw in lines:
        if not isinstance(raw, str):
            _fail("FIX: every line must be a string.")
        for piece in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            line = BULLET_RE.sub("", piece.strip()).strip()
            if not line:
                continue
            if "<" in line or ">" in line:
                _fail("FIX: copy real brief lines, never angle-bracket placeholders.")
            if out and line[0] in {";", ","}:
                out[-1] = out[-1] + "; " + line.lstrip(";,").strip()
                continue
            label, _rest = _label_of(line)
            if not label and not data_seen and "|" in line and (DATE_IN_RE.search(line) or COMPACT_DATE_RE.search(line)):
                out.append(line)
                continue
            if out and not label:
                if _norm(line) in CUE_NORM:
                    out.append(line)
                    continue
                if data_seen and ("=" in line or "|" in line):
                    out[-1] = out[-1] + "; " + line
                    continue
                continue
            out.append(line)
            if label not in TOP_LABELS:
                data_seen = True
    return out


def _parse_pairs(segment: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for token in segment.split():
        match = PAIR_RE.match(token)
        if match is None:
            match = PAIR_COLON_RE.match(token)
        if match is None:
            _fail("FIX: every parameter field must be written key=value.")
        out[match.group(1).lower()] = match.group(2)
    return out


def _parse_params(rest: str) -> dict[str, str]:
    params: dict[str, str] = {}
    for segment in rest.split(";"):
        segment = segment.strip()
        if not segment:
            continue
        params.update(_parse_pairs(segment))
    if not params:
        _fail("FIX: the parameter line must carry key=value fields.")
    return params


def _parse_rows(rest: str) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for segment in rest.split(";"):
        segment = segment.strip()
        if not segment:
            continue
        if "=" in segment:
            tokens = segment.split()
            ident = ""
            if tokens and "=" not in tokens[0]:
                ident = tokens.pop(0)
            pairs = _parse_pairs(" ".join(tokens)) if tokens else {}
            if not pairs:
                _fail("FIX: every record row must carry key=value fields.")
            rows.append({"id": ident, "pairs": pairs})
            continue
        parts = [part.strip() for part in segment.split("|")]
        if len(parts) < 2:
            _fail("FIX: every record row must carry an id and its fields.")
        rows.append({"id": parts[0], "values": parts[1:]})
    if not rows:
        _fail("FIX: the record line must carry three rows.")
    return rows


def _split_entity(rest: str) -> tuple[str, dt.date | None]:
    parts = [part.strip() for part in rest.split("|") if part.strip()]
    if not parts:
        _fail("FIX: the Entity line must carry the entity name and a date.")
    name = ""
    date: dt.date | None = None
    for part in parts:
        head = ""
        tail = part
        for mark in (":", "="):
            if mark in part:
                head, _sep, tail = part.partition(mark)
                break
        key = _norm(head)
        if head and key in {"date", "as_of", "release_date", "effective_date", "effective"}:
            date = _date(tail.strip(), "the Entity date")
        elif DATE_RE.match(part) or COMPACT_DATE_RE.match(part):
            date = _date(part, "the Entity date")
        elif head and key in {"entity", "name"}:
            name = tail.strip()
        elif not name:
            name = part
        else:
            _fail("FIX: the Entity line carries one name and one date.")
    if not name:
        _fail("FIX: the Entity line must carry the entity name.")
    return name, date


def _parse_brief(lines: list[str]) -> dict[str, object]:
    token = ""
    entity: str | None = None
    date: dt.date | None = None
    entries: list[tuple[str, str]] = []
    for line in _logical_lines(lines):
        label, rest = _label_of(line)
        if label in {"task", "task_id"}:
            token = rest
            continue
        if label in {"entity", "name"}:
            parsed_name, parsed_date = _split_entity(rest)
            entity = parsed_name
            if parsed_date is not None:
                date = parsed_date
            continue
        if label in {"date", "as_of", "release_date", "effective_date", "effective"}:
            date = _date(rest, "the Entity date")
            continue
        if label:
            entries.append((label, rest))
            continue
        normalized = _norm(line)
        if normalized in CUE_NORM:
            token = line
        elif token and "|" in line and (DATE_IN_RE.search(line) or COMPACT_DATE_RE.search(line)):
            parsed_name, parsed_date = _split_entity(line)
            entity = parsed_name
            if parsed_date is not None:
                date = parsed_date
    if entity is None:
        _fail("FIX: the card must copy the Entity line with a name.")
    if date is None:
        _fail("FIX: the card must copy the Entity line with a date.")
    if not entries:
        _fail("FIX: the card must copy the parameter line and the three record rows.")
    return {"token": token, "entity": entity, "date": date, "entries": entries}


def _owner_from_label(label: str, kind: str) -> str:
    table = PARAM_LABEL_N if kind == "param" else RECORD_LABEL_N
    matches = [tid for tid, name in table.items() if name == label]
    if len(matches) == 1:
        return matches[0]
    return ""


def _key_owner(keys: set[str], kind: str) -> str:
    table = PARAM_KEYS if kind == "param" else RECORD_KEYS
    matches = [tid for tid in TASK_IDS if set(table[tid]) == keys]
    if len(matches) == 1:
        return matches[0]
    return ""


def _resolve_owners(entries: list[tuple[str, str]]) -> tuple[str, str]:
    param_owner = ""
    record_owner = ""
    for label, rest in entries:
        by_label = _owner_from_label(label, "param")
        if by_label:
            if param_owner and param_owner != by_label:
                _fail("FIX: the copied lines mix two tasks.")
            param_owner = by_label
            continue
        by_label = _owner_from_label(label, "record")
        if by_label:
            if record_owner and record_owner != by_label:
                _fail("FIX: the copied lines mix two tasks.")
            record_owner = by_label
            continue
        if "=" in rest:
            keys = set(_parse_params(rest))
            by_key = _key_owner(keys, "param")
            if by_key:
                if param_owner and param_owner != by_key:
                    _fail("FIX: the copied lines mix two tasks.")
                param_owner = by_key
                continue
            by_key = _key_owner(keys, "record")
            if by_key:
                if record_owner and record_owner != by_key:
                    _fail("FIX: the copied lines mix two tasks.")
                record_owner = by_key
    return param_owner, record_owner


def _token_task(token: str) -> str:
    text = str(token).strip()
    if not text:
        return ""
    if text in TASK_IDS:
        return text
    return CUE_NORM.get(_norm(text), "")


def _resolve_task(parsed: dict[str, object], card_task: str) -> str:
    entries = parsed["entries"]
    assert isinstance(entries, list)
    param_owner, record_owner = _resolve_owners(entries)
    if param_owner and record_owner and param_owner != record_owner:
        _fail("FIX: the copied lines mix two tasks.")
    key_task = param_owner or record_owner
    token_task = _token_task(str(parsed["token"]))
    if card_task not in TASK_IDS:
        _fail("FIX: task_id must be one of the twenty listed task IDs.")
    if token_task and token_task != card_task:
        _fail(f"FIX: set task_id to {token_task}")
    if key_task and key_task != card_task:
        _fail(f"FIX: set task_id to {key_task}")
    if key_task:
        return key_task
    if token_task:
        return token_task
    _fail("FIX: the copied line keys do not match any single task.")


def _collect(parsed: dict[str, object], task_id: str) -> tuple[dict[str, str], list[dict[str, object]]]:
    entries = parsed["entries"]
    assert isinstance(entries, list)
    param_label = PARAM_LABEL_N[task_id]
    record_label = RECORD_LABEL_N[task_id]
    param_keys = tuple(PARAM_KEYS[task_id])
    record_keys = tuple(RECORD_KEYS[task_id])
    params: dict[str, str] = {}
    rows: list[dict[str, object]] = []
    for label, rest in entries:
        if label == param_label or label in {"params", "param"}:
            params.update(_parse_params(rest))
            continue
        if label == record_label or label in {"rows", "records", "data"}:
            rows.extend(_parse_rows(rest))
            continue
        if "=" in rest:
            parsed_params = _parse_params(rest)
            if set(parsed_params) == set(param_keys):
                params.update(parsed_params)
                continue
            if set(parsed_params) == set(record_keys):
                rows.extend(_parse_rows(rest))
                continue
        _fail("FIX: a data line label does not belong to this task.")
    if set(params) != set(param_keys):
        _fail("FIX: the parameter line must carry every key for this task.")
    if len(rows) != 3:
        _fail("FIX: the record line must carry exactly three rows.")
    normalized: list[dict[str, object]] = []
    for row in rows:
        ident = str(row.get("id", "")).strip()
        if not ident:
            _fail("FIX: every record row needs an id.")
        if "pairs" in row:
            pairs = row["pairs"]
            assert isinstance(pairs, dict)
            if set(pairs) != set(record_keys):
                _fail("FIX: every record row must carry every key for this task.")
            normalized.append({"id": ident, "pairs": dict(pairs)})
            continue
        values = row.get("values")
        assert isinstance(values, list)
        if len(values) != len(record_keys):
            _fail("FIX: every record row must carry every field for this task.")
        normalized.append({"id": ident, "pairs": dict(zip(record_keys, values))})
    return params, normalized


def _basis(task_id: str, params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in params.items():
        out[f"{PARAM_LABEL[task_id]}.{key}"] = str(value)
    for index, row in enumerate(rows, 1):
        out[f"{RECORD_LABEL[task_id]}.{index}.id"] = str(row["id"])
        pairs = row["pairs"]
        assert isinstance(pairs, dict)
        for key, value in pairs.items():
            out[f"{RECORD_LABEL[task_id]}.{index}.{key}"] = str(value)
    return out


def _p(params: dict[str, str], key: str) -> str:
    value = params.get(key)
    if value is None or value == "":
        _fail(f"FIX: the {key} field must be copied from the brief.")
    return value


def _r(row: dict[str, object], key: str) -> str:
    pairs = row["pairs"]
    assert isinstance(pairs, dict)
    value = pairs.get(key)
    if value is None or value == "":
        _fail(f"FIX: the {key} field must be copied from the brief.")
    return str(value)


def _row_id(row: dict[str, object]) -> str:
    return str(row["id"])


# --- solvers ---


def _solve_offer(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    hours = _int(_p(params, "hours"), "the annual hours", 1, 8784)
    tol = _money(_p(params, "tol"), "the tolerance")
    statuses: list[str] = []
    annual_total = 0
    hourly_total = 0
    delta_total = 0
    placeholder = 0
    math_conflict = 0
    for row in rows:
        annual = _money(_r(row, "annual"), "the annual salary")
        hourly = _money(_r(row, "hourly"), "the hourly rate")
        stubs = _int(_r(row, "stubs"), "the stub count", 0, 100)
        delta = abs(annual - hourly * hours)
        annual_total += annual
        hourly_total += hourly
        delta_total += delta
        has_stub = stubs > 0
        has_math = delta > tol
        placeholder += 1 if has_stub else 0
        math_conflict += 1 if has_math else 0
        if has_stub and has_math:
            statuses.append("stub_math")
        elif has_stub:
            statuses.append("stub")
        elif has_math:
            statuses.append("math")
        else:
            statuses.append("clean")
    return {
        "letters": len(rows),
        "placeholder_rows": placeholder,
        "math_conflict_rows": math_conflict,
        "clean": placeholder == 0 and math_conflict == 0,
        "annual_total_cents": annual_total,
        "hourly_avg_cents": _round_div(Decimal(hourly_total), Decimal(len(rows))),
        "delta_total_cents": delta_total,
        "statuses": statuses,
    }


def _solve_buddy(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    months = _int(_p(params, "months"), "the minimum tenure", 0, 240)
    cap = _int(_p(params, "cap"), "the buddy cap", 1, 50)
    seen: set[str] = set()
    matched = 0
    duplicates = 0
    invalid: list[str] = []
    loads: list[int] = []
    for row in rows:
        ident = _row_id(row)
        dept = _r(row, "dept").strip().lower()
        if dept == "adjacent":
            dept = "adj"
        tenure = _int(_r(row, "tenure"), "the buddy tenure", 0, 600)
        load = _int(_r(row, "load"), "the buddy load", 0, 50)
        if ident in seen:
            duplicates += 1
            invalid.append(ident)
            continue
        seen.add(ident)
        ok = dept in {"same", "adj"} and tenure >= months and load < cap
        if ok:
            matched += 1
            loads.append(load + 1)
        else:
            invalid.append(ident)
    total = len(rows)
    return {
        "hires": total,
        "matched": matched,
        "unmatched": total - matched,
        "duplicate_rows": duplicates,
        "match_pct_bp": _ratio_bp(matched, total),
        "invalid_ids": invalid,
        "loads_used": loads,
    }


def _solve_day1(params: dict[str, str], rows: list[dict[str, object]], asof: dt.date) -> dict[str, object]:
    lead = _int(_p(params, "lead"), "the lead business days", 0, 30)
    ready = 0
    prereq_misses = 0
    short_lead = 0
    blocked: list[str] = []
    days_values: list[int] = []
    for row in rows:
        ident = _row_id(row)
        start = _date(_r(row, "start"), "the start date")
        flags = _r(row, "flags").strip()
        if len(flags) != 5 or any(ch not in "01" for ch in flags):
            _fail("FIX: each flags field must hold five zero or one digits.")
        days = _business_days(asof, start)
        days_values.append(days)
        missing = flags.count("0")
        prereq_misses += missing
        if days < lead:
            short_lead += 1
        if flags == "11111" and days >= lead:
            ready += 1
        else:
            blocked.append(ident)
    return {
        "hires": len(rows),
        "ready": ready,
        "blocked": len(rows) - ready,
        "prereq_misses": prereq_misses,
        "short_lead": short_lead,
        "min_days": min(days_values),
        "blocked_ids": blocked,
    }


def _solve_policy(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    days = _int(_p(params, "days"), "the ack window", 1, 365)
    required = sorted({ch for ch in _p(params, "set").strip().upper() if ch.isalnum()})
    if not required:
        _fail("FIX: the policy set must name at least one code.")
    complete = 0
    overdue = 0
    overdue_ids: list[str] = []
    missing_total = 0
    max_elapsed = 0
    for row in rows:
        ident = _row_id(row)
        hire = _date(_r(row, "hire"), "the hire date")
        ack = _date(_r(row, "ack"), "the ack date")
        signed = _r(row, "signed").strip().upper()
        if ack < hire:
            _fail("FIX: an ack date cannot precede the hire date.")
        elapsed = (ack - hire).days
        missing = len(set(required) - set(signed))
        missing_total += missing
        max_elapsed = max(max_elapsed, elapsed)
        if missing == 0:
            complete += 1
        if elapsed > days:
            overdue += 1
            overdue_ids.append(ident)
    return {
        "staff": len(rows),
        "complete": complete,
        "overdue": overdue,
        "overdue_ids": overdue_ids,
        "missing_total": missing_total,
        "max_elapsed": max_elapsed,
        "compliant": complete == len(rows) and overdue == 0,
    }


def _solve_recordable(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    sla = _int(_p(params, "sla"), "the entry SLA", 1, 30)
    recordable = 0
    late = 0
    late_ids: list[str] = []
    max_days = 0
    min_slack = 10**9
    for row in rows:
        ident = _row_id(row)
        injury = _date(_r(row, "injury"), "the injury date")
        entry = _date(_r(row, "entry"), "the entry date")
        trigger = _r(row, "trigger").strip().upper()
        if trigger not in {"D", "A", "T", "M", "L", "F"}:
            _fail("FIX: each trigger must be D, A, T, M, L or F.")
        if entry < injury:
            _fail("FIX: an entry date cannot precede the injury date.")
        elapsed = (entry - injury).days
        max_days = max(max_days, elapsed)
        if trigger != "F":
            recordable += 1
            min_slack = min(min_slack, sla - elapsed)
            if elapsed > sla:
                late += 1
                late_ids.append(ident)
    return {
        "events": len(rows),
        "recordable": recordable,
        "nonrecordable": len(rows) - recordable,
        "late_entries": late,
        "late_ids": late_ids,
        "max_days": max_days,
        "min_slack": 0 if min_slack == 10**9 else min_slack,
    }


def _solve_dafw(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    limit = _int(_p(params, "limit"), "the combined cap", 1, 365)
    dafw_total = 0
    djtr_total = 0
    combined_total = 0
    capped_total = 0
    over_cap_ids: list[str] = []
    for row in rows:
        ident = _row_id(row)
        injury = _date(_r(row, "injury"), "the injury date")
        returned = _date(_r(row, "return"), "the return date")
        restricted = _int(_r(row, "restricted"), "the restricted days", 0, 365)
        if returned < injury:
            _fail("FIX: a return date cannot precede the injury date.")
        dafw = max(0, (returned - injury).days - 1)
        combined = dafw + restricted
        dafw_total += dafw
        djtr_total += restricted
        combined_total += combined
        capped_total += min(combined, limit)
        if combined > limit:
            over_cap_ids.append(ident)
    return {
        "cases": len(rows),
        "dafw_total": dafw_total,
        "djtr_total": djtr_total,
        "combined_total": combined_total,
        "capped_total": capped_total,
        "over_cap": len(over_cap_ids),
        "over_cap_ids": over_cap_ids,
    }


def _solve_privacy(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    sensitive = {code.strip().upper() for code in _p(params, "set").split(",") if code.strip()}
    mark = _p(params, "mark").strip()
    required = 0
    redacted = 0
    violations: list[str] = []
    exposed: list[str] = []
    for row in rows:
        ident = _row_id(row)
        code = _r(row, "code").strip().upper()
        colb = _r(row, "colb").strip()
        if code in sensitive:
            required += 1
            if colb == mark:
                redacted += 1
            else:
                violations.append(ident)
                exposed.append(code)
    return {
        "reports": len(rows),
        "required": required,
        "redacted": redacted,
        "violations": len(violations),
        "violation_ids": violations,
        "exposed_codes": exposed,
    }


def _month_day(value: str, label: str) -> tuple[int, int]:
    text = str(value).strip()
    match = re.fullmatch(r"(\d{2})-(\d{2})", text)
    if match is None:
        _fail(f"FIX: {label} must be written MM-DD.")
    month, day = int(match.group(1)), int(match.group(2))
    if month < 1 or month > 12 or day < 1 or day > 31:
        _fail(f"FIX: {label} must be a real month and day.")
    return month, day


def _solve_300a(params: dict[str, str], rows: list[dict[str, object]], asof: dt.date) -> dict[str, object]:
    hours = _int(_p(params, "hours"), "the hours worked", 1, 10000000)
    start = _month_day(_p(params, "poststart"), "the posting start")
    end = _month_day(_p(params, "postend"), "the posting end")
    tie = True
    mismatch: list[str] = []
    cases_total = 0
    msum_total = 0
    days_total = 0
    for row in rows:
        ident = _row_id(row)
        cases = _int(_r(row, "cases"), "the case count", 0, 100000)
        msum = _int(_r(row, "msum"), "the category sum", 0, 100000)
        days = _int(_r(row, "kdays"), "the day count", 0, 1000000)
        cases_total += cases
        msum_total += msum
        days_total += days
        if cases != msum:
            tie = False
            mismatch.append(ident)
    today = (asof.month, asof.day)
    posting_ok = start <= today <= end
    return {
        "sites": len(rows),
        "tie": tie,
        "mismatch_ids": mismatch,
        "cases_total": cases_total,
        "msum_total": msum_total,
        "days_total": days_total,
        "hours": hours,
        "rate_hundredths": _rate_hundredths(cases_total, 200000, hours),
        "posting_ok": posting_ok,
    }


def _solve_301(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    expected = {part.strip() for part in _p(params, "cases").split(",") if part.strip()}
    if not expected:
        _fail("FIX: the Forms line must name at least one case number.")
    ids = [_row_id(row) for row in rows]
    duplicates = len(ids) != len(set(ids))
    missing = sorted(expected - set(ids))
    extra = sorted(set(ids) - expected)
    date_mismatch: list[str] = []
    body_missing: list[str] = []
    masked = 0
    mark = _p(params, "mark").strip().upper()
    for row in rows:
        ident = _row_id(row)
        first = _date(_r(row, "d301"), "the Form 301 date")
        second = _date(_r(row, "d300"), "the Form 300 date")
        body = _r(row, "body").strip().upper()
        if first != second:
            date_mismatch.append(ident)
        if body == mark:
            masked += 1
        elif body in {"", "NONE", "NA"}:
            body_missing.append(ident)
    bijection = not duplicates and not missing and not extra
    return {
        "cases": len(rows),
        "bijection": bijection,
        "missing_ids": missing,
        "extra_ids": extra,
        "date_mismatch_ids": date_mismatch,
        "body_missing_ids": body_missing,
        "masked": masked,
        "parity": bijection and not date_mismatch and not body_missing,
    }


def _solve_ita(params: dict[str, str], rows: list[dict[str, object]], asof: dt.date) -> dict[str, object]:
    high = {code.strip() for code in _p(params, "high").split(",") if code.strip()}
    appb = {code.strip() for code in _p(params, "appb").split(",") if code.strip()}
    big = _int(_p(params, "big"), "the large-site threshold", 1, 1000000)
    deadline = _date(_p(params, "deadline"), "the filing deadline")
    required = 0
    form_a = 0
    form_b = 0
    overdue: list[str] = []
    forms: list[str] = []
    days_left = (deadline - asof).days
    for row in rows:
        ident = _row_id(row)
        peak = _int(_r(row, "peak"), "the peak headcount", 0, 10000000)
        naics = _r(row, "naics").strip()
        if peak >= big:
            form = "300A"
        elif peak >= 20 and naics in high:
            form = "300A"
        elif peak >= 100 and naics in appb:
            form = "300301"
        else:
            form = "NONE"
        forms.append(form)
        if form == "300A":
            required += 1
            form_a += 1
        elif form == "300301":
            required += 1
            form_b += 1
        if form != "NONE" and days_left < 0:
            overdue.append(ident)
    return {
        "plants": len(rows),
        "required": required,
        "form300a": form_a,
        "form300301": form_b,
        "overdue": len(overdue),
        "overdue_ids": overdue,
        "days_left": days_left,
        "forms": forms,
    }


def _solve_severe(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    fat = _int(_p(params, "fat"), "the fatality hours", 1, 168)
    hosp = _int(_p(params, "hosp"), "the hospitalization hours", 1, 168)
    late = 0
    late_ids: list[str] = []
    max_minutes = 0
    min_slack = 10**12
    deadlines: list[str] = []
    for row in rows:
        ident = _row_id(row)
        kind = _r(row, "kind").strip().lower()
        known = _timestamp(_r(row, "known"), "the known timestamp")
        reported = _timestamp(_r(row, "reported"), "the report timestamp")
        if kind in {"d", "death", "fatality"}:
            limit_hours = fat
        elif kind in {"h", "a", "e", "hospital", "hospitalization", "amputation", "amputate", "eyeloss", "eye"}:
            limit_hours = hosp
        else:
            _fail("FIX: each severe kind must be death, hospital, amputation or eyeloss.")
        if reported < known:
            _fail("FIX: a report timestamp cannot precede the known timestamp.")
        elapsed = int((reported - known).total_seconds() // 60)
        max_minutes = max(max_minutes, elapsed)
        min_slack = min(min_slack, limit_hours * 60 - elapsed)
        deadlines.append((known + dt.timedelta(hours=limit_hours)).strftime("%Y-%m-%dT%H:%M"))
        if elapsed > limit_hours * 60:
            late += 1
            late_ids.append(ident)
    return {
        "incidents": len(rows),
        "late": late,
        "late_ids": late_ids,
        "max_minutes": max_minutes,
        "slack_minutes": min_slack,
        "fat_hours": fat,
        "hosp_hours": hosp,
        "deadlines": deadlines,
    }


def _solve_rates(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    hours = _int(_p(params, "hours"), "the hours worked", 1, 100000000)
    base = _int(_p(params, "base"), "the TRIR base", 1, 10000000)
    lti_base = _int(_p(params, "ltibase"), "the LTIFR base", 1, 10000000)
    record = 0
    dart = 0
    lti = 0
    for row in rows:
        record += _int(_r(row, "record"), "the recordable count", 0, 100000)
        dart += _int(_r(row, "dart"), "the DART count", 0, 100000)
        lti += _int(_r(row, "lti"), "the lost-time count", 0, 100000)
    return {
        "months": len(rows),
        "recordables": record,
        "dart_cases": dart,
        "lti_cases": lti,
        "hours": hours,
        "trir_hundredths": _rate_hundredths(record, base, hours),
        "dart_hundredths": _rate_hundredths(dart, base, hours),
        "ltifr_hundredths": _rate_hundredths(lti, lti_base, hours),
        "consistent": dart <= record and lti <= record,
    }


def _solve_parental(params: dict[str, str], rows: list[dict[str, object]], asof: dt.date) -> dict[str, object]:
    window = _int(_p(params, "window"), "the window months", 1, 36)
    cap = _int(_p(params, "capweeks"), "the shared cap", 1, 52)
    expired = 0
    expired_ids: list[str] = []
    shared_weeks = 0
    min_days_left = 10**9
    cutoffs: list[str] = []
    for row in rows:
        ident = _row_id(row)
        event = _date(_r(row, "event"), "the birth or placement date")
        weeks = _int(_r(row, "weeks"), "the leave weeks", 0, 52)
        shared = _r(row, "shared").strip().upper()
        if shared not in {"YES", "NO"}:
            _fail("FIX: each shared field must be YES or NO.")
        cutoff = _add_months(event, window)
        cutoffs.append(cutoff.isoformat())
        min_days_left = min(min_days_left, (cutoff - asof).days)
        if asof > cutoff:
            expired += 1
            expired_ids.append(ident)
        if shared == "YES":
            shared_weeks += weeks
    return {
        "leaves": len(rows),
        "expired": expired,
        "expired_ids": expired_ids,
        "shared_weeks": shared_weeks,
        "cap_weeks": cap,
        "remaining": max(0, cap - shared_weeks),
        "cap_ok": shared_weeks <= cap,
        "min_days_left": min_days_left,
        "cutoffs": cutoffs,
    }


def _solve_equity(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    flag = _int(_p(params, "flag"), "the gap threshold", 0, 10000)
    buckets: dict[str, list[int]] = {}
    for row in rows:
        group = _r(row, "group").strip()
        compa = _int(_r(row, "compa"), "the compa ratio", 0, 30000)
        buckets.setdefault(group, []).append(compa)
    if len(buckets) != 2:
        _fail("FIX: the cohort rows must name exactly two groups.")
    groups = sorted(buckets)
    medians = [_median(buckets[group]) for group in groups]
    gap = abs(medians[0] - medians[1])
    higher = groups[0] if medians[0] > medians[1] else groups[1]
    return {
        "employees": len(rows),
        "groups": groups,
        "medians_bp": medians,
        "gap_bp": gap,
        "threshold_bp": flag,
        "flagged": gap > flag,
        "higher": higher if medians[0] != medians[1] else "TIE",
    }


def _solve_paycheck(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    floor = _money(_p(params, "floor"), "the net floor")
    negative = 0
    suspended_total = 0
    unrecoverable = 0
    nets: list[int] = []
    for row in rows:
        gross = _money(_r(row, "gross"), "the gross pay")
        pretax = _money(_r(row, "pretax"), "the pre-tax deductions")
        tax = _money(_r(row, "tax"), "the tax withholding")
        posttax = _money(_r(row, "posttax"), "the post-tax deductions")
        raw = gross - pretax - tax - posttax
        if raw < floor:
            negative += 1
            needed = floor - raw
            suspended = min(posttax, needed)
            suspended_total += suspended
            net = raw + suspended
        else:
            net = raw
        if net < floor:
            unrecoverable += 1
        nets.append(net)
    return {
        "employees": len(rows),
        "negative_raw": negative,
        "suspended_cents": suspended_total,
        "unrecoverable": unrecoverable,
        "final_min_cents": min(nets),
        "clean": unrecoverable == 0 and min(nets) >= floor,
        "nets_cents": nets,
    }


def _solve_anon(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    k = _int(_p(params, "k"), "the anonymity threshold", 1, 100)
    suppressed = 0
    visible = 0
    visible_responses = 0
    suppressed_responses = 0
    for row in rows:
        submitted = _int(_r(row, "submitted"), "the submitted count", 0, 100000)
        invited = _int(_r(row, "invited"), "the invited count", 0, 100000)
        if submitted > invited:
            _fail("FIX: submitted reviews cannot exceed invited reviews.")
        if submitted < k:
            suppressed += 1
            suppressed_responses += submitted
        else:
            visible += 1
            visible_responses += submitted
    total = visible_responses + suppressed_responses
    return {
        "buckets": len(rows),
        "suppressed": suppressed,
        "visible": visible,
        "visible_responses": visible_responses,
        "suppressed_responses": suppressed_responses,
        "total_responses": total,
        "visible_share_bp": _ratio_bp(visible_responses, total) if total > 0 else 0,
        "bijection": visible + suppressed == len(rows),
    }


def _solve_curve(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    cap = _int(_p(params, "cap"), "the exceeds cap", 0, 100)
    headcount = 0
    exceeds = 0
    flagged: list[str] = []
    max_pct = 0
    excess = 0
    for row in rows:
        ident = _row_id(row)
        heads = _int(_r(row, "headcount"), "the headcount", 1, 1000000)
        tops = _int(_r(row, "exceeds"), "the exceeds count", 0, 1000000)
        if tops > heads:
            _fail("FIX: exceeds reviews cannot exceed the headcount.")
        pct = _ratio_bp(tops, heads)
        headcount += heads
        exceeds += tops
        max_pct = max(max_pct, pct)
        if pct > cap * 100:
            flagged.append(ident)
        excess += max(0, pct - cap * 100)
    return {
        "units": len(rows),
        "headcount": headcount,
        "exceeds": exceeds,
        "org_pct_bp": _ratio_bp(exceeds, headcount),
        "cap_bp": cap * 100,
        "flagged": len(flagged),
        "flagged_ids": flagged,
        "max_pct_bp": max_pct,
        "excess_bp": excess,
    }


def _solve_funnel(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    target = _int(_p(params, "target"), "the completion target", 0, 100)
    done_total = 0
    expected_total = 0
    below: list[str] = []
    bottleneck = ""
    bottleneck_bp = 10001
    for row in rows:
        ident = _row_id(row)
        done = _int(_r(row, "done"), "the done count", 0, 1000000)
        expected = _int(_r(row, "expected"), "the expected count", 1, 1000000)
        if done > expected:
            _fail("FIX: done cannot exceed expected.")
        pct = _ratio_bp(done, expected)
        done_total += done
        expected_total += expected
        if pct < target * 100:
            below.append(ident)
        if pct < bottleneck_bp:
            bottleneck = ident
            bottleneck_bp = pct
    overall = _ratio_bp(done_total, expected_total)
    return {
        "stages": len(rows),
        "done_total": done_total,
        "expected_total": expected_total,
        "overall_bp": overall,
        "target_bp": target * 100,
        "below": len(below),
        "below_stages": below,
        "bottleneck": bottleneck,
        "bottleneck_bp": bottleneck_bp,
        "complete": overall >= target * 100,
    }


def _solve_goals(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    target = _int(_p(params, "target"), "the weight target", 1, 1000)
    required = [part.strip().upper() for part in _p(params, "quarters").split(",") if part.strip()]
    if not required:
        _fail("FIX: the Goals line must name at least one quarter.")
    bad_sum: list[str] = []
    bad_due: list[str] = []
    bad_weight: list[str] = []
    sums: list[int] = []
    for row in rows:
        ident = _row_id(row)
        weights = [part.strip() for part in _r(row, "weights").split(",") if part.strip()]
        dues = [part.strip().upper() for part in _r(row, "dues").split(",") if part.strip()]
        numbers = [_int(value, "a goal weight", 0, 1000) for value in weights]
        total = sum(numbers)
        sums.append(total)
        if total != target:
            bad_sum.append(ident)
        if any(value <= 0 for value in numbers):
            bad_weight.append(ident)
        if sorted(dues) != sorted(required):
            bad_due.append(ident)
    return {
        "sheets": len(rows),
        "balanced": len(rows) - len(bad_sum),
        "bad_sum_ids": bad_sum,
        "bad_due_ids": bad_due,
        "bad_weight_ids": bad_weight,
        "max_sum": max(sums),
        "min_sum": min(sums),
        "compliant": not bad_sum and not bad_due and not bad_weight,
    }


def _solve_review(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    threshold = _int(_p(params, "threshold"), "the leave threshold", 0, 366)
    floor = _int(_p(params, "floor"), "the rating floor", 1, 5)
    protected = 0
    violations: list[str] = []
    rating_flags: list[str] = []
    active_total = 0
    ratios: list[int] = []
    for row in rows:
        ident = _row_id(row)
        loa = _int(_r(row, "loa"), "the leave days", 0, 366)
        status = _r(row, "status").strip().upper()
        rating = _int(_r(row, "rating"), "the rating", 1, 5)
        active = 366 - loa
        active_total += active
        ratios.append(_ratio_bp(active, 366))
        if loa > threshold:
            protected += 1
            if status != "PRORATED":
                violations.append(ident)
            if rating < floor:
                rating_flags.append(ident)
    return {
        "staff": len(rows),
        "protected": protected,
        "violations": len(violations),
        "violation_ids": violations,
        "rating_flags": len(rating_flags),
        "rating_flag_ids": rating_flags,
        "active_days_total": active_total,
        "ratio_bp_avg": _round_div(Decimal(sum(ratios)), Decimal(len(rows))),
        "compliant": not violations and not rating_flags,
    }


SOLVERS = {
    TASK_IDS[0]: _solve_offer,
    TASK_IDS[1]: _solve_buddy,
    TASK_IDS[2]: _solve_day1,
    TASK_IDS[3]: _solve_policy,
    TASK_IDS[4]: _solve_recordable,
    TASK_IDS[5]: _solve_dafw,
    TASK_IDS[6]: _solve_privacy,
    TASK_IDS[7]: _solve_300a,
    TASK_IDS[8]: _solve_301,
    TASK_IDS[9]: _solve_ita,
    TASK_IDS[10]: _solve_severe,
    TASK_IDS[11]: _solve_rates,
    TASK_IDS[12]: _solve_parental,
    TASK_IDS[13]: _solve_equity,
    TASK_IDS[14]: _solve_paycheck,
    TASK_IDS[15]: _solve_anon,
    TASK_IDS[16]: _solve_curve,
    TASK_IDS[17]: _solve_funnel,
    TASK_IDS[18]: _solve_goals,
    TASK_IDS[19]: _solve_review,
}


def build_result(task_id: str, params: dict[str, str], rows: list[dict[str, object]], entity: str, date: dt.date) -> dict[str, object]:
    if task_id in {TASK_IDS[2], TASK_IDS[7], TASK_IDS[9], TASK_IDS[12]}:
        body = SOLVERS[task_id](params, rows, date)  # type: ignore[call-arg]
    else:
        body = SOLVERS[task_id](params, rows)
    body["task_id"] = task_id
    body["entity"] = entity
    body["date"] = date.isoformat()
    body["basis"] = _basis(task_id, params, rows)
    return body


def read_card(text: str) -> dict[str, object]:
    if not text.strip():
        _fail("FIX: the reply is empty; output the whole card as one JSON object.")
    stripped = text.strip()
    if not stripped.startswith("{") or not stripped.endswith("}"):
        _fail("FIX: output must be one JSON object starting with an opening brace and ending with a closing brace.")
    try:
        card = json.loads(stripped)
    except (json.JSONDecodeError, ValueError):
        _fail("FIX: repair the JSON syntax and output the whole card again.")
    if not isinstance(card, dict):
        _fail("FIX: the top-level JSON value must be an object.")
    return card


def render_card(card: dict[str, object]) -> dict[str, object]:
    if set(card) != CARD_KEYS:
        _fail("FIX: use exactly two keys: task_id and lines.")
    task_id = card.get("task_id")
    if not isinstance(task_id, str):
        _fail("FIX: task_id must be one of the twenty listed task IDs.")
    lines = card.get("lines")
    if not isinstance(lines, list) or not lines or not all(isinstance(line, str) for line in lines):
        _fail("FIX: lines must be a non-empty array of strings.")
    parsed = _parse_brief(lines)
    chosen = _resolve_task(parsed, task_id)
    params, rows = _collect(parsed, chosen)
    entity = parsed["entity"]
    date = parsed["date"]
    assert isinstance(entity, str) and isinstance(date, dt.date)
    try:
        return build_result(chosen, params, rows, entity, date)
    except CardError:
        raise
    except (ValueError, KeyError, ArithmeticError):
        _fail("FIX: the copied lines do not satisfy this task's rule.")


def proof_digest(result: dict[str, object]) -> str:
    payload = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]



# --- checker core ---


def _loads(text: str) -> dict[str, object] | None:
    try:
        value = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(value, dict):
        return None
    return value


def _recompute(input_text: str) -> dict[str, object]:
    parsed = _parse_brief(input_text.splitlines())
    token_task = _token_task(str(parsed["token"]))
    owners = _resolve_owners(parsed["entries"])  # type: ignore[arg-type]
    key_task = owners[0] or owners[1]
    task_id = key_task or token_task
    if not task_id:
        _fail("FIX: the copied line keys do not match any single task.")
    params, rows = _collect(parsed, task_id)
    entity = parsed["entity"]
    date = parsed["date"]
    assert isinstance(entity, str) and isinstance(date, dt.date)
    result = build_result(task_id, params, rows, entity, date)
    result["proof"] = proof_digest(result)
    return result


def _type_name(value: object) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    if value is None:
        return "null"
    return "value"


def _compare(expected: object, actual: object, path: str, errors: list[str]) -> None:
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            errors.append(f"FIX: {path} must be a JSON object.")
            return
        if any(key not in actual for key in expected):
            errors.append(f"FIX: {path} is missing a required field.")
        if any(key not in expected for key in actual):
            errors.append(f"FIX: {path} carries an unexpected field.")
        for key in expected:
            if key in actual:
                _compare(expected[key], actual[key], f"{path}.{key}", errors)
        return
    if isinstance(expected, list):
        if not isinstance(actual, list):
            errors.append(f"FIX: {path} must be a JSON array.")
            return
        if len(expected) != len(actual):
            errors.append(f"FIX: {path} must hold the right number of entries.")
        for index, item in enumerate(expected):
            if index < len(actual):
                _compare(item, actual[index], f"{path}[{index}]", errors)
        return
    if isinstance(expected, bool):
        if not isinstance(actual, bool) or actual != expected:
            errors.append(f"FIX: {path} must equal the recomputed value.")
        return
    if isinstance(expected, int):
        if not isinstance(actual, int) or isinstance(actual, bool) or actual != expected:
            errors.append(f"FIX: {path} must equal the recomputed value.")
        return
    if isinstance(expected, str):
        if not isinstance(actual, str) or actual != expected:
            errors.append(f"FIX: {path} must equal the copied or recomputed string.")
        return
    if actual != expected:
        errors.append(f"FIX: {path} must equal the recomputed value.")


def _grounded(input_text: str, expected: dict[str, object]) -> list[str]:
    errors: list[str] = []
    entity = expected.get("entity")
    date = expected.get("date")
    if not isinstance(entity, str) or entity not in input_text:
        errors.append("FIX: output.entity must be copied verbatim from the brief.")
    if not isinstance(date, str) or (date not in input_text and date.replace("-", "") not in input_text):
        errors.append("FIX: output.date must be copied verbatim from the brief.")
    basis = expected.get("basis")
    if isinstance(basis, dict):
        for key, value in basis.items():
            if str(key).endswith(".id") and str(value) not in input_text:
                errors.append("FIX: output.basis must copy every record id from the brief.")
                break
    return errors


def check_runtime(output: str, input_text: str | None = None) -> list[str]:
    data = _loads(output)
    if data is None:
        return ["FIX: output must be one complete valid JSON object."]
    task_id = data.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return ["FIX: output must contain one supported task_id."]
    if not isinstance(input_text, str) or not input_text.strip():
        return ["FIX: runtime needs the copied brief."]
    try:
        expected = _recompute(input_text)
    except CardError as exc:
        return [str(exc)]
    errors: list[str] = []
    _compare(expected, data, "output", errors)
    errors.extend(_grounded(input_text, expected))
    return errors


def _case_parts(case: dict[str, object]) -> tuple[str, dict[str, str], list[dict[str, object]], dt.date]:
    text = case.get("input")
    if not isinstance(text, str):
        raise CardError("FIX: the case input is missing.")
    parsed = _parse_brief(text.splitlines())
    token_task = _token_task(str(parsed["token"]))
    owners = _resolve_owners(parsed["entries"])  # type: ignore[arg-type]
    task_id = owners[0] or owners[1] or token_task
    if not task_id:
        raise CardError("FIX: the case input does not name one task.")
    params, rows = _collect(parsed, task_id)
    date = parsed["date"]
    assert isinstance(date, dt.date)
    return task_id, params, rows, date


def _check(errors: list[str], condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def _grade_offer(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    hours = int(params["hours"])
    tol = _money(params["tol"], "tol")
    placeholder = sum(1 for row in rows if int(row["pairs"]["stubs"]) > 0)  # type: ignore[index]
    math_rows = sum(1 for row in rows if abs(_money(row["pairs"]["annual"], "a") - _money(row["pairs"]["hourly"], "h") * hours) > tol)  # type: ignore[index]
    _check(errors, data.get("placeholder_rows") == placeholder, "FIX: placeholder_rows must count every stub row.")
    _check(errors, data.get("math_conflict_rows") == math_rows, "FIX: math_conflict_rows must count every annual and hourly mismatch.")
    _check(errors, data.get("clean") is (placeholder == 0 and math_rows == 0), "FIX: clean must follow both counts.")
    _check(errors, isinstance(data.get("statuses"), list) and len(data["statuses"]) == 3, "FIX: statuses must hold one value per letter.")


def _grade_buddy(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    months = int(params["months"])
    cap = int(params["cap"])
    ok = 0
    for row in rows:
        pairs = row["pairs"]  # type: ignore[index]
        dept = str(pairs["dept"]).lower()
        if dept == "adjacent":
            dept = "adj"
        if dept in {"same", "adj"} and int(pairs["tenure"]) >= months and int(pairs["load"]) < cap:
            ok += 1
    _check(errors, data.get("matched") == ok, "FIX: matched must follow the dept, tenure and cap rules.")
    _check(errors, data.get("match_pct_bp") == _ratio_bp(ok, len(rows)), "FIX: match_pct_bp must divide matched hires by all hires.")
    _check(errors, data.get("unmatched") == len(rows) - ok, "FIX: unmatched must be the hires minus matched.")


def _grade_day1(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, asof = _case_parts(case)
    lead = int(params["lead"])
    ready = 0
    missing = 0
    for row in rows:
        pairs = row["pairs"]  # type: ignore[index]
        flags = str(pairs["flags"])
        missing += flags.count("0")
        if flags == "11111" and _business_days(asof, _date(str(pairs["start"]), "start")) >= lead:
            ready += 1
    _check(errors, data.get("ready") == ready, "FIX: ready must require five flags and the lead business days.")
    _check(errors, data.get("prereq_misses") == missing, "FIX: prereq_misses must count every zero flag.")
    _check(errors, data.get("blocked") == len(rows) - ready, "FIX: blocked must be the hires minus ready.")


def _grade_policy(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _asof = _case_parts(case)
    days = int(params["days"])
    required = set(params["set"].upper())
    complete = 0
    overdue = 0
    for row in rows:
        pairs = row["pairs"]  # type: ignore[index]
        elapsed = (_date(str(pairs["ack"]), "ack") - _date(str(pairs["hire"]), "hire")).days
        if not (required - set(str(pairs["signed"]).upper())):
            complete += 1
        if elapsed > days:
            overdue += 1
    _check(errors, data.get("complete") == complete, "FIX: complete must cover the full policy set.")
    _check(errors, data.get("overdue") == overdue, "FIX: overdue must use the ack window.")
    _check(errors, data.get("compliant") is (complete == len(rows) and overdue == 0), "FIX: compliant must require complete and on-time acks.")


def _grade_recordable(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _asof = _case_parts(case)
    sla = int(params["sla"])
    recordable = sum(1 for row in rows if str(row["pairs"]["trigger"]).upper() != "F")  # type: ignore[index]
    late = sum(1 for row in rows if str(row["pairs"]["trigger"]).upper() != "F" and (_date(str(row["pairs"]["entry"]), "entry") - _date(str(row["pairs"]["injury"]), "injury")).days > sla)  # type: ignore[index]
    _check(errors, data.get("recordable") == recordable, "FIX: recordable must use the trigger set.")
    _check(errors, data.get("late_entries") == late, "FIX: late_entries must use the entry deadline.")
    _check(errors, data.get("nonrecordable") == len(rows) - recordable, "FIX: nonrecordable must be the first-aid rows.")


def _grade_dafw(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _asof = _case_parts(case)
    limit = int(params["limit"])
    dafw = 0
    djtr = 0
    for row in rows:
        pairs = row["pairs"]  # type: ignore[index]
        days = max(0, (_date(str(pairs["return"]), "return") - _date(str(pairs["injury"]), "injury")).days - 1)
        dafw += days
        djtr += int(pairs["restricted"])
    _check(errors, data.get("dafw_total") == dafw, "FIX: dafw_total must exclude the injury day.")
    _check(errors, data.get("djtr_total") == djtr, "FIX: djtr_total must sum the restricted days.")
    _check(errors, data.get("capped_total") == sum(min(max(0, (_date(str(row["pairs"]["return"]), "r") - _date(str(row["pairs"]["injury"]), "i")).days - 1) + int(row["pairs"]["restricted"]), limit) for row in rows), "FIX: capped_total must apply the combined cap per case.")  # type: ignore[index]


def _grade_privacy(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    sensitive = {code.strip().upper() for code in params["set"].split(",")}
    mark = params["mark"]
    required = sum(1 for row in rows if str(row["pairs"]["code"]).upper() in sensitive)  # type: ignore[index]
    violations = sum(1 for row in rows if str(row["pairs"]["code"]).upper() in sensitive and str(row["pairs"]["colb"]) != mark)  # type: ignore[index]
    _check(errors, data.get("required") == required, "FIX: required must count the sensitive injury codes.")
    _check(errors, data.get("violations") == violations, "FIX: violations must count redaction misses.")
    _check(errors, data.get("redacted") == required - violations, "FIX: redacted must be required minus violations.")


def _grade_300a(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, asof = _case_parts(case)
    hours = int(params["hours"])
    total = sum(int(row["pairs"]["cases"]) for row in rows)  # type: ignore[index]
    msum = sum(int(row["pairs"]["msum"]) for row in rows)  # type: ignore[index]
    _check(errors, data.get("tie") is (total == msum), "FIX: tie must compare the case column with the category sum.")
    _check(errors, data.get("cases_total") == total and data.get("msum_total") == msum, "FIX: the totals must sum the sites.")
    _check(errors, data.get("rate_hundredths") == _rate_hundredths(total, 200000, hours), "FIX: the incidence rate must use cases times 200000 over hours.")
    start = _month_day(params["poststart"], "poststart")
    end = _month_day(params["postend"], "postend")
    _check(errors, data.get("posting_ok") is (start <= (asof.month, asof.day) <= end), "FIX: posting_ok must use the posting window.")


def _grade_301(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _asof = _case_parts(case)
    expected = {part.strip() for part in params["cases"].split(",") if part.strip()}
    ids = [str(row["id"]) for row in rows]
    _check(errors, data.get("bijection") is (len(ids) == len(set(ids)) and set(ids) == expected), "FIX: bijection must match the case-number set exactly once.")
    mismatch = sum(1 for row in rows if _date(str(row["pairs"]["d301"]), "d301") != _date(str(row["pairs"]["d300"]), "d300"))  # type: ignore[index]
    _check(errors, data.get("date_mismatch_ids") == [str(row["id"]) for row in rows if _date(str(row["pairs"]["d301"]), "d301") != _date(str(row["pairs"]["d300"]), "d300")], "FIX: date_mismatch_ids must name every unequal date pair.")  # type: ignore[index]
    _check(errors, data.get("parity") is (data.get("bijection") is True and mismatch == 0 and not data.get("body_missing_ids")), "FIX: parity must require bijection, equal dates and a body code.")


def _grade_ita(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, asof = _case_parts(case)
    high = {code.strip() for code in params["high"].split(",") if code.strip()}
    appb = {code.strip() for code in params["appb"].split(",") if code.strip()}
    big = int(params["big"])
    forms = []
    for row in rows:
        peak = int(row["pairs"]["peak"])  # type: ignore[index]
        naics = str(row["pairs"]["naics"])  # type: ignore[index]
        if peak >= big or (peak >= 20 and naics in high):
            forms.append("300A")
        elif peak >= 100 and naics in appb:
            forms.append("300301")
        else:
            forms.append("NONE")
    _check(errors, data.get("forms") == forms, "FIX: forms must follow the peak and NAICS gates.")
    _check(errors, data.get("required") == sum(1 for form in forms if form != "NONE"), "FIX: required must count the filing forms.")
    _check(errors, data.get("days_left") == (_date(params["deadline"], "deadline") - asof).days, "FIX: days_left must count to the deadline.")


def _grade_severe(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    fat = int(params["fat"])
    hosp = int(params["hosp"])
    late = 0
    for row in rows:
        pairs = row["pairs"]  # type: ignore[index]
        kind = str(pairs["kind"]).lower()
        limit = fat if kind in {"d", "death", "fatality"} else hosp
        elapsed = int((_timestamp(str(pairs["reported"]), "r") - _timestamp(str(pairs["known"]), "k")).total_seconds() // 60)
        if elapsed > limit * 60:
            late += 1
    _check(errors, data.get("late") == late, "FIX: late must use the fatality and hospitalization clocks.")
    _check(errors, data.get("fat_hours") == fat and data.get("hosp_hours") == hosp, "FIX: the clock limits must match the brief.")
    _check(errors, isinstance(data.get("deadlines"), list) and len(data["deadlines"]) == 3, "FIX: deadlines must hold one value per incident.")


def _grade_rates(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    record = sum(int(row["pairs"]["record"]) for row in rows)  # type: ignore[index]
    dart = sum(int(row["pairs"]["dart"]) for row in rows)  # type: ignore[index]
    lti = sum(int(row["pairs"]["lti"]) for row in rows)  # type: ignore[index]
    hours = int(params["hours"])
    _check(errors, data.get("recordables") == record and data.get("dart_cases") == dart and data.get("lti_cases") == lti, "FIX: the case totals must sum the periods.")
    _check(errors, data.get("trir_hundredths") == _rate_hundredths(record, int(params["base"]), hours), "FIX: TRIR must use the recordable count and the base.")
    _check(errors, data.get("ltifr_hundredths") == _rate_hundredths(lti, int(params["ltibase"]), hours), "FIX: LTIFR must use the lost-time count and its base.")
    _check(errors, data.get("consistent") is (dart <= record and lti <= record), "FIX: the DART and lost-time counts cannot exceed recordables.")


def _grade_parental(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, asof = _case_parts(case)
    window = int(params["window"])
    cap = int(params["capweeks"])
    shared = sum(int(row["pairs"]["weeks"]) for row in rows if str(row["pairs"]["shared"]).upper() == "YES")  # type: ignore[index]
    expired = [str(row["id"]) for row in rows if asof > _add_months(_date(str(row["pairs"]["event"]), "event"), window)]  # type: ignore[index]
    _check(errors, data.get("shared_weeks") == shared, "FIX: shared_weeks must sum the shared leave rows.")
    _check(errors, data.get("expired_ids") == expired, "FIX: expired_ids must use the window from the event date.")
    _check(errors, data.get("cap_ok") is (shared <= cap), "FIX: cap_ok must compare the shared weeks with the cap.")


def _grade_equity(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    buckets: dict[str, list[int]] = {}
    for row in rows:
        buckets.setdefault(str(row["pairs"]["group"]), []).append(int(row["pairs"]["compa"]))  # type: ignore[index]
    medians = [_median(buckets[group]) for group in sorted(buckets)]
    gap = abs(medians[0] - medians[1])
    _check(errors, data.get("medians_bp") == medians, "FIX: medians_bp must hold the exact cohort medians.")
    _check(errors, data.get("gap_bp") == gap, "FIX: gap_bp must be the absolute median difference.")
    _check(errors, data.get("flagged") is (gap > int(params["flag"])), "FIX: flagged must use the unexplained gap threshold.")


def _grade_paycheck(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    floor = _money(params["floor"], "floor")
    nets = []
    suspended = 0
    for row in rows:
        pairs = row["pairs"]  # type: ignore[index]
        raw = _money(str(pairs["gross"]), "g") - _money(str(pairs["pretax"]), "p") - _money(str(pairs["tax"]), "t") - _money(str(pairs["posttax"]), "q")
        if raw < floor:
            extra = min(_money(str(pairs["posttax"]), "q"), floor - raw)
            suspended += extra
            raw += extra
        nets.append(raw)
    _check(errors, data.get("nets_cents") == nets, "FIX: nets_cents must suspend the post-tax deduction to the floor.")
    _check(errors, data.get("suspended_cents") == suspended, "FIX: suspended_cents must sum the suspended deductions.")
    _check(errors, data.get("final_min_cents") == min(nets), "FIX: final_min_cents must be the smallest net.")


def _grade_anon(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    k = int(params["k"])
    suppressed = sum(1 for row in rows if int(row["pairs"]["submitted"]) < k)  # type: ignore[index]
    visible = len(rows) - suppressed
    total = sum(int(row["pairs"]["submitted"]) for row in rows)  # type: ignore[index]
    visible_responses = sum(int(row["pairs"]["submitted"]) for row in rows if int(row["pairs"]["submitted"]) >= k)  # type: ignore[index]
    _check(errors, data.get("suppressed") == suppressed and data.get("visible") == visible, "FIX: the bucket counts must use the k threshold.")
    _check(errors, data.get("total_responses") == total, "FIX: total_responses must sum every bucket.")
    _check(errors, data.get("visible_share_bp") == _ratio_bp(visible_responses, total), "FIX: visible_share_bp must divide visible responses by the total.")


def _grade_curve(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    cap = int(params["cap"]) * 100
    heads = sum(int(row["pairs"]["headcount"]) for row in rows)  # type: ignore[index]
    tops = sum(int(row["pairs"]["exceeds"]) for row in rows)  # type: ignore[index]
    flagged = [str(row["id"]) for row in rows if _ratio_bp(int(row["pairs"]["exceeds"]), int(row["pairs"]["headcount"])) > cap]  # type: ignore[index]
    _check(errors, data.get("org_pct_bp") == _ratio_bp(tops, heads), "FIX: org_pct_bp must divide the totals.")
    _check(errors, data.get("flagged_ids") == flagged, "FIX: flagged_ids must use the exceeds cap.")
    _check(errors, data.get("excess_bp") == sum(max(0, _ratio_bp(int(row["pairs"]["exceeds"]), int(row["pairs"]["headcount"])) - cap) for row in rows), "FIX: excess_bp must sum the overage in basis points.")  # type: ignore[index]


def _grade_funnel(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    done = sum(int(row["pairs"]["done"]) for row in rows)  # type: ignore[index]
    expected = sum(int(row["pairs"]["expected"]) for row in rows)  # type: ignore[index]
    overall = _ratio_bp(done, expected)
    _check(errors, data.get("overall_bp") == overall, "FIX: overall_bp must divide the funnel totals.")
    _check(errors, data.get("complete") is (overall >= int(params["target"]) * 100), "FIX: complete must use the completion target.")
    _check(errors, data.get("done_total") == done and data.get("expected_total") == expected, "FIX: the funnel totals must sum the stages.")


def _grade_goals(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    target = int(params["target"])
    required = sorted(part.strip().upper() for part in params["quarters"].split(","))
    bad_sum = [str(row["id"]) for row in rows if sum(int(part) for part in str(row["pairs"]["weights"]).split(",")) != target]  # type: ignore[index]
    bad_due = [str(row["id"]) for row in rows if sorted(part.strip().upper() for part in str(row["pairs"]["dues"]).split(",")) != required]  # type: ignore[index]
    _check(errors, data.get("bad_sum_ids") == bad_sum, "FIX: bad_sum_ids must use the weight target.")
    _check(errors, data.get("bad_due_ids") == bad_due, "FIX: bad_due_ids must use the full quarter set.")
    _check(errors, data.get("compliant") is (not bad_sum and not bad_due and not data.get("bad_weight_ids")), "FIX: compliant must require weights, sums and due dates.")


def _grade_review(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _tid, params, rows, _date = _case_parts(case)
    threshold = int(params["threshold"])
    floor = int(params["floor"])
    protected = sum(1 for row in rows if int(row["pairs"]["loa"]) > threshold)  # type: ignore[index]
    violations = [str(row["id"]) for row in rows if int(row["pairs"]["loa"]) > threshold and str(row["pairs"]["status"]).upper() != "PRORATED"]  # type: ignore[index]
    flags = [str(row["id"]) for row in rows if int(row["pairs"]["loa"]) > threshold and int(row["pairs"]["rating"]) < floor]  # type: ignore[index]
    _check(errors, data.get("protected") == protected, "FIX: protected must count the long leaves.")
    _check(errors, data.get("violation_ids") == violations, "FIX: violation_ids must require the prorated status.")
    _check(errors, data.get("rating_flag_ids") == flags, "FIX: rating_flag_ids must use the rating floor.")


GRADERS = {
    TASK_IDS[0]: _grade_offer,
    TASK_IDS[1]: _grade_buddy,
    TASK_IDS[2]: _grade_day1,
    TASK_IDS[3]: _grade_policy,
    TASK_IDS[4]: _grade_recordable,
    TASK_IDS[5]: _grade_dafw,
    TASK_IDS[6]: _grade_privacy,
    TASK_IDS[7]: _grade_300a,
    TASK_IDS[8]: _grade_301,
    TASK_IDS[9]: _grade_ita,
    TASK_IDS[10]: _grade_severe,
    TASK_IDS[11]: _grade_rates,
    TASK_IDS[12]: _grade_parental,
    TASK_IDS[13]: _grade_equity,
    TASK_IDS[14]: _grade_paycheck,
    TASK_IDS[15]: _grade_anon,
    TASK_IDS[16]: _grade_curve,
    TASK_IDS[17]: _grade_funnel,
    TASK_IDS[18]: _grade_goals,
    TASK_IDS[19]: _grade_review,
}


def check_grade(case: dict[str, object], output: str) -> list[str]:
    task_id = case.get("task_id")
    if task_id not in GRADERS:
        return ["FIX: the case task_id is not supported."]
    data = _loads(output)
    if data is None:
        return ["FIX: output must be one complete valid JSON object."]
    input_text = case.get("input")
    errors = check_runtime(output, input_text if isinstance(input_text, str) else None)
    if errors:
        return errors
    if data.get("task_id") != task_id:
        return ["FIX: task_id does not match the case."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: the case expected card is missing."]
    _compare(expected, data, "output", errors)
    try:
        GRADERS[str(task_id)](case, data, errors)
    except (CardError, ValueError, KeyError, TypeError, ArithmeticError):
        errors.append("FIX: the case brief does not satisfy this task's rule.")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if phase is None:
        print("FIX: choose the runtime or grade phase.")
        return 1
    if phase == "grade" and not args.case:
        print("FIX: the grade phase needs a case record.")
        return 1
    case: dict[str, object] = {}
    if args.case:
        try:
            loaded = json.loads(Path(args.case).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print("FIX: the case record could not be read as JSON.")
            return 1
        if not isinstance(loaded, dict):
            print("FIX: the case record must contain a JSON object.")
            return 1
        case = loaded
    try:
        output = Path(args.output).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the output file could not be read.")
        return 1
    if phase == "runtime":
        input_text = case.get("input") if isinstance(case.get("input"), str) else None
        issues = check_runtime(output, input_text)
    else:
        issues = check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
