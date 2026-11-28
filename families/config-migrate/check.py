"""Deterministic checker for config-migrate (promoted from f2f04a7b; lossless JSON/YAML/TOML round-trip)."""
from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    has_code_fence,
    make_classify,
    parse_abstain,
    parse_sendback,
)

REQUIRED_INPUTS = ["source_format", "target_format", "content"]
ALLOWED_FORMATS = {"json", "yaml", "toml"}


def parse_config(fmt: str, text: str) -> Any:
    f = fmt.strip().lower()
    if f == "json":
        return json.loads(text)
    if f == "yaml":
        return yaml.safe_load(text)
    if f == "toml":
        return tomllib.loads(text)
    raise ValueError(f"Unsupported format: {fmt}")


def _extract_target_fmt(case_input: Any) -> str | None:
    if isinstance(case_input, dict) and isinstance(case_input.get("target_format"), str):
        return case_input["target_format"].strip().lower()
    if isinstance(case_input, dict) and isinstance(case_input.get("text"), str):
        import re
        m = re.search(r"^target_format\s*[:=]\s*(json|yaml|toml)\b", case_input["text"], re.M | re.I)
        if m:
            return m.group(1).lower()
    return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    if parse_abstain(output) is not None or parse_sendback(output) is not None:
        return []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    if has_code_fence(output):
        return ["FIX: Do not wrap config output in markdown code fences."]
    tfmt = _extract_target_fmt(case_input)
    if tfmt not in ALLOWED_FORMATS:
        return ["FIX: Unknown target_format."]
    try:
        parsed = parse_config(tfmt, output)
    except Exception as exc:
        return [f"FIX: Output is not valid {tfmt.upper()} ({exc})."]
    if not isinstance(parsed, dict):
        return [f"FIX: Parsed {tfmt.upper()} config must be a mapping/object."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    tfmt = _extract_target_fmt(case["input"])
    assert tfmt is not None
    got_obj = parse_config(tfmt, output)
    exp_obj = parse_config(tfmt, case["expected"])
    if json.dumps(got_obj, sort_keys=True) != json.dumps(exp_obj, sort_keys=True):
        return ["FAIL: Converted config does not round-trip to semantically equal structure."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)

if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
