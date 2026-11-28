"""Deterministic checker for hazmat-hmt-lookup (49 CFR 172.101 HMT + 49 CFR 172.202 basic description)."""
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

REQUIRED_INPUTS = ["shipping_paper_text", "packing_group_basis"]

_HMT_BY_UN: dict[str, list[dict[str, str]]] | None = None
_UN_RE = re.compile(r"^(?:UN|NA)\d{4}$")


def load_hmt() -> dict[str, list[dict[str, str]]]:
    global _HMT_BY_UN
    if _HMT_BY_UN is None:
        rows = json.loads(gzip.decompress((DATA_DIR / "cfr49-172-101-hmt.json.gz").read_bytes()))
        by_un: dict[str, list[dict[str, str]]] = {}
        for r in rows:
            by_un.setdefault(r["un"], []).append(r)
        _HMT_BY_UN = by_un
    return _HMT_BY_UN


def format_basic_description(un: str, psn: str, hazard_class: str, pg: str | None) -> str:
    """Format 49 CFR 172.202(a)(1)-(4) basic description in mandatory order:
    (1) UN/NA number, (2) Proper shipping name, (3) Hazard class/division, (4) Packing group (if assigned).
    """
    parts = [un, psn, hazard_class]
    if pg:
        parts.append(f"PG {pg}")
    return ", ".join(parts)


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs

    val, errs = check_json_object_keys(
        output,
        {"un", "proper_shipping_name", "hazard_class", "packing_group", "basic_description"},
    )
    if errs or val is None:
        return errs

    fixes: list[str] = []
    un = val["un"]
    psn = val["proper_shipping_name"]
    hcls = val["hazard_class"]
    pg = val["packing_group"]
    bd = val["basic_description"]

    if not isinstance(un, str) or not _UN_RE.fullmatch(un):
        fixes.append("FIX: 'un' must match ^(UN|NA)\\d{4}$ (e.g. 'UN1088').")
    if not isinstance(psn, str) or not psn.strip():
        fixes.append("FIX: 'proper_shipping_name' must be a non-empty string.")
    if not isinstance(hcls, str) or not hcls.strip():
        fixes.append("FIX: 'hazard_class' must be a non-empty string.")
    if pg is not None and pg not in {"I", "II", "III"}:
        fixes.append("FIX: 'packing_group' must be 'I', 'II', 'III', or null when none is assigned.")
    if not isinstance(bd, str) or not bd.strip():
        fixes.append("FIX: 'basic_description' must be a non-empty string.")

    if not fixes:
        # Verify entry exists in 49 CFR 172.101 and basic_description follows 49 CFR 172.202 exact order
        hmt = load_hmt()
        entries = hmt.get(un, [])
        if not entries:
            fixes.append(f"FIX: {un} is not a valid active entry in 49 CFR 172.101 HMT.")
        else:
            want_bd = format_basic_description(un, psn, hcls, pg)
            if bd != want_bd:
                fixes.append(
                    f"FIX: 'basic_description' must follow 49 CFR 172.202(a)(1)-(4) order exactly: {want_bd!r}."
                )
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
