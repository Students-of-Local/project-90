#!/usr/bin/env python3
"""Deterministic generator for uuid-inspect (RFC 9562)."""
from __future__ import annotations

import datetime as dt
import random
import sys
import uuid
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

FAMILY_ID = "uuid-inspect"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc9562"
SOURCE_VERSION = "RFC 9562 (May 2024)"
STANDARD_REF = "RFC 9562 §4–§5"
LICENSE_STR = "MIT (synthetic generator)"

UUID_EPOCH = dt.datetime(1582, 10, 15, tzinfo=dt.timezone.utc)
LOGS = ["trace", "event", "span", "req", "corr", "job"]


def _make_v7(rng: random.Random, ts_ms: int) -> str:
    rand_a = rng.getrandbits(12)
    rand_b = rng.getrandbits(62)
    val = (ts_ms << 80) | (0x7 << 76) | (rand_a << 64) | (0x2 << 62) | rand_b
    return str(uuid.UUID(int=val))


def _make_v6(rng: random.Random, ts_ms: int) -> str:
    # 100ns ticks since UUID epoch (exact millisecond granularity)
    t = dt.datetime.fromtimestamp(ts_ms / 1000.0, tz=dt.timezone.utc)
    ticks = int((t - UUID_EPOCH).total_seconds() * 10_000_000)
    th = (ticks >> 28) & 0xFFFFFFFF
    tm = (ticks >> 12) & 0xFFFF
    tl = ticks & 0x0FFF
    clk = rng.getrandbits(14)
    node = rng.getrandbits(48)
    val = (th << 96) | (tm << 80) | (0x6 << 76) | (tl << 64) | (0x2 << 62) | (clk << 48) | node
    return str(uuid.UUID(int=val))


def _make_v1(rng: random.Random, ts_ms: int) -> str:
    t = dt.datetime.fromtimestamp(ts_ms / 1000.0, tz=dt.timezone.utc)
    ticks = int((t - UUID_EPOCH).total_seconds() * 10_000_000)
    time_low = ticks & 0xFFFFFFFF
    time_mid = (ticks >> 32) & 0xFFFF
    time_hi = (ticks >> 48) & 0x0FFF
    clk = rng.getrandbits(14)
    node = rng.getrandbits(48)
    val = (time_low << 96) | (time_mid << 80) | (0x1 << 76) | (time_hi << 64) | (0x2 << 62) | (clk << 48) | node
    return str(uuid.UUID(int=val))


def _make_v_rand(rng: random.Random, ver: int) -> str:
    b = bytearray(rng.getrandbits(8) for _ in range(16))
    b[6] = (b[6] & 0x0F) | (ver << 4)
    b[8] = (b[8] & 0x3F) | 0x80
    return str(uuid.UUID(bytes=bytes(b)))


def _make_non_rfc(rng: random.Random, variant: str) -> str:
    b = bytearray(rng.getrandbits(8) for _ in range(16))
    if variant == "NCS":
        b[8] &= 0x7F
    elif variant == "Microsoft":
        b[8] = (b[8] & 0x1F) | 0xC0
    else:
        b[8] = (b[8] & 0x1F) | 0xE0
    return str(uuid.UUID(bytes=bytes(b)))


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

    base_ms = int(dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    span_ms = int(7 * 365 * 86400 * 1000)

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        kind = rng.choices(["v7", "v4", "v1", "v6", "v3", "v5", "ms", "ncs"], weights=[30, 20, 15, 15, 6, 6, 4, 4])[0]
        ts_ms = base_ms + rng.randint(0, span_ms)
        ts_dt = dt.datetime.fromtimestamp(ts_ms / 1000.0, tz=dt.timezone.utc)
        ts_str = ts_dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ts_ms % 1000:03d}Z"

        if kind == "v7":
            u_str = _make_v7(rng, ts_ms)
            exp = {"version": 7, "variant": "RFC9562", "timestamp_utc": ts_str}
            diff = "medium"
        elif kind == "v6":
            u_str = _make_v6(rng, ts_ms)
            exp = {"version": 6, "variant": "RFC9562", "timestamp_utc": ts_str}
            diff = "hard"
        elif kind == "v1":
            u_str = _make_v1(rng, ts_ms)
            exp = {"version": 1, "variant": "RFC9562", "timestamp_utc": ts_str}
            diff = "hard"
        elif kind == "v4":
            u_str = _make_v_rand(rng, 4)
            exp = {"version": 4, "variant": "RFC9562", "timestamp_utc": None}
            diff = "easy"
        elif kind == "v3":
            u_str = _make_v_rand(rng, 3)
            exp = {"version": 3, "variant": "RFC9562", "timestamp_utc": None}
            diff = "easy"
        elif kind == "v5":
            u_str = _make_v_rand(rng, 5)
            exp = {"version": 5, "variant": "RFC9562", "timestamp_utc": None}
            diff = "easy"
        elif kind == "ms":
            u_str = _make_non_rfc(rng, "Microsoft")
            exp = {"version": None, "variant": "Microsoft", "timestamp_utc": None}
            diff = "hard"
        else:
            u_str = _make_non_rfc(rng, "NCS")
            exp = {"version": None, "variant": "NCS", "timestamp_utc": None}
            diff = "hard"

        shown = u_str.upper() if rng.random() < 0.3 else u_str
        tag = f"{rng.choice(LOGS)}={shown}"
        inp = {"context": f"log [{rng.randint(100, 9999)}] {tag}", "uuid_text": shown, "timestamp_format": "rfc3339_utc"}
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
        mode = rng.choice(["missing_uuid", "missing_fmt", "missing_both"])
        rid = rng.randint(100, 99999)
        if mode == "missing_uuid":
            inp = {"context": f"log [{rid}] id=<redacted>", "timestamp_format": "rfc3339_utc"}
            missing = ["uuid_text"]
        elif mode == "missing_fmt":
            u_str = _make_v7(rng, base_ms + rng.randint(0, span_ms))
            inp = {"context": f"log [{rid}] id={u_str}", "uuid_text": u_str}
            missing = ["timestamp_format"]
        else:
            inp = {"context": f"log [{rid}] empty"}
            missing = ["timestamp_format", "uuid_text"]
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
