#!/usr/bin/env python3
"""Deterministic checker for openapi-path-item (OpenAPI 3.1.1 via openapi-spec-validator==0.9.0)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from openapi_spec_validator import validate as validate_openapi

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

REQUIRED_INPUTS = ["route_spec", "openapi_version"]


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
    if not isinstance(val, dict):
        return ["FIX: Output must be an OpenAPI 3.1.1 JSON document object."]
    if str(val.get("openapi", "")) != "3.1.1":
        return ["FIX: 'openapi' field must be '3.1.1'."]
    paths = val.get("paths")
    if not isinstance(paths, dict) or len(paths) != 1:
        return ["FIX: 'paths' must contain exactly one path item."]
    try:
        validate_openapi(val)
    except Exception as exc:
        msg = str(exc).splitlines()[0][:200]
        return [f"FIX: Invalid OpenAPI 3.1.1 specification: {msg}"]
    return []


def _extract_grounded_facts(doc: dict[str, Any]) -> dict[str, Any]:
    path_key = next(iter(doc["paths"].keys()))
    path_item = doc["paths"][path_key]
    http_methods = [m for m in ("get", "post", "put", "patch", "delete") if m in path_item]
    method = http_methods[0] if len(http_methods) == 1 else ""
    op = path_item.get(method, {}) if method else {}
    params = sorted(
        (p.get("name"), p.get("in"), bool(p.get("required", False)))
        for p in (path_item.get("parameters", []) + op.get("parameters", []))
        if isinstance(p, dict)
    )
    responses = sorted(str(k) for k in op.get("responses", {}).keys())
    body_req: list[str] = []
    rb = op.get("requestBody")
    if isinstance(rb, dict):
        app_json = (rb.get("content") or {}).get("application/json") or {}
        schema = app_json.get("schema") or {}
        body_req = sorted(str(x) for x in schema.get("required", []))
    return {
        "path": path_key,
        "method": method,
        "params": params,
        "responses": responses,
        "body_required": body_req,
    }


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    doc, _ = parse_strict_json(output)
    assert isinstance(doc, dict)
    got = _extract_grounded_facts(doc)
    exp = _extract_grounded_facts(case["expected"])
    if got != exp:
        return [f"FAIL: OpenAPI path item facts mismatch: expected {exp!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
