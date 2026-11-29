#!/usr/bin/env python3
"""Deterministic checker for jwt-decode-claims (RFC 7519; RFC 7515 §7.1; RFC 4648 §5; decode-only)."""
from __future__ import annotations

import base64
import datetime as dt
import json
import re
import sys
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

REQUIRED_INPUTS = ["jwt", "verify_signature"]
UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def b64url_decode_json(segment: str) -> dict[str, Any]:
    if not re.match(r"^[A-Za-z0-9_-]+$", segment):
        raise ValueError("Invalid base64url characters or forbidden '=' padding")
    pad = "=" * ((4 - len(segment) % 4) % 4)
    raw = base64.urlsafe_b64decode((segment + pad).encode("ascii"))
    obj = json.loads(raw.decode("utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("JWT segment must decode to a JSON object")
    return obj


def decode_jwt_unverified(token: str) -> dict[str, Any]:
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise ValueError("Compact JWS must have exactly 3 dot-separated segments")
    header = b64url_decode_json(parts[0])
    payload = b64url_decode_json(parts[1])
    if not re.match(r"^[A-Za-z0-9_-]+$", parts[2]):
        raise ValueError("Invalid base64url signature segment")
    exp = payload.get("exp")
    exp_utc = None
    if isinstance(exp, (int, float)) and not isinstance(exp, bool):
        exp_utc = dt.datetime.fromtimestamp(int(exp), tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"header": header, "payload": payload, "exp_utc": exp_utc}


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"header", "payload", "exp_utc"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    if not isinstance(obj["header"], dict):
        fixes.append("FIX: 'header' must be a JSON object.")
    if not isinstance(obj["payload"], dict):
        fixes.append("FIX: 'payload' must be a JSON object.")
    eu = obj["exp_utc"]
    if eu is not None and (not isinstance(eu, str) or not UTC_RE.match(eu)):
        fixes.append("FIX: 'exp_utc' must be RFC 3339 UTC 'YYYY-MM-DDTHH:MM:SSZ' or null.")
    if not fixes:
        p_exp = obj["payload"].get("exp")
        if isinstance(p_exp, (int, float)) and not isinstance(p_exp, bool):
            want = dt.datetime.fromtimestamp(int(p_exp), tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if eu != want:
                fixes.append(f"FIX: 'exp_utc' disagrees with payload.exp (expected {want!r}).")
        elif eu is not None:
            fixes.append("FIX: 'exp_utc' must be null when payload has no numeric 'exp'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"header", "payload", "exp_utc"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
