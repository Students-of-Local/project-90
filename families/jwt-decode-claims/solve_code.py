#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for jwt-decode-claims."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
import base64
import datetime as dt

REQUIRED_INPUTS = ["jwt", "verify_signature"]


def _dec(seg: str) -> dict[str, Any]:
    pad = "=" * ((4 - len(seg) % 4) % 4)
    return json.loads(base64.urlsafe_b64decode((seg + pad).encode("ascii")).decode("utf-8"))


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    parts = str(case_input["jwt"]).strip().split(".")
    header, payload = _dec(parts[0]), _dec(parts[1])
    exp = payload.get("exp")
    exp_utc = dt.datetime.fromtimestamp(int(exp), tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if isinstance(exp, (int, float)) and not isinstance(exp, bool) else None
    return json.dumps({"header": header, "payload": payload, "exp_utc": exp_utc}, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
