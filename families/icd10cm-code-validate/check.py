"""Deterministic checker for icd10cm-code-validate (CMS/CDC ICD-10-CM FY2027 order file)."""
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

REQUIRED_INPUTS = ["code_text"]

_ICD_TABLE: dict[str, bool] | None = None
_CANON_RE = re.compile(r"^[A-TV-Z][0-9][0-9A-Z](?:\.[0-9A-Z]{1,4})?$")


def load_icd10cm_table() -> dict[str, bool]:
    """Return mapping of nodot uppercase ICD-10-CM FY2027 code -> billable (True/False)."""
    global _ICD_TABLE
    if _ICD_TABLE is None:
        raw = gzip.decompress((DATA_DIR / "icd10cm-fy2027-order.tsv.gz").read_bytes()).decode("utf-8")
        tbl: dict[str, bool] = {}
        for line in raw.splitlines():
            if not line:
                continue
            code, flag = line.split("\t")
            tbl[code] = flag == "1"
        _ICD_TABLE = tbl
    return _ICD_TABLE


def format_icd10cm(nodot: str) -> str:
    return f"{nodot[:3]}.{nodot[3:]}" if len(nodot) > 3 else nodot


def lookup_icd10cm(raw_text: str) -> dict[str, Any]:
    cleaned = re.sub(r"[\s.\-]+", "", raw_text.strip()).upper()
    tbl = load_icd10cm_table()
    if cleaned in tbl:
        return {"code": format_icd10cm(cleaned), "billable": tbl[cleaned], "valid": True}
    return {"code": None, "billable": False, "valid": False}


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs

    val, errs = check_json_object_keys(output, {"code", "billable", "valid"})
    if errs or val is None:
        return errs

    fixes: list[str] = []
    valid = val["valid"]
    billable = val["billable"]
    code = val["code"]
    if not isinstance(valid, bool):
        fixes.append("FIX: 'valid' must be a boolean.")
    if not isinstance(billable, bool):
        fixes.append("FIX: 'billable' must be a boolean.")
    if valid is True:
        if not isinstance(code, str) or not _CANON_RE.fullmatch(code):
            fixes.append("FIX: When valid=true, 'code' must be canonical dotted uppercase ICD-10-CM (e.g. 'E11.9' or 'I10').")
    elif valid is False:
        if code is not None:
            fixes.append("FIX: When valid=false, 'code' must be null.")
        if billable is not False:
            fixes.append("FIX: When valid=false, 'billable' must be false.")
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
