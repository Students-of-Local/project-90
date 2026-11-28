#!/usr/bin/env python3
"""Deterministic generator for tz-to-rfc3339-utc (RFC 3339 + IANA tzdata 2026f)."""
from __future__ import annotations

import datetime as dt
import random
import sys
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

FAMILY_ID = "tz-to-rfc3339-utc"
SOURCE_URL = "https://www.iana.org/time-zones"
SOURCE_VERSION = "RFC 3339; IANA tzdata 2026f (tzdata==2026.6)"
STANDARD_REF = "RFC 3339 §5.6; IANA tzdata 2026f"
LICENSE_STR = "MIT (synthetic generator) + Public Domain IANA tzdata"

ZONES = [
    "America/New_York",
    "America/Chicago",
    "America/Denver",
    "America/Los_Angeles",
    "Europe/London",
    "Europe/Berlin",
    "Asia/Tokyo",
    "Asia/Kolkata",
    "Asia/Kathmandu",
    "Australia/Sydney",
    "Pacific/Auckland",
    "America/Sao_Paulo",
]
DST_ANCHORS = [
    ("America/New_York", dt.date(2026, 3, 8)),
    ("America/New_York", dt.date(2026, 11, 1)),
    ("America/Los_Angeles", dt.date(2026, 3, 8)),
    ("America/Los_Angeles", dt.date(2026, 11, 1)),
    ("Europe/London", dt.date(2026, 3, 29)),
    ("Europe/London", dt.date(2026, 10, 25)),
    ("Europe/Berlin", dt.date(2026, 3, 29)),
    ("Europe/Berlin", dt.date(2026, 10, 25)),
    ("Australia/Sydney", dt.date(2026, 4, 5)),
    ("Australia/Sydney", dt.date(2026, 10, 4)),
    ("Pacific/Auckland", dt.date(2026, 4, 5)),
    ("Pacific/Auckland", dt.date(2026, 9, 27)),
]
EVENTS = ["Call", "Deploy", "Hearing", "Flight", "Sync", "Cutoff", "Release", "Backup"]


def _is_unambiguous_and_valid(naive: dt.datetime, tz: ZoneInfo) -> bool:
    d0 = naive.replace(tzinfo=tz, fold=0)
    d1 = naive.replace(tzinfo=tz, fold=1)
    # Round-trip check rejects spring-forward nonexistent gap
    rt0 = d0.astimezone(dt.timezone.utc).astimezone(tz).replace(tzinfo=None)
    if rt0 != naive:
        return False
    # Fold offset equality rejects fall-back ambiguous repeated hour
    if d0.utcoffset() != d1.utcoffset():
        return False
    return True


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
    while len(rows) < complete_target and attempts < count * 60:
        attempts += 1
        near_dst = rng.random() < 0.45
        if near_dst:
            zname, base_d = rng.choice(DST_ANCHORS)
            d = base_d + dt.timedelta(days=rng.randint(-1, 1))
            hr = rng.choice([0, 1, 2, 3, 4, 5, 9, 12, 18, 23])
        else:
            zname = rng.choice(ZONES)
            d = dt.date(rng.randint(2024, 2028), rng.randint(1, 12), rng.randint(1, 28))
            hr = rng.randint(0, 23)
        mi = rng.choice([0, 15, 30, 45, rng.randint(0, 59)])
        sec = rng.choice([0, 0, rng.randint(1, 59)])
        naive = dt.datetime(d.year, d.month, d.day, hr, mi, sec)
        tz = ZoneInfo(zname)
        if not _is_unambiguous_and_valid(naive, tz):
            continue
        utc_dt = naive.replace(tzinfo=tz).astimezone(dt.timezone.utc)
        exp = utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        local_str = naive.strftime("%Y-%m-%d %H:%M:%S")
        diff = "hard" if near_dst or zname in {"Asia/Kolkata", "Asia/Kathmandu"} else "easy"
        tag = f"{rng.choice(EVENTS)} #{rng.randint(100, 99999)}"
        inp = {"context": f"{tag} at {local_str} {zname}", "local_datetime": local_str, "iana_zone": zname}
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
        tag = f"{rng.choice(EVENTS)} #{rng.randint(100, 99999)}"
        mode = rng.choice(["missing_zone", "missing_dt", "missing_both"])
        d = dt.date(rng.randint(2025, 2027), rng.randint(1, 12), rng.randint(1, 28))
        local_str = f"{d.isoformat()} {rng.randint(0, 23):02d}:{rng.choice([0, 15, 30, 45]):02d}:00"
        if mode == "missing_zone":
            inp = {"context": f"{tag} at {local_str} local", "local_datetime": local_str}
            missing = ["iana_zone"]
        elif mode == "missing_dt":
            z = rng.choice(ZONES)
            inp = {"context": f"{tag} in {z}", "iana_zone": z}
            missing = ["local_datetime"]
        else:
            inp = {"context": f"{tag} TBD"}
            missing = ["iana_zone", "local_datetime"]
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
