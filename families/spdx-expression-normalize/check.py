#!/usr/bin/env python3
"""Deterministic checker for spdx-expression-normalize (SPDX v3.0.1 Annex + SPDX List v3.29.0)."""
from __future__ import annotations

import functools
import json
import sys
from pathlib import Path
from typing import Any

from license_expression import get_spdx_licensing

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    DATA_DIR,
    check_sendback_runtime,
    check_single_line_string,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["license_text", "spdx_version"]
SPDX_PATH = DATA_DIR / "spdx-licenses-v3.29.0.json"


@functools.lru_cache(maxsize=1)
def valid_spdx_ids() -> set[str]:
    data = json.loads(SPDX_PATH.read_text(encoding="utf-8"))
    return {lic["licenseId"] for lic in data.get("licenses", [])}


@functools.lru_cache(maxsize=1)
def _licensing() -> Any:
    return get_spdx_licensing()


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    import re
    if re.search(r"(?:^|\s)(?:and|or|with)(?:\s|$)", raw):
        return ["FIX: SPDX compound operators must be uppercase (AND, OR, WITH)."]
    lic = _licensing()
    try:
        parsed = lic.parse(raw, validate=True, strict=True)
    except Exception as exc:
        return [f"FIX: Invalid SPDX license expression {raw!r}: {exc}"]
    known = valid_spdx_ids()
    for sym in lic.license_keys(parsed):
        base_id = sym[:-1] if sym.endswith("+") else sym
        if base_id not in known:
            return [f"FIX: License identifier {sym!r} is not in pinned SPDX License List v3.29.0."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    lic = _licensing()
    got_expr = lic.parse(output.strip(), validate=True, strict=True).simplify()
    exp_expr = lic.parse(case["expected"], validate=True, strict=True).simplify()
    if got_expr != exp_expr:
        return [f"FAIL: SPDX expression {output.strip()!r} is not equivalent to {case['expected']!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
