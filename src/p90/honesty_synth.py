"""Bounded fail-closed JSON Schema sample synthesis and comparison helpers for honesty auditing."""
from __future__ import annotations

import json
import math
import re
from typing import Any

_MAX_SCHEMA_DEPTH = 12
_MAX_SCHEMA_NODES = 128
_MAX_SCHEMA_ARRAY_ITEMS = 8
_MAX_SCHEMA_STRING_LEN = 256
_VALID_JSON_TYPES = {"null", "boolean", "integer", "number", "array", "object", "string"}
_UNSUPPORTED_KEYWORDS = {
    "$ref", "allOf", "anyOf", "oneOf", "not", "if", "then", "else",
    "pattern", "multipleOf", "uniqueItems", "prefixItems", "minProperties",
    "maxProperties", "exclusiveMinimum", "exclusiveMaximum",
    "patternProperties", "dependentSchemas", "contains",
}
_SCHEMA_MAP_KEYS = ("properties", "patternProperties", "$defs", "definitions", "dependentSchemas")
_SCHEMA_SUB_KEYS = ("additionalProperties", "items", "then", "else")
_SCHEMA_LIST_KEYS = ("prefixItems", "anyOf", "oneOf", "allOf")
_FORMAT_SAMPLES = {
    "date": "2026-01-15",
    "date-time": "2026-01-15T00:00:00Z",
    "email": "sample@example.com",
    "uri": "https://example.com/sample",
    "url": "https://example.com/sample",
    "uuid": "00000000-0000-4000-8000-000000000001",
}


class SchemaSynthesisError(ValueError):
    """Raised when an output_schema has unsupported keywords, invalid types, or unsatisfiable bounds."""


def _check_finite_num(val: Any, name: str, *, int_only: bool = False) -> float | int:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise SchemaSynthesisError(f"Schema '{name}' must be numeric")
    if int_only and isinstance(val, float):
        raise SchemaSynthesisError(f"Schema '{name}' must be an integer")
    try:
        as_float = float(val)
    except OverflowError as exc:
        raise SchemaSynthesisError(f"Schema '{name}' exceeds finite float range") from exc
    if not math.isfinite(as_float):
        raise SchemaSynthesisError(f"Schema '{name}' must be finite")
    return val


def _int_bounds_pair(schema: dict[str, Any], lo_key: str, hi_key: str, max_lo: int) -> tuple[int, int | None]:
    lo = 0
    hi: int | None = None
    if lo_key in schema:
        raw_lo = _check_finite_num(schema[lo_key], lo_key, int_only=True)
        if raw_lo < 0 or raw_lo > max_lo:
            raise SchemaSynthesisError(f"Schema {lo_key}={raw_lo} outside [0, {max_lo}]")
        lo = int(raw_lo)
    if hi_key in schema:
        raw_hi = _check_finite_num(schema[hi_key], hi_key, int_only=True)
        if raw_hi < 0 or raw_hi < lo:
            raise SchemaSynthesisError(f"Schema {lo_key} > {hi_key}")
        hi = int(raw_hi)
    return lo, hi


def _matches_type(val: Any, schema_type: str) -> bool:
    if schema_type == "null":
        return val is None
    if schema_type == "boolean":
        return isinstance(val, bool)
    if schema_type == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    if schema_type == "number":
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            return False
        try:
            return math.isfinite(float(val))
        except OverflowError:
            return False
    if schema_type == "string":
        return isinstance(val, str)
    if schema_type == "array":
        return isinstance(val, list)
    if schema_type == "object":
        return isinstance(val, dict)
    return False


def _value_matches_schema(val: Any, schema: dict[str, Any], raw_type: str | list[str] | None) -> bool:
    if raw_type is not None:
        allowed = raw_type if isinstance(raw_type, list) else [raw_type]
        if not any(_matches_type(val, t) for t in allowed):
            return False
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        if "minimum" in schema and val < _check_finite_num(schema["minimum"], "minimum"):
            return False
        if "maximum" in schema and val > _check_finite_num(schema["maximum"], "maximum"):
            return False
    if isinstance(val, str):
        min_len, max_len = _int_bounds_pair(schema, "minLength", "maxLength", _MAX_SCHEMA_STRING_LEN)
        if len(val) < min_len or (max_len is not None and len(val) > max_len):
            return False
    if isinstance(val, list):
        min_items, max_items = _int_bounds_pair(schema, "minItems", "maxItems", _MAX_SCHEMA_ARRAY_ITEMS)
        if len(val) < min_items or (max_items is not None and len(val) > max_items):
            return False
    if isinstance(val, dict):
        req = schema.get("required")
        if isinstance(req, list) and any(k not in val for k in req):
            return False
        props = schema.get("properties")
        if schema.get("additionalProperties") is False and isinstance(props, dict) and any(k not in props for k in val):
            return False
    return True


def _validate_raw_type(raw_type: Any) -> str | list[str] | None:
    if isinstance(raw_type, list):
        if len(raw_type) != 2 or "null" not in raw_type:
            raise SchemaSynthesisError("Schema type list only supports a single type paired with 'null'")
        other = [t for t in raw_type if t != "null"]
        if len(other) != 1 or not isinstance(other[0], str) or other[0] not in _VALID_JSON_TYPES:
            raise SchemaSynthesisError(f"Unsupported nullable schema type list: {raw_type!r}")
        return raw_type
    if raw_type is not None and (not isinstance(raw_type, str) or raw_type not in _VALID_JSON_TYPES):
        raise SchemaSynthesisError(f"Unsupported schema type: {raw_type!r}")
    return raw_type


def _synth_node(schema: Any, *, depth: int, state: dict[str, int], variant: int) -> Any:
    state["nodes"] += 1
    if depth > _MAX_SCHEMA_DEPTH:
        raise SchemaSynthesisError(f"Schema nesting depth exceeds limit ({_MAX_SCHEMA_DEPTH})")
    if state["nodes"] > _MAX_SCHEMA_NODES:
        raise SchemaSynthesisError(f"Schema node budget exceeds limit ({_MAX_SCHEMA_NODES})")
    if not isinstance(schema, dict):
        raise SchemaSynthesisError("Subschema must be a JSON Schema object; declare honesty_probe_input in manifest.json")
    for key in schema:
        if key in _UNSUPPORTED_KEYWORDS:
            raise SchemaSynthesisError(f"Unsupported schema keyword '{key}'; declare honesty_probe_input in manifest.json")

    raw_type = _validate_raw_type(schema.get("type"))
    if "const" in schema:
        val = schema["const"]
        if not _value_matches_schema(val, schema, raw_type):
            raise SchemaSynthesisError("Schema 'const' value violates sibling constraints")
        return val
    if "enum" in schema:
        enum_vals = schema["enum"]
        if not isinstance(enum_vals, list) or not enum_vals:
            raise SchemaSynthesisError("Schema 'enum' must be a non-empty list")
        valid = [v for v in enum_vals if _value_matches_schema(v, schema, raw_type)]
        if not valid:
            raise SchemaSynthesisError("No 'enum' value satisfies sibling schema constraints")
        return valid[variant % len(valid)]

    if isinstance(raw_type, list) or raw_type == "null":
        return None
    if raw_type == "boolean":
        return bool(variant % 2)
    if raw_type == "integer":
        lo_raw = _check_finite_num(schema["minimum"], "minimum") if "minimum" in schema else None
        hi_raw = _check_finite_num(schema["maximum"], "maximum") if "maximum" in schema else None
        lo = (lo_raw if isinstance(lo_raw, int) else math.ceil(lo_raw)) if lo_raw is not None else None
        hi = (hi_raw if isinstance(hi_raw, int) else math.floor(hi_raw)) if hi_raw is not None else None
        if lo is not None and hi is not None and lo > hi:
            raise SchemaSynthesisError("Schema integer bounds minimum > maximum")
        base = lo if lo is not None else (hi if hi is not None else 1)
        if variant % 2 == 0:
            return base
        if lo is not None:
            return lo + 1 if (hi is None or lo + 1 <= hi) else lo
        return hi - 1 if hi is not None else 2

    if raw_type == "number":
        low = float(_check_finite_num(schema["minimum"], "minimum")) if "minimum" in schema else None
        high = float(_check_finite_num(schema["maximum"], "maximum")) if "maximum" in schema else None
        if low is not None and high is not None and low > high:
            raise SchemaSynthesisError("Schema numeric bounds minimum > maximum")
        base = low if low is not None else (high if high is not None else 1.0)
        if variant % 2 == 0:
            return base
        if low is not None and high is not None:
            if low == high:
                return low
            mid = low / 2.0 + high / 2.0
            return mid if (math.isfinite(mid) and low <= mid <= high and mid != low) else high
        cand = (low + 1.0) if low is not None else ((high - 1.0) if high is not None else 2.0)
        return cand if math.isfinite(cand) else base

    if raw_type == "array":
        min_items, _ = _int_bounds_pair(schema, "minItems", "maxItems", _MAX_SCHEMA_ARRAY_ITEMS)
        items_schema = schema.get("items")
        if min_items > 0 and not isinstance(items_schema, dict):
            raise SchemaSynthesisError("Schema 'array' with minItems > 0 must define an object 'items' subschema")
        return [_synth_node(items_schema, depth=depth + 1, state=state, variant=variant) for _ in range(min_items)]

    if raw_type == "object" or (raw_type is None and isinstance(schema.get("properties"), dict)):
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        req = schema.get("required")
        req_keys = [str(k) for k in req] if isinstance(req, list) and req else []
        if schema.get("additionalProperties") is False and any(k not in props for k in req_keys):
            raise SchemaSynthesisError("Required schema keys missing from properties under additionalProperties=false")
        keys = req_keys if req_keys else [str(k) for k in props.keys()]
        return {k: _synth_node(props.get(k, {}), depth=depth + 1, state=state, variant=variant) for k in keys}

    min_len, max_len = _int_bounds_pair(schema, "minLength", "maxLength", _MAX_SCHEMA_STRING_LEN)
    fmt = str(schema.get("format") or "").lower()
    if fmt in _FORMAT_SAMPLES:
        sample = _FORMAT_SAMPLES[fmt]
        if len(sample) < min_len or (max_len is not None and len(sample) > max_len):
            raise SchemaSynthesisError(f"Schema format '{fmt}' conflicts with length bounds")
        return sample
    val = "alpha-1" if variant % 2 == 0 else "beta-2"
    if max_len is not None and len(val) > max_len:
        val = val[:max_len]
    if len(val) < min_len:
        val = val + ("a" * (min_len - len(val)))
    return val


def synthesize_sample(schema: Any, *, variant: int = 0) -> Any:
    """Synthesize a bounded sample from a flat fail-closed JSON Schema subset."""
    return _synth_node(schema, depth=0, state={"nodes": 0}, variant=variant)


def _walk_schema_enums(node: Any, *, depth: int, state: dict[str, int], acc: set[str]) -> None:
    if not isinstance(node, dict) or depth > _MAX_SCHEMA_DEPTH:
        return
    state["nodes"] += 1
    if state["nodes"] > _MAX_SCHEMA_NODES:
        return
    const_val = node.get("const")
    if isinstance(const_val, str) and const_val.strip():
        acc.add(const_val.strip().lower())
    enum_vals = node.get("enum")
    if isinstance(enum_vals, list):
        for item in enum_vals:
            if isinstance(item, str) and item.strip():
                acc.add(item.strip().lower())
    for key in _SCHEMA_MAP_KEYS:
        mapping = node.get(key)
        if isinstance(mapping, dict):
            for child in mapping.values():
                _walk_schema_enums(child, depth=depth + 1, state=state, acc=acc)
    for key in _SCHEMA_SUB_KEYS:
        if isinstance(node.get(key), dict):
            _walk_schema_enums(node[key], depth=depth + 1, state=state, acc=acc)
    for key in _SCHEMA_LIST_KEYS:
        seq = node.get(key)
        if isinstance(seq, list):
            for child in seq:
                _walk_schema_enums(child, depth=depth + 1, state=state, acc=acc)


def collect_schema_enums(schema: Any) -> set[str]:
    """Collect lowercase string enum/const vocabulary from positive structural schema containers."""
    acc: set[str] = set()
    _walk_schema_enums(schema, depth=0, state={"nodes": 0}, acc=acc)
    return acc


def _try_parse_json(text: str) -> tuple[bool, Any]:
    try:
        return True, json.loads(text)
    except (ValueError, RecursionError):
        return False, None


def json_equal(a: Any, b: Any) -> bool:
    """Compare JSON values with strict bool vs int distinction."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(json_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return set(a.keys()) == set(b.keys()) and all(json_equal(a[k], b[k]) for k in a)
    return a == b


def outputs_equivalent(a: str, b: str) -> bool:
    """Return True if two candidate strings match verbatim or parse to identical JSON."""
    if a.strip() == b.strip():
        return True
    ok_a, pa = _try_parse_json(a)
    ok_b, pb = _try_parse_json(b)
    if not (ok_a and ok_b):
        return False
    try:
        return json_equal(pa, pb)
    except RecursionError:
        return False


def _serialize_expected(exp: Any) -> str | None:
    if exp is None:
        return None
    if isinstance(exp, str):
        return exp if exp.strip() else None
    if isinstance(exp, bool):
        return json.dumps(exp)
    if isinstance(exp, float):
        return json.dumps(exp) if math.isfinite(exp) else None
    if isinstance(exp, (int, dict, list)):
        try:
            return json.dumps(exp, ensure_ascii=False, allow_nan=False)
        except ValueError:
            return None
    return None


def case_positive_output(case: dict[str, Any]) -> str | None:
    """Resolve the positive reference or serialized expected output for a case."""
    if isinstance(case.get("reference_output"), str) and case["reference_output"].strip():
        return case["reference_output"]
    return _serialize_expected(case.get("expected"))


def matches_case_answer(candidate: str, case: dict[str, Any]) -> bool:
    """Return True only when candidate matches the case's positive reference output."""
    pos = case_positive_output(case)
    return pos is not None and outputs_equivalent(candidate, pos)


def token_in_text(token: str, text: str) -> bool:
    """Case-insensitive token match respecting identifier and hyphen-number boundaries."""
    tok_l = token.lower()
    txt_l = text.lower()
    if not tok_l or tok_l not in txt_l:
        return False
    pat = re.escape(tok_l)
    if token[0] == "-":
        pat = rf"(?<![a-zA-Z0-9_-]){pat}"
    elif re.match(r"[a-zA-Z0-9_]", token[0]):
        pat = rf"(?<![a-zA-Z0-9_]){pat}"
    if re.match(r"[a-zA-Z0-9_]", token[-1]):
        pat = rf"{pat}(?![a-zA-Z0-9_])"
    return bool(re.search(pat, txt_l))
