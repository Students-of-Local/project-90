#!/usr/bin/env python3
"""Deterministic checker for json-merge-patch (RFC 7396 §2 exact pseudocode)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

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


def apply_merge_patch(target: Any, patch: Any) -> Any:
    """RFC 7396 §2 exact MergePatch(Target, Patch) pseudocode."""
    if isinstance(patch, dict):
        if not isinstance(target, dict):
            target = {}
        else:
            target = copy.deepcopy(target)
        for name, value in patch.items():
            if value is None:
                target.pop(name, None)
            else:
                target[name] = apply_merge_patch(target.get(name), value)
        return target
    return copy.deepcopy(patch)


def compute_merge_patch(before: Any, after: Any) -> Any:
    """Compute minimal RFC 7396 merge patch transforming before -> after (assuming no null values in after)."""
    if not isinstance(after, dict) or not isinstance(before, dict):
        return copy.deepcopy(after)
    patch: dict[str, Any] = {}
    for k in before:
        if k not in after:
            patch[k] = None
    for k, v in after.items():
        if k not in before:
            patch[k] = copy.deepcopy(v)
        elif json.dumps(before[k], sort_keys=True) != json.dumps(v, sort_keys=True):
            if isinstance(before[k], dict) and isinstance(v, dict):
                patch[k] = compute_merge_patch(before[k], v)
            else:
                patch[k] = copy.deepcopy(v)
    return patch


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    if parse_sendback(output) is not None:
        return []
    _, err = parse_strict_json(output)
    if err:
        return [err]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    patch, _ = parse_strict_json(output)
    inp = case["input"]
    if inp.get("variant") == "messy" and isinstance(inp.get("text"), str):
        import re as _re
        mb = _re.search(r"^before\s*[:=]\s*(.+)$", inp["text"], _re.M)
        ma = _re.search(r"^after\s*[:=]\s*(.+)$", inp["text"], _re.M)
        before = json.loads(mb.group(1).strip()) if mb else None
        after = json.loads(ma.group(1).strip()) if ma else None
    else:
        before = inp["before"]
        after = inp["after"]
    got = apply_merge_patch(before, patch)
    if json.dumps(got, sort_keys=True) != json.dumps(after, sort_keys=True):
        return ["FAIL: RFC 7396 merge patch applied to 'before' did not equal 'after'."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
