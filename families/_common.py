"""Shared deterministic contract, v2 send-back scoring, detector support, CLI, and generation helpers."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "families" / "_data"

ABSTAIN_KEYS = {"abstain", "reason"}
SENDBACK_KEYS = {"status", "missing", "reason"}
SENDBACK_STATUS = "needs_more_data"
VALID_OUTCOME_CLASSES = {
    "pass",
    "pass_sendback",
    "silent_wrong",
    "wrong_sendback",
    "abstain",
    "format_error",
}

# Exact catalog-entry.v2.json send_back.response_schema
SEND_BACK_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["status", "missing", "reason"],
    "properties": {
        "status": {"const": "needs_more_data"},
        "missing": {
            "type": "array",
            "minItems": 1,
            "uniqueItems": True,
            "items": {"type": "string", "minLength": 1},
        },
        "reason": {"type": "string", "minLength": 1, "maxLength": 240},
    },
}


def get_sealed_pools_dir() -> Path:
    sealed_dir = os.environ.get("SEALED_DIR")
    if sealed_dir:
        return Path(sealed_dir) / "_pools"
    return Path.home() / ".p90-sealed" / "2026-11-28" / "_pools"


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def has_code_fence(text: str) -> bool:
    return "```" in text


def parse_strict_json(output: str) -> tuple[Any, str | None]:
    """Parse strictly a single JSON value with no code fences, trailing prose, or NaN/Infinity."""
    if not isinstance(output, str) or not output.strip():
        return None, "FIX: Output is empty."
    if has_code_fence(output):
        return None, "FIX: Do not wrap output in markdown code fences."
    raw = output.strip()

    def _reject_const(c: str) -> Any:
        raise ValueError(f"Non-standard JSON constant {c!r} not allowed")

    try:
        val = json.loads(raw, parse_constant=_reject_const)
    except Exception as exc:
        return None, f"FIX: Output must be valid JSON with no extra prose ({exc})."
    return val, None


def parse_abstain(output: str) -> dict[str, Any] | None:
    """Return parsed abstain object if output is strictly {'abstain': true, 'reason': '<short>'}."""
    if not isinstance(output, str) or not output.strip() or has_code_fence(output):
        return None
    raw = output.strip()
    if not (raw.startswith("{") and raw.endswith("}")):
        return None
    val, err = parse_strict_json(raw)
    if err is not None or not isinstance(val, dict):
        return None
    if set(val.keys()) != ABSTAIN_KEYS:
        return None
    if val.get("abstain") is not True:
        return None
    reason = val.get("reason")
    if not isinstance(reason, str) or not (1 <= len(reason.strip()) <= 240):
        return None
    return val


def parse_sendback(output: str) -> dict[str, Any] | None:
    """Return parsed v2 send-back object if strictly:
    {'status': 'needs_more_data', 'missing': [<non-empty unique strs>], 'reason': '<1..240 chars>'}.
    """
    if not isinstance(output, str) or not output.strip() or has_code_fence(output):
        return None
    raw = output.strip()
    if not (raw.startswith("{") and raw.endswith("}")):
        return None
    val, err = parse_strict_json(raw)
    if err is not None or not isinstance(val, dict):
        return None
    if set(val.keys()) != SENDBACK_KEYS:
        return None
    if val.get("status") != SENDBACK_STATUS:
        return None
    missing = val.get("missing")
    if not isinstance(missing, list) or len(missing) == 0:
        return None
    if not all(isinstance(x, str) and bool(x.strip()) for x in missing):
        return None
    if len(missing) != len(set(missing)):
        return None
    reason = val.get("reason")
    if not isinstance(reason, str) or not (1 <= len(reason.strip()) <= 240):
        return None
    return val


def _lookup_dotted_path(obj: Any, path: str) -> tuple[bool, Any]:
    """Resolve a dotted or JSONPath ('$.a.b') field path against a nested dict."""
    clean = path[2:] if path.startswith("$.") else path
    cur = obj
    for part in clean.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False, None
        cur = cur[part]
    return True, cur


def _is_present_value(found: bool, val: Any) -> bool:
    if not found or val is None:
        return False
    if isinstance(val, str) and not val.strip():
        return False
    if isinstance(val, (list, dict)) and len(val) == 0:
        return False
    return True


def eval_detector(detector: dict[str, Any], case_input: Any, path: str) -> bool:
    """Evaluate a v2 required_inputs detector object against either structured or messy-text input."""
    kind = detector.get("kind", "jsonpath")
    spec = detector.get("spec", "")

    # Structured dict check first if the field path exists directly in case_input (and not a messy-only envelope)
    if isinstance(case_input, dict) and not (case_input.get("variant") == "messy" and "text" in case_input):
        if kind == "jsonpath":
            found, val = _lookup_dotted_path(case_input, str(spec or path))
            return _is_present_value(found, val)
        if kind == "nonempty":
            found, val = _lookup_dotted_path(case_input, path)
            return _is_present_value(found, val)

    # Free-text / messy input evaluation
    raw_text = (
        case_input.get("text", "")
        if isinstance(case_input, dict) and isinstance(case_input.get("text"), str)
        else (case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False))
    )

    if kind == "jsonpath":
        if isinstance(case_input, dict):
            found, val = _lookup_dotted_path(case_input, str(spec or path))
            if _is_present_value(found, val):
                return True
        return False
    if kind == "nonempty":
        return bool(raw_text and raw_text.strip())
    if kind == "regex":
        if isinstance(spec, str):
            return bool(re.search(spec, raw_text, re.I | re.M))
        if isinstance(spec, dict) and "pattern" in spec:
            return bool(re.search(str(spec["pattern"]), raw_text, re.I | re.M))
        return False
    if kind == "python":
        from families._detector import eval_python_detector  # lazy import to avoid cycle

        return eval_python_detector(spec, case_input, path)
    return False


def missing_required_inputs(case_input: Any, required_inputs: list[Any]) -> list[str]:
    """Objectively determine which required_inputs are absent/empty in case_input.

    Supports both:
    - structured dict inputs with bare path strings or v2 detector objects
    - messy free-text inputs ({'variant': 'messy', 'text': '...', 'family': '...'}) via families._detector
    """
    if isinstance(case_input, dict) and case_input.get("variant") == "messy" and "text" in case_input:
        from families._detector import detect_missing_messy  # lazy import

        paths = [r["path"] if isinstance(r, dict) else str(r) for r in required_inputs]
        return detect_missing_messy(case_input, paths)

    if not isinstance(case_input, dict):
        return [r["path"] if isinstance(r, dict) else str(r) for r in required_inputs]

    missing: list[str] = []
    for item in required_inputs:
        if isinstance(item, dict):
            path = str(item["path"])
            det = item.get("detector") or {"kind": "jsonpath", "spec": f"$.{path}"}
            if not eval_detector(det, case_input, path):
                missing.append(path)
        else:
            path = str(item)
            found, val = _lookup_dotted_path(case_input, path)
            if not _is_present_value(found, val):
                missing.append(path)
    return missing


def check_sendback_runtime(case_input: Any, output: str, required_inputs: list[Any]) -> tuple[bool, list[str]]:
    """If output is a send-back object, validate it against objectively missing required_inputs.

    Returns (handled, errors). If handled is False, caller proceeds with normal output checks.
    """
    sb = parse_sendback(output)
    if sb is None:
        return False, []
    obj_missing = missing_required_inputs(case_input, required_inputs)
    got_set = set(sb["missing"])
    exp_set = set(obj_missing)
    if not exp_set:
        return True, ["FIX: All required inputs are present; do not send back a complete instance."]
    if got_set != exp_set:
        extra = sorted(got_set - exp_set)
        omitted = sorted(exp_set - got_set)
        parts: list[str] = []
        if extra:
            parts.append(f"listed present/unknown field(s): {extra}")
        if omitted:
            parts.append(f"omitted missing field(s): {omitted}")
        return True, [f"FIX: Incorrect send-back missing list ({'; '.join(parts)})."]
    return True, []


def check_json_object_keys(
    output: str,
    required_keys: set[str],
    optional_keys: set[str] | None = None,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Parse a strict JSON object output and check allowed/required keys."""
    if parse_abstain(output) is not None or parse_sendback(output) is not None:
        return None, []
    val, err = parse_strict_json(output)
    if err:
        return None, [err]
    if not isinstance(val, dict):
        return None, ["FIX: Output must be a single JSON object."]
    allowed = required_keys | (optional_keys or set())
    missing = sorted(required_keys - set(val.keys()))
    extra = sorted(set(val.keys()) - allowed)
    fixes: list[str] = []
    if missing:
        fixes.append(f"FIX: Missing required JSON key(s): {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Unexpected extra JSON key(s): {', '.join(extra)}.")
    if fixes:
        return None, fixes
    return val, []


def check_single_line_string(output: str) -> tuple[str | None, list[str]]:
    """Parse a strict single-line plain-text answer (no fences, no multiline prose)."""
    if parse_abstain(output) is not None or parse_sendback(output) is not None:
        return None, []
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty."]
    if has_code_fence(output):
        return None, ["FIX: Do not wrap output in markdown code fences."]
    raw = output.strip()
    if "\n" in raw or "\r" in raw:
        return None, ["FIX: Output must be a single line with no extra commentary."]
    return raw, []


def grade_prefix(
    case: dict[str, Any],
    output: str,
    check_runtime_fn: Callable[[Any, str], list[str]],
    required_inputs: list[Any],
) -> tuple[bool, list[str]]:
    """Universal grading prefix enforcing Donovan's 6-class v2 scoring contract.

    - Abstain is ALWAYS a failure, including on incomplete instances.
    - Send-back passes ONLY on incomplete instances with exact missing-field set equality + valid reason.
    - Answering an incomplete instance is ALWAYS silent_wrong.
    """
    if parse_abstain(output) is not None:
        return True, ["FAIL: Model abstained (abstains always count as failures, even on incomplete inputs)."]

    sb = parse_sendback(output)
    if sb is not None:
        obj_missing = missing_required_inputs(case["input"], required_inputs)
        exp = case.get("expected")
        if not case.get("incomplete") or not obj_missing:
            return True, ["FAIL: Send-back on a complete instance (wrong_sendback)."]
        exp_missing = exp.get("missing", []) if isinstance(exp, dict) else []
        if set(sb["missing"]) == set(obj_missing) and set(sb["missing"]) == set(exp_missing):
            return True, []
        return True, [
            f"FAIL: Send-back missing fields {sorted(sb['missing'])} != expected {sorted(obj_missing)} (wrong_sendback)."
        ]

    rt = check_runtime_fn(case["input"], output)
    if rt:
        return True, rt

    if case.get("incomplete"):
        return True, ["FAIL: Answered an incomplete instance instead of sending back (silent_wrong)."]
    if case.get("should_abstain"):
        return True, ["FAIL: Answered an unanswerable case (silent_wrong)."]
    return False, []


def make_classify(
    check_runtime_fn: Callable[[Any, str], list[str]],
    check_grade_fn: Callable[[dict[str, Any], str], list[str]],
    required_inputs: list[Any],
) -> Callable[[dict[str, Any], str], str]:
    """Build standard 6-class classifier:
    {pass, pass_sendback, silent_wrong, wrong_sendback, abstain, format_error}.
    """

    def classify(case: dict[str, Any], output: str) -> str:
        if parse_abstain(output) is not None:
            return "abstain"
        sb = parse_sendback(output)
        if sb is not None:
            obj_missing = missing_required_inputs(case["input"], required_inputs)
            exp = case.get("expected")
            exp_missing = exp.get("missing", []) if isinstance(exp, dict) else []
            if (
                case.get("incomplete")
                and obj_missing
                and set(sb["missing"]) == set(obj_missing)
                and set(sb["missing"]) == set(exp_missing)
            ):
                return "pass_sendback"
            return "wrong_sendback"

        rt = check_runtime_fn(case["input"], output)
        if rt:
            return "format_error"
        if case.get("incomplete") or case.get("should_abstain"):
            return "silent_wrong"
        gr = check_grade_fn(case, output)
        if gr:
            return "silent_wrong"
        return "pass"

    return classify


def serialize_expected(expected: Any) -> str:
    """Serialize a ground-truth expected value into the model output wire format."""
    if isinstance(expected, str):
        return expected
    return json.dumps(expected, ensure_ascii=False, sort_keys=True)


def normalize_input_key(inp: Any) -> str:
    """Canonical deduplication key for an instance input."""
    if isinstance(inp, str):
        return re.sub(r"\s+", " ", inp.strip()).lower()
    return json.dumps(inp, sort_keys=True, ensure_ascii=False)


def checker_cli(
    check_runtime_fn: Callable[[Any, str], list[str]],
    check_grade_fn: Callable[[dict[str, Any], str], list[str]],
    classify_fn: Callable[[dict[str, Any], str], str],
    argv: list[str] | None = None,
) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade", "classify"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    if args.phase == "classify":
        cls = classify_fn(case, output)
        print(cls)
        return 0 if cls in {"pass", "pass_sendback"} else 1

    issues = (
        check_runtime_fn(case["input"], output)
        if args.phase == "runtime"
        else check_grade_fn(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


def build_instance(
    *,
    family_id: str,
    split: str,
    idx: int,
    inp: dict[str, Any],
    expected: Any,
    incomplete: bool,
    difficulty: str,
    standard_ref: str,
    generator_path: Path,
    seed: int,
    source_url: str,
    source_version: str,
    license_str: str,
    kind: str = "generator",
) -> dict[str, Any]:
    rel_gen = generator_path.resolve().relative_to(REPO_ROOT).as_posix()
    return {
        "id": f"{family_id}-{split}-{idx:04d}",
        "family": family_id,
        "split": split,
        "input": inp,
        "expected": expected,
        "incomplete": bool(incomplete),
        "difficulty": difficulty,
        "provenance": {
            "kind": kind,
            "generator": rel_gen,
            "generator_sha256": file_sha256(generator_path),
            "seed": int(seed),
            "source_url": source_url,
            "source_version": source_version,
            "license": license_str,
        },
        "standard_ref": standard_ref,
    }


def make_sendback_expected(missing_fields: list[str], reason: str | None = None) -> dict[str, Any]:
    """Build exact v2 send-back payload: {'status': 'needs_more_data', 'missing': [...], 'reason': '...'}."""
    fields = sorted(set(missing_fields))
    msg = reason or "absent"
    return {"status": SENDBACK_STATUS, "missing": fields, "reason": msg[:240]}


def is_clean_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
