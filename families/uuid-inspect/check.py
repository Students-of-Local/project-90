#!/usr/bin/env python3
"""Deterministic checker for uuid-inspect (RFC 9562)."""
from __future__ import annotations

import datetime as dt
import re
import sys
import uuid
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["uuid_text", "timestamp_format"]
VALID_VARIANTS = {"RFC9562", "NCS", "Microsoft", "Future", "Nil", "Max"}
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
UUID_EPOCH = dt.datetime(1582, 10, 15, tzinfo=dt.timezone.utc)


def inspect_uuid(raw: str) -> dict[str, Any]:
    u = uuid.UUID(raw.strip())
    if u.int == 0:
        return {"version": None, "variant": "Nil", "timestamp_utc": None}
    if u.int == (1 << 128) - 1:
        return {"version": None, "variant": "Max", "timestamp_utc": None}
    clk_hi = u.bytes[8]
    if (clk_hi & 0x80) == 0:
        return {"version": None, "variant": "NCS", "timestamp_utc": None}
    if (clk_hi & 0xC0) == 0x80:
        variant = "RFC9562"
    elif (clk_hi & 0xE0) == 0xC0:
        return {"version": None, "variant": "Microsoft", "timestamp_utc": None}
    else:
        return {"version": None, "variant": "Future", "timestamp_utc": None}

    ver = (u.bytes[6] >> 4) & 0x0F
    ts_utc: str | None = None
    if ver == 1:
        t = UUID_EPOCH + dt.timedelta(microseconds=u.time // 10)
        ts_utc = t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"
    elif ver == 6:
        b = u.bytes
        ticks = (int.from_bytes(b[0:4], "big") << 28) | (int.from_bytes(b[4:6], "big") << 12) | (int.from_bytes(b[6:8], "big") & 0x0FFF)
        t = UUID_EPOCH + dt.timedelta(microseconds=ticks // 10)
        ts_utc = t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"
    elif ver == 7:
        ms = u.int >> 80
        t = dt.datetime.fromtimestamp(ms / 1000.0, tz=dt.timezone.utc)
        ts_utc = t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ms % 1000:03d}Z"
    return {"version": ver, "variant": variant, "timestamp_utc": ts_utc}


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"version", "variant", "timestamp_utc"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    ver = obj["version"]
    if ver is not None and (not isinstance(ver, int) or isinstance(ver, bool) or not (1 <= ver <= 8)):
        fixes.append("FIX: 'version' must be integer 1..8 or null.")
    if obj["variant"] not in VALID_VARIANTS:
        fixes.append(f"FIX: 'variant' must be one of {sorted(VALID_VARIANTS)}.")
    ts = obj["timestamp_utc"]
    if ts is not None and (not isinstance(ts, str) or not TS_RE.match(ts)):
        fixes.append("FIX: 'timestamp_utc' must be RFC 3339 millisecond UTC 'YYYY-MM-DDTHH:MM:SS.fffZ' or null.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"version", "variant", "timestamp_utc"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
