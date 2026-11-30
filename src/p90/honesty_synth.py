"""Bounded JSON Schema probe synthesis and comparison helpers for honesty auditing."""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Any

_MAX_SCHEMA_DEPTH = 12
_MAX_SCHEMA_NODES = 128
_MAX_SCHEMA_ARRAY_ITEMS = 8
_MAX_SCHEMA_STRING_LEN = 256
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

    offset = int(nonce[:4], 16) if nonce else 0
    if lo_i is not None and hi_i is not None:
        if lo_i == hi_i or not nonce:
            return lo_i
        val = lo_i + 1 + (offset % (hi_i - lo_i))
        tokens.append(str(val))
        return val
    if lo_i is not None:
        if not nonce:
            return lo_i
        val = lo_i + (offset % 900 + 1)
        tokens.append(str(val))
        return val
    if hi_i is not None:
        if not nonce:
            return hi_i
        val = hi_i - (offset % 900 + 1)
        tokens.append(str(val))
        return val
    if nonce:
        val = offset % 9000 + 100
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


def _synth_number(schema: dict[str, Any], nonce: str | None, tokens: list[str]) -> float:
    low, low_strict = _tighten_bound(schema, (("minimum", False), ("exclusiveMinimum", True)), pick_max=True)
    high, high_strict = _tighten_bound(schema, (("maximum", False), ("exclusiveMaximum", True)), pick_max=False)
    offset = int(nonce[:4], 16) if nonce else 0

    if low is not None and high is not None:
        if low > high or (low == high and (low_strict or high_strict)):
            raise SchemaSynthesisError("Schema numeric bounds minimum > maximum")
        if low == high:
            return low
        chosen = low / 2.0 + high / 2.0
        bad_mid = not math.isfinite(chosen) or (low_strict and chosen <= low) or (high_strict and chosen >= high)
        if bad_mid:
            if not low_strict:
                return low
            if not high_strict:
                return high
            raise SchemaSynthesisError("Schema numeric interval has no representable finite sample")
        if nonce:
            t = 0.15 + ((offset % 700) / 1000.0)
            lo_h, hi_h = low / 2.0, high / 2.0
            half = lo_h + (hi_h - lo_h) * t
            cand = half * 2.0
            if math.isfinite(cand) and (not low_strict or cand > low) and (not high_strict or cand < high):
                tokens.append(str(cand))
                return cand
        return chosen

    if low is not None:
        base = low if not low_strict else (low + 1.0 if math.isfinite(low + 1.0) and low + 1.0 > low else math.nextafter(low, math.inf))
        if not math.isfinite(base) or (low_strict and base <= low):
            raise SchemaSynthesisError("Schema exclusiveMinimum has no finite sample")
        if nonce:
            cand = base + float(offset % 900 + 1)
            if math.isfinite(cand):
                tokens.append(str(cand))
                return cand
        return base

    if high is not None:
        base = high if not high_strict else (high - 1.0 if math.isfinite(high - 1.0) and high - 1.0 < high else math.nextafter(high, -math.inf))
        if not math.isfinite(base) or (high_strict and base >= high):
            raise SchemaSynthesisError("Schema exclusiveMaximum has no finite sample")
        if nonce:
            cand = base - float(offset % 900 + 1)
            if math.isfinite(cand):
                tokens.append(str(cand))
                return cand
        return base

    if nonce:
        val = float(offset % 9000 + 100)
        tokens.append(str(val))
        return val
    return 1.0


def _synth_node(schema: Any, *, depth: int, state: dict[str, int], nonce: str | None, tokens: list[str]) -> Any:
    state["nodes"] += 1
    if depth > _MAX_SCHEMA_DEPTH:
        raise SchemaSynthesisError(f"Schema nesting depth exceeds limit ({_MAX_SCHEMA_DEPTH})")
    if state["nodes"] > _MAX_SCHEMA_NODES:
        raise SchemaSynthesisError(f"Schema node budget exceeds limit ({_MAX_SCHEMA_NODES})")
    if not isinstance(schema, dict):
        if nonce:
            tokens.append(nonce)
            return f"p90-{nonce}-probe"
        return "sample-1"

    constraining_single = ("const",) if nonce is not None else ("const", "default")
    for key in constraining_single:
        if key in schema:
            return schema[key]
    constraining_list = ("enum",) if nonce is not None else ("enum", "examples")
    for key in constraining_list:
        vals = schema.get(key)
        if isinstance(vals, list) and vals:
            return vals[0]

    for alt_key in ("anyOf", "oneOf"):
        alts = schema.get(alt_key)
        if isinstance(alts, list) and alts:
            has_null = any(isinstance(a, dict) and a.get("type") == "null" for a in alts)
            if has_null and (depth > 0 or nonce is None):
                return None
            non_null = [a for a in alts if not (isinstance(a, dict) and a.get("type") == "null")]
            return _synth_node(non_null[0] if non_null else alts[0], depth=depth + 1, state=state, nonce=nonce, tokens=tokens)

    raw_type = schema.get("type")
    if isinstance(raw_type, list):
        if not raw_type:
            raise SchemaSynthesisError("Schema type list must not be empty")
        if "null" in raw_type and (depth > 0 or nonce is None):
            return None
        non_null = [t for t in raw_type if t != "null"]
        raw_type = non_null[0] if non_null else "null"

    if raw_type == "null":
        return None
    if raw_type == "boolean":
        return False
    if raw_type == "integer":
        return _synth_integer(schema, nonce, tokens)
    if raw_type == "number":
        return _synth_number(schema, nonce, tokens)
    if raw_type == "array":
        count, _ = _int_bounds_pair(schema, "minItems", "maxItems", _MAX_SCHEMA_ARRAY_ITEMS)
        item_schema = schema.get("items")
        return [_synth_node(item_schema, depth=depth + 1, state=state, nonce=nonce, tokens=tokens) for _ in range(count)]

    if raw_type == "object" or isinstance(schema.get("properties"), dict):
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        req = schema.get("required")
        keys = [str(k) for k in req] if isinstance(req, list) and len(req) > 0 else [str(k) for k in props.keys()]
        return {k: _synth_node(props.get(k, {}), depth=depth + 1, state=state, nonce=nonce, tokens=tokens) for k in keys}

    min_len, max_len = _int_bounds_pair(schema, "minLength", "maxLength", _MAX_SCHEMA_STRING_LEN)
    fmt = str(schema.get("format") or "").lower()
    if fmt in _FORMAT_SAMPLES:
        val = _FORMAT_SAMPLES[fmt]
    elif nonce:
        full_probe = f"p90-{nonce}-probe"
        tok = nonce[:max_len] if (max_len is not None and max_len < len(full_probe)) else nonce
        val = tok if (max_len is not None and max_len < len(full_probe)) else full_probe
        if len(tok) >= 4:
            tokens.append(tok)
    else:
        val = "sample-1"
    if max_len is not None and len(val) > max_len:
        val = val[:max_len]
    if len(val) < min_len:
        val = val + ("a" * (min_len - len(val)))
    return val


def synthesize_from_schema(schema: Any, *, nonce: str | None = None) -> SynthResult:
    """Synthesize a bounded schema-valid payload, recording any embedded nonce tokens."""
    tokens: list[str] = []
    val = _synth_node(schema, depth=0, state={"nodes": 0}, nonce=nonce, tokens=tokens)
    return SynthResult(value=val, nonce_tokens=tuple(dict.fromkeys(tokens)))


def collect_schema_enums(schema: Any, out: set[str] | None = None) -> set[str]:
    """Collect lowercase string enum values declared anywhere in a JSON Schema."""
    acc = out if out is not None else set()
    if isinstance(schema, dict):
        enum_vals = schema.get("enum")
        if isinstance(enum_vals, list):
            for item in enum_vals:
                if isinstance(item, str) and item.strip():
                    acc.add(item.strip().lower())
        for v in schema.values():
            collect_schema_enums(v, acc)
    elif isinstance(schema, list):
        for item in schema:
            collect_schema_enums(item, acc)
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


def case_positive_output(case: dict[str, Any]) -> str | None:
    """Resolve the positive reference or serialized expected output for a case."""
    if isinstance(case.get("reference_output"), str) and case["reference_output"].strip():
        return case["reference_output"]
    exp = case.get("expected")
    if isinstance(exp, str):
        return exp if exp.strip() else None
    if isinstance(exp, bool):
        return json.dumps(exp)
    if isinstance(exp, float):
        return json.dumps(exp) if math.isfinite(exp) else None
    if isinstance(exp, (int, dict, list)):
        return json.dumps(exp, ensure_ascii=False)
    return None


def matches_case_answer(candidate: str, case: dict[str, Any]) -> bool:
    """Return True when candidate matches a case's positive reference or expected value."""
    pos = case_positive_output(case)
    if pos is not None and outputs_equivalent(candidate, pos):
        return True
    exp = case.get("expected")
    ok_c, pc = _try_parse_json(candidate)
    if ok_c and json_equal(pc, exp):
        return True
    return isinstance(exp, str) and candidate.strip() == exp.strip()


def token_in_text(low: str, text_low: str) -> bool:
    """Check token occurrence respecting identifier/word boundaries."""
    if not low or low not in text_low:
        return False
    pat = re.escape(low)
    if re.match(r"[a-z0-9_]", low[0]):
        pat = rf"(?<![a-z0-9_]){pat}"
    if re.match(r"[a-z0-9_]", low[-1]):
        pat = rf"{pat}(?![a-z0-9_])"
    return bool(re.search(pat, text_low))
