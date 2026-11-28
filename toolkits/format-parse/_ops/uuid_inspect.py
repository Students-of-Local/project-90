#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for uuid-inspect."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
import datetime as dt
import uuid

REQUIRED_INPUTS = ["uuid_text", "timestamp_format"]
UUID_EPOCH = dt.datetime(1582, 10, 15, tzinfo=dt.timezone.utc)


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    u = uuid.UUID(str(case_input["uuid_text"]).strip())
    if u.int == 0:
        out = {"version": None, "variant": "Nil", "timestamp_utc": None}
    elif u.int == (1 << 128) - 1:
        out = {"version": None, "variant": "Max", "timestamp_utc": None}
    else:
        c = u.bytes[8]
        if (c & 0x80) == 0:
            out = {"version": None, "variant": "NCS", "timestamp_utc": None}
        elif (c & 0xC0) == 0x80:
            ver = (u.bytes[6] >> 4) & 0x0F
            ts = None
            if ver == 1:
                t = UUID_EPOCH + dt.timedelta(microseconds=u.time // 10)
                ts = t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"
            elif ver == 6:
                b = u.bytes
                ticks = (int.from_bytes(b[0:4], "big") << 28) | (int.from_bytes(b[4:6], "big") << 12) | (int.from_bytes(b[6:8], "big") & 0x0FFF)
                t = UUID_EPOCH + dt.timedelta(microseconds=ticks // 10)
                ts = t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"
            elif ver == 7:
                ms = u.int >> 80
                t = dt.datetime.fromtimestamp(ms / 1000.0, tz=dt.timezone.utc)
                ts = t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ms % 1000:03d}Z"
            out = {"version": ver, "variant": "RFC9562", "timestamp_utc": ts}
        elif (c & 0xE0) == 0xC0:
            out = {"version": None, "variant": "Microsoft", "timestamp_utc": None}
        else:
            out = {"version": None, "variant": "Future", "timestamp_utc": None}
    return json.dumps(out, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
