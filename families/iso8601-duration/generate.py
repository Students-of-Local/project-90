#!/usr/bin/env python3
"""Deterministic generator for iso8601-duration."""
from __future__ import annotations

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

FAMILY_ID = "iso8601-duration"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc3339"
SOURCE_VERSION = "ISO 8601-1:2019; RFC 3339 Appendix A"
STANDARD_REF = "ISO 8601-1:2019; RFC 3339 Appendix A"
LICENSE_STR = "MIT (synthetic generator)"

WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
PREFIXES = ["SLA", "TTL", "Timeout", "Job", "Window", "Hold", "Cache", "Lease"]


def _canonical_duration(y: int, mo: int, w: int, d: int, h: int, mi: int, s: int) -> str:
    if w > 0 and (y, mo, d, h, mi, s) == (0, 0, 0, 0, 0, 0):
        return f"P{w}W"
    # Roll up s -> mi -> h -> d
    total_s = (((d * 24 + h) * 60 + mi) * 60) + s
    d, rem = divmod(total_s, 86400)
    h, rem = divmod(rem, 3600)
    mi, s = divmod(rem, 60)
    if (y, mo, d, h, mi, s) == (0, 0, 0, 0, 0, 0):
        return "PT0S"
    date_part = f"{f'{y}Y' if y else ''}{f'{mo}M' if mo else ''}{f'{d}D' if d else ''}"
    time_part = f"{f'{h}H' if h else ''}{f'{mi}M' if mi else ''}{f'{s}S' if s else ''}"
    return f"P{date_part}{'T' + time_part if time_part else ''}"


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

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        kind = rng.choice(["hm", "half_days", "overflow_min", "overflow_hr", "ymd", "weeks", "hms", "half_hr"])
        y = mo = w = d = h = mi = s = 0
        if kind == "hm":
            h = rng.randint(1, 20)
            mi = rng.randint(1, 59)
            raw = f"{h} hr {mi} min" if rng.random() < 0.5 else f"{h}h {mi}m"
            diff = "easy"
        elif kind == "half_days":
            whole = rng.randint(1, 6)
            d = whole
            h = 12
            raw = f"{WORDS[whole]} and a half days" if rng.random() < 0.6 else f"{whole}.5 days"
            diff = "hard"
        elif kind == "overflow_min":
            total_m = rng.randint(65, 340)
            mi = total_m
            raw = f"{total_m} minutes" if rng.random() < 0.5 else f"{total_m} mins"
            diff = "medium"
        elif kind == "overflow_hr":
            total_h = rng.randint(25, 110)
            h = total_h
            mi = rng.choice([0, 15, 30, 45])
            raw = f"{total_h} hours" + (f" {mi} min" if mi else "")
            diff = "medium"
        elif kind == "ymd":
            y = rng.randint(1, 5)
            mo = rng.randint(0, 11)
            d = rng.randint(0, 20)
            parts = [f"{y} yr" if y == 1 else f"{y} yrs"]
            if mo:
                parts.append(f"{mo} mo")
            if d:
                parts.append(f"{d} d")
            raw = ", ".join(parts)
            diff = "medium"
        elif kind == "weeks":
            w = rng.randint(1, 16)
            raw = f"{w} week" if w == 1 else f"{w} weeks"
            diff = "easy"
        elif kind == "hms":
            d = rng.randint(0, 5)
            h = rng.randint(1, 22)
            mi = rng.randint(1, 58)
            s = rng.randint(1, 58)
            raw = (f"{d}d " if d else "") + f"{h}h {mi}m {s}s"
            diff = "medium"
        else:
            whole = rng.randint(1, 6)
            h = whole
            mi = 30
            raw = f"{WORDS[whole]} and a half hours"
            diff = "hard"

        exp = _canonical_duration(y, mo, w, d, h, mi, s)
        pfx = rng.choice(["Job", "Cap", "Span", "Run", "Wait", "Lag"] if split == "sealed" else PREFIXES)
        ref = f"{pfx}-{rng.randint(100, 99999)}" if split == "sealed" else f"{pfx} #{rng.randint(100, 99999)}"
        ctx = f"{ref} window" if split == "sealed" else f"{ref}: {raw}"
        inp = {"context": ctx, "duration_text": raw, "unit_policy": "canonical_largest"}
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
        ref = f"{rng.choice(PREFIXES)} #{rng.randint(100, 99999)}"
        mode = rng.choice(["missing_text", "missing_policy", "missing_both"])
        if mode == "missing_text":
            inp = {"context": f"{ref}: pending", "unit_policy": "canonical_largest"}
            missing = ["duration_text"]
        elif mode == "missing_policy":
            raw = f"{rng.randint(2, 10)} hours {rng.randint(5, 55)} min"
            inp = {"context": f"{ref}: {raw}", "duration_text": raw}
            missing = ["unit_policy"]
        else:
            inp = {"context": f"{ref}: unspecified"}
            missing = ["duration_text", "unit_policy"]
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
