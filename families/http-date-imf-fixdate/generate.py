#!/usr/bin/env python3
"""Deterministic generator for http-date-imf-fixdate (RFC 9110 §5.6.7)."""
from __future__ import annotations

import datetime as dt
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

FAMILY_ID = "http-date-imf-fixdate"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc9110"
SOURCE_VERSION = "RFC 9110 §5.6.7 (June 2022)"
STANDARD_REF = "RFC 9110 §5.6.7"
LICENSE_STR = "MIT (synthetic generator)"

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
OFFSETS = [
    ("+00:00", 0), ("-05:00", -300), ("-04:00", -240), ("-08:00", -480),
    ("+01:00", 60), ("+02:00", 120), ("+05:30", 330), ("+09:00", 540),
    ("-03:30", -210), ("+10:00", 600), ("+12:45", 765), ("-07:00", -420),
]
HEADERS = ["Date", "Last-Modified", "Expires", "If-Modified-Since"]


def _fmt_imf(utc_dt: dt.datetime) -> str:
    return (
        f"{DAYS[utc_dt.weekday()]}, {utc_dt.day:02d} {MONTHS[utc_dt.month - 1]} "
        f"{utc_dt.year:04d} {utc_dt.hour:02d}:{utc_dt.minute:02d}:{utc_dt.second:02d} GMT"
    )


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.06))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    start_ord = dt.date(1994, 1, 1).toordinal()
    end_ord = dt.date(2032, 12, 31).toordinal()

    attempts = 0
    while len(rows) < complete_target and attempts < count * 40:
        attempts += 1
        d = dt.date.fromordinal(rng.randint(start_ord, end_ord))
        hr, mi, sec = rng.randint(0, 23), rng.randint(0, 59), rng.randint(0, 59)
        off_str, off_min = rng.choice(OFFSETS)
        tz = dt.timezone(dt.timedelta(minutes=off_min))
        local_dt = dt.datetime(d.year, d.month, d.day, hr, mi, sec, tzinfo=tz)
        utc_dt = local_dt.astimezone(dt.timezone.utc)
        exp = _fmt_imf(utc_dt)
        local_str = local_dt.strftime("%Y-%m-%dT%H:%M:%S")
        hdr = rng.choice(HEADERS)
        req_id = rng.randint(1000, 99999)
        inp = {
            "context": f"HTTP {hdr} req={req_id} ts={local_str}{off_str}",
            "local_timestamp": local_str,
            "utc_offset": off_str,
        }
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if (utc_dt.date() != local_dt.date() or off_min % 60 != 0) else ("medium" if off_min != 0 else "easy")
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=exp,
                incomplete=False,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    inc_added = 0
    attempts = 0
    while inc_added < inc_target and attempts < count * 20:
        attempts += 1
        hdr = rng.choice(HEADERS)
        req_id = rng.randint(1000, 99999)
        mode = rng.choice(["missing_offset", "missing_ts", "missing_both"])
        local_str = f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:00"
        if mode == "missing_offset":
            inp = {"context": f"HTTP {hdr} req={req_id} ts={local_str}", "local_timestamp": local_str}
            missing = ["utc_offset"]
        elif mode == "missing_ts":
            off_str, _ = rng.choice(OFFSETS)
            inp = {"context": f"HTTP {hdr} req={req_id} offset={off_str}", "utc_offset": off_str}
            missing = ["local_timestamp"]
        else:
            inp = {"context": f"HTTP {hdr} req={req_id} empty"}
            missing = ["local_timestamp", "utc_offset"]
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        inc_added += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=make_sendback_expected(missing),
                incomplete=True,
                difficulty="hard",
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    rng.shuffle(rows)
    for i, r in enumerate(rows, start=1):
        r["id"] = f"{FAMILY_ID}-{split}-{i:04d}"
    return rows
