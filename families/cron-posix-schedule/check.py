#!/usr/bin/env python3
"""Deterministic checker for cron-posix-schedule (POSIX Issue 8 crontab, semantic fire-time equivalence)."""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_sendback_runtime,
    check_single_line_string,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["schedule_text", "run_time"]
ANCHOR_UTC = dt.datetime(2026, 1, 1, 0, 0, 0)
NUM_FIRES = 20
FIELD_BOUNDS = [
    ("minute", 0, 59),
    ("hour", 0, 23),
    ("dom", 1, 31),
    ("month", 1, 12),
    ("dow", 0, 6),  # POSIX Issue 8: 0=Sunday .. 6=Saturday
]
ELEMENT_RE = re.compile(r"^(\d+)(?:-(\d+))?$")


def parse_posix_cron(expr: str) -> tuple[tuple[frozenset[int], bool, frozenset[int], frozenset[int], frozenset[int], bool, frozenset[int]] | None, str | None]:
    """Parse strictly POSIX crontab 5 fields (no Vixie steps '*/n', no names, no '@daily')."""
    parts = expr.strip().split()
    if len(parts) != 5:
        return None, "FIX: POSIX cron must have exactly 5 whitespace-separated fields."
    parsed_sets: list[frozenset[int]] = []
    is_star: list[bool] = []
    for raw_field, (name, lo, hi) in zip(parts, FIELD_BOUNDS):
        if "/" in raw_field:
            return None, f"FIX: Step syntax ('/') in {name} is a Vixie extension, not POSIX crontab."
        if raw_field == "*":
            parsed_sets.append(frozenset(range(lo, hi + 1)))
            is_star.append(True)
            continue
        vals: set[int] = set()
        for item in raw_field.split(","):
            m = ELEMENT_RE.match(item)
            if not m:
                return None, f"FIX: Invalid POSIX token {item!r} in {name} field (integers, ranges, lists, or '*' only)."
            a = int(m.group(1))
            b = int(m.group(2)) if m.group(2) is not None else a
            if a < lo or b > hi or a > b:
                return None, f"FIX: Out-of-range or inverted bounds {item!r} in {name} (allowed {lo}..{hi})."
            vals.update(range(a, b + 1))
        parsed_sets.append(frozenset(vals))
        is_star.append(False)
    mins, hrs, doms, mos, dows = parsed_sets
    return (mins, is_star[2], doms, hrs, mos, is_star[4], dows), None


def next_fire_times(expr: str, anchor: dt.datetime = ANCHOR_UTC, count: int = NUM_FIRES) -> list[str]:
    """Compute next `count` fire times under POSIX Issue 8 crontab semantics (dom OR dow when both restricted)."""
    parsed, err = parse_posix_cron(expr)
    if err or parsed is None:
        raise ValueError(err or "Invalid cron")
    mins, dom_star, doms, hrs, mos, dow_star, dows = parsed
    sorted_mins = sorted(mins)
    sorted_hrs = sorted(hrs)

    out: list[str] = []
    cur_date = anchor.date()
    end_date = dt.date(anchor.year + 8, 12, 31)
    while len(out) < count and cur_date <= end_date:
        if cur_date.month not in mos:
            cur_date = dt.date(cur_date.year + 1, 1, 1) if cur_date.month == 12 else dt.date(cur_date.year, cur_date.month + 1, 1)
            continue
        posix_dow = (cur_date.weekday() + 1) % 7
        dom_ok = cur_date.day in doms
        dow_ok = posix_dow in dows
        if dom_star and dow_star:
            day_match = True
        elif dom_star:
            day_match = dow_ok
        elif dow_star:
            day_match = dom_ok
        else:
            day_match = dom_ok or dow_ok

        if day_match:
            for h in sorted_hrs:
                for m in sorted_mins:
                    ts = dt.datetime(cur_date.year, cur_date.month, cur_date.day, h, m)
                    if ts >= anchor:
                        out.append(ts.strftime("%Y-%m-%dT%H:%M"))
                        if len(out) >= count:
                            return out
        cur_date += dt.timedelta(days=1)
    return out


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    _, err = parse_posix_cron(raw)
    if err:
        return [err]
    if not next_fire_times(raw, count=1):
        return ["FIX: Cron expression never fires within 8 years (impossible calendar date)."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = output.strip()
    exp = case["expected"]
    got_fires = next_fire_times(got, anchor=ANCHOR_UTC, count=NUM_FIRES)
    exp_fires = next_fire_times(exp, anchor=ANCHOR_UTC, count=NUM_FIRES)
    if got_fires != exp_fires:
        return [
            f"FAIL: Cron schedule semantics mismatch. First 3 expected fires {exp_fires[:3]}, got {got_fires[:3]}."
        ]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
