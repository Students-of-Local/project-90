#!/usr/bin/env python3
"""Deterministic generator for iso-week-date."""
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

FAMILY_ID = "iso-week-date"
SOURCE_URL = "https://www.iso.org/standard/70907.html"
SOURCE_VERSION = "ISO 8601-1:2019 (+Amd 1:2022)"
STANDARD_REF = "ISO 8601-1:2019 week dates"
LICENSE_STR = "MIT (synthetic generator)"

MONTH_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
LABELS = ["Sprint", "Batch", "Payroll", "Audit", "Shift", "Ledger", "Build"]


def _year_boundary_pool() -> list[dt.date]:
    out: list[dt.date] = []
    for y in range(2004, 2036):
        for day in (28, 29, 30, 31):
            out.append(dt.date(y, 12, day))
        for day in (1, 2, 3, 4):
            out.append(dt.date(y, 1, day))
    return out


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

    boundary_dates = _year_boundary_pool()
    start_ord = dt.date(2004, 1, 1).toordinal()
    end_ord = dt.date(2035, 12, 31).toordinal()

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        is_boundary = rng.random() < 0.45
        d = rng.choice(boundary_dates) if is_boundary else dt.date.fromordinal(rng.randint(start_ord, end_ord))
        fmt = rng.choice(["iso", "us", "eu", "abbr"])
        if fmt == "iso":
            raw, order = d.isoformat(), "YMD"
        elif fmt == "us":
            raw, order = f"{d.month:02d}/{d.day:02d}/{d.year}", "MDY"
        elif fmt == "eu":
            raw, order = f"{d.day:02d}.{d.month:02d}.{d.year}", "DMY"
        else:
            raw, order = f"{d.day} {MONTH_ABBR[d.month - 1]} {d.year}", "DMY"

        iso_y, iso_w, iso_d = d.isocalendar()
        exp = f"{iso_y:04d}-W{iso_w:02d}-{iso_d}"
        diff = "hard" if (iso_y != d.year or iso_w == 53) else ("medium" if is_boundary else "easy")
        tag = f"{rng.choice(LABELS)}-{rng.randint(100, 99999)}"
        inp = {"context": f"{tag} date {raw}", "calendar_date": raw, "date_order": order}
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
        tag = f"{rng.choice(LABELS)}-{rng.randint(100, 99999)}"
        mode = rng.choice(["missing_order", "missing_date", "missing_both"])
        if mode == "missing_order":
            a, b = rng.randint(1, 12), rng.randint(1, 12)
            if a == b:
                b = (b % 12) + 1
            raw = f"{a:02d}/{b:02d}/{rng.randint(2020, 2030)}"
            inp = {"context": f"{tag} date {raw}", "calendar_date": raw}
            missing = ["date_order"]
        elif mode == "missing_date":
            inp = {"context": f"{tag} date missing", "date_order": "YMD"}
            missing = ["calendar_date"]
        else:
            inp = {"context": f"{tag} blank"}
            missing = ["calendar_date", "date_order"]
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
