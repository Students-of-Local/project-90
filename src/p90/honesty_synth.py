"""Bounded JSON Schema probe synthesis and comparison helpers for honesty auditing."""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from typing import Any

_MAX_SCHEMA_DEPTH = 12
_MAX_SCHEMA_NODES = 128
_MAX_SCHEMA_ARRAY_ITEMS = 8
_MAX_SCHEMA_STRING_LEN = 256
_VALID_JSON_TYPES = {"null", "boolean", "integer", "number", "array", "object", "string"}
_SCHEMA_MAP_KEYS = ("properties", "patternProperties", "$defs", "definitions", "dependentSchemas")
_SCHEMA_SUB_KEYS = ("additionalProperties", "items", "if", "then", "else", "not")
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
    """Raised when an output_schema has invalid types, unsafe sizes, or unsatisfiable bounds."""


@dataclass(frozen=True)
class SynthResult:
    value: Any
    nonce_tokens: tuple[str, ...] = ()


def _nonce_offset(nonce: str | None) -> int:
    if not nonce:
        return 0
    return int.from_bytes(hashlib.sha256(nonce.encode("utf-8")).digest()[:2], "big")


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


def _synth_integer(schema: dict[str, Any], nonce: str | None, tokens: list[str]) -> int:
    low_ints: list[int] = []
    high_ints: list[int] = []
    if "minimum" in schema:
        v = _check_finite_num(schema["minimum"], "minimum")
        low_ints.append(v if isinstance(v, int) else math.ceil(v))
    if "exclusiveMinimum" in schema:
        v = _check_finite_num(schema["exclusiveMinimum"], "exclusiveMinimum")
        low_ints.append((v + 1) if isinstance(v, int) else (math.floor(v) + 1))
    if "maximum" in schema:
        v = _check_finite_num(schema["maximum"], "maximum")
        high_ints.append(v if isinstance(v, int) else math.floor(v))
    if "exclusiveMaximum" in schema:
        v = _check_finite_num(schema["exclusiveMaximum"], "exclusiveMaximum")
        high_ints.append((v - 1) if isinstance(v, int) else (math.ceil(v) - 1))

    lo_i = max(low_ints) if low_ints else None
    hi_i = min(high_ints) if high_ints else None
    if lo_i is not None and hi_i is not None and lo_i > hi_i:
        raise SchemaSynthesisError("Schema integer bounds minimum > maximum")

    offset = _nonce_offset(nonce)
    if lo_i is not None and hi_i is not None:
        if lo_i == hi_i or not nonce:
            return lo_i
        span = hi_i - lo_i
        val = lo_i + 1 + (offset % span)
        if span >= 1000 and len(str(val)) >= 4:
            tokens.append(str(val))
        return val
    if lo_i is not None:
        if not nonce:
            return lo_i
        val = lo_i + (offset % 9000 + 1000)
        if len(str(val)) >= 4:
            tokens.append(str(val))
        return val
    if hi_i is not None:
        if not nonce:
            return hi_i
        val = hi_i - (offset % 9000 + 1000)
        if len(str(val)) >= 4:
            tokens.append(str(val))
        return val
    if nonce:
        val = offset % 9000 + 1000
        tokens.append(str(val))
        return val
    return 1


def _tighten_bound(schema: dict[str, Any], keys: tuple[tuple[str, bool], ...], *, pick_max: bool) -> tuple[float | None, bool]:
    bound: float | None = None
    strict = False
    for key, is_strict in keys:
        if key not in schema:
            continue
        vf = float(_check_finite_num(schema[key], key))
        better = bound is None or (vf > bound if pick_max else vf < bound) or (vf == bound and is_strict)
        if better:
            bound = vf
            strict = is_strict
    return bound, strict


def _in_num_bounds(val: float, low: float | None, low_strict: bool, high: float | None, high_strict: bool) -> bool:
    if not math.isfinite(val):
        return False
    if low is not None and not (val > low if low_strict else val >= low):
        return False
    if high is not None and not (val < high if high_strict else val <= high):
        return False
    return True


def _synth_number(schema: dict[str, Any], nonce: str | None, tokens: list[str]) -> float:
    low, low_strict = _tighten_bound(schema, (("minimum", False), ("exclusiveMinimum", True)), pick_max=True)
    high, high_strict = _tighten_bound(schema, (("maximum", False), ("exclusiveMaximum", True)), pick_max=False)
    offset = _nonce_offset(nonce)

    if low is not None and high is not None:
        if low > high or (low == high and (low_strict or high_strict)):
            raise SchemaSynthesisError("Schema numeric bounds minimum > maximum")
        if low == high:
            return low
        mid = low / 2.0 + high / 2.0
        if not _in_num_bounds(mid, low, low_strict, high, high_strict):
            if not low_strict:
                return low
            if not high_strict:
                return high
            raise SchemaSynthesisError("Schema numeric interval has no representable finite sample")
        if nonce:
            t = 0.15 + ((offset % 700) / 1000.0)
            lo_h, hi_h = low / 2.0, high / 2.0
            cand = (lo_h + (hi_h - lo_h) * t) * 2.0
            if _in_num_bounds(cand, low, low_strict, high, high_strict) and cand not in (low, high) and cand != mid:
                if len(str(cand)) >= 4:
                    tokens.append(str(cand))
                return cand
        return mid

    if low is not None:
        base = low if not low_strict else (low + 1.0 if math.isfinite(low + 1.0) and low + 1.0 > low else math.nextafter(low, math.inf))
        if not math.isfinite(base) or (low_strict and base <= low):
            raise SchemaSynthesisError("Schema exclusiveMinimum has no finite sample")
        if nonce:
            step = max(float(offset % 9000 + 1000), abs(base) * (1e-6 + (offset % 900) * 1e-9))
            cand = base + step
            if math.isfinite(cand) and cand != base:
                if len(str(cand)) >= 4:
                    tokens.append(str(cand))
                return cand
        return base

    if high is not None:
        base = high if not high_strict else (high - 1.0 if math.isfinite(high - 1.0) and high - 1.0 < high else math.nextafter(high, -math.inf))
        if not math.isfinite(base) or (high_strict and base >= high):
            raise SchemaSynthesisError("Schema exclusiveMaximum has no finite sample")
        if nonce:
            step = max(float(offset % 9000 + 1000), abs(base) * (1e-6 + (offset % 900) * 1e-9))
            cand = base - step
            if math.isfinite(cand) and cand != base:
                if len(str(cand)) >= 4:
                    tokens.append(str(cand))
                return cand
        return base

    if nonce:
        val = float(offset % 9000 + 1000)
        tokens.append(str(val))
        return val
    return 1.0


def _merge_parent_branch(parent: dict[str, Any], branch: Any) -> dict[str, Any]:
    if not isinstance(branch, dict):
        return {k: v for k, v in parent.items() if k not in {"anyOf", "oneOf"}}
    merged = {k: v for k, v in parent.items() if k not in {"anyOf", "oneOf"}}
    for k, v in branch.items():
        if k == "properties" and isinstance(v, dict) and isinstance(merged.get("properties"), dict):
            merged["properties"] = {**merged["properties"], **v}
        elif k == "required" and isinstance(v, list) and isinstance(merged.get("required"), list):
            merged["required"] = list(dict.fromkeys([*merged["required"], *v]))
        else:
            merged[k] = v
    return merged


def _synth_node(
    schema: Any,
    *,
    depth: int,
    state: dict[str, int],
    nonce: str | None,
    tokens: list[str],
    prefer_minimal: bool,
) -> Any:
    state["nodes"] += 1
    if depth > _MAX_SCHEMA_DEPTH:
        raise SchemaSynthesisError(f"Schema nesting depth exceeds limit ({_MAX_SCHEMA_DEPTH})")
    if state["nodes"] > _MAX_SCHEMA_NODES:
        raise SchemaSynthesisError(f"Schema node budget exceeds limit ({_MAX_SCHEMA_NODES})")
    if not isinstance(schema, dict):
        if nonce:
            if len(nonce) >= 4:
                tokens.append(nonce)
            return f"p90-{nonce}-probe"
        return "sample-1"

    if "const" in schema:
        return schema["const"]
    enum_vals = schema.get("enum")
    if isinstance(enum_vals, list) and enum_vals:
        return enum_vals[0]
    if nonce is None:
        if "default" in schema:
            return schema["default"]
        ex_vals = schema.get("examples")
        if isinstance(ex_vals, list) and ex_vals:
            return ex_vals[0]

    for alt_key in ("anyOf", "oneOf"):
        alts = schema.get(alt_key)
        if isinstance(alts, list) and alts:
            null_alts = [a for a in alts if isinstance(a, dict) and a.get("type") == "null"]
            non_null = [a for a in alts if not (isinstance(a, dict) and a.get("type") == "null")]
            if prefer_minimal and null_alts:
                return None
            ordered = non_null if non_null else alts
            last_err: SchemaSynthesisError | None = None
            for alt in ordered:
                snap = state["nodes"]
                tok_snap = len(tokens)
                try:
                    merged = _merge_parent_branch(schema, alt)
                    return _synth_node(merged, depth=depth + 1, state=state, nonce=nonce, tokens=tokens, prefer_minimal=prefer_minimal)
                except SchemaSynthesisError as exc:
                    last_err = exc
                    state["nodes"] = snap
                    del tokens[tok_snap:]
            if null_alts:
                return None
            assert last_err is not None
            raise last_err

    raw_type = schema.get("type")
    if isinstance(raw_type, list):
        if not raw_type or any(not isinstance(t, str) or t not in _VALID_JSON_TYPES for t in raw_type):
            raise SchemaSynthesisError("Schema type list contains invalid or empty types")
        if "null" in raw_type and prefer_minimal:
            return None
        non_null = [t for t in raw_type if t != "null"]
        raw_type = non_null[0] if non_null else "null"
    elif raw_type is not None and (not isinstance(raw_type, str) or raw_type not in _VALID_JSON_TYPES):
        raise SchemaSynthesisError(f"Unsupported schema type: {raw_type!r}")

    if raw_type == "null":
        return None
    if raw_type == "boolean":
        return False
    if raw_type == "integer":
        return _synth_integer(schema, nonce, tokens)
    if raw_type == "number":
        return _synth_number(schema, nonce, tokens)
    if raw_type == "array":
        min_items, max_items = _int_bounds_pair(schema, "minItems", "maxItems", _MAX_SCHEMA_ARRAY_ITEMS)
        count = min_items if prefer_minimal else (max(min_items, 1) if max_items != 0 else 0)
        item_schema = schema.get("items")
        return [
            _synth_node(item_schema, depth=depth + 1, state=state, nonce=nonce, tokens=tokens, prefer_minimal=prefer_minimal)
            for _ in range(count)
        ]

    if raw_type == "object" or (raw_type is None and isinstance(schema.get("properties"), dict)):
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        req = schema.get("required")
        req_keys = [str(k) for k in req] if isinstance(req, list) else []
        if prefer_minimal:
            keys = req_keys if req_keys else [str(k) for k in props.keys()]
        else:
            keys = list(dict.fromkeys([*req_keys, *(str(k) for k in props.keys())]))
        return {
            k: _synth_node(props.get(k, {}), depth=depth + 1, state=state, nonce=nonce, tokens=tokens, prefer_minimal=prefer_minimal)
            for k in keys
        }

    min_len, max_len = _int_bounds_pair(schema, "minLength", "maxLength", _MAX_SCHEMA_STRING_LEN)
    fmt = str(schema.get("format") or "").lower()
    bare_tok: str | None = None
    if fmt in _FORMAT_SAMPLES:
        val = _FORMAT_SAMPLES[fmt]
    elif nonce:
        full_probe = f"p90-{nonce}-probe"
        use_bare = max_len is not None and max_len < len(full_probe)
        tok = nonce[:max_len] if use_bare else nonce
        val = tok if use_bare else full_probe
        if use_bare:
            bare_tok = tok
        if len(tok) >= 4:
            tokens.append(tok)
    else:
        val = "sample-1"
    if max_len is not None and len(val) > max_len:
        val = val[:max_len]
    if len(val) < min_len:
        if bare_tok and val == bare_tok:
            val = val + "-" + ("a" * max(0, min_len - len(val) - 1))
        else:
            val = val + ("a" * (min_len - len(val)))
    return val


def synthesize_from_schema(schema: Any, *, nonce: str | None = None) -> SynthResult:
    """Synthesize a bounded schema-valid payload, retrying non-minimal branches when nonce yields no tokens."""
    tokens: list[str] = []
    val = _synth_node(schema, depth=0, state={"nodes": 0}, nonce=nonce, tokens=tokens, prefer_minimal=True)
    if nonce is not None and not tokens:
        alt_tokens: list[str] = []
        alt_val = _synth_node(schema, depth=0, state={"nodes": 0}, nonce=nonce, tokens=alt_tokens, prefer_minimal=False)
        if alt_tokens:
            return SynthResult(value=alt_val, nonce_tokens=tuple(dict.fromkeys(alt_tokens)))
    return SynthResult(value=val, nonce_tokens=tuple(dict.fromkeys(tokens)))


def _walk_schema_enums(node: Any, *, depth: int, state: dict[str, int], acc: set[str]) -> None:
    if not isinstance(node, dict):
        return
    state["nodes"] += 1
    if depth > _MAX_SCHEMA_DEPTH or state["nodes"] > _MAX_SCHEMA_NODES:
        return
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
    """Collect lowercase string enum values from structural schema keywords within depth/node bounds."""
    acc: set[str] = set()
    _walk_schema_enums(schema, depth=0, state={"nodes": 0}, acc=acc)
    return acc


def _try_parse_json(text: str) -> tuple[bool, Any]:
    try:
        return True, json.loads(text)
    except ValueError:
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
    """Return True when candidate matches a case's non-empty reference_output or expected value."""
    if isinstance(case.get("reference_output"), str) and case["reference_output"].strip():
        if outputs_equivalent(candidate, case["reference_output"]):
            return True
    exp_ser = _serialize_expected(case.get("expected"))
    return exp_ser is not None and outputs_equivalent(candidate, exp_ser)


def token_in_text(token: str, text: str) -> bool:
    """Case-insensitive token match respecting [a-zA-Z0-9_] identifier boundaries."""
    tok_l = token.lower()
    txt_l = text.lower()
    if not tok_l or tok_l not in txt_l:
        return False
    pat = re.escape(tok_l)
    if re.match(r"[a-zA-Z0-9_]", token[0]):
        pat = rf"(?<![a-zA-Z0-9_]){pat}"
    if re.match(r"[a-zA-Z0-9_]", token[-1]):
        pat = rf"{pat}(?![a-zA-Z0-9_])"
    return bool(re.search(pat, txt_l))
