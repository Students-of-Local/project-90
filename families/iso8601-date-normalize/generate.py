#!/usr/bin/env python3
"""Deterministic generator for iso8601-date-normalize."""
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

FAMILY_ID = "iso8601-date-normalize"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc3339"
SOURCE_VERSION = "ISO 8601-1:2019 (+Amd 1:2022); RFC 3339 §5.6"
STANDARD_REF = "ISO 8601-1:2019; RFC 3339 §5.6"
LICENSE_STR = "MIT (synthetic generator)"

MONTH_FULL = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
MONTH_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PREFIXES = ["Due:", "Ticket", "Invoice", "Memo", "Ship", "Log", "Row", "Ref"]
TAGS = ["AP", "OPS", "HR", "QA", "FIN", "CRM", "ERP"]


def _ordinal(d: int) -> str:
    if 11 <= (d % 100) <= 13:
        return f"{d}th"
    return f"{d}{['th', 'st', 'nd', 'rd', 'th', 'th', 'th', 'th', 'th', 'th'][d % 10]}"


def _render_date(rng: random.Random, d: dt.date) -> tuple[str, str, str]:
    style = rng.choice(["us_slash", "eu_dot", "uk_slash", "cjk", "ordinal", "abbr", "compact", "iso_slash"])
    if style == "us_slash":
        return f"{d.month:02d}/{d.day:02d}/{d.year}", "MDY", "medium"
    if style == "eu_dot":
        return f"{d.day:02d}.{d.month:02d}.{d.year}", "DMY", "medium"
    if style == "uk_slash":
        return f"{d.day}/{d.month}/{d.year}", "DMY", "medium"
    if style == "cjk":
        return f"{d.year}年{d.month}月{d.day}日", "YMD", "hard"
    if style == "ordinal":
        return f"{_ordinal(d.day)} of {MONTH_FULL[d.month - 1]} '{d.year % 100:02d}", "DMY", "hard"
    if style == "abbr":
        return f"{MONTH_ABBR[d.month - 1]} {d.day}, {d.year}", "MDY", "easy"
    if style == "compact":
        return f"{d.day:02d}-{MONTH_ABBR[d.month - 1].upper()}-{d.year}", "DMY", "easy"
    return f"{d.year}/{d.month:02d}/{d.day:02d}", "YMD", "easy"


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.08))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    start_ord = dt.date(2000, 1, 1).toordinal()
    end_ord = dt.date(2035, 12, 31).toordinal()
    leap_dates = [dt.date(y, 2, 29) for y in (2000, 2004, 2008, 2012, 2016, 2020, 2024, 2028, 2032)]

    attempts = 0
    while len(rows) < complete_target and attempts < count * 40:
        attempts += 1
        d = rng.choice(leap_dates) if rng.random() < 0.08 else dt.date.fromordinal(rng.randint(start_ord, end_ord))
        raw_dt, order, diff = _render_date(rng, d)
        ref_id = f"{rng.choice(TAGS)}-{rng.randint(1000, 99999)}"
        ctx = f"{rng.choice(PREFIXES)} {ref_id} ({raw_dt})"
        inp = {"context": ctx, "date_text": raw_dt, "date_order": order}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=d.isoformat(),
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
        m_val = rng.randint(1, 12)
        d_val = rng.randint(1, 12)
        if m_val == d_val:
            d_val = (d_val % 12) + 1
        yr = rng.randint(2020, 2030)
        raw_dt = f"{m_val:02d}/{d_val:02d}/{yr}"
        ref_id = f"{rng.choice(TAGS)}-{rng.randint(1000, 99999)}"
        mode = rng.choice(["missing_order", "missing_text", "missing_both"])
        if mode == "missing_order":
            inp = {"context": f"{rng.choice(PREFIXES)} {ref_id} ({raw_dt})", "date_text": raw_dt}
            missing = ["date_order"]
        elif mode == "missing_text":
            inp = {"context": f"{rng.choice(PREFIXES)} {ref_id} (TBD)", "date_order": rng.choice(["MDY", "DMY"])}
            missing = ["date_text"]
        else:
            inp = {"context": f"{rng.choice(PREFIXES)} {ref_id} (blank cell)"}
            missing = ["date_order", "date_text"]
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
