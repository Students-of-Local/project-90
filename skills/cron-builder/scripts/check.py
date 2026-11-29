#!/usr/bin/env python3
"""Deterministic two-layer checker for the cron-builder Project 90 skill.

Layer 1 (`runtime`): checks ONLY case["input"] and candidate output (JSON schema,
anchor match, 5-field POSIX cron syntax, calendar feasibility, and exact next_5_utc).
Layer 2 (`grade`):   runs Layer 1 + eternal POSIX equivalence and expected next_5_utc.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"cron", "anchor_utc", "next_5_utc"}
ANCHOR_INPUT_RE = re.compile(r"Anchor UTC:\s*(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)")
FIRE_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00Z$")
DIGITS_RE = re.compile(r"^\d+$")

MONTH_NAMES: dict[str, int] = {
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "APR": 4,
    "MAY": 5,
    "JUN": 6,
    "JUL": 7,
    "AUG": 8,
    "SEP": 9,
    "OCT": 10,
    "NOV": 11,
    "DEC": 12,
}

DOW_NAMES: dict[str, int] = {
    "SUN": 0,
    "MON": 1,
    "TUE": 2,
    "WED": 3,
    "THU": 4,
    "FRI": 5,
    "SAT": 6,
}

MONTH_WORD_MAP: dict[str, int] = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}

DOW_WORD_MAP: dict[str, int] = {
    "sun": 0, "sunday": 0, "sundays": 0,
    "mon": 1, "monday": 1, "mondays": 1,
    "tue": 2, "tues": 2, "tuesday": 2, "tuesdays": 2,
    "wed": 3, "wednesday": 3, "wednesdays": 3,
    "thu": 4, "thur": 4, "thurs": 4, "thursday": 4, "thursdays": 4,
    "fri": 5, "friday": 5, "fridays": 5,
    "sat": 6, "saturday": 6, "saturdays": 6,
}

MONTH_MAX_DAYS_LEAP: dict[int, int] = {
    1: 31,
    2: 29,
    3: 31,
    4: 30,
    5: 31,
    6: 30,
    7: 31,
    8: 31,
    9: 30,
    10: 31,
    11: 30,
    12: 31,
}


@dataclass(frozen=True)
class ParsedCron:
    canonical: str
    minutes: frozenset[int]
    hours: frozenset[int]
    doms: frozenset[int]
    months: frozenset[int]
    dows: frozenset[int]
    dom_is_star: bool
    dow_is_star: bool


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object with keys: cron, anchor_utc, next_5_utc."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must start with `{` and end with `}` with no prose before or after."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def _parse_atom(
    atom: str,
    field_name: str,
    lo: int,
    hi_explicit: int,
    names: dict[str, int] | None,
) -> tuple[int | None, str | None]:
    up = atom.upper()
    if names is not None and up in names:
        return names[up], None
    if not DIGITS_RE.match(atom):
        return None, f"FIX: Invalid token {atom!r} in {field_name} field (expected {lo}-{hi_explicit})."
    val = int(atom)
    if val < lo or val > hi_explicit:
        return None, f"FIX: Value {val} out of range [{lo}, {hi_explicit}] in {field_name} field."
    return val, None


def _parse_field(
    raw_field: str,
    field_name: str,
    lo: int,
    hi_star: int,
    hi_explicit: int,
    names: dict[str, int] | None,
) -> tuple[str | None, frozenset[int] | None, list[str]]:
    items = raw_field.split(",")
    if any(item == "" for item in items):
        return None, None, [f"FIX: Empty list item in {field_name} field {raw_field!r}."]

    values: set[int] = set()
    canon_items: list[str] = []

    for part in items:
        step: int | None = None
        if "/" in part:
            pieces = part.split("/")
            if len(pieces) != 2 or not pieces[0] or not pieces[1]:
                return None, None, [f"FIX: Invalid step syntax {part!r} in {field_name} field."]
            base_str, step_str = pieces
            if not DIGITS_RE.match(step_str):
                return None, None, [f"FIX: Step {step_str!r} in {field_name} field must be a positive integer."]
            step = int(step_str)
            if step <= 0:
                return None, None, [f"FIX: Step in {field_name} field must be >= 1, got {step} ({part!r})."]
        else:
            base_str = part

        if base_str == "*":
            step_val = step if step is not None else 1
            values.update(range(lo, hi_star + 1, step_val))
            canon_items.append(f"*/{step}" if step is not None else "*")
        elif "-" in base_str:
            bounds = base_str.split("-")
            if len(bounds) != 2 or not bounds[0] or not bounds[1]:
                return None, None, [f"FIX: Invalid range syntax {part!r} in {field_name} field."]
            start, err_a = _parse_atom(bounds[0], field_name, lo, hi_explicit, names)
            if err_a is not None or start is None:
                return None, None, [err_a or f"FIX: Invalid range start in {part!r}."]
            end, err_b = _parse_atom(bounds[1], field_name, lo, hi_explicit, names)
            if err_b is not None or end is None:
                return None, None, [err_b or f"FIX: Invalid range end in {part!r}."]
            if start > end:
                return None, None, [
                    f"FIX: Invalid range {part!r} in {field_name} field: start ({start}) > end ({end})."
                ]
            step_val = step if step is not None else 1
            raw_vals = list(range(start, end + 1, step_val))
            mapped = [0 if (field_name == "dow" and v == 7) else v for v in raw_vals]
            values.update(mapped)
            if field_name == "dow" and 7 in raw_vals:
                if start in (0, 1) and end == 7 and step_val == 1:
                    canon_items.append("0-6")
                else:
                    canon_items.append(",".join(str(v) for v in sorted(set(mapped))))
            else:
                canon_items.append(f"{start}-{end}/{step}" if step is not None else f"{start}-{end}")
        else:
            if step is not None:
                return None, None, [
                    f"FIX: Step syntax '/{step}' in {field_name} field requires '*' or a range 'A-B', got {part!r}."
                ]
            val, err = _parse_atom(base_str, field_name, lo, hi_explicit, names)
            if err is not None or val is None:
                return None, None, [err or f"FIX: Invalid token {part!r} in {field_name} field."]
            if field_name == "dow" and val == 7:
                val = 0
            values.add(val)
            canon_items.append(str(val))

    if not values:
        return None, None, [f"FIX: Empty value set in {field_name} field {raw_field!r}."]
    return ",".join(canon_items), frozenset(values), []


def parse_cron(expr: str) -> tuple[ParsedCron | None, list[str]]:
    cleaned = re.sub(r"\s+", " ", expr.strip())
    if not cleaned:
        return None, ["FIX: `cron` expression is empty."]
    if cleaned.startswith("@"):
        return None, [f"FIX: Use standard 5-field POSIX cron syntax, not macro {cleaned!r}."]
    fields = cleaned.split(" ")
    if len(fields) != 5:
        return None, [
            f"FIX: `cron` must have exactly 5 whitespace-separated fields (minute hour dom mon dow), got {len(fields)}."
        ]

    specs = (
        ("minute", 0, 59, 59, None),
        ("hour", 0, 23, 23, None),
        ("dom", 1, 31, 31, None),
        ("month", 1, 12, 12, MONTH_NAMES),
        ("dow", 0, 6, 7, DOW_NAMES),
    )

    canon_fields: list[str] = []
    parsed_sets: list[frozenset[int]] = []
    for raw_field, (fname, lo, hi_star, hi_exp, names) in zip(fields, specs):
        cf, vals, errs = _parse_field(raw_field, fname, lo, hi_star, hi_exp, names)
        if errs or cf is None or vals is None:
            return None, errs
        canon_fields.append(cf)
        parsed_sets.append(vals)

    minutes, hours, doms, months, dows = parsed_sets
    dom_is_star = canon_fields[2] == "*"
    dow_is_star = canon_fields[4] == "*"

    if not dom_is_star:
        feasible_day = any(d <= MONTH_MAX_DAYS_LEAP[m] for m in months for d in doms)
        if not feasible_day:
            return None, [
                f"FIX: Impossible schedule: month(s) {sorted(months)} never contain day(s) {sorted(doms)}."
            ]

    parsed = ParsedCron(
        canonical=" ".join(canon_fields),
        minutes=minutes,
        hours=hours,
        doms=doms,
        months=months,
        dows=dows,
        dom_is_star=dom_is_star,
        dow_is_star=dow_is_star,
    )
    return parsed, []


def parse_anchor_from_input(input_text: str) -> tuple[str | None, datetime | None, list[str]]:
    match = ANCHOR_INPUT_RE.search(input_text)
    if not match:
        return None, None, ["FIX: Case input is missing 'Anchor UTC: YYYY-MM-DDTHH:MM:SSZ'."]
    anchor_str = match.group(1)
    try:
        dt = datetime.strptime(anchor_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        return None, None, [f"FIX: Invalid Anchor UTC timestamp {anchor_str!r}: {exc}."]
    return anchor_str, dt, []


def _day_matches(parsed: ParsedCron, day: int, dow: int) -> bool:
    if parsed.dom_is_star and parsed.dow_is_star:
        return True
    if parsed.dom_is_star:
        return dow in parsed.dows
    if parsed.dow_is_star:
        return day in parsed.doms
    return (day in parsed.doms) or (dow in parsed.dows)


def compute_next_n_utc(parsed: ParsedCron, anchor_dt: datetime, count: int = 5) -> list[str]:
    first_dt = anchor_dt.replace(second=0, microsecond=0) + timedelta(minutes=1)
    cur_date = first_dt.date()
    end_date = date(min(9999, first_dt.year + 40), 12, 31)
    sorted_hours = sorted(parsed.hours)
    sorted_minutes = sorted(parsed.minutes)
    out: list[str] = []

    while cur_date <= end_date:
        if cur_date.month not in parsed.months:
            if cur_date.month == 12:
                if cur_date.year >= end_date.year:
                    break
                cur_date = date(cur_date.year + 1, 1, 1)
            else:
                cur_date = date(cur_date.year, cur_date.month + 1, 1)
            continue

        if _day_matches(parsed, cur_date.day, cur_date.isoweekday() % 7):
            is_first_day = cur_date == first_dt.date()
            for hour in sorted_hours:
                if is_first_day and hour < first_dt.hour:
                    continue
                for minute in sorted_minutes:
                    if is_first_day and hour == first_dt.hour and minute < first_dt.minute:
                        continue
                    dt = datetime(
                        cur_date.year,
                        cur_date.month,
                        cur_date.day,
                        hour,
                        minute,
                        0,
                        tzinfo=timezone.utc,
                    )
                    out.append(dt.strftime("%Y-%m-%dT%H:%M:%SZ"))
                    if len(out) == count:
                        return out

        if cur_date == date(9999, 12, 31):
            break
        cur_date += timedelta(days=1)

    return out


def schedules_equivalent(a: ParsedCron, b: ParsedCron) -> bool:
    if a.minutes != b.minutes or a.hours != b.hours or a.months != b.months:
        return False
    for m in a.months:
        max_d = MONTH_MAX_DAYS_LEAP[m]
        for d in range(1, max_d + 1):
            for w in range(7):
                if _day_matches(a, d, w) != _day_matches(b, d, w):
                    return False
    return True


def check_runtime(input_text: str, output: str) -> list[str]:
    anchor_str, anchor_dt, anchor_errs = parse_anchor_from_input(input_text)
    if anchor_errs or anchor_str is None or anchor_dt is None:
        return anchor_errs

    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    missing = sorted(REQUIRED_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - REQUIRED_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected JSON keys: {', '.join(extra)}.")
    if missing or extra:
        return fixes

    if data["anchor_utc"] != anchor_str:
        fixes.append(f"FIX: `anchor_utc` must exactly match input Anchor UTC {anchor_str!r}, got {data['anchor_utc']!r}.")

    cron_val = data["cron"]
    parsed: ParsedCron | None = None
    if not isinstance(cron_val, str) or not cron_val.strip():
        fixes.append("FIX: `cron` must be a non-empty 5-field POSIX cron string.")
    else:
        parsed, cron_errs = parse_cron(cron_val)
        fixes.extend(cron_errs)

    next_5 = data["next_5_utc"]
    next_5_valid = True
    if not isinstance(next_5, list) or len(next_5) != 5:
        fixes.append("FIX: `next_5_utc` must be a JSON array of exactly 5 UTC timestamp strings.")
        next_5_valid = False
    else:
        for idx, item in enumerate(next_5, start=1):
            if not isinstance(item, str) or not FIRE_TS_RE.match(item):
                fixes.append(
                    f"FIX: `next_5_utc[{idx}]` must match `YYYY-MM-DDTHH:MM:00Z`, got {item!r}."
                )
                next_5_valid = False
                continue
            try:
                ts_dt = datetime.strptime(item, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            except ValueError:
                fixes.append(f"FIX: `next_5_utc[{idx}]` ({item!r}) is not a valid UTC calendar datetime.")
                next_5_valid = False
                continue
            if ts_dt <= anchor_dt:
                fixes.append(
                    f"FIX: `next_5_utc[{idx}]` ({item}) must be strictly after Anchor UTC ({anchor_str})."
                )
                next_5_valid = False

    if parsed is not None:
        body = ANCHOR_INPUT_RE.sub("", input_text)
        cfields = parsed.canonical.split(" ")
        if (
            re.search(r"\bevery\s+\d+\s+minutes?\b", body, re.I)
            and not re.search(r"\bevery\s+(?:\d+\s+)?hours?\b", body, re.I)
            and cfields[0] == "0"
            and cfields[1].startswith("*/")
        ):
            fixes.append(
                f"FIX: Request says every N minutes — put `{cfields[1]}` in `minute` (NOT in `hour` with `minute=0`)."
            )
        if cfields[3] != "*" and not re.search(
            r"\b(?:jan\w*|feb\w*|mar\w*|apr\w*|may|jun\w*|jul\w*|aug\w*|sep\w*|oct\w*|nov\w*|dec\w*|"
            r"quarter\w*|annual\w*|semi-annual|month\s+\d|only\s+in|spring|summer|winter|autumn|fall|fiscal)\b",
            body,
            re.I,
        ):
            fixes.append(
                f"FIX: No specific months were requested — set `month` to `*` instead of {cfields[3]!r}, "
                "and put days of week in `day_of_week` (0=Sun..6=Sat)."
            )
        has_nonzero_min_cue = bool(
            re.search(r"(?:\b(?:0?\d|1\d|2[0-3]):(0[1-9]|[1-5]\d)\b|(?<!\d):(0[1-9]|[1-5]\d)\b)", body)
        )
        has_zero_min_cue = bool(re.search(r"(?::00\b|top of every hour|\bnoons?\b|\bmidnights?\b)", body, re.I))
        if has_nonzero_min_cue and not has_zero_min_cue and cfields[0] == "0":
            fixes.append(
                "FIX: The request specifies a non-zero minute (such as :30, :45, :20, :05) — set `minute` to that exact minute instead of 0."
            )
        if not parsed.dow_is_star and not re.search(
            r"\b(?:mon(?:days?)?|tue(?:s(?:days?)?)?|wed(?:nesdays?)?|thu(?:rs(?:days?)?)?|fri(?:days?)?|"
            r"sat(?:urdays?)?|sun(?:days?)?|weekdays?|weekends?|business\s+(?:days?|hours?))\b",
            body,
            re.I,
        ):
            fixes.append("FIX: Request does not restrict days of the week — set `weekdays` to `null` (day_of_week `*`).")
        m_hr = re.search(r"\bevery\s+(\d+)\s+hours?\b", body, re.I)
        if m_hr and not re.search(r"\b(?:between\s+\d|from\s+\d|\d{1,2}(?::\d{2}|am|pm)\s+through)\b", body, re.I):
            n_hr = int(m_hr.group(1))
            if 1 < n_hr < 24 and parsed.hours != frozenset(range(0, 24, n_hr)):
                fixes.append(
                    f"FIX: Request asks for every {n_hr} hours — set `every_n_hours` to {n_hr} and `times_utc` to `null`."
                )
        m_min = re.search(r"\bevery\s+(\d+)\s+minutes?\b", body, re.I)
        if m_min:
            n_min = int(m_min.group(1))
            if 1 < n_min < 60 and len(parsed.minutes) == 1:
                fixes.append(
                    f"FIX: Request asks for every {n_min} minutes — set `every_n_minutes` to {n_min} and `times_utc` to `null`."
                )
        if re.search(r"\bevery\s+single\s+minute\b", body, re.I) and len(parsed.minutes) != 60:
            fixes.append("FIX: Request asks for every single minute — set `every_n_minutes` to 1 and `times_utc` to `null`.")
        m_win = re.search(r"\b(\d{2}):00\s+(?:and|through|to)\s+(\d{2}):59\b", body, re.I)
        if m_win:
            h1, h2 = int(m_win.group(1)), int(m_win.group(2))
            if h1 < h2 and parsed.hours != frozenset(range(h1, h2 + 1)):
                fixes.append(f'FIX: Request specifies UTC hour window {h1}-{h2} — set `hour_range` to "{h1}-{h2}".')
        m_ampm_win = re.search(r"\b(\d{1,2})\s*(am|pm)\s+(?:through|to|-)\s+(\d{1,2})\s*(am|pm)\b", body, re.I)
        if m_ampm_win:
            def _to24(hr_val: int, ap_str: str) -> int:
                ap_l = ap_str.lower()
                if ap_l == "am":
                    return 0 if hr_val == 12 else hr_val
                return 12 if hr_val == 12 else hr_val + 12

            h1 = _to24(int(m_ampm_win.group(1)), m_ampm_win.group(2))
            h2 = _to24(int(m_ampm_win.group(3)), m_ampm_win.group(4))
            if 0 <= h1 < h2 <= 23 and parsed.hours != frozenset(range(h1, h2 + 1)):
                fixes.append(f'FIX: Request specifies UTC hour range {h1}-{h2} — set `hour_range` to "{h1}-{h2}" and `times_utc` to `null`.')
        if not parsed.dom_is_star and len(parsed.doms) < 28 and not re.search(
            r"\b(?:\d{1,2}(?:st|nd|rd|th)|day\s+\d{1,2}|first\s+day|last\s+day|each\s+month|"
            r"every\s+month|monthly|quarter\w*|annual\w*|semi-annual|every\s+year|"
            r"jan(?:uary)?\s+\d{1,2}|feb(?:ruary)?\s+\d{1,2}|mar(?:ch)?\s+\d{1,2}|apr(?:il)?\s+\d{1,2}|may\s+\d{1,2}|"
            r"jun(?:e)?\s+\d{1,2}|jul(?:y)?\s+\d{1,2}|aug(?:ust)?\s+\d{1,2}|sep(?:t(?:ember)?)?\s+\d{1,2}|"
            r"oct(?:ober)?\s+\d{1,2}|nov(?:ember)?\s+\d{1,2}|dec(?:ember)?\s+\d{1,2})\b",
            body,
            re.I,
        ):
            fixes.append("FIX: Request does not specify a day of the month — set `days_of_month` to `null`.")
        if (
            re.search(r"\b(?:mon(?:day)?\s*(?:to|through|-)\s*fri(?:day)?|weekdays?|business\s+(?:days?|hours?))\b", body, re.I)
            and not re.search(r"\b(?:ignore|not|instead|scratch)\b[^\n]*\b(?:weekday|mon|fri)\b", body, re.I)
            and not parsed.dow_is_star
            and len(parsed.dows) >= 6
        ):
            fixes.append('FIX: Request specifies Monday through Friday — set `weekdays` to `"weekdays"` (1-5).')
        if (
            re.search(r"\bpast\s+(?:every|the)\s+hour\b", body, re.I)
            and not re.search(r"\b(?:between|from|through|every\s+\d+\s+hours?)\b", body, re.I)
            and parsed.hours != frozenset(range(24))
        ):
            fixes.append('FIX: `"past every hour"` with no hour range means `hour_range` must be `null` (all 24 hours).')
        if (
            re.search(r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december|quarter\w*|semi-annual)\b", body, re.I)
            and parsed.months == frozenset(range(1, 13))
        ):
            fixes.append("FIX: Request names specific months/quarters — set `months` to the matching month integers (1-12) instead of `null`.")
        if re.search(r"\bfirst\s+day\b", body, re.I) and parsed.doms != frozenset({1}):
            fixes.append('FIX: `"first day"` means `days_of_month` must be `[1]` (put quarter months in `months`).')

        active_clauses = [
            sent for sent in re.split(r"[.!?\n]+", body)
            if sent.strip() and not re.search(r"\b(?:instead|correction|ignore)\b", sent, re.I)
        ]
        active_text = " ".join(active_clauses) if active_clauses else body
        explicit_colon_mins = sorted({int(m) for m in re.findall(r"(?<!\d):([0-5]\d)\b", active_text)})
        if len(explicit_colon_mins) >= 2 and any(m not in parsed.minutes for m in explicit_colon_mins):
            fixes.append(
                f"FIX: Request specifies multiple minutes ({explicit_colon_mins}) — include ALL of them in `minutes_in_hour`."
            )
        explicit_full_months = sorted({
            MONTH_WORD_MAP[m.lower()]
            for m in re.findall(
                r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b",
                active_text,
                re.I,
            )
        })
        if len(explicit_full_months) >= 2 and any(mo not in parsed.months for mo in explicit_full_months):
            fixes.append(
                f"FIX: Request names multiple months ({explicit_full_months}) — include ALL of them in `months`."
            )
        explicit_dom_ordinals = sorted({
            int(d) for d in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)\b", active_text, re.I) if 1 <= int(d) <= 31
        })
        if (
            len(explicit_full_months) >= 2
            and len(explicit_dom_ordinals) == 1
            and parsed.doms != frozenset(explicit_dom_ordinals)
        ):
            d_only = explicit_dom_ordinals[0]
            fixes.append(
                f"FIX: Request names only day {d_only} of the month — set `days_of_month` to [{d_only}] (do not copy month numbers into `days_of_month`)."
            )
        if (
            re.search(r"\b(?:weekends?|saturday\s+and\s+sunday|saturdays?\s+and\s+sundays?)\b", active_text, re.I)
            and parsed.dows != frozenset({0, 6})
        ):
            fixes.append('FIX: Request is weekends (Saturday and Sunday) — set `weekdays` to `"weekends"`.')
        explicit_dows = sorted({
            DOW_WORD_MAP[d.lower()]
            for d in re.findall(
                r"\b(?:sundays?|mondays?|tuesdays?|wednesdays?|thursdays?|fridays?|saturdays?)\b",
                active_text,
                re.I,
            )
        })
        if (
            explicit_dows == [0]
            and not re.search(
                r"\b(?:mon|tue|wed|thu|fri|sat|monday\w*|tuesday\w*|wednesday\w*|thursday\w*|friday\w*|saturday\w*|weekends?|weekdays?|business)\b",
                active_text,
                re.I,
            )
            and parsed.dows != frozenset({0})
        ):
            fixes.append('FIX: Request is Sundays only — set `weekdays` to `["sun"]` (NOT `"weekends"`).')
        if (
            len(explicit_dows) >= 2
            and not re.search(r"\b(?:weekdays?|business\s+(?:days?|hours?)|weekends?|through|to)\b", active_text, re.I)
            and parsed.dows != frozenset(explicit_dows)
        ):
            dow_tokens = [["sun", "mon", "tue", "wed", "thu", "fri", "sat"][i] for i in explicit_dows]
            fixes.append(
                f"FIX: Request lists specific weekdays ({dow_tokens}) — set `weekdays` to that exact array instead of `\"weekdays\"` or `null`."
            )

        expected_next_5 = compute_next_n_utc(parsed, anchor_dt, count=5)
        if len(expected_next_5) != 5:
            fixes.append("FIX: Schedule does not produce 5 valid UTC timestamps within 40 years.")
        elif next_5_valid and next_5 != expected_next_5:
            fixes.append(
                f"FIX: `next_5_utc` does not match cron {parsed.canonical!r} after {anchor_str}. "
                f"Expected {expected_next_5}, got {next_5}."
            )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    input_text = str(case["input"])
    errors = check_runtime(input_text, output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]

    _anchor_str, anchor_dt, anchor_errs = parse_anchor_from_input(input_text)
    if anchor_errs or anchor_dt is None:
        return anchor_errs

    cand_parsed, cand_errs = parse_cron(str(data["cron"]))
    if cand_errs or cand_parsed is None:
        return cand_errs

    exp_parsed, exp_errs = parse_cron(str(exp["cron"]))
    if exp_errs or exp_parsed is None:
        return [f"FAIL: Invalid expected cron {exp.get('cron')!r}: {exp_errs}"]

    if "anchor_utc" in exp and data["anchor_utc"] != exp["anchor_utc"]:
        errors.append(f"FAIL: anchor_utc={data['anchor_utc']!r} expected {exp['anchor_utc']!r}")

    if not schedules_equivalent(cand_parsed, exp_parsed):
        errors.append(
            f"FAIL: cron={data['cron']!r} (canonical {cand_parsed.canonical!r}) is not POSIX-equivalent to "
            f"expected {exp['cron']!r}"
        )

    exp_computed_5 = compute_next_n_utc(exp_parsed, anchor_dt, count=5)
    if data["next_5_utc"] != exp_computed_5:
        errors.append(f"FAIL: next_5_utc={data['next_5_utc']} expected {exp_computed_5}")
    if "next_5_utc" in exp and data["next_5_utc"] != exp["next_5_utc"]:
        errors.append(f"FAIL: next_5_utc={data['next_5_utc']} expected fixture {exp['next_5_utc']}")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(str(case["input"]), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
