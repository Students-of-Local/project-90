"""Deterministic checker for hts-code-format-lookup (USITC HTS 2026 Revision 23)."""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    DATA_DIR,
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
)

REQUIRED_INPUTS = ["hts_text"]

_HTS_TABLE: dict[str, str] | None = None
_HTS_FMT_RE = re.compile(r"^\d{4}\.\d{2}\.\d{2}\.\d{2}$")


def load_hts() -> dict[str, str]:
    global _HTS_TABLE
    if _HTS_TABLE is None:
        _HTS_TABLE = json.loads(gzip.decompress((DATA_DIR / "hts-2026-rev23.json.gz").read_bytes()))
    return _HTS_TABLE


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs

    val, errs = check_json_object_keys(output, {"hts_code", "digits_10", "description", "exists"})
    if errs or val is None:
        return errs

    fixes: list[str] = []
    exists = val["exists"]
    code = val["hts_code"]
    d10 = val["digits_10"]
    desc = val["description"]

    if not isinstance(exists, bool):
        fixes.append("FIX: 'exists' must be a boolean.")
    if exists is True:
        if not isinstance(code, str) or not _HTS_FMT_RE.fullmatch(code):
            fixes.append("FIX: When exists=true, 'hts_code' must be formatted XXXX.XX.XX.XX.")
        if not isinstance(d10, str) or not re.fullmatch(r"\d{10}", d10):
            fixes.append("FIX: When exists=true, 'digits_10' must be a 10-digit string.")
        elif isinstance(code, str) and code.replace(".", "") != d10:
            fixes.append("FIX: 'digits_10' must equal 'hts_code' with dots removed.")
        if not isinstance(desc, str) or not desc.strip():
            fixes.append("FIX: When exists=true, 'description' must be the official USITC article description.")
    elif exists is False:
        if desc is not None:
            fixes.append("FIX: When exists=false, 'description' must be null.")
        if code is not None and (not isinstance(code, str) or not _HTS_FMT_RE.fullmatch(code)):
            fixes.append("FIX: 'hts_code' must be XXXX.XX.XX.XX or null when input does not have 10 digits.")
        if d10 is not None and (not isinstance(d10, str) or not re.fullmatch(r"\d{10}", d10)):
            fixes.append("FIX: 'digits_10' must be a 10-digit string or null.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs

    got = json.loads(output.strip())
    exp = case["expected"]
    if got != exp:
        return [f"FAIL: Expected {exp!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
