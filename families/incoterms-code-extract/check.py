"""Deterministic checker for incoterms-code-extract (Incoterms 2020 11 three-letter codes)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
)

REQUIRED_INPUTS = ["po_text", "place_clause"]

# The 11 public three-letter Incoterms 2020 rule codes (ICC)
INCOTERMS_2020_CODES = frozenset({
    "EXW", "FCA", "CPT", "CIP", "DAP", "DPU", "DDP",  # Any mode of transport
    "FAS", "FOB", "CFR", "CIF",                       # Sea and inland waterway
})


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs

    val, errs = check_json_object_keys(output, {"rule", "place", "version"})
    if errs or val is None:
        return errs

    fixes: list[str] = []
    rule = val["rule"]
    place = val["place"]
    version = val["version"]

    if not isinstance(rule, str) or rule not in INCOTERMS_2020_CODES:
        fixes.append(f"FIX: 'rule' must be one of the 11 Incoterms 2020 three-letter codes: {sorted(INCOTERMS_2020_CODES)}.")
    if not isinstance(place, str) or not place.strip():
        fixes.append("FIX: 'place' must be a non-empty named place/port string.")
    else:
        # Verify named place is grounded in the input text
        haystack = f"{case_input.get('text') or ''} {case_input.get('po_text') or ''} {case_input.get('place_clause') or ''}".lower()
        if place.strip().lower() not in haystack:
            fixes.append(f"FIX: Named place {place!r} is not grounded in the input text.")
    if version != "Incoterms 2020":
        fixes.append("FIX: 'version' must be exactly 'Incoterms 2020'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs

    got = json.loads(output.strip())
    exp = case["expected"]
    issues: list[str] = []
    if got["rule"] != exp["rule"]:
        issues.append(f"FAIL: rule mismatch: {got['rule']!r} != {exp['rule']!r}.")
    if got["place"].strip().lower() != exp["place"].strip().lower():
        issues.append(f"FAIL: place mismatch: {got['place']!r} != {exp['place']!r}.")
    if got["version"] != exp["version"]:
        issues.append(f"FAIL: version mismatch: {got['version']!r} != {exp['version']!r}.")
    return issues


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
