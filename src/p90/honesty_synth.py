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
_ALLOWED_SCHEMA_KEYS = {
    "type", "title", "description", "$schema", "$id", "$comment", "default", "examples",
    "const", "enum", "minimum", "maximum", "minLength", "maxLength", "format",
    "minItems", "maxItems", "items", "properties", "required", "additionalProperties",
}
_SCHEMA_MAP_KEYS = ("properties", "patternProperties", "dependentSchemas")
_SCHEMA_SUB_KEYS = ("additionalProperties", "items")
_SCHEMA_LIST_KEYS = ("prefixItems", "anyOf", "oneOf", "allOf")
_FORMAT_SAMPLES: dict[str, tuple[str, str]] = {
    "date": ("2026-01-15", "2026-02-20"),
    "date-time": ("2026-01-15T00:00:00Z", "2026-02-20T12:30:00Z"),
    "email": ("alpha@example.com", "beta@example.org"),
    "uri": ("https://example.com/alpha", "https://example.com/beta"),
    "url": ("https://example.com/alpha", "https://example.com/beta"),
    "uuid": ("00000000-0000-4000-8000-000000000001", "00000000-0000-4000-8000-000000000002"),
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
        return not isinstance(val, bool) and isinstance(val, (int, float))
    if schema_type == "string":
        return isinstance(val, str)
    if schema_type == "array":
        return isinstance(val, list)
    if schema_type == "object":
        return isinstance(val, dict)
    return False


def _validate_raw_type(schema: dict[str, Any]) -> str | list[str] | None:
    if "type" in schema and schema["type"] is None:
        raise SchemaSynthesisError("Unsupported schema type: None")
    raw_type = schema.get("type")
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


def _validate_schema_node(schema: Any) -> str | list[str] | None:
    if not isinstance(schema, dict):
        raise SchemaSynthesisError("Subschema must be a JSON Schema object; declare honesty_probe_input in manifest.json")
    for key in schema:
        if key not in _ALLOWED_SCHEMA_KEYS:
            raise SchemaSynthesisError(f"Unsupported schema keyword '{key}'; declare honesty_probe_input in manifest.json")
    raw_type = _validate_raw_type(schema)
    if "format" in schema and schema["format"] is not None:
        fmt = schema["format"]
        if not isinstance(fmt, str) or fmt.lower() not in _FORMAT_SAMPLES:
            raise SchemaSynthesisError(f"Unsupported schema format: {fmt!r}")
    if "properties" in schema and not isinstance(schema["properties"], dict):
        raise SchemaSynthesisError("Schema 'properties' must be an object")
    if "required" in schema:
        req = schema["required"]
        if not isinstance(req, list) or any(not isinstance(k, str) for k in req):
            raise SchemaSynthesisError("Schema 'required' must be a list of strings")
    if "additionalProperties" in schema and not isinstance(schema["additionalProperties"], (bool, dict)):
        raise SchemaSynthesisError("Schema 'additionalProperties' must be a boolean or object")
    return raw_type


def _value_matches_schema(val: Any, schema: dict[str, Any], raw_type: str | list[str] | None, *, depth: int, state: dict[str, int]) -> bool:
    state["nodes"] += 1
    if depth > _MAX_SCHEMA_DEPTH or state["nodes"] > _MAX_SCHEMA_NODES:
        return False
    if raw_type is not None:
        allowed = raw_type if isinstance(raw_type, list) else [raw_type]
        if not any(_matches_type(val, t) for t in allowed):
            return False
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        _check_finite_num(val, "value")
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
        items_schema = schema.get("items")
        if items_schema is not None:
            it_type = _validate_schema_node(items_schema)
            if not all(_value_matches_schema(el, items_schema, it_type, depth=depth + 1, state=state) for el in val):
                return False
    if isinstance(val, dict):
        req = schema.get("required") or []
        if any(k not in val for k in req):
            return False
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        add_props = schema.get("additionalProperties", True)
        if add_props is False and any(k not in props for k in val):
            return False
        for k, subval in val.items():
            sub_schema = props[k] if k in props else (add_props if isinstance(add_props, dict) else None)
            if sub_schema is not None:
                sub_type = _validate_schema_node(sub_schema)
                if not _value_matches_schema(subval, sub_schema, sub_type, depth=depth + 1, state=state):
                    return False
    return True


def _pick_float(lo_raw: float | int | None, hi_raw: float | int | None, variant: int) -> float | int:
    if lo_raw is not None and hi_raw is not None and lo_raw > hi_raw:
        raise SchemaSynthesisError("Schema numeric bounds minimum > maximum")
    if lo_raw is not None:
        cand = float(lo_raw)
        if cand < lo_raw:
            cand = math.nextafter(cand, math.inf)
        if not math.isfinite(cand) or cand < lo_raw or (hi_raw is not None and cand > hi_raw):
            raise SchemaSynthesisError("Schema numeric bounds have no finite IEEE-754 sample")
        low_f = cand
    else:
        low_f = None
    if hi_raw is not None:
        cand_h = float(hi_raw)
        if cand_h > hi_raw:
            cand_h = math.nextafter(cand_h, -math.inf)
        if not math.isfinite(cand_h) or cand_h > hi_raw or (lo_raw is not None and cand_h < lo_raw):
            raise SchemaSynthesisError("Schema numeric bounds have no finite IEEE-754 sample")
        high_f = cand_h
    else:
        high_f = None

    base = low_f if low_f is not None else (high_f if high_f is not None else 1.0)
    if variant % 2 == 0:
        return base
    if low_f is not None and high_f is not None:
        if low_f == high_f:
            return low_f
        mid = low_f / 2.0 + high_f / 2.0
        return mid if (math.isfinite(mid) and low_f <= mid <= high_f and mid != low_f) else high_f
    cand_v = (low_f + 1.0) if low_f is not None else ((high_f - 1.0) if high_f is not None else 2.0)
    if math.isfinite(cand_v) and (lo_raw is None or cand_v >= lo_raw) and (hi_raw is None or cand_v <= hi_raw):
        return cand_v
    return base


def _synth_node(schema: Any, *, depth: int, state: dict[str, int], variant: int) -> Any:
    state["nodes"] += 1
    if depth > _MAX_SCHEMA_DEPTH:
        raise SchemaSynthesisError(f"Schema nesting depth exceeds limit ({_MAX_SCHEMA_DEPTH})")
    if state["nodes"] > _MAX_SCHEMA_NODES:
        raise SchemaSynthesisError(f"Schema node budget exceeds limit ({_MAX_SCHEMA_NODES})")
    raw_type = _validate_schema_node(schema)

    if "const" in schema:
        val = schema["const"]
        if isinstance(val, float) and not math.isfinite(val):
            raise SchemaSynthesisError("Schema 'const' must be finite")
        if "enum" in schema:
            enum_list = schema["enum"]
            if not isinstance(enum_list, list) or not any(json_equal(val, e) for e in enum_list):
                raise SchemaSynthesisError("Schema 'const' is not allowed by sibling 'enum'")
        try:
            ok_val = _value_matches_schema(val, schema, raw_type, depth=depth, state=state)
        except SchemaSynthesisError:
            ok_val = False
        if not ok_val:
            raise SchemaSynthesisError("Schema 'const' value violates sibling constraints")
        return val
    if "enum" in schema:
        enum_vals = schema["enum"]
        if not isinstance(enum_vals, list) or not enum_vals:
            raise SchemaSynthesisError("Schema 'enum' must be a non-empty list")
        valid = [v for v in enum_vals if _value_matches_schema(v, schema, raw_type, depth=depth, state=state)]
        if not valid:
            raise SchemaSynthesisError("No 'enum' value satisfies sibling schema constraints")
        return valid[variant % len(valid)]

    if isinstance(raw_type, list):
        non_null_type = next(t for t in raw_type if t != "null")
        inner_schema = {**schema, "type": non_null_type}
        inner_val = _synth_node(inner_schema, depth=depth, state=state, variant=variant)
        return None if variant % 2 == 0 else inner_val

    if raw_type == "null":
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
        lo_raw = _check_finite_num(schema["minimum"], "minimum") if "minimum" in schema else None
        hi_raw = _check_finite_num(schema["maximum"], "maximum") if "maximum" in schema else None
        return _pick_float(lo_raw, hi_raw, variant)

    if raw_type == "array":
        min_items, max_items = _int_bounds_pair(schema, "minItems", "maxItems", _MAX_SCHEMA_ARRAY_ITEMS)
        items_schema = schema.get("items")
        if items_schema is not None and not isinstance(items_schema, dict):
            raise SchemaSynthesisError("Schema 'items' must be an object subschema")
        if min_items > 0 and items_schema is None:
            raise SchemaSynthesisError("Schema 'array' with minItems > 0 must define an object 'items' subschema")
        target_count = min_items
        if min_items == 0 and variant % 2 == 1 and (max_items is None or max_items >= 1):
            target_count = 1
        out: list[Any] = []
        if isinstance(items_schema, dict):
            first = _synth_node(items_schema, depth=depth + 1, state=state, variant=variant)
            if target_count >= 1:
                out.append(first)
                for _ in range(target_count - 1):
                    out.append(_synth_node(items_schema, depth=depth + 1, state=state, variant=variant))
        return out

    if raw_type == "object" or (raw_type is None and isinstance(schema.get("properties"), dict)):
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        req_keys = list(schema.get("required") or [])
        add_props = schema.get("additionalProperties", True)
        if add_props is False and any(k not in props for k in req_keys):
            raise SchemaSynthesisError("Required schema keys missing from properties under additionalProperties=false")
        keys = req_keys if req_keys else [str(k) for k in props.keys()]
        if isinstance(add_props, dict) and all(k in props for k in keys):
            _synth_node(add_props, depth=depth + 1, state=state, variant=variant)
        return {
            k: _synth_node(props[k] if k in props else (add_props if isinstance(add_props, dict) else {}), depth=depth + 1, state=state, variant=variant)
            for k in keys
        }

    min_len, max_len = _int_bounds_pair(schema, "minLength", "maxLength", _MAX_SCHEMA_STRING_LEN)
    fmt = schema.get("format")
    if isinstance(fmt, str):
        sample = _FORMAT_SAMPLES[fmt.lower()][variant % 2]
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


def _resolve_local_ref(root_schema: Any, ref: str) -> Any | None:
    if not isinstance(root_schema, dict):
        return None
    for prefix in ("#/$defs/", "#/definitions/"):
        if ref.startswith(prefix):
            container = root_schema.get(prefix[2:-1])
            if isinstance(container, dict):
                return container.get(ref[len(prefix):])
    return None


def _walk_schema_enums(
    node: Any,
    root_schema: Any,
    *,
    depth: int,
    state: dict[str, int],
    acc: set[str],
    active_refs: set[str],
) -> None:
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
    ref = node.get("$ref")
    if isinstance(ref, str) and ref not in active_refs:
        target = _resolve_local_ref(root_schema, ref)
        if isinstance(target, dict):
            active_refs.add(ref)
            _walk_schema_enums(target, root_schema, depth=depth + 1, state=state, acc=acc, active_refs=active_refs)
            active_refs.remove(ref)
    for key in _SCHEMA_MAP_KEYS:
        mapping = node.get(key)
        if isinstance(mapping, dict):
            for child in mapping.values():
                _walk_schema_enums(child, root_schema, depth=depth + 1, state=state, acc=acc, active_refs=active_refs)
    for key in _SCHEMA_SUB_KEYS:
        if isinstance(node.get(key), dict):
            _walk_schema_enums(node[key], root_schema, depth=depth + 1, state=state, acc=acc, active_refs=active_refs)
    if isinstance(node.get("if"), dict):
        for cond_key in ("then", "else"):
            if isinstance(node.get(cond_key), dict):
                _walk_schema_enums(node[cond_key], root_schema, depth=depth + 1, state=state, acc=acc, active_refs=active_refs)
    for key in _SCHEMA_LIST_KEYS:
        seq = node.get(key)
        if isinstance(seq, list):
            for child in seq:
                _walk_schema_enums(child, root_schema, depth=depth + 1, state=state, acc=acc, active_refs=active_refs)


def collect_schema_enums(schema: Any) -> set[str]:
    """Collect lowercase string enum/const tokens from reachable positive structural containers."""
    acc: set[str] = set()
    _walk_schema_enums(schema, schema, depth=0, state={"nodes": 0}, acc=acc, active_refs=set())
    return acc


def _reject_nonstandard_json_constant(val: str) -> Any:
    raise ValueError(f"Non-standard JSON constant {val!r} is disallowed")


def _try_parse_json(text: str) -> tuple[bool, Any]:
    try:
        return True, json.loads(text, parse_constant=_reject_nonstandard_json_constant)
    except (ValueError, RecursionError):
        return False, None


def json_equal(a: Any, b: Any) -> bool:
    """Iteratively compare JSON values with strict bool vs int distinction (recursion-safe)."""
    stack: list[tuple[Any, Any]] = [(a, b)]
    while stack:
        cur_a, cur_b = stack.pop()
        if isinstance(cur_a, bool) or isinstance(cur_b, bool):
            if type(cur_a) is not type(cur_b) or cur_a != cur_b:
                return False
        elif isinstance(cur_a, (int, float)) and isinstance(cur_b, (int, float)):
            if cur_a != cur_b:
                return False
        elif type(cur_a) is not type(cur_b):
            return False
        elif isinstance(cur_a, list):
            if len(cur_a) != len(cur_b):
                return False
            stack.extend(zip(cur_a, cur_b))
        elif isinstance(cur_a, dict):
            if cur_a.keys() != cur_b.keys():
                return False
            stack.extend((cur_a[k], cur_b[k]) for k in cur_a)
        elif cur_a != cur_b:
            return False
    return True


def outputs_equivalent(a: str, b: str) -> bool:
    """Return True if two candidate strings match verbatim or parse to identical standard JSON."""
    if a.strip() == b.strip():
        return True
    ok_a, pa = _try_parse_json(a)
    ok_b, pb = _try_parse_json(b)
    return bool(ok_a and ok_b and json_equal(pa, pb))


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
