#!/usr/bin/env python3
"""Deterministic two-layer checker for the json-repair-validate Project 90 skill.

Layer 1 (`runtime`): case-blind format checks only. It rejects an empty output, markdown fences,
invalid JSON, duplicate keys, and anything that is not one top-level JSON object.
Layer 2 (`grade`): runs Layer 1, validates the repaired object against the SCHEMA carried in
case["input"], then compares it with case["expected"] exactly.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_BROKEN_RE = re.compile(r"(?im)^[ \t]*BROKEN[ \t]*:")
_SCHEMA_RE = re.compile(r"(?im)^[ \t]*SCHEMA[ \t]*:")
_PY_LITERAL_RE = re.compile(r"(?<![\w\"'])\b(?:True|False|None)\b")
_TRAILING_COMMA_RE = re.compile(r",\s*[}\]]")
_BARE_KEY_RE = re.compile(r"(?:^|[{,\[])\s*[A-Za-z_$][\w$.-]*\s*:")
_COMMENT_RE = re.compile(r"(?m)^\s*[#;]|//|/\*")


class _StrictJSONError(ValueError):
    pass


def _no_constant(name: str) -> Any:
    raise _StrictJSONError("non-standard numeric constant is not valid JSON")


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise _StrictJSONError("duplicate object key")
        obj[key] = value
    return obj


def _loads_strict(text: str) -> Any:
    return json.loads(
        text, object_pairs_hook=_unique_pairs, parse_constant=_no_constant
    )


def split_input(text: str) -> tuple[str, str]:
    """Return (schema_text, broken_text) from the SCHEMA:/BROKEN: input contract."""
    raw = text or ""
    broken_match = _BROKEN_RE.search(raw)
    if broken_match:
        head, broken = raw[: broken_match.start()], raw[broken_match.end() :]
    else:
        head, broken = raw, ""
    schema_match = _SCHEMA_RE.search(head)
    schema_text = head[schema_match.end() :] if schema_match else ""
    return schema_text.strip(), broken.strip()


def _is_type(value: Any, name: str) -> bool:
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "string":
        return isinstance(value, str)
    if name == "null":
        return value is None
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    return True


def _strict_equal(left: Any, right: Any) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    return type(left) is type(right) and left == right


def _validate(
    value: Any, schema: dict[str, Any], path: str, fixes: list[str], depth: int = 0
) -> None:
    if depth > 12 or not isinstance(schema, dict):
        return
    types = schema.get("type")
    if isinstance(types, str):
        types = [types]
    if isinstance(types, list) and types:
        if not any(_is_type(value, name) for name in types):
            fixes.append(
                f"FIX: {path or 'root'} has the wrong type; expected {' or '.join(map(str, types))}."
            )
            return
    enum = schema.get("enum")
    if isinstance(enum, list) and not any(
        _strict_equal(value, option) for option in enum
    ):
        fixes.append(
            f"FIX: {path or 'root'} value {value!r} is not one of the allowed enum values."
        )
    if isinstance(value, dict):
        properties = schema.get("properties")
        properties = properties if isinstance(properties, dict) else {}
        required = schema.get("required")
        if isinstance(required, list):
            for key in required:
                if key not in value:
                    fixes.append(f"FIX: Missing required property {key!r}.")
        additional = schema.get("additionalProperties", True)
        for key, item in value.items():
            child = f"{path}.{key}" if path else str(key)
            if key in properties:
                _validate(item, properties[key], child, fixes, depth + 1)
            elif additional is False:
                fixes.append(
                    f"FIX: Property {key!r} is not allowed by the SCHEMA; delete it."
                )
            elif isinstance(additional, dict):
                _validate(item, additional, child, fixes, depth + 1)
    if isinstance(value, list):
        items = schema.get("items")
        if isinstance(items, dict):
            for index, item in enumerate(value):
                _validate(item, items, f"{path}[{index}]", fixes, depth + 1)


def _format_errors(raw: str) -> list[str]:
    fixes = ["FIX: Output is not valid JSON. Output one strict JSON object."]
    if _PY_LITERAL_RE.search(raw):
        fixes.append(
            "FIX: Convert Python literals True/False/None to JSON true/false/null."
        )
    if "'" in raw:
        fixes.append(
            "FIX: Replace single quotes with double quotes around every key and string."
        )
    if _TRAILING_COMMA_RE.search(raw):
        fixes.append(
            "FIX: Remove the trailing comma before a closing brace or bracket."
        )
    if _BARE_KEY_RE.search(raw):
        fixes.append("FIX: Put double quotes around every object key.")
    if _COMMENT_RE.search(raw):
        fixes.append("FIX: Delete every comment (#, //, /* */) from the output.")
    return fixes


def _parse_candidate(output: str) -> tuple[Any, list[str]]:
    raw = output or ""
    if not raw.strip():
        return None, ["FIX: Output is empty. Output one JSON object."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output only the JSON object."]
    try:
        return _loads_strict(raw.strip()), []
    except ValueError:
        return None, _format_errors(raw)


def check_runtime(input_text: str, output: str) -> list[str]:
    """Case-blind Layer 1: format and shape only, never the case's schema or values."""
    del (
        input_text
    )  # runtime diagnostics must be identical for the same output on every case
    value, fixes = _parse_candidate(output)
    if value is None:
        return fixes
    if not isinstance(value, dict):
        return fixes + [
            "FIX: Output must be one JSON object starting with { and ending with }."
        ]
    return fixes


def _schema_contract_errors(input_text: str, value: dict[str, Any]) -> list[str]:
    """Case-specific schema validation, used by grade only."""
    schema_text, _ = split_input(input_text)
    if not schema_text:
        return []
    try:
        schema = _loads_strict(schema_text)
    except ValueError:
        return []
    if not isinstance(schema, dict):
        return []
    fixes: list[str] = []
    _validate(value, schema, "", fixes)
    return fixes


def _diff(expected: Any, actual: Any, path: str) -> list[str]:
    label = path or "root"
    if isinstance(expected, bool) or isinstance(actual, bool):
        if not (
            isinstance(expected, bool)
            and isinstance(actual, bool)
            and expected == actual
        ):
            return [f"FAIL: {label} = {actual!r}, expected {expected!r}."]
        return []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"FAIL: {label} = {actual!r}, expected an object."]
        problems: list[str] = []
        for key in sorted(set(expected) | set(actual)):
            child = f"{path}.{key}" if path else str(key)
            if key not in actual:
                problems.append(f"FAIL: Missing key {key!r}.")
            elif key not in expected:
                problems.append(f"FAIL: Unexpected key {key!r}.")
            else:
                problems.extend(_diff(expected[key], actual[key], child))
        return problems
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return [f"FAIL: {label} = {actual!r}, expected an array."]
        if len(expected) != len(actual):
            return [f"FAIL: {label} has {len(actual)} items, expected {len(expected)}."]
        problems = []
        for index, (want, got) in enumerate(zip(expected, actual)):
            problems.extend(_diff(want, got, f"{path}[{index}]"))
        return problems
    if isinstance(expected, int) and not isinstance(expected, bool):
        if not (
            isinstance(actual, int)
            and not isinstance(actual, bool)
            and actual == expected
        ):
            return [f"FAIL: {label} = {actual!r}, expected integer {expected!r}."]
        return []
    if isinstance(expected, float):
        if (
            isinstance(actual, bool)
            or not isinstance(actual, (int, float))
            or abs(actual - expected) > 1e-6
        ):
            return [f"FAIL: {label} = {actual!r}, expected {expected!r}."]
        return []
    if type(expected) is not type(actual) or expected != actual:
        return [f"FAIL: {label} = {actual!r}, expected {expected!r}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors
    try:
        actual = _loads_strict(output.strip())
    except ValueError:
        return ["FAIL: Output is not valid JSON."]
    input_text = str(case["input"])
    schema_errors = _schema_contract_errors(input_text, actual)
    if schema_errors:
        return schema_errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = _loads_strict(expected)
        except ValueError:
            return [f"FAIL: Expected value is not JSON: {expected!r}."]
    return _diff(expected, actual, "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = (
        check_runtime(str(case["input"]), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
