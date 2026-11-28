#!/usr/bin/env python3
"""Deterministic checker for json-patch-diff (RFC 6902; RFC 6901 JSON Pointer; jsonpatch==1.48)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import jsonpatch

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

REQUIRED_INPUTS = ["before", "after"]
VALID_OPS = {"add", "remove", "replace", "move", "copy", "test"}


def _strict_json_equal(a: Any, b: Any) -> bool:
    """Deep JSON equality distinguishing bool from int (e.g. True != 1)."""
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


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
        return ["FIX: RFC 6902 patch must be a JSON array of operation objects."]
    for idx, op_obj in enumerate(val):
        if not isinstance(op_obj, dict):
            return [f"FIX: Operation {idx} must be a JSON object."]
        op = op_obj.get("op")
        if op not in VALID_OPS:
            return [f"FIX: Operation {idx} has invalid 'op' {op!r}."]
        path = op_obj.get("path")
        if not isinstance(path, str) or (path != "" and not path.startswith("/")):
            return [f"FIX: Operation {idx} has invalid RFC 6901 JSON Pointer 'path' {path!r}."]
        if op in {"add", "replace", "test"} and "value" not in op_obj:
            return [f"FIX: Operation {idx} ({op}) requires 'value'."]
        if op in {"move", "copy"} and (not isinstance(op_obj.get("from"), str) or (op_obj["from"] != "" and not op_obj["from"].startswith("/"))):
            return [f"FIX: Operation {idx} ({op}) requires valid JSON Pointer 'from'."]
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
        mb = _re.search(r"^before\s*[:=]\s*(.+)$", inp["text"], _re.M)
        ma = _re.search(r"^after\s*[:=]\s*(.+)$", inp["text"], _re.M)
        before = copy.deepcopy(_json.loads(mb.group(1).strip())) if mb else None
        after = _json.loads(ma.group(1).strip()) if ma else None
    else:
        before = copy.deepcopy(inp["before"])
        after = inp["after"]
    try:
        patch = jsonpatch.JsonPatch(val)
        result = patch.apply(before, in_place=False)
    except Exception as exc:
        return [f"FAIL: RFC 6902 patch failed to apply cleanly: {exc}."]
    if not _strict_json_equal(result, after):
        return ["FAIL: Applying patch to 'before' did not equal 'after'."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
