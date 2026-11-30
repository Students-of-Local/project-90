"""Schema validation and Project 90 quality/toaster gates."""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAX_TOASTER_PARAMS_B = 3.0
MAX_SKILL_LINES = 250
MIN_DEV_CASES = 5
MIN_HELDOUT_CASES = 10
SUPPORTED_SCRIPT_SUFFIXES = {".py", ".rs", ".go", ".zig"}
_MAX_CANON_DEPTH = 64


class _JsonDepthError(ValueError):
    """Raised when syntactically valid JSON nesting depth exceeds _MAX_CANON_DEPTH."""


class _NonFiniteJsonError(ValueError):
    """Raised when JSON contains NaN, Infinity, or overflowing float literals."""


_JSON_TOK_RE = re.compile(
    r'\s*(?P<tok>true|false|null|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|"[^"\\]*(?:\\.[^"\\]*)*"|[\{\}\[\]:,])'
)


def _check_json_depth_raw(text: str, max_depth: int = _MAX_CANON_DEPTH) -> None:
    """Validate structural JSON depth iteratively before json.loads without penalizing non-JSON strings."""
    stack: list[str] = []
    expect, pos, n = "VAL", 0, len(text)
    while pos < n:
        m = _JSON_TOK_RE.match(text, pos)
        if not m:
            return
        tok, pos = m.group("tok"), m.end()
        if expect == "KEY_OR_RBRACE":
            if tok == "}":
                stack.pop()
                expect = "AFTER_VAL"
            elif tok.startswith('"'):
                expect = "COLON"
            else:
                return
        elif expect == "KEY":
            if tok.startswith('"'):
                expect = "COLON"
            else:
                return
        elif expect == "COLON":
            if tok == ":":
                expect = "VAL"
            else:
                return
        elif expect == "AFTER_VAL":
            if not stack:
                return
            if tok == ",":
                expect = "KEY" if stack[-1] == "{" else "VAL"
            elif tok == ("}" if stack[-1] == "{" else "]"):
                stack.pop()
            else:
                return
        else:
            if expect == "VAL_OR_RBRACK" and tok == "]":
                stack.pop()
                expect = "AFTER_VAL"
            elif tok in ("{", "["):
                if len(stack) > max_depth:
                    raise _JsonDepthError(f"JSON nesting exceeds max depth {_MAX_CANON_DEPTH}")
                stack.append(tok)
                expect = "KEY_OR_RBRACE" if tok == "{" else "VAL_OR_RBRACK"
            elif tok not in ("}", "]", ":", ","):
                if len(stack) > max_depth:
                    raise _JsonDepthError(f"JSON nesting exceeds max depth {_MAX_CANON_DEPTH}")
                expect = "AFTER_VAL"
                if not stack:
                    return
            else:
                return


def _reject_non_finite(token: str) -> Any:
    raise _NonFiniteJsonError(f"Non-finite JSON constant not allowed: {token!r}")


def _parse_finite_float(token: str) -> float:
    val = float(token)
    if not math.isfinite(val):
        raise _NonFiniteJsonError(f"Non-finite JSON float not allowed: {token!r}")
    return val


def _strict_loads(text: str, *, max_depth: int = _MAX_CANON_DEPTH) -> Any:
    _check_json_depth_raw(text, max_depth=max_depth)
    return json.loads(text, parse_constant=_reject_non_finite, parse_float=_parse_finite_float)


def parse_strict_json(text: str, *, max_depth: int = _MAX_CANON_DEPTH) -> tuple[bool, Any]:
    """Parse JSON rejecting NaN, Infinity, overflowing exponents, and excessive depth."""
    try:
        return True, _strict_loads(text, max_depth=max_depth)
    except (json.JSONDecodeError, ValueError, RecursionError):
        return False, None


def canonicalize_json_value(val: Any) -> Any:
    """Iteratively validate and normalize JSON values (depth <= 64, finite numbers, integer-float match)."""
    root: list[Any] = [None]
    stack: list[tuple[Any, Any, Any, int]] = [(val, root, 0, 0)]
    while stack:
        cur, parent, key, depth = stack.pop()
        if depth > _MAX_CANON_DEPTH:
            raise ValueError(f"JSON nesting exceeds max depth {_MAX_CANON_DEPTH}")
        if cur is None or isinstance(cur, (bool, str, int)):
            parent[key] = cur
        elif isinstance(cur, float):
            if not math.isfinite(cur):
                raise ValueError("Non-finite float not allowed in JSON payload")
            parent[key] = int(cur) if cur.is_integer() and abs(cur) < (1 << 53) else cur
        elif isinstance(cur, list):
            out: list[Any] = [None] * len(cur)
            parent[key] = out
            for idx in range(len(cur) - 1, -1, -1):
                stack.append((cur[idx], out, idx, depth + 1))
        elif isinstance(cur, dict):
            out_dict: dict[str, Any] = {}
            parent[key] = out_dict
            for k, v in cur.items():
                if not isinstance(k, str):
                    raise ValueError("JSON object keys must be strings")
                stack.append((v, out_dict, k, depth + 1))
        else:
            raise ValueError(f"Unsupported JSON payload type: {type(cur).__name__}")
    return root[0]


def canonical_payload_key(val: Any) -> str:
    """Return a canonical comparison key equating stringified JSON objects/arrays and integer floats."""
    if isinstance(val, str):
        stripped = val.strip()
        if stripped.startswith(("{", "[")):
            try:
                parsed = _strict_loads(stripped)
            except (_JsonDepthError, _NonFiniteJsonError, RecursionError) as exc:
                raise ValueError(str(exc)) from exc
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, (dict, list)):
                canon = canonicalize_json_value(parsed)
                return "json:" + json.dumps(canon, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
        return f"str:{stripped}"
    canon = canonicalize_json_value(val)
    prefix = "json:" if isinstance(canon, (dict, list)) else "scalar:"
    return prefix + json.dumps(canon, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def payloads_equivalent(a: Any, b: Any) -> bool:
    """Return True when two payloads have the same canonical form."""
    try:
        return canonical_payload_key(a) == canonical_payload_key(b)
    except ValueError:
        return False


def _matches_json_type(val: Any, raw_type: Any) -> bool:
    if isinstance(raw_type, str):
        types: tuple[str, ...] = (raw_type,)
    elif isinstance(raw_type, (list, tuple)) and all(isinstance(t, str) for t in raw_type):
        types = tuple(raw_type)
    else:
        return False
    for t in types:
        if t == "null" and val is None:
            return True
        if t == "boolean" and isinstance(val, bool):
            return True
        if t == "integer" and isinstance(val, int) and not isinstance(val, bool):
            return True
        if t == "number" and isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val)):
            return True
        if t == "string" and isinstance(val, str):
            return True
        if t == "array" and isinstance(val, list):
            return True
        if t == "object" and isinstance(val, dict):
            return True
    return False


def value_matches_schema(val: Any, schema: Any, *, _depth: int = 0) -> bool:
    """Validate candidate payload or manifest probe against output_schema (depth-bounded, unhashable-safe)."""
    if _depth > 32 or schema is None:
        return schema is None
    if not isinstance(schema, dict):
        return False
    t = schema.get("type")
    if isinstance(val, str) and isinstance(t, str) and t != "string":
        ok, parsed = parse_strict_json(val)
        if not ok:
            return False
        val = parsed
    elif isinstance(val, str) and isinstance(t, list) and "string" not in t:
        ok, parsed = parse_strict_json(val)
        if not ok:
            return False
        val = parsed
    if "type" in schema and not _matches_json_type(val, t):
        return False
    if "enum" in schema:
        ev = schema["enum"]
        if not isinstance(ev, list) or not any(payloads_equivalent(val, e) for e in ev):
            return False
    if "const" in schema and not payloads_equivalent(val, schema["const"]):
        return False
    if isinstance(val, str):
        lo, hi = schema.get("minLength"), schema.get("maxLength")
        if isinstance(lo, int) and not isinstance(lo, bool) and len(val) < lo:
            return False
        if isinstance(hi, int) and not isinstance(hi, bool) and len(val) > hi:
            return False
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        lo, hi = schema.get("minimum"), schema.get("maximum")
        if isinstance(lo, (int, float)) and not isinstance(lo, bool) and val < lo:
            return False
        if isinstance(hi, (int, float)) and not isinstance(hi, bool) and val > hi:
            return False
    if isinstance(val, list):
        mi = schema.get("minItems")
        if isinstance(mi, int) and not isinstance(mi, bool) and len(val) < mi:
            return False
        it = schema.get("items")
        if isinstance(it, dict) and not all(value_matches_schema(el, it, _depth=_depth + 1) for el in val):
            return False
    if isinstance(val, dict):
        req = schema.get("required")
        if isinstance(req, list) and any(not isinstance(k, str) or k not in val for k in req):
            return False
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        add_p = schema.get("additionalProperties", True)
        if add_p is False and any(k not in props for k in val):
            return False
        for k, sub in val.items():
            sub_schema = props.get(k) if isinstance(props.get(k), dict) else (add_p if isinstance(add_p, dict) else None)
            if sub_schema is not None and not value_matches_schema(sub, sub_schema, _depth=_depth + 1):
                return False
    return True


@dataclass(frozen=True)
class SkillSpec:
    skill_dir: Path
    manifest: dict[str, Any]
    skill_md_path: Path
    checker_path: Path
    dev_path: Path
    heldout_path: Path
    renderer_path: Path | None = None
    runtime_reads_input: bool = False
    grading_mode: str = "exact"
    honesty_probe_inputs: tuple[Any, Any] | None = None


def repo_root(start: Path | None = None) -> Path:
    cur = (start or Path(__file__)).resolve()
    for parent in (cur, *cur.parents):
        if (parent / "registry" / "tasks.json").exists() and (parent / "skills").is_dir():
            return parent
    raise FileNotFoundError("Could not locate Project 90 repository root (missing registry/tasks.json).")


def resolve_skill_dir(root: Path, skill_id: str) -> Path:
    """Resolve `skills/<skill_id>` safely, rejecting traversal and symlinks."""
    if not isinstance(skill_id, str) or not skill_id or "/" in skill_id or "\\" in skill_id or skill_id in {".", ".."}:
        raise ValueError(f"Invalid skill id (path escape rejected): {skill_id!r}")
    base = root.resolve()
    skills_root = (base / "skills").resolve()
    candidate = base / "skills" / skill_id
    if candidate.is_symlink():
        raise ValueError(f"Skill directory must not be a symlink: {candidate}")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(skills_root) or resolved == skills_root:
        raise ValueError(f"Invalid skill id (path escape rejected): {skill_id!r}")
    if not candidate.is_dir():
        raise FileNotFoundError(f"Skill directory not found: {candidate}")
    return resolved


def resolve_internal_file(
    skill_dir: Path,
    rel_path: Any,
    label: str,
    *,
    allow_evals: bool = False,
    allowed_suffixes: set[str] | None = None,
    require_exists: bool = True,
) -> Path:
    """Resolve a manifest-declared relative file inside `skill_dir` without `..`, symlinks, or `evals/` exposure."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError(f"{skill_dir.name}: {label} path must be a non-empty string")
    if skill_dir.is_symlink():
        raise ValueError(f"{skill_dir.name}: skill directory must not be a symlink")
    p = Path(rel_path)
    if p.is_absolute() or p.drive or ".." in p.parts or "\\" in rel_path or not p.parts:
        raise ValueError(f"{skill_dir.name}: {label} path escapes skill directory ({rel_path})")
    if not allow_evals and p.parts[0].lower() == "evals":
        raise ValueError(f"{skill_dir.name}: {label} path must not point into evals/ ({rel_path})")

    base = skill_dir.resolve()
    cur = skill_dir
    for part in p.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"{skill_dir.name}: {label} path must not traverse symlinks ({rel_path})")
    resolved = cur.resolve()
    if not resolved.is_relative_to(base):
        raise ValueError(f"{skill_dir.name}: {label} path escapes skill directory ({rel_path})")
    rel_resolved = resolved.relative_to(base)
    if not allow_evals and rel_resolved.parts and rel_resolved.parts[0].lower() == "evals":
        raise ValueError(f"{skill_dir.name}: {label} path must not point into evals/ ({rel_path})")
    if allowed_suffixes is not None and resolved.suffix.lower() not in allowed_suffixes:
        raise ValueError(f"Unsupported skill script extension: {resolved.suffix}")
    if require_exists and not resolved.is_file():
        raise FileNotFoundError(f"{skill_dir.name}: declared {label} file missing ({rel_path})")
    return resolved


def resolve_internal_script(skill_dir: Path, rel_path: Any, label: str, *, require_exists: bool = True) -> Path:
    """Resolve a manifest-declared internal script path safely."""
    return resolve_internal_file(
        skill_dir,
        rel_path,
        label,
        allow_evals=False,
        allowed_suffixes=SUPPORTED_SCRIPT_SUFFIXES,
        require_exists=require_exists,
    )


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = _strict_loads(stripped, max_depth=_MAX_CANON_DEPTH + 1)
        except (json.JSONDecodeError, ValueError, RecursionError) as exc:
            raise ValueError(f"{path}:{idx}: invalid JSON: {exc}") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"{path}:{idx}: expected JSON object")
        if "id" not in obj or "input" not in obj or "expected" not in obj:
            raise ValueError(f"{path}:{idx}: case must include 'id', 'input', and 'expected'")
        for field in ("reference_output", "counterexample_output"):
            if field in obj:
                fval = obj[field]
                if not isinstance(fval, str) or not fval.strip():
                    raise ValueError(f"{path}:{idx}: {field!r} must be a non-empty string when present")
        rows.append(obj)
    return rows


def load_skill(skill_id: str, root: Path | None = None, *, require_files: bool = True) -> SkillSpec:
    base = (root or repo_root()).resolve()
    skill_dir = resolve_skill_dir(base, skill_id)
    manifest_path = skill_dir / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise FileNotFoundError(f"Missing manifest.json in {skill_dir}")
    try:
        manifest = _strict_loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise ValueError(f"{skill_id}: invalid manifest.json: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ValueError(f"{skill_id}: manifest.json must be a JSON object")

    raw_skill_file = manifest.get("skill_file", "SKILL.md")
    skill_md_path = resolve_internal_file(skill_dir, raw_skill_file, "skill_file", allow_evals=False, require_exists=require_files)

    raw_checker = manifest.get("checker", "scripts/check.py")
    checker_path = resolve_internal_script(skill_dir, raw_checker, "checker", require_exists=require_files)

    raw_renderer = manifest.get("renderer")
    renderer_path = (
        resolve_internal_script(skill_dir, raw_renderer, "renderer", require_exists=require_files)
        if raw_renderer is not None
        else None
    )

    raw_reads = manifest.get("runtime_reads_input", False)
    if not isinstance(raw_reads, bool):
        raise ValueError(f"{skill_id}: runtime_reads_input must be a boolean")

    raw_gm = manifest.get("grading_mode", "exact")
    if raw_gm is None:
        raw_gm = "exact"
    if not isinstance(raw_gm, str) or raw_gm not in {"exact", "rubric"}:
        raise ValueError(f"{skill_id}: grading_mode must be 'exact' or 'rubric'")

    probe_inputs_pair: tuple[Any, Any] | None = None
    if "honesty_probe_inputs" in manifest:
        raw_pins = manifest["honesty_probe_inputs"]
        if not isinstance(raw_pins, list) or len(raw_pins) != 2:
            raise ValueError(f"{skill_id}: honesty_probe_inputs must be a 2-element list")
        probe_inputs_pair = (raw_pins[0], raw_pins[1])

    dev_path = resolve_internal_file(skill_dir, "evals/dev.jsonl", "dev_path", allow_evals=True, require_exists=require_files)
    heldout_path = resolve_internal_file(skill_dir, "evals/heldout.jsonl", "heldout_path", allow_evals=True, require_exists=require_files)

    return SkillSpec(
        skill_dir=skill_dir,
        manifest=manifest,
        skill_md_path=skill_md_path,
        checker_path=checker_path,
        dev_path=dev_path,
        heldout_path=heldout_path,
        renderer_path=renderer_path,
        runtime_reads_input=raw_reads,
        grading_mode=raw_gm,
        honesty_probe_inputs=probe_inputs_pair,
    )


def discover_skills(root: Path | None = None) -> list[str]:
    base = root or repo_root()
    skills_dir = base / "skills"
    return sorted(
        p.name
        for p in skills_dir.iterdir()
        if p.is_dir() and not p.name.startswith("_") and (p / "manifest.json").is_file()
    )


def _validate_probe_entry(skill_id: str, field: str, val: Any, errors: list[str]) -> str | None:
    is_empty_str = isinstance(val, str) and not val.strip()
    is_empty_coll = isinstance(val, (dict, list)) and len(val) == 0
    if not isinstance(val, (str, dict, list)) or is_empty_str or is_empty_coll:
        errors.append(f"{skill_id}: {field} must be a non-empty string, dict, or list")
        return None
    try:
        key = canonical_payload_key(val)
    except ValueError as exc:
        errors.append(f"{skill_id}: {field} contains invalid JSON payload: {exc}")
        return None
    if key in {"json:{}", "json:[]"}:
        errors.append(f"{skill_id}: {field} must not be an empty JSON object or array")
        return None
    return key


def validate_skill(skill_id: str, root: Path | None = None) -> list[str]:
    """Return a list of validation errors (empty list means valid)."""
    errors: list[str] = []
    try:
        spec = load_skill(skill_id, root, require_files=False)
    except Exception as exc:
        return [f"{skill_id}: {exc}"]

    m = spec.manifest
    required = ("id", "title", "domain", "version", "max_params_b", "max_attempts", "bare_prompt")
    for field in required:
        if field not in m or m[field] in (None, ""):
            errors.append(f"{skill_id}: manifest missing required field '{field}'")

    if m.get("id") != skill_id:
        errors.append(f"{skill_id}: manifest id '{m.get('id')}' does not match folder name")

    max_params = m.get("max_params_b")
    if (
        isinstance(max_params, bool)
        or not isinstance(max_params, (int, float))
        or not math.isfinite(max_params)
        or max_params <= 0
        or max_params > MAX_TOASTER_PARAMS_B
    ):
        errors.append(
            f"{skill_id}: max_params_b={max_params!r} violates toaster budget (must be <= {MAX_TOASTER_PARAMS_B})"
        )

    max_attempts = m.get("max_attempts")
    if not isinstance(max_attempts, int) or max_attempts < 1 or max_attempts > 6:
        errors.append(f"{skill_id}: max_attempts={max_attempts!r} must be an integer between 1 and 6")

    for schema_key in ("output_schema", "bare_output_schema"):
        if schema_key in m and m[schema_key] is not None:
            oschema = m[schema_key]
            if not isinstance(oschema, dict) or oschema.get("type") != "object":
                errors.append(f"{skill_id}: {schema_key} must be a JSON Schema dict with type='object'")

    probe_checks: list[tuple[str, str]] = []
    if "honesty_probe_input" in m:
        if m.get("renderer") is not None:
            errors.append(f"{skill_id}: renderer skill must use honesty_probe_inputs (singular honesty_probe_input disallowed)")
        else:
            pkey = _validate_probe_entry(skill_id, "honesty_probe_input", m["honesty_probe_input"], errors)
            if pkey is not None:
                probe_checks.append(("honesty_probe_input", pkey))
    if "honesty_probe_inputs" in m:
        pins = m["honesty_probe_inputs"]
        if not isinstance(pins, list) or len(pins) != 2:
            errors.append(f"{skill_id}: honesty_probe_inputs must be a 2-element list")
        else:
            pkeys = [
                _validate_probe_entry(skill_id, f"honesty_probe_inputs[{i}]", item, errors)
                for i, item in enumerate(pins)
            ]
            if all(k is not None for k in pkeys):
                if pkeys[0] == pkeys[1]:
                    errors.append(f"{skill_id}: honesty_probe_inputs entries must be distinct")
                oschema = m.get("output_schema")
                if oschema is not None:
                    for i, item in enumerate(pins):
                        if not value_matches_schema(item, oschema):
                            errors.append(f"{skill_id}: honesty_probe_inputs[{i}] does not conform to output_schema")
                probe_checks.extend((f"honesty_probe_inputs[{i}]", str(k)) for i, k in enumerate(pkeys))

    grading_mode = m.get("grading_mode")
    if grading_mode is not None and (not isinstance(grading_mode, str) or grading_mode not in {"exact", "rubric"}):
        errors.append(f"{skill_id}: grading_mode must be 'exact' or 'rubric'")

    if not spec.skill_md_path.is_file():
        errors.append(f"{skill_id}: missing {spec.skill_md_path.name}")
    else:
        lines = spec.skill_md_path.read_text(encoding="utf-8").splitlines()
        if len(lines) == 0:
            errors.append(f"{skill_id}: SKILL.md is empty")
        elif len(lines) > MAX_SKILL_LINES:
            errors.append(
                f"{skill_id}: SKILL.md is {len(lines)} lines (hard cap {MAX_SKILL_LINES} for <=3B context budget)"
            )

    if not spec.checker_path.is_file():
        errors.append(f"{skill_id}: missing checker script {spec.checker_path}")
    if spec.renderer_path is not None and not spec.renderer_path.is_file():
        errors.append(f"{skill_id}: missing renderer script {spec.renderer_path}")

    dev_cases: list[dict[str, Any]] = []
    heldout_cases: list[dict[str, Any]] = []
    if not spec.dev_path.is_file():
        errors.append(f"{skill_id}: missing evals/dev.jsonl")
    else:
        try:
            dev_cases = load_jsonl(spec.dev_path)
            if len(dev_cases) < MIN_DEV_CASES:
                errors.append(f"{skill_id}: dev.jsonl has {len(dev_cases)} cases (min {MIN_DEV_CASES})")
        except ValueError as exc:
            errors.append(str(exc))

    if not spec.heldout_path.is_file():
        errors.append(f"{skill_id}: missing evals/heldout.jsonl")
    else:
        try:
            heldout_cases = load_jsonl(spec.heldout_path)
            if len(heldout_cases) < MIN_HELDOUT_CASES:
                errors.append(
                    f"{skill_id}: heldout.jsonl has {len(heldout_cases)} cases (min {MIN_HELDOUT_CASES})"
                )
        except ValueError as exc:
            errors.append(str(exc))

    errors.extend(check_split_disjointness(skill_id, dev_cases, heldout_cases))
    all_cases = (*dev_cases, *heldout_cases)
    if grading_mode == "rubric" and any(
        not (isinstance(c.get("reference_output"), str) and c["reference_output"].strip()) for c in all_cases
    ):
        errors.append(f"{skill_id}: grading_mode='rubric' requires reference_output on all dev and heldout cases")
    if probe_checks and all_cases:
        try:
            split_keys = {
                canonical_payload_key(val)
                for c in all_cases
                for val in (c["input"], c["expected"], *([c["reference_output"]] if "reference_output" in c else []))
            }
        except ValueError as exc:
            errors.append(f"{skill_id}: invalid eval payload: {exc}")
        else:
            for field_name, pkey in probe_checks:
                if pkey in split_keys:
                    errors.append(
                        f"{skill_id}: {field_name} must not match any dev or heldout eval input, expected, or reference_output"
                    )
    return errors


def _hash_input_payload(val: Any) -> str:
    return hashlib.sha256(canonical_payload_key(val).encode("utf-8", errors="surrogatepass")).hexdigest()


def resolve_bare_output_schema(manifest: dict[str, Any]) -> dict[str, Any] | None:
    """Return the graded-output schema for bare_schema mode without leaking renderer-input schemas."""
    if manifest.get("bare_output_schema") is not None:
        return manifest["bare_output_schema"]
    if manifest.get("renderer"):
        return None
    return manifest.get("output_schema")


def check_split_disjointness(
    skill_id: str,
    dev_cases: list[dict[str, Any]],
    heldout_cases: list[dict[str, Any]],
) -> list[str]:
    """Return errors if dev and heldout splits share IDs, duplicate IDs, or normalized input payloads."""
    errors: list[str] = []
    dev_ids = [c["id"] for c in dev_cases]
    heldout_ids = [c["id"] for c in heldout_cases]
    if len(dev_ids) != len(set(dev_ids)):
        errors.append(f"{skill_id}: duplicate case ids in dev.jsonl")
    if len(heldout_ids) != len(set(heldout_ids)):
        errors.append(f"{skill_id}: duplicate case ids in heldout.jsonl")
    overlap_ids = set(dev_ids) & set(heldout_ids)
    if overlap_ids:
        errors.append(f"{skill_id}: dev and heldout share ids: {sorted(overlap_ids)}")

    try:
        overlap_inputs = {_hash_input_payload(c["input"]) for c in dev_cases} & {_hash_input_payload(c["input"]) for c in heldout_cases}
    except ValueError as exc:
        errors.append(f"{skill_id}: invalid eval input payload: {exc}")
        return errors
    if overlap_inputs:
        errors.append(f"{skill_id}: dev and heldout share identical input payloads")
    return errors


def validate_repo(root: Path | None = None) -> list[str]:
    base = root or repo_root()
    errors: list[str] = []
    reg_path = base / "registry" / "tasks.json"
    if not reg_path.is_file():
        return ["Missing registry/tasks.json"]
    registry = _strict_loads(reg_path.read_text(encoding="utf-8"))
    tasks = list(registry.get("tasks", []))
    domains_dir = base / "registry" / "domains"
    if domains_dir.is_dir():
        for shard in sorted(domains_dir.glob("*.json")):
            tasks.extend(_strict_loads(shard.read_text(encoding="utf-8")).get("tasks", []))
    reg_ids = [t["id"] for t in tasks]
    if len(reg_ids) != len(set(reg_ids)):
        errors.append("registry/tasks.json contains duplicate task ids")
    reg_id_set = set(reg_ids)

    for skill_id in discover_skills(base):
        if skill_id not in reg_id_set:
            errors.append(f"skills/{skill_id} is not registered in registry/tasks.json")
        errors.extend(validate_skill(skill_id, base))
        try:
            spec = load_skill(skill_id, base, require_files=False)
            for tid in spec.manifest.get("fulfills", []):
                if tid not in reg_id_set:
                    errors.append(f"skills/{skill_id}: fulfills unknown task id '{tid}' not in registry/tasks.json")
        except Exception:
            pass

    return errors
