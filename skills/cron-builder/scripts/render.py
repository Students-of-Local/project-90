#!/usr/bin/env python3
"""Deterministic renderer: converts bounded <=3B cron JSON into verified 5-field cron + next_5_utc."""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ANCHOR_INPUT_RE = re.compile(r"Anchor UTC:\s*(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)")
DIGITS_RE = re.compile(r"^\d+$")
NAMED_CRON_FIELDS = ("minute", "hour", "day_of_month", "month", "day_of_week")
SEMANTIC_KEYS = (
    "every_n_minutes",
    "every_n_hours",
    "times_utc",
    "hour_range",
    "minutes_in_hour",
    "days_of_month",
    "months",
    "weekdays",
)
TIME_12H_RE = re.compile(r"^(\d{1,2})(?::(\d{2}))?\s*(AM|PM)$", re.IGNORECASE)
TIME_24H_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::00)?(?:\s*UTC)?$", re.IGNORECASE)
DOW_WORD_MAP: dict[str, int] = {
    "sun": 0, "sunday": 0, "sundays": 0,
    "mon": 1, "monday": 1, "mondays": 1,
    "tue": 2, "tues": 2, "tuesday": 2, "tuesdays": 2,
    "wed": 3, "wednesday": 3, "wednesdays": 3,
    "thu": 4, "thur": 4, "thurs": 4, "thursday": 4, "thursdays": 4,
    "fri": 5, "friday": 5, "fridays": 5,
    "sat": 6, "saturday": 6, "saturdays": 6,
}
MONTH_WORD_MAP: dict[str, int] = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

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
                    f"FIX: Step syntax '/{step}' in {field_name} requires '*' or a range 'A-B', got {part!r}."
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
        return None, ["FIX: 'cron' expression is empty."]
    if cleaned.startswith("@"):
        return None, [f"FIX: Use standard 5-field POSIX cron syntax, not macro {cleaned!r}."]
    fields = cleaned.split(" ")
    if len(fields) != 5:
        return None, [
            f"FIX: Cron expression must have exactly 5 whitespace-separated fields (minute hour dom mon dow), got {len(fields)}."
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
        return None, None, ["FIX: Input is missing 'Anchor UTC: YYYY-MM-DDTHH:MM:SSZ'."]
    anchor_str = match.group(1)
    try:
        dt = datetime.strptime(anchor_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        return None, None, [f"FIX: Invalid Anchor UTC timestamp {anchor_str!r}: {exc}."]
    return anchor_str, dt, []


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

        dom_match = cur_date.day in parsed.doms
        dow_match = (cur_date.isoweekday() % 7) in parsed.dows
        if parsed.dom_is_star and parsed.dow_is_star:
            day_ok = True
        elif parsed.dom_is_star:
            day_ok = dow_match
        elif parsed.dow_is_star:
            day_ok = dom_match
        else:
            day_ok = dom_match or dow_match

        if day_ok:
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


def _parse_time_str(raw_t: str) -> tuple[int, int] | None:
    s = raw_t.strip()
    m12 = TIME_12H_RE.match(s)
    if m12:
        h = int(m12.group(1))
        mi = int(m12.group(2) or "0")
        ap = m12.group(3).upper()
        if not (1 <= h <= 12 and 0 <= mi <= 59):
            return None
        if ap == "AM":
            h = 0 if h == 12 else h
        else:
            h = 12 if h == 12 else h + 12
        return h, mi
    m24 = TIME_24H_RE.match(s)
    if m24:
        h = int(m24.group(1))
        mi = int(m24.group(2))
        if 0 <= h <= 23 and 0 <= mi <= 59:
            return h, mi
    return None


def _compile_semantic_card(data: dict[str, Any]) -> tuple[str | None, list[str]]:
    missing = [k for k in SEMANTIC_KEYS if k not in data]
    if missing:
        return None, [
            f"FIX: Missing required semantic schedule key(s): {', '.join(missing)}. Include all 8 keys."
        ]
    extra = sorted(set(data.keys()) - (set(SEMANTIC_KEYS) | {"summary"}))
    if extra:
        return None, [f"FIX: Remove unexpected JSON key(s): {', '.join(extra)}."]

    en_min = data["every_n_minutes"]
    en_hr = data["every_n_hours"]
    times_utc = data["times_utc"]
    hr_range = data["hour_range"]
    mins_in_hr = data["minutes_in_hour"]
    doms = data["days_of_month"]
    months = data["months"]
    weekdays = data["weekdays"]

    if en_min is not None and en_hr is not None:
        return None, ["FIX: Set either `every_n_minutes` or `every_n_hours`, not both."]

    def _clean_hour_range(val: Any) -> tuple[str | None, list[str]]:
        if val is None or val == "*":
            return None, []
        if isinstance(val, int) and not isinstance(val, bool):
            return str(val), []
        if isinstance(val, list) and len(val) >= 1:
            return ",".join(str(x).strip() for x in val), []
        if isinstance(val, str):
            s = re.sub(r"\s+", "", val.strip())
            return (None if s in {"", "*"} else s), []
        return None, [f"FIX: Invalid `hour_range` {val!r}."]

    def _clean_min_list(val: Any) -> tuple[str | None, list[str]]:
        if val is None or val == "*":
            return None, []
        if isinstance(val, int) and not isinstance(val, bool):
            return str(val), []
        if isinstance(val, str):
            s = re.sub(r"\s+", "", val.strip())
            return (None if s in {"", "*"} else s), []
        if isinstance(val, list):
            if not val:
                return None, []
            return ",".join(str(int(x)) if isinstance(x, int) and not isinstance(x, bool) else str(x).strip() for x in val), []
        return None, [f"FIX: Invalid `minutes_in_hour` {val!r}."]

    hr_range_clean, hr_errs = _clean_hour_range(hr_range)
    if hr_errs:
        return None, hr_errs
    mins_clean, min_errs = _clean_min_list(mins_in_hr)
    if min_errs:
        return None, min_errs

    if (en_min is not None or en_hr is not None) and isinstance(times_utc, list) and len(times_utc) > 0:
        return None, [
            "FIX: Do not fill `times_utc` when `every_n_minutes` or `every_n_hours` is set — set `times_utc` to `null`."
        ]

    if isinstance(times_utc, list) and len(times_utc) > 0:
        parsed_times: list[tuple[int, int]] = []
        for item in times_utc:
            if not isinstance(item, str):
                return None, [f"FIX: Each item in `times_utc` must be an \"HH:MM\" string, got {item!r}."]
            pt = _parse_time_str(item)
            if pt is None:
                return None, [f"FIX: Invalid UTC time {item!r} in `times_utc` (expected \"HH:MM\")."]
            parsed_times.append(pt)
        hrs = sorted({h for h, _ in parsed_times})
        mins = sorted({m for _, m in parsed_times})
        if len(mins) == 1:
            min_field = str(mins[0])
            hr_field = ",".join(str(h) for h in hrs)
        elif len(hrs) == 1:
            hr_field = str(hrs[0])
            min_field = ",".join(str(m) for m in mins)
        else:
            return None, [
                "FIX: Multiple `times_utc` values have different minutes AND hours; represent with matching minutes or separate runs."
            ]
    elif en_min is not None:
        if isinstance(en_min, bool) or not isinstance(en_min, int) or en_min <= 0:
            return None, [f"FIX: `every_n_minutes` must be a positive integer (e.g., 10, 15), got {en_min!r}."]
        min_field = "*" if en_min == 1 else f"*/{en_min}"
        hr_field = hr_range_clean or "*"
    elif en_hr is not None:
        if isinstance(en_hr, bool) or not isinstance(en_hr, int) or en_hr <= 0:
            return None, [f"FIX: `every_n_hours` must be a positive integer (e.g., 3), got {en_hr!r}."]
        hr_field = "*" if en_hr == 1 else f"*/{en_hr}"
        min_field = mins_clean or "0"
    elif hr_range_clean is not None or mins_clean is not None:
        hr_field = hr_range_clean or "*"
        min_field = mins_clean or "0"
    else:
        return None, [
            "FIX: Specify schedule timing via `times_utc`, `every_n_minutes`, `every_n_hours`, or `hour_range` + `minutes_in_hour`."
        ]

    # day_of_month
    if doms is None or doms == "*":
        dom_field = "*"
    elif isinstance(doms, int) and not isinstance(doms, bool):
        dom_field = str(doms)
    elif isinstance(doms, str):
        s = re.sub(r"\s+", "", doms.strip())
        dom_field = "*" if s in {"", "*"} else s
    elif isinstance(doms, list):
        if not doms:
            dom_field = "*"
        else:
            dom_field = ",".join(dict.fromkeys(str(x).strip() for x in doms))
    else:
        return None, [f"FIX: Invalid `days_of_month` {doms!r}."]

    # months
    if months is None or months == "*":
        mon_field = "*"
    elif isinstance(months, int) and not isinstance(months, bool):
        mon_field = str(months)
    elif isinstance(months, str):
        s = re.sub(r"\s+", "", months.strip())
        mon_field = "*" if s in {"", "*"} else s
    elif isinstance(months, list):
        if not months:
            mon_field = "*"
        else:
            m_parts: list[str] = []
            for x in months:
                if isinstance(x, int) and not isinstance(x, bool):
                    m_parts.append(str(x))
                elif isinstance(x, str):
                    xs = x.strip().lower()
                    m_parts.append(str(MONTH_WORD_MAP[xs]) if xs in MONTH_WORD_MAP else xs)
                else:
                    return None, [f"FIX: Invalid month value {x!r}."]
            mon_field = ",".join(dict.fromkeys(m_parts))
    else:
        return None, [f"FIX: Invalid `months` {months!r}."]

    # weekdays
    if weekdays is None or weekdays == "*":
        dow_field = "*"
    elif isinstance(weekdays, int) and not isinstance(weekdays, bool):
        dow_field = "0" if weekdays == 7 else str(weekdays)
    elif isinstance(weekdays, str):
        wl = weekdays.strip().lower()
        if wl in {"", "*", "all", "daily", "every day"}:
            dow_field = "*"
        elif wl in {"weekday", "weekdays", "business days", "mon-fri"}:
            dow_field = "1-5"
        elif wl in {"weekend", "weekends", "sat-sun"}:
            dow_field = "0,6"
        elif wl in DOW_WORD_MAP:
            dow_field = str(DOW_WORD_MAP[wl])
        else:
            dow_field = re.sub(r"\s+", "", wl)
    elif isinstance(weekdays, list):
        if not weekdays:
            dow_field = "*"
        else:
            d_nums: list[int] = []
            d_raw: list[str] = []
            for x in weekdays:
                if isinstance(x, int) and not isinstance(x, bool):
                    d_nums.append(0 if x == 7 else x)
                elif isinstance(x, str):
                    xs = x.strip().lower()
                    if xs in DOW_WORD_MAP:
                        d_nums.append(DOW_WORD_MAP[xs])
                    elif xs in {"7", "0", "1", "2", "3", "4", "5", "6"}:
                        d_nums.append(0 if xs == "7" else int(xs))
                    else:
                        d_raw.append(xs)
                else:
                    return None, [f"FIX: Invalid weekday value {x!r}."]
            if d_raw:
                dow_field = ",".join([*(str(n) for n in sorted(set(d_nums))), *d_raw])
            else:
                dow_field = ",".join(str(n) for n in sorted(set(d_nums)))
    else:
        return None, [f"FIX: Invalid `weekdays` {weekdays!r}."]

    return f"{min_field} {hr_field} {dom_field} {mon_field} {dow_field}", []


def render_cron_json(raw_text: str, input_text: str) -> tuple[str | None, list[str]]:
    anchor_str, anchor_dt, anchor_errs = parse_anchor_from_input(input_text)
    if anchor_errs or anchor_str is None or anchor_dt is None:
        return None, anchor_errs

    raw = raw_text.strip()
    if not raw:
        return None, ['FIX: Output is empty. Output one raw JSON object: {"cron": "...", "summary": "..."}.']
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must be a single raw JSON object starting with `{` and ending with `}`."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    if "cron" in data:
        if not isinstance(data["cron"], str) or not data["cron"].strip():
            return None, ["FIX: `cron` must be a non-empty 5-field POSIX cron string."]
        cron_expr = data["cron"]
    elif any(k in data for k in SEMANTIC_KEYS):
        cron_expr, card_errs = _compile_semantic_card(data)
        if card_errs or cron_expr is None:
            return None, card_errs
    elif any(k in data for k in NAMED_CRON_FIELDS):
        missing = [k for k in NAMED_CRON_FIELDS if k not in data]
        if missing:
            return None, [
                f"FIX: Missing required JSON key(s): {', '.join(missing)}. "
                "Include all 5 fields: minute, hour, day_of_month, month, day_of_week."
            ]
        allowed = set(NAMED_CRON_FIELDS) | {"summary"}
        extra = sorted(set(data.keys()) - allowed)
        if extra:
            return None, [f"FIX: Remove unexpected JSON key(s): {', '.join(extra)}."]
        parts: list[str] = []
        for k in NAMED_CRON_FIELDS:
            val = data[k]
            if isinstance(val, int) and not isinstance(val, bool):
                s = str(val)
            elif isinstance(val, str):
                s = re.sub(r"\s+", "", val.strip())
            else:
                return None, [f"FIX: Field `{k}` must be a cron string (not {type(val).__name__})."]
            if not s:
                return None, [f"FIX: Field `{k}` must not be empty."]
            parts.append(s)
        cron_expr = " ".join(parts)
    else:
        return None, [
            "FIX: Missing required JSON key: provide the 8 semantic schedule keys "
            "(`every_n_minutes`, `every_n_hours`, `times_utc`, `hour_range`, `minutes_in_hour`, "
            "`days_of_month`, `months`, `weekdays`), or `cron`, or the 5 named fields "
            "(`minute`, `hour`, `day_of_month`, `month`, `day_of_week`)."
        ]

    if "summary" in data and data["summary"] is not None and not isinstance(data["summary"], str):
        return None, ["FIX: `summary` must be a string."]

    parsed, cron_errs = parse_cron(cron_expr)
    if cron_errs or parsed is None:
        return None, cron_errs

    next_5 = compute_next_n_utc(parsed, anchor_dt, count=5)
    if len(next_5) != 5:
        return None, ["FIX: Schedule produces fewer than 5 valid UTC timestamps within 40 years."]

    payload = {
        "cron": parsed.canonical,
        "anchor_utc": anchor_str,
        "next_5_utc": next_5,
    }
    return json.dumps(payload, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", required=True)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    input_text = str(case.get("input", ""))

    rendered, fixes = render_cron_json(raw, input_text)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
