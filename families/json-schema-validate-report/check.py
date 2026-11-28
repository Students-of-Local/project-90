#!/usr/bin/env python3
"""Deterministic checker for json-schema-validate-report (JSON Schema 2020-12 via jsonschema==4.26.0)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
    parse_sendback,
    parse_strict_json,
)

REQUIRED_INPUTS = ["schema", "instance"]


def _escape_ptr_token(tok: Any) -> str:
    return str(tok).replace("~", "~0").replace("/", "~1")


def failing_pointers_2020_12(schema: dict[str, Any], instance: Any) -> list[str]:
    """Return sorted unique RFC 6901 JSON Pointers of failing instance locations."""
    v = Draft202012Validator(schema)
    ptrs: set[str] = set()
    for err in v.iter_errors(instance):
        path = list(err.absolute_path)
        ptr = "" if not path else "/" + "/".join(_escape_ptr_token(p) for p in path)
        ptrs.add(ptr)
    return sorted(ptrs)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    if parse_sendback(output) is not None:
        return []
    val, err = parse_strict_json(output)
    if err:
        return [err]
    if not isinstance(val, list):
        return ["FIX: Output must be a JSON array of RFC 6901 JSON Pointer strings."]
    for idx, item in enumerate(val):
        if not isinstance(item, str) or (item != "" and not item.startswith("/")):
            return [f"FIX: Element {idx} ({item!r}) is not a valid RFC 6901 JSON Pointer."]
    if val != sorted(set(val)):
        return ["FIX: Output JSON Pointer list must be sorted and contain unique entries."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    val, _ = parse_strict_json(output)
    inp = case["input"]
    if inp.get("variant") == "messy" and isinstance(inp.get("text"), str):
        import json as _json
        import re as _re
        ms = _re.search(r"^schema\s*[:=]\s*(.+)$", inp["text"], _re.M)
        mi = _re.search(r"^instance\s*[:=]\s*(.+)$", inp["text"], _re.M)
        exp = failing_pointers_2020_12(_json.loads(ms.group(1).strip()), _json.loads(mi.group(1).strip()))
    else:
        exp = failing_pointers_2020_12(inp["schema"], inp["instance"])
    if val != exp:
        return [f"FAIL: Expected failing pointers {exp!r}, got {val!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
