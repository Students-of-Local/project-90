#!/usr/bin/env python3
"""Deterministic two-layer checker for the schema-field-map skill.

Layer 1 (`runtime`): inspects ONLY the case input (the CONTRACT) and the candidate output.
It enforces the result shape, the declared target keys, per-type conformance, and the exact
unmapped_source / missing_required lists. It never prints the expected answer.
Layer 2 (`grade`):   runs Layer 1, then compares the candidate against case["expected"] with
exact deep equality (numbers within 1e-6).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path
from typing import Any

RESULT_KEYS = {"mapped", "unmapped_source", "missing_required", "warnings"}


def _parse_json(text: str) -> tuple[Any, bool]:
    try:
        return json.loads(text), True
    except json.JSONDecodeError:
        return None, False


def _source_keys(source: Any) -> list[str] | None:
    if isinstance(source, dict):
        return [str(k) for k in source]
    if isinstance(source, str):
        rows = [
            row
            for row in csv.reader(io.StringIO(source))
            if any(cell.strip() for cell in row)
        ]
        if not rows:
            return None
        return [cell.strip() for cell in rows[0]]
    return None


def _contract(input_text: str) -> tuple[dict[str, Any] | None, list[str]]:
    contract, ok = _parse_json(input_text)
    if not ok or not isinstance(contract, dict):
        return None, ["FIX: The case input is not a JSON CONTRACT object."]
    schema = contract.get("target_schema")
    mapping = contract.get("mapping")
    if not isinstance(schema, dict) or not isinstance(mapping, list):
        return None, ["FIX: The CONTRACT needs target_schema and mapping."]
    return contract, []


def _type_label(schema: dict[str, Any]) -> str:
    raw_type = schema.get("type")
    if isinstance(raw_type, str):
        return raw_type
    if isinstance(raw_type, list):
        names = [t for t in raw_type if isinstance(t, str)]
        return "/".join(names) if names else "value"
    return "value"


def _type_ok(value: Any, schema: dict[str, Any]) -> bool:
    raw_type = schema.get("type")
    if raw_type is None:
        return True
    types = (
        [raw_type]
        if isinstance(raw_type, str)
        else [t for t in raw_type if isinstance(t, str)]
    )
    for kind in types:
        if kind == "null" and value is None:
            return True
        if kind == "string" and isinstance(value, str):
            return True
        if kind == "integer" and not isinstance(value, bool):
            if isinstance(value, int):
                return True
            if isinstance(value, float) and value.is_integer():
                return True
        if (
            kind == "number"
            and not isinstance(value, bool)
            and isinstance(value, (int, float))
        ):
            return True
        if kind == "boolean" and isinstance(value, bool):
            return True
        if kind == "object" and isinstance(value, dict):
            return True
        if kind == "array" and isinstance(value, list):
            return True
    return False


def _walk_types(value: Any, schema: dict[str, Any], path: str) -> list[str]:
    fixes: list[str] = []
    if not _type_ok(value, schema):
        fixes.append(
            f"`mapped.{path}` must be a {_type_label(schema)}, not {type(value).__name__}."
        )
        return fixes
    if schema.get("type") == "object" and isinstance(value, dict):
        props = schema.get("properties")
        if not isinstance(props, dict):
            return fixes
        for key, sub in value.items():
            if key not in props:
                fixes.append(
                    f"`mapped.{path}.{key}` is not declared in target_schema.properties."
                )
                continue
            child = props.get(key)
            if isinstance(child, dict):
                fixes.extend(_walk_types(sub, child, f"{path}.{key}"))
    return fixes


def _missing_required(
    schema: dict[str, Any], mapped: dict[str, Any], prefix: str = ""
) -> list[str]:
    out: list[str] = []
    required = schema.get("required")
    props = schema.get("properties")
    if not isinstance(required, list) or not isinstance(props, dict):
        return out
    for key in required:
        if not isinstance(key, str):
            continue
        if key not in mapped:
            out.append(prefix + key)
            continue
        sub = props.get(key)
        if (
            isinstance(sub, dict)
            and sub.get("type") == "object"
            and isinstance(mapped[key], dict)
        ):
            out.extend(_missing_required(sub, mapped[key], prefix + key + "."))
    return out


def check_runtime(input_text: str, output: str) -> list[str]:
    text = output.strip()
    if not text:
        return ["FIX: Output is empty. Output the result JSON object."]
    if "```" in text:
        return [
            "FIX: Remove markdown code fences. Output only the raw result JSON object."
        ]
    result, ok = _parse_json(text)
    if not ok:
        return [
            "FIX: Output is not valid JSON. Output one result object with no prose."
        ]
    if not isinstance(result, dict):
        return ["FIX: Output must be one JSON object."]

    keys = set(result)
    if keys != RESULT_KEYS:
        missing = sorted(RESULT_KEYS - keys)
        extra = sorted(keys - RESULT_KEYS)
        parts = []
        if missing:
            parts.append("missing " + ", ".join(missing))
        if extra:
            parts.append("extra " + ", ".join(extra))
        return [
            "FIX: Result must have exactly mapped, unmapped_source, missing_required, warnings ("
            + "; ".join(parts)
            + ")."
        ]

    mapped = result["mapped"]
    if not isinstance(mapped, dict):
        return ["FIX: `mapped` must be a JSON object."]
    for name in ("unmapped_source", "missing_required", "warnings"):
        value = result[name]
        if not isinstance(value, list) or any(
            not isinstance(item, str) for item in value
        ):
            return [f"FIX: `{name}` must be a JSON array of strings."]

    contract, fixes = _contract(input_text)
    if contract is None:
        return fixes

    schema = contract["target_schema"]
    mapping = contract["mapping"]
    used: set[str] = set()
    for entry in mapping:
        if not isinstance(entry, dict) or not isinstance(entry.get("from"), str):
            return ["FIX: The CONTRACT has a mapping entry without a string 'from'."]
        used.add(entry["from"].split(".")[0])
    source_keys = _source_keys(contract.get("source"))
    if source_keys is None:
        return ["FIX: The CONTRACT source is not an object or CSV text."]

    expected_unmapped = [key for key in source_keys if key not in used]
    if result["unmapped_source"] != expected_unmapped:
        return [
            "FIX: `unmapped_source` must list every source field that no mapping entry uses, "
            "in source order, and no other field."
        ]

    props = schema.get("properties")
    if not isinstance(props, dict):
        return ["FIX: target_schema needs a properties object."]
    for key in mapped:
        if key not in props:
            return [
                f"FIX: `mapped` has key `{key}`, which target_schema.properties does not declare."
            ]
        sub = props.get(key)
        if isinstance(sub, dict):
            fixes = _walk_types(mapped[key], sub, key)
            if fixes:
                return fixes

    expected_missing = _missing_required(schema, mapped)
    if result["missing_required"] != expected_missing:
        return [
            "FIX: `missing_required` must list every required target field absent from mapped, "
            "in schema order, and no other field."
        ]
    return []


def _numbers_equal(got: Any, exp: Any) -> bool:
    try:
        return abs(float(got) - float(exp)) <= 1e-6
    except (TypeError, ValueError, OverflowError):
        return False


def _diff(got: Any, exp: Any, path: str) -> list[str]:
    if isinstance(exp, bool) or isinstance(got, bool):
        if got is not exp:
            return [f"FAIL: {path}: got {got!r}, expected {exp!r}."]
        return []
    if isinstance(exp, (int, float)) and isinstance(got, (int, float)):
        if not _numbers_equal(got, exp):
            return [f"FAIL: {path}: got {got!r}, expected {exp!r}."]
        return []
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            return [f"FAIL: {path}: got {type(got).__name__}, expected object."]
        errors: list[str] = []
        for key in exp:
            if key not in got:
                errors.append(f"FAIL: {path}.{key} is missing.")
            else:
                errors.extend(_diff(got[key], exp[key], f"{path}.{key}"))
        for key in got:
            if key not in exp:
                errors.append(f"FAIL: {path}.{key} is not expected.")
        return errors
    if isinstance(exp, list):
        if not isinstance(got, list):
            return [f"FAIL: {path}: got {type(got).__name__}, expected array."]
        errors = []
        if len(got) != len(exp):
            errors.append(f"FAIL: {path}: got {len(got)} item(s), expected {len(exp)}.")
        for idx in range(min(len(got), len(exp))):
            errors.extend(_diff(got[idx], exp[idx], f"{path}[{idx}]"))
        return errors
    if got != exp:
        return [f"FAIL: {path}: got {got!r}, expected {exp!r}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors
    result, ok = _parse_json(output.strip())
    if not ok:
        return ["FAIL: Output is not valid JSON."]
    expected = case["expected"]
    if isinstance(expected, str):
        expected, ok = _parse_json(expected)
        if not ok:
            return ["FAIL: expected value is not valid JSON."]
    return _diff(result, expected, "result")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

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
