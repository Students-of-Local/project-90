#!/usr/bin/env python3
"""Deterministic generator for rfc3339-validate-repair (RFC 3339 §5.6)."""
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

FAMILY_ID = "rfc3339-validate-repair"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc3339"
SOURCE_VERSION = "RFC 3339 §5.6 (July 2002)"
STANDARD_REF = "RFC 3339 §5.6"
LICENSE_STR = "MIT (synthetic generator)"

OFFSETS = [
    ("Z", "+00:00", 0), ("-05:00", "-05:00", -300), ("-04:00", "-04:00", -240),
    ("+02:00", "+02:00", 120), ("+05:30", "+05:30", 330), ("+09:00", "+09:00", 540),
    ("-08:00", "-08:00", -480), ("+01:00", "+01:00", 60),
]
SERVICES = ["ingest", "auth", "worker", "cron", "proxy", "api"]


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

    start_ord = dt.date(2020, 1, 1).toordinal()
    end_ord = dt.date(2028, 12, 31).toordinal()

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        d = dt.date.fromordinal(rng.randint(start_ord, end_ord))
        h, m, s = rng.randint(0, 23), rng.randint(0, 59), rng.randint(0, 59)
        off_canon, off_iso, _ = rng.choice(OFFSETS)
        ms = rng.choice([None, None, rng.randint(1, 999)])
        frac_str = f".{ms:03d}" if ms is not None else ""
        exp = f"{d.year:04d}-{d.month:02d}-{d.day:02d}T{h:02d}:{m:02d}:{s:02d}{frac_str}{off_canon}"

        bug = rng.choice(["space_short_off", "no_colon_off", "slash_date", "unpadded", "utc_word", "comma_ms"])
        if bug == "space_short_off" and off_canon.endswith(":00") and off_canon != "Z":
            short_off = f"{off_canon[0]}{int(off_canon[1:3])}"
            raw = f"{d.isoformat()} {h:02d}:{m:02d}:{s:02d}{frac_str}{short_off}"
            diff = "medium"
        elif bug == "no_colon_off" and off_canon != "Z":
            raw = f"{d.isoformat()}T{h:02d}:{m:02d}:{s:02d}{frac_str}{off_canon.replace(':', '')}"
            diff = "easy"
        elif bug == "slash_date":
            raw = f"{d.year}/{d.month:02d}/{d.day:02d} {h:02d}:{m:02d}:{s:02d}{frac_str}{off_canon}"
            diff = "medium"
        elif bug == "unpadded":
            raw = f"{d.year}-{d.month}-{d.day}T{h}:{m}:{s}{frac_str}{off_canon}"
            diff = "hard"
        elif bug == "utc_word" and off_canon == "Z":
            raw = f"{d.isoformat()} {h:02d}:{m:02d}:{s:02d}{frac_str} UTC"
            diff = "easy"
        else:
            if ms is not None:
                raw = f"{d.isoformat()} {h:02d}:{m:02d}:{s:02d},{ms:03d}{off_canon}"
                diff = "hard"
            else:
                raw = f"{d.isoformat()} {h:02d}:{m:02d}:{s:02d}{off_iso.replace(':', '')}"
                diff = "easy"

        svc = f"{rng.choice(SERVICES)}-{rng.randint(1, 99)}"
        inp = {"context": f"[{svc}] ts={raw}", "raw_timestamp": raw, "preserve_offset": True}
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
        svc = f"{rng.choice(SERVICES)}-{rng.randint(1, 99)}"
        mode = rng.choice(["missing_ts", "missing_flag", "missing_both"])
        if mode == "missing_ts":
            inp = {"context": f"[{svc}] ts=<null>", "preserve_offset": True}
            missing = ["raw_timestamp"]
        elif mode == "missing_flag":
            raw = f"2026-{rng.randint(1,12):02d}-{rng.randint(1,28):02d} {rng.randint(0,23):02d}:15:00-5"
            inp = {"context": f"[{svc}] ts={raw}", "raw_timestamp": raw}
            missing = ["preserve_offset"]
        else:
            inp = {"context": f"[{svc}] blank"}
            missing = ["preserve_offset", "raw_timestamp"]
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
